"""Pitch-class timing in frozen low-band music estimates and the shipped receiver WAVs."""
import argparse
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from scipy.io import wavfile
from threadpoolctl import threadpool_limits


HERE=Path(__file__).resolve().parent
STUDY=HERE.parent/'music-error-budget'
ROOT=HERE.parents[3]
WORK=ROOT/'work/dec02-spectrum'
PROTOCOL='e5970185baa4f113932138140fa731dd306236d074b841d5a6cadb4b66d6f050'
ESTIMATOR='5efc31ef2b1b7d91174c4504c583d13ea8869281355e773ff6b17fd8c9471685'
SHIPPED='b7c5c153fa3c3462c6a0b71671491130d197ce7df3995efcf1a7fc457059becf'
WINDOW=np.hanning(4096)
RATE,HOP,FFT=32000,800,8192
LAG,SHIFT=4,80
PUBLIC=('librosa-brahms','librosa-fishin','librosa-vibeace')
RF=('3205','6140')


def digest(p):
    with p.open('rb') as f:
        import hashlib
        return hashlib.file_digest(f,'sha256').hexdigest()


def raw(pcm):
    return sha256(np.ascontiguousarray(pcm).tobytes()).hexdigest()


def read_pin(path,pin):
    if digest(path)!=pin:
        raise ValueError(f'Changed published pin for {path}')
    return json.loads(path.read_bytes())


def chroma(pcm):
    pcm=np.asarray(pcm,dtype=np.float64)
    if pcm.ndim!=1 or len(pcm)<4096 or not np.isfinite(pcm).all():
        raise ValueError('Invalid music waveform')
    frames=np.lib.stride_tricks.sliding_window_view(pcm,len(WINDOW))[::HOP]
    out=np.full((len(frames),12),1/12)
    present=np.zeros(len(frames),bool)
    rms=np.sqrt(np.mean(frames**2,axis=1))
    flux=np.zeros(len(frames))
    prev=None
    df=RATE/FFT
    lo=int(np.ceil(100/df))
    hi=int(np.floor(4000/df))
    for start in range(0,len(frames),32):
        block=frames[start:start+32]
        amplitude=np.abs(np.fft.rfft((block-block.mean(axis=1,keepdims=True))*WINDOW,n=FFT))
        onset=np.log1p(1000*amplitude[:,int(np.ceil(80/df)):int(8000/df)+1]/(32768*WINDOW.sum()))
        flux[start]=0 if prev is None else np.maximum(0,onset[0]-prev).sum()
        flux[start+1:start+len(block)]=np.maximum(0,np.diff(onset,axis=0)).sum(axis=1)
        prev=onset[-1]
        for j,mag in enumerate(amplitude):
            mx=mag.max()
            if mx==0:
                continue
            region=mag[lo:hi+1]
            peaks=lo+np.flatnonzero((region>mag[lo-1:hi])&(region>mag[lo+1:hi+2])&(region>=mx*10**(-45/20)))
            if not len(peaks):
                continue
            levels=20*np.log10(np.maximum(mag,1e-15))
            prominence=levels[peaks]-np.median(levels[peaks[:,None]+np.arange(-16,17)],axis=1)
            valid=prominence>=6
            peaks, prominence=peaks[valid],prominence[valid]
            if not len(peaks):
                continue
            left,mid,right=levels[peaks-1],levels[peaks],levels[peaks+1]
            offset=np.clip(.5*(left-right)/(left+right-2*mid),-.5,.5)
            notes=69+12*np.log2((peaks+offset)*df/440)
            base=np.floor(notes).astype(int)
            frac=notes-base
            weights=(mag[peaks]/mx)*np.minimum(prominence,24)/24
            hist=np.bincount(base%12,weights=weights*(1-frac),minlength=12)
            hist+=np.bincount((base+1)%12,weights=weights*frac,minlength=12)
            out[start+j]=hist/hist.sum()
            present[start+j]=True
    return dict(pitch=out,present=present,rms=rms,level=np.maximum(-90,20*np.log10(np.maximum(rms,1e-15)/32768)),flux=flux[1:])


def circular(a,b):
    """Columns at k equal sum over time of a[t] times b[t-k]."""
    return np.fft.irfft(np.fft.rfft(a,axis=0)*np.fft.rfft(b,axis=0).conj(),n=len(a),axis=0)


def correlations(ref,est,mask):
    ref=np.asarray(ref).reshape(len(ref),-1)
    est=np.asarray(est).reshape(len(est),-1)
    ok=mask.astype(float)[:,None]
    count=mask.sum()
    if count<2:
        raise ValueError('Insufficient target frames')
    centered=(ref-ref[mask].mean(axis=0))*ok
    numerator=np.sum(circular(centered,est),axis=1)
    sums=circular(ok,est)
    energy=(circular(ok,(est**2).sum(axis=1,keepdims=True))[:,0]-(sums**2).sum(axis=1)/count)
    norm=np.sqrt((centered**2).sum()*np.maximum(0,energy))
    return np.divide(numerator,norm,out=np.zeros(len(ref)),where=norm>1e-20)


def onehot(x):
    return np.eye(12)[x['pitch'].argmax(axis=1)]*x['present'][:,None]


def agreement(target,est,mask):
    return circular(target*mask[:,None],est).sum(axis=1)/mask.sum()


def null(scores):
    if len(scores)<=SHIFT*2:
        raise ValueError('Interval too short for circular controls')
    alternatives=scores[SHIFT:len(scores)-SHIFT+1]
    value=float(scores[0])
    return dict(aligned=value,shift_count=len(alternatives),shift_q95=float(np.quantile(alternatives,.95)),
                shift_median=float(np.median(alternatives)),rank_tail_fraction=float((1+(alternatives>=value-1e-12).sum())/(1+len(alternatives))))


def compare(target,test):
    p,t=target['pitch'],test['pitch']
    active=target['present'] & (target['rms']>=target['rms'].max()*10**(-50/20))
    eligible=active[LAG:]&active[:-LAG]
    change,estimate=p[LAG:]-p[:-LAG],t[LAG:]-t[:-LAG]
    notes,target_notes=onehot(test),onehot(target)
    timing=null(correlations(change,estimate,eligible))
    dominant=null(agreement(target_notes,notes,active))
    shift_corr,shift_dominant=[],[]
    ref=change[eligible]-change[eligible].mean(axis=0)
    pred=estimate[eligible]-estimate[eligible].mean(axis=0)
    denom=np.linalg.norm(ref)*np.linalg.norm(pred)
    for k in range(1,12):
        shift_corr.append(float((ref*np.roll(pred,k,axis=1)).sum()/denom) if denom else 0.)
        shift_dominant.append(float((target_notes[active]*np.roll(notes,k,axis=1)[active]).sum()/active.sum()))
    for row,transpose in ((timing,shift_corr),(dominant,shift_dominant)):
        row.update(transpositions_1_to_11=transpose,best_wrong_transposition=max(transpose))
    material=(timing['aligned']>=.15 and timing['aligned']>timing['shift_q95'] and timing['aligned']>max(shift_corr)
              and dominant['aligned']>1/12 and dominant['aligned']>dominant['shift_q95'])
    aux={}
    for k in ('level','flux'):
        a,b=target[k],test[k]
        value=null(correlations(a,b,np.ones(len(a),bool)))
        value['above_registered_null']=value['aligned']>=.2 and value['aligned']>value['shift_q95']
        aux[k]=value
    return dict(frames=len(p),eligible_chroma_frames=int(active.sum()),eligible_change_frames=int(eligible.sum()),
                estimate_with_peaks=int(test['present'].sum()),chroma_change=timing,dominant_class_agreement=dominant,
                secondary=aux,passes_pitch_class_test=bool(material))


def synthetic():
    rng=np.random.default_rng(20270205)
    notes=np.concatenate([rng.permutation(np.arange(60,72)) for _ in range(4)])
    n=16000
    t=np.arange(n)/RATE
    envelope=np.maximum(0,np.minimum.reduce([np.ones(n),t/.025,(.5-t)/.025]))
    def waveform(harmonics,transpose):
        blocks=[]
        for note in notes:
            hz=440*2**((int(note)+transpose-69)/12)
            sig=sum(a*np.sin(2*np.pi*hz*h*t+.16*h) for h,a in enumerate(harmonics,1))
            blocks.append(12000*sig*envelope)
        return np.concatenate(blocks)
    reference=chroma(waveform((1,.34,.18,.09),0))
    same=chroma(waveform((.83,.28,.25,.13),0))
    wrong=chroma(waveform((.83,.28,.25,.13),3))
    center=(2048+HOP*np.arange(len(same['pitch'])))/RATE
    expected=notes[(center/.5).astype(int)]%12
    interior=(center%.5>=.1)&(center%.5<=.4)
    acc=lambda z:float(np.mean((z['pitch'][interior].argmax(axis=1)==expected[interior]) & z['present'][interior]))
    aligned,transposed=compare(reference,same),compare(reference,wrong)
    if min(acc(reference),acc(same))<=.9 or not aligned['passes_pitch_class_test'] or transposed['passes_pitch_class_test'] or acc(wrong)>=.1:
        raise ValueError('Synthetic matched or wrong-transposition control failed')
    return dict(seed=20270205,pure_harmonic_notes=len(notes),interior_frames=int(interior.sum()),
                reference_note_accuracy=acc(reference),other_timbre_note_accuracy=acc(same),wrong_note_accuracy=acc(wrong),
                same_schedule=aligned,transposed_three_semitones=transposed)


def frozen():
    spec=importlib.util.spec_from_file_location('previous_music_quality',STUDY/'score_waveforms.py')
    prior=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(prior)
    args=SimpleNamespace(original=WORK/'music-waveform-training',estimator=WORK/'music-error-budget/estimator',iq=prior.old.RAW_IQ)
    old=read_pin(prior.OLD/'result.json',prior.OLD_SHA)
    read_pin(args.estimator/'manifest.json',ESTIMATOR)
    source,_=prior.freeze(args,old)
    sealed={}
    for name,(coords,sel,arms,meta) in source.items():
        sealed[name]=dict(coords=coords[sel],old=arms['old']['samples'][sel].ravel(),coarse=arms['coarse']['samples'][sel].ravel(),
                          donors=meta['new_estimator_donors'])
    production=read_pin(ROOT/'examples/receiver-control/estimated-music/replays.json',SHIPPED)
    wave_pins={}
    for ch in RF:
        name='nov27-'+ch
        row=production['replays'][name]
        folder=WORK/'estimated-music'/name/'estimated-music'
        files=json.loads((folder/'report.json').read_bytes())['files']
        if len(files)!=1:
            raise ValueError('Unexpected separate-file boundary on November 27')
        f=files[0]
        path=folder/f['file']
        if digest(path)!=f['sha256'] or f['sha256']!=row['music_files'][0]['sha256']:
            raise ValueError('Shipped WAV hash mismatch')
        rate,audio=wavfile.read(path)
        coord=sealed[ch]['coords']
        first=f['first_native_tick']*20+f['first_slot']
        if rate!=32000 or audio.dtype!=np.int16 or len(coord)!=600:
            raise ValueError('Wrong production sample rate or grid')
        np.testing.assert_array_equal(coord,np.arange(2631293400,2631294000))
        crop=audio.reshape(-1,640)[coord-first].ravel()
        np.testing.assert_array_equal(crop,sealed[ch]['coarse'])
        if raw(crop)!=row['research_match']['fixed_pcm_s16le_sha256']:
            raise ValueError('Production crop hash mismatch')
        wave_pins[ch]=dict(shipped_wav_sha256=digest(path),excerpt_signed_pcm_sha256=raw(crop),samples=len(crop),
                           iq_sha256=row['source_sha256'],native_projection_sha256=row['native_projection_sha256'])
    for arm in ('coarse','old'):
        np.testing.assert_array_equal(sealed['3205'][arm],sealed['6140'][arm])
    return prior,old,sealed,wave_pins


def run(output):
    if digest(HERE/'protocol.md')!=PROTOCOL:
        raise ValueError('Changed protocol')
    control=synthetic()
    prior,old,pred,pins=frozen()
    # Every estimate and both shipped frequency crops are now verified; targets enter here.
    ref={}
    for name in PUBLIC:
        p=WORK/'music-waveform-training/input/pcm'/(name+'.npy')
        a=np.load(p,allow_pickle=False)
        if raw(a)!=old['folds'][name]['stock_pcm_sha256']:
            raise ValueError('Public stock reference changed')
        ref[name]=a[pred[name]['coords']].ravel()
    ids,_,wave,_,_,info=prior.old.history.reference()
    if info!=old['historical_reference']:
        raise ValueError('Historical comparator provenance differs')
    lo,hi=info['fixed_reference_samples']
    np.testing.assert_array_equal(ids[lo//640:hi//640],pred['3205']['coords'])
    ref['3205']=wave[lo:hi]
    results={}
    for name,wave in ref.items():
        target=chroma(wave)
        rows={}
        for arm in ('old','coarse'):
            estimate=pred[name][arm]
            if estimate.shape!=wave.shape:
                raise ValueError('Estimate and comparator clocks differ')
            rows[arm]=dict(pcm_sha256=raw(estimate),**compare(target,chroma(estimate)))
        results[name]=dict(seconds=len(wave)/RATE,scored_words=len(wave)//640,reference_pcm_sha256=raw(wave),
                           training_donors=pred[name]['donors'],arms=rows)
    coarse=results['3205']['arms']['coarse']
    n_public=sum(r['arms']['coarse']['passes_pitch_class_test'] for n,r in results.items() if n in PUBLIC)
    report=dict(protocol_sha256=PROTOCOL,scorer_sha256=digest(Path(__file__)),old_study_sha256=prior.OLD_SHA,
        coarse_manifest_sha256=ESTIMATOR,shipped_receiver_replays_sha256=SHIPPED,synthetic=control,
        independently_shipped_frequencies=pins,common_radio_excerpt_identical=True,historical_reference=info,sources=results,
        distinct_sources=4,replicated_rf_comparisons_counted_once=True,public_passing_coarse=n_public,
        rf_passing_coarse=coarse['passes_pitch_class_test'],overall_pitch_class_gate=bool(n_public>=2 and coarse['passes_pitch_class_test']))
    with output.open('x') as f:
        json.dump(report,f,indent=2,allow_nan=False)
        f.write('\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    with threadpool_limits(limits=1):
        run(p.parse_args().output)
