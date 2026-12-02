"""Fit on studio training mixtures, freeze test predictions and gate the four IQ trials."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import numpy as np
import soundfile as sf
from scipy.io import wavfile
from scipy.ndimage import binary_erosion
from scipy.signal import resample_poly

from measure import CAL,DEST,FIELD,HERE,OUT,SECTIONS,check,flux,hits,read,save,sha
from score import evaluate,inspect,panel
from studio import LEARN, REGISTER, corpus,feature

CONTEXT='aa74bdb22c1d98db1bb4702bb5d2e0375fe4dd50826ffd166649d65dfd6a833e'


def regress():
    receipt=read(LEARN/'features.json')
    assert receipt['protocol']==REGISTER and receipt['reader']==sha(HERE/'studio.py')
    all_x=[]; all_y=[]
    for key,row in receipt['rows'].items():
        if row['training']:
            with np.load(check(LEARN/(key+'-features.npz'),row['sha256'])) as data:
                y=data['y'][7:-7]
                all_x.append(data['x'][7:-7])
                all_y.append((y-y.mean())/max(1e-8,y.std()))
    x=np.concatenate(all_x).astype('f8'); y=np.concatenate(all_y)
    mean=x.mean(0); scale=np.maximum(1e-8,x.std(0))
    x=(x-mean)/scale
    coeff=np.linalg.solve(x.T@x+np.eye(x.shape[1])*(.01*len(x)),x.T@y)
    model=LEARN/'onset-model.npz'
    np.savez(model,mean=mean,scale=scale,coeff=coeff)
    pred={}
    for key,row in receipt['rows'].items():
        if not row['training']:
            with np.load(check(LEARN/(key+'-features.npz'),row['sha256'])) as data:
                assert 'y' not in data
                pred[key]=((data['x']-mean)/scale)@coeff
    dest=LEARN/'test-forecasts.npz'
    np.savez(dest,**pred)
    save(LEARN/'forecast.json',dict(protocol=REGISTER,reader=sha(__file__),sources=sha(LEARN/'features.json'),
        fit_songs=len(all_y),fit_frames=len(y),test_songs=len(pred),features=x.shape[1],
        model_sha256=sha(model),predictions_sha256=sha(dest)))


def pooled(records,key):
    count=np.sum([[x['events'][key][name] for name in ('matches','query','target')] for x in records],axis=0)
    m,q,t=map(int,count)
    return dict(matches=m,query=q,target=t,recall=m/max(1,t),precision=m/max(1,q),f1=2*m/max(1,q+t))


def studio_test():
    frozen=read(LEARN/'forecast.json')
    original=read(check(LEARN/'features.json',frozen['sources']))
    rows={}
    with ZipFile(check(CAL/'controls.zip',corpus.ARCHIVE)) as z, TemporaryDirectory() as tmp, \
            np.load(check(LEARN/'test-forecasts.npz',frozen['predictions_sha256'])) as predictions:
        for key in predictions.files:
            row=original['rows'][key]
            assert not row['training'] and row['member'].startswith('test/')
            path=Path(tmp)/'track.mp4'
            path.write_bytes(z.read(row['member']))
            q=predictions[key]
            d=flux(corpus.decode_studio(path,1,16000),0,len(q),False)
            non=sum(corpus.decode_studio(path,i,16000) for i in (2,3,4))
            n=flux(non,0,len(q),False)
            mask=np.ones(len(q),bool); mask[:7]=False; mask[-7:]=False
            seq=panel(q,mask,hits(q,mask),d,n)
            stats=evaluate([seq])
            rows[key]=dict(member=row['member'],words=len(q),true_drum_mean=float(d.mean()),**stats)
    assert len(rows)==50
    lead=np.array([r['aligned']['drum_strength']-max(r[k]['drum_strength'] for k in ('minus_two','plus_two')) for r in rows.values()])
    rng=np.random.default_rng(6742)
    bounds=np.percentile(np.mean(lead[rng.integers(0,len(lead),(2000,len(lead)))],axis=1),[2.5,97.5])
    merged={}
    for clock in ('aligned','minus_two','plus_two'):
        records=[r[clock] for r in rows.values()]
        merged[clock]={k:pooled(records,k) for k in records[0]['events']}
        for k in ('drum_strength','drum_partial','non_drum_strength','non_drum_partial'):
            merged[clock][k+'_median']=float(np.median([r[k] for r in records]))
    a=merged['aligned']; controls=[merged[s] for s in ('minus_two','plus_two')]
    gates=dict(studio_median_correlation=a['drum_strength_median']>=.2,
        bootstrap_advantage=bounds[0]>0, event_advantage=a['drum']['f1']>max(s['drum']['f1'] for s in controls)+.05,
        isolated_drum_advantage=a['isolated_drum']['recall']>max(s['isolated_drum']['recall'] for s in controls))
    return dict(protocol=REGISTER,forecast=frozen,rows=rows,pooled=merged,
                paired_mean_corr_minus_strongest_displacement_95=bounds.tolist(),
                criteria={k:bool(v) for k,v in gates.items()},passed=all(gates.values()))


def broadcast_forecasts():
    orig=read(OUT/'queries.json')
    weights=read(LEARN/'forecast.json')
    seals={}
    with np.load(check(LEARN/'onset-model.npz',weights['model_sha256'])) as m:
        for label,(group,start,ref,n) in SECTIONS.items():
            row=orig['rows'][label]
            d=FIELD/'programme-listening'/DEST[group]
            rep=read(d/'report.json'); item=rep['music']['files'][0]
            fs,wav=wavfile.read(check(d/item['file'],row['pcm_wav_sha256']))
            assert fs==32000 and wav.dtype==np.int16 and rep['iq_sha256']==row['iq_sha256']
            v=np.zeros(len(wav)//640,bool)
            for ix,length in item['received_ranges']: v[ix:ix+length]=True
            mask=binary_erosion(v,structure=np.ones(21,bool))[round(50*start):round(50*start)+n]
            assert not wav.reshape(-1,640)[~v].any()
            x=feature(resample_poly(wav.astype(float)/32768,1,2),start,n)
            q=((x-m['mean'])/m['scale'])@m['coeff']
            out=LEARN/(label+'-forecast.npz')
            np.savez(out,q=q,mask=mask,hits=hits(q,mask))
            seals[label]=dict(native_first=row['native_first'],iq=row['iq_sha256'],
                             signed_music=row['pcm_wav_sha256'],eligible=int(mask.sum()),forecast=sha(out))
    save(LEARN/'broadcast-seal.json',dict(protocol=REGISTER,context=CONTEXT,
        model=weights['model_sha256'],query_reader=sha(__file__),sources=seals))


def broadcast_score():
    seals=read(LEARN/'broadcast-seal.json')
    ref=read(OUT/'performance-references.json')
    reference_ok=read(HERE/'results.json')['calibration']['passed']
    seq={}
    for name,s in seals['sources'].items():
        with np.load(check(LEARN/(name+'-forecast.npz'),s['forecast'])) as q, \
             np.load(check(OUT/(name+'-reference.npz'),ref['rows'][name]['sha256'])) as r:
            seq[name]=panel(q['q'],q['mask'],q['hits'],r['drum'],r['non_drum'])
    results={}
    for title,keys in [*[(k,[k]) for k in SECTIONS],('cd-pooled',['cd-primary','cd-second'])]:
        stats=evaluate([seq[k] for k in keys])
        stats['drum_timing_attributed']=reference_ok and stats['meets_performance_criteria']
        if stats['drum_timing_attributed']:
            click=np.rint(11000*np.sin(2*np.pi*1100*np.arange(640)/32000)*np.hanning(640)).astype('<i2')
            audio=[]
            for k in keys:
                p=seq[k]
                assert p['mask'][p['qhits']].all()
                wave=np.zeros((len(p['mask']),640),dtype='<i2')
                wave[p['qhits']]=click
                audio.append(wave.ravel())
            out=HERE/(title+'-learned-onsets.flac')
            x=np.concatenate(audio); sf.write(out,x,32000,subtype='PCM_16')
            y,fs=sf.read(out,dtype='int16')
            np.testing.assert_array_equal(y,x)
            assert fs==32000
            stats['clicks']=dict(file=out.name,sha256=sha(out),seconds=len(x)/32000)
        results[title]=stats
    return dict(seals=seals,results=results)


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('step',choices=['train','test','broadcast'])
    args=p.parse_args()
    check(HERE/'learned-protocol.md',REGISTER);check(HERE/'learned-context.md',CONTEXT)
    if args.step=='train': regress()
    elif args.step=='test': save(HERE/'studio-test.json',studio_test())
    elif read(HERE/'studio-test.json')['passed']:
        broadcast_forecasts()
        save(HERE/'learned-performance.json',broadcast_score())
    else:
        print('Studio transfer gate did not clear.')
