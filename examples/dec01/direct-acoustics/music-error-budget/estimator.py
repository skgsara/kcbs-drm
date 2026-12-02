"""Predict source-disjoint fine music magnitudes and render them on the 20 ms score grid."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from hashlib import file_digest, sha256
import json
from pathlib import Path
import sys

import numpy as np
from scipy import linalg, sparse
from threadpoolctl import threadpool_limits


HERE = Path(__file__).resolve().parent
ACOUSTICS = HERE.parent
ROOT = ACOUSTICS.parents[2]
MUSIC = ACOUSTICS/'music-waveform-training'
PRIOR = ROOT/'work/dec02-spectrum/music-waveform-training'
INPUT = PRIOR/'input'
OUT = ROOT/'work/dec02-spectrum/music-error-budget/estimator'
PROTOCOL = '4ada89b6b27dbaddac2aea207382426112a0da0f91200095a7ff2a18320a9725'
INPUT_SHA = 'd05fe668b98dee48cf8bcaeb4da798b07700c8aef5641ec46f60f4619ebd7f37'
TRAINING_SHA = 'ca7bf986007298c861e4edf12e18196721806908c8e67ddf050bcfcac69ca166'
RESULT_SHA = '6bb042653973148e61779f52faa66c53610af3f55375173b5056a7c30b30258b'
sys.path[:0] = [str(ACOUSTICS/'on-air-music-quality'),str(MUSIC)]
import predict as receiver
from train_music import direct_parameters
from evs_direct_tcx_pitch import tcx_ltp_pitch_fields

NAMES = tuple(s for s,_ in receiver.DONORS)
VISIBLE = receiver.VISIBLE
FREQ = np.arange(1,160)*50.
WIDTH, STEP = 640, 320
WINDOW = np.hanning(WIDTH)
CENTERS = receiver.model.CENTERS
BASIS = np.column_stack([np.interp(2595*np.log10(1+FREQ/700),CENTERS,col) for col in np.eye(32)])
U = linalg.orth(BASIS)
COARSE = U @ U.T
FINE = np.eye(len(FREQ))-COARSE
REGIONS = [(FREQ>=a)&(FREQ<b) for a,b in ((50,500),(500,1500),(1500,4000),(4000,8000))]
L2 = 64.


def digest(path):
    with path.open('rb') as f:
        return file_digest(f,'sha256').hexdigest()


def checked(path, expected):
    if digest(path)!=expected:
        raise ValueError(f'Checksum mismatch for {path}')
    return path


def read(path):
    return json.loads(path.read_bytes())


def save(path, row):
    content=json.dumps(row,indent=2,allow_nan=False)+'\n'
    if path.exists():
        if path.read_text()!=content:
            raise ValueError(f'Existing receipt differs: {path}')
    else:
        with path.open('x') as f:
            f.write(content)


def raw(a):
    return sha256(np.ascontiguousarray(a).tobytes()).hexdigest()


def registry():
    checked(HERE/'estimator-protocol.md',PROTOCOL)
    return (read(checked(INPUT/'manifest.json',INPUT_SHA)),
            read(checked(MUSIC/'training.json',TRAINING_SHA)),
            read(checked(MUSIC/'result.json',RESULT_SHA)))


@lru_cache(maxsize=256)
def combs(mode, byte_six):
    word=np.zeros(33,np.uint8)
    word[0],word[6]=mode,byte_six
    evidence=tcx_ltp_pitch_fields(word,VISIBLE)
    result=np.zeros((len(FREQ),3))
    if not evidence:
        return result
    (lo,hi),(a,b)=sorted((evidence['short_lag_samples'],evidence['long_lag_samples']))
    ranges=[(lo,max(hi,b))] if a<=hi else [(lo,hi),(a,b)]
    total=sum(y-x for x,y in ranges)
    multiples=FREQ[:,None]*np.arange(1,4)/12800
    for x,y in ranges:
        result+=(y-x)/total*np.cos(np.pi*(x+y)*multiples)*np.sinc((y-x)*multiples)
    return result


def build_input(entry):
    path=checked(INPUT/entry['file'],entry['sha256'])
    with np.load(path,allow_pickle=False) as archive:
        coords,words,mask,bands,runs,score_mask=(archive[k] for k in ('coords','words','observed','bands','runs','score_mask'))
    if (not np.array_equal(mask,np.broadcast_to(VISIBLE,words.shape)) or words[:,~VISIBLE].any()
            or len(words)!=len(coords) or raw(words)!=entry['words_sha256'] or raw(bands)!=entry['full_bands_sha256']):
        raise ValueError('Incorrect received word mask or frozen Ridge')
    n=len(coords)
    row=np.arange(n)
    before,after=row-1,row+1
    for start,end in runs:
        if start>=end or np.any(np.diff(coords[start:end])!=1):
            raise ValueError('Broken native run')
        before[start],after[end-1]=start,end-1
    categories=[words[:,0].astype(np.int32)]
    offset=256
    for column in np.flatnonzero(VISIBLE)[1:]:
        for value in (words[:,column]>>4,words[:,column]&15):
            categories.append(offset+value.astype(np.int32))
            offset+=16
    if offset!=928:
        raise ValueError('Unexpected received category count')
    ix=np.stack(categories,axis=1)
    oh=sparse.csr_matrix((np.ones(ix.size), (np.repeat(row,ix.shape[1]),ix.ravel())),shape=(n,offset))
    cats=sparse.hstack((oh,(oh[before]+oh[after])*.5),format='csr')
    b=bands.astype(float)
    continuous=np.column_stack((b,(b[before]+b[after])*.5-b,b[after]-b[before],
                                direct_parameters(words,mask))).astype(float,copy=False)
    harmonic=np.stack([combs(int(w[0]),int(w[6])) for w in words])
    return dict(coords=coords, words=words, runs=runs, score_mask=score_mask,
                categories=cats, continuous=continuous,harmonic=harmonic)


def fit_harmonics(harmonic,target,weights):
    result=[]
    for mask in REGIONS:
        h=harmonic[:,mask,:].reshape(-1,3)
        w=np.repeat(weights,int(mask.sum()))
        gram=h.T @ (w[:,None]*h)
        gram.flat[::4]+=L2
        result.append(linalg.solve(gram,h.T @ (w*target[:,mask].ravel()),assume_a='pos'))
    return np.stack(result)


def physical(harmonics,coef):
    detail=np.empty(harmonics.shape[:2],float)
    for mask,b in zip(REGIONS,coef,strict=True):
        detail[:,mask]=harmonics[:,mask] @ b
    return detail @ FINE


def design(cats,continuous,mean,scale):
    z=np.clip((continuous-mean)/scale,-6,6)
    return sparse.hstack((cats,sparse.csr_matrix(z)),format='csr')


def learn(names, predictions, pcm_pins):
    categories,continuous,harmonics,targets,masses=[],[],[],[],[]
    counts={}
    for name in names:
        row=predictions[name]
        if name in row['ridge_training_sources']:
            raise ValueError('Correction-training donor entered its own initial Ridge')
        item=build_input(row)
        p=pcm_pins[name]
        pcm=np.load(checked(INPUT/p['file'],p['sha256']),allow_pickle=False)
        if pcm.shape!=(len(item['coords']),WIDTH) or raw(pcm)!=p['decoded_pcm_sha256'] or pcm.dtype!='<i2':
            raise ValueError('Stock donor identity or clock mismatch')
        active=np.mean(pcm.astype(float)**2,axis=1)>(32768*10**(-60/20))**2
        counts[name]=int(active.sum())
        low=np.log1p(np.abs(np.fft.rfft(pcm[active]*WINDOW,axis=1))[:,1:160])
        categories.append(item['categories'][active]); continuous.append(item['continuous'][active])
        harmonics.append(item['harmonic'][active]); targets.append(low @ FINE)
        masses.append(np.full(active.sum(),2400/active.sum()))
    cats=sparse.vstack(categories,format='csr')
    continuous=np.concatenate(continuous); harmonic=np.concatenate(harmonics); y=np.concatenate(targets)
    w=np.concatenate(masses)
    mean=np.average(continuous,axis=0,weights=w)
    scale=np.maximum(np.sqrt(np.average((continuous-mean)**2,axis=0,weights=w)),.1)
    h_coef=fit_harmonics(harmonic,y,w)
    y-=physical(harmonic,h_coef)
    x=design(cats,continuous,mean,scale)
    feature_mean=np.asarray(x.T @ w).ravel()/w.sum()
    center=np.average(y,axis=0,weights=w)
    weighted=x.multiply(w[:,None]).tocsr()
    gram=(x.T @ weighted).toarray()-w.sum()*np.outer(feature_mean,feature_mean)
    gram.flat[::len(gram)+1]+=L2
    coef=linalg.solve(gram,weighted.T @ (y-center),assume_a='pos')
    offset=center-feature_mean@coef
    return dict(mean=mean,scale=scale,coef=coef,offset=offset,harmonic_coef=h_coef),counts


def predict_detail(item, weights):
    x=design(item['categories'],item['continuous'],weights['mean'],weights['scale'])
    out=(x @ weights['coef']+weights['offset']+physical(item['harmonic'],weights['harmonic_coef'])) @ FINE
    return out / np.maximum(1,np.max(np.abs(out),axis=1)/np.log(2))[:,None]


def analysis(wave):
    padded=np.pad(wave,(STEP,STEP))
    frames=np.lib.stride_tricks.sliding_window_view(padded,WIDTH)[::STEP]
    return np.fft.rfft(frames*WINDOW,axis=1)


def inverse(spectrum,norm):
    blocks=np.fft.irfft(spectrum,n=WIDTH,axis=1)*WINDOW
    padded=np.zeros(len(norm))
    padded[:-STEP]+=blocks[:,:STEP].ravel()
    padded[STEP:]+=blocks[:,STEP:].ravel()
    return padded[STEP:-STEP]/norm[STEP:-STEP]


def project_wave(target,initial_phase,norm):
    phase=initial_phase
    for _ in range(12):
        reanalyzed=analysis(inverse(target*phase,norm))
        phase=reanalyzed/np.maximum(np.abs(reanalyzed),np.finfo(float).tiny)
        phase[np.abs(reanalyzed)==0]=1
    return inverse(target*phase,norm)


def run_wave(original,details):
    frequency=analysis(original.ravel())
    mag=np.abs(frequency)
    phase=frequency/np.maximum(mag,np.finfo(float).tiny)
    phase[mag==0]=1
    coarse=np.log1p(mag[:,1:160]) @ COARSE
    w2=WINDOW**2
    norm=np.zeros((len(frequency)+1)*STEP)
    norm[:-STEP]=np.tile(w2[:STEP],len(frequency))
    norm[STEP:]+=np.tile(w2[STEP:],len(frequency))
    for arm,delta in details.items():
        low=coarse.copy()
        low[1::2]+=delta
        low[2:-1:2]=(low[1:-2:2]+low[3::2])*.5
        target=mag.copy()
        target[:,1:160]=np.maximum(0,np.expm1(low))
        yield arm,project_wave(target,phase,norm).reshape(-1,WIDTH)


def export(out, name, fold, entry, weights, fit, prior_receipt, model_pin):
    item=build_input(entry)
    coords=item['coords']
    score_mask=item['score_mask']
    model=checked(PRIOR/'models'/(name+'.npz'),model_pin['output_sha256'])
    if entry['sha256']!=model_pin['input_sha256']:
        raise ValueError('Original frozen correction used different received inputs')
    with np.load(model,allow_pickle=False) as z:
        np.testing.assert_array_equal(coords,z['coordinates'])
        bands=z['candidate']
    if name in receiver.PROJECTIONS:
        iq=ROOT/'work/dec01-iq/nov27-research'/f'KCBS2_20261127T061722Z_{name}kHz_IQ.wav'
        native=INPUT/f'radio-reproduction/rf-{name}/transport/direct-slots.npz'
        checksum,proj_sha=receiver.PROJECTIONS[name]
        checked(iq,checksum); checked(native,proj_sha)
        with np.load(native,allow_pickle=False) as z:
            available=z['direct_octet_mask'][:,:,VISIBLE].all(axis=2)
            words=np.where(VISIBLE,z['direct_octets'][available],np.uint8(0))
            ticks=(z['ticks'][:,None]*20+np.arange(20))[available]
        np.testing.assert_array_equal(item['words'],words); np.testing.assert_array_equal(ticks,coords)
        np.testing.assert_array_equal(coords[score_mask],np.arange(2631293400,2631294000))
    delta=predict_detail(item,weights)
    order=np.arange(len(coords)); mode=item['words'][:,0]
    for m in sorted(set(mode)):
        ids=np.flatnonzero(mode==m)
        order[ids]=np.random.default_rng([20261202,174,int(m)]).permutation(ids)
    details=dict(coarse=np.zeros_like(delta),candidate=delta,shuffle=delta[order])
    pcm={k:np.empty((len(coords),WIDTH),'<i2') for k in details}
    stats={k:dict(energy=0.,peak=0.,clip=0) for k in details}
    old=np.empty_like(pcm['coarse'])
    for start,end in item['runs']:
        sl=slice(start,end)
        prior_wave=receiver.synthesize(bands[sl],coords[sl])
        old[sl]=np.clip(np.rint(prior_wave),-32768,32767).astype('<i2')
        for key,wave in run_wave(prior_wave,{k:v[sl] for k,v in details.items()}):
            if not np.isfinite(wave).all():
                raise ValueError(f'Nonfinite {key} waveform for {name}')
            sv=wave[score_mask[sl]]
            if sv.size:
                s=stats[key]
                s['energy']+=np.sum((sv/32768)**2)
                s['peak']=max(s['peak'],float(np.max(np.abs(sv))/32768))
                quantized=np.rint(sv)
                s['clip']+=int(np.sum((quantized< -32768)|(quantized>32767)))
            pcm[key][sl]=np.clip(np.rint(wave),-32768,32767).astype('<i2')
    prior_sha=prior_receipt['arms']['candidate']['in_memory_waveform_sha256']
    if raw(old[score_mask])!=prior_sha:
        raise ValueError(f'Did not reproduce frozen baseline waveform: {name}')
    arrays=dict(coordinates=coords,**pcm)
    for key,s in stats.items():
        arrays[key+'_raw_rms']=np.sqrt(s['energy']/(score_mask.sum()*WIDTH))
        arrays[key+'_raw_peak']=s['peak']
        arrays[key+'_clip_count']=s['clip']
    file=out/(name+'.npz')
    with file.open('xb') as f:
        np.savez_compressed(f,**arrays)
    return dict(file=file.name,sha256=digest(file),fold=fold,donors=fit['donors'],
                weights_sha256=fit['weights_sha256'],input_sha256=entry['sha256'],prior_bands_npz_sha256=digest(model),
                prior_scored_waveform_sha256=prior_sha,active_training_words=fit['active_training_words'],
                available_words=len(coords),scored_words=int(score_mask.sum()),scored_native_start=int(coords[score_mask][0]),
                tcx_union_available_scored=int(np.count_nonzero(np.any(item['harmonic'][score_mask]!=0,axis=(1,2)))),
                shuffle_moved=int(np.count_nonzero(order!=np.arange(len(coords)))),
                scored_fine_ln_amplitude_sha256={k:raw(v[score_mask]) for k,v in details.items()},
                signed_scored_pcm_sha256={k:raw(v[score_mask]) for k,v in pcm.items()})


def fold(task):
    out,i=task
    reg,trained,old=registry()
    tag=str(i) if i<3 else 'rf'
    rows={e['source']:e for e in reg['predictions'] if e['fold']==tag}
    donors=[s for j,s in enumerate(NAMES) if j!=i]
    test=[NAMES[i]] if i<3 else list(receiver.PROJECTIONS)
    if any(set(rows[n]['ridge_training_sources'])!=set(donors)-{n} for n in donors+test):
        raise ValueError('Held-out recording enters an initial Ridge model')
    w,counts=learn(donors, rows, {p['source']:p for p in reg['donor_pcm']})
    path=out/f'weights-{i}.npz'
    with path.open('xb') as f:
        np.savez_compressed(f,**w)
    fit=dict(fold=i,donors=donors,weights_sha256=digest(path),active_training_words=counts,
             training_feature_hashes={n:rows[n]['sha256'] for n in donors})
    old_fold=trained['folds'][i]
    if sorted(old_fold['donors'])!=sorted(donors) or old_fold['fold']!=i:
        raise ValueError('Previous frozen prior used a different donor fold')
    output={}
    for name in test:
        report=old['folds' if i<3 else 'receivers'][name]
        output[name]=export(out,name,i,rows[name],w,fit,report,old_fold['predictions'][name])
        print(f'Frozen {name} on fold {i}',flush=True)
    save(out/f'fold-{i}.json',dict(**fit,sources=output))
    return output


def main(out, workers):
    out.mkdir(exist_ok=True,parents=True)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        groups=list(pool.map(fold,[(out,i) for i in range(4)]))
    sources={k:v for group in groups for k,v in group.items()}
    if list(sources)!=[*NAMES,*receiver.PROJECTIONS]:
        raise ValueError('Incomplete test roster')
    first,second=(sources[n] for n in receiver.PROJECTIONS)
    for key in ('coarse','candidate'):
        if first['signed_scored_pcm_sha256'][key]!=second['signed_scored_pcm_sha256'][key]:
            raise ValueError('Independent RF playback disagrees over the registered interval')
    save(out/'manifest.json',dict(protocol_sha256=PROTOCOL,code_sha256=digest(Path(__file__)),
         previous_input_sha256=INPUT_SHA,previous_training_sha256=TRAINING_SHA,previous_quality_sha256=RESULT_SHA,
         sources=sources))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,default=OUT)
    p.add_argument('--workers',type=int,choices=range(1,5),default=2)
    args=p.parse_args()
    with threadpool_limits(limits=1):
        main(args.output.resolve(),args.workers)
