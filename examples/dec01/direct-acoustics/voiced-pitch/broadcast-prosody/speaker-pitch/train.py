"""Choose the absolute VOICED correction by leaving each complete Seoul speaker out."""
from hashlib import sha256
import numpy as np
from model import HERE,FIELD,WORK,DONORS,REGISTER,checked,read,save,sha,schedules,predictors,corrected,fit,predict
from voiced import voiced_pitch_bounds
from voiced_score import word_pitch


def fraction(estimate,ref):
    ok=np.isfinite(ref)
    distance=1200*np.abs(np.log2(estimate[ok]/ref[ok]))
    return dict(hits=int((distance<=100).sum()),denominator=int(ok.sum()),measurable=int(np.isfinite(distance).sum()),
                fraction=float((distance<=100).mean()),mean_abs_cents=float(distance.mean()))


def prepare(root,name,manifest):
    source=read(checked(root/name/'manifest.json',manifest))
    archive=checked(root/name/'features.npz',source['files']['features.npz'])
    with np.load(archive) as z:
        words,mask,coord=z['words'],z['observed'],z['coords']
        ordinal=z['local_coords']
    stream=checked(root/name/'speech.192',source['files']['speech.192'])
    d=np.fromfile(stream,'<u2').reshape(-1,266)
    assert np.all(d[:,:2]==[0x6b21,264]) and np.isin(d[:,2:],[0x7f,0x81]).all()
    full=np.packbits(d[:,2:]==0x81,axis=1)
    np.testing.assert_array_equal(words[mask],full[mask])
    assert np.all(words[~mask]==0) and np.all(mask.sum(1)==22)
    schedule=schedules(words,mask,coord)
    s=schedule['vi']
    full_lo,full_hi,_=voiced_pitch_bounds(full,np.ones_like(mask))
    np.testing.assert_array_equal(full_lo[s],full_hi[s])
    truth=full_lo[s,-1]
    assert np.isfinite(truth).all()
    x=predictors(schedule)
    stock_path=checked(root/name/'stock.pcm',source['files']['stock.pcm'])
    stock=np.memmap(stock_path,dtype='<i2',mode='r')
    assert np.array_equal(ordinal,np.arange(len(words))) and len(stock)==len(words)*640
    acoustic=word_pitch(stock,ordinal[s])
    del stock
    return dict(x=x,y=truth-schedule['base'][:,-1],schedule=schedule,
                truth=12800/truth,acoustic=acoustic,pin=sha(archive),stock=sha(stock_path),
                projected_word_hash=sha256(words.tobytes()).hexdigest())


def run():
    checked(HERE/'protocol.md',REGISTER)
    WORK.mkdir(parents=True,exist_ok=True)
    root=FIELD/'speaker-diversity/donors'
    cohort=read(checked(root/'manifest.json',DONORS))
    speakers={n:prepare(root,n,h) for n,h in sorted(cohort['source_manifests'].items())}
    assert len(speakers)==16
    rows={};configs=['current',*[f'{a}/{v}' for a in (.001,.01,.1) for v in (.5,1.)]]
    totals={k:[] for k in configs}
    for n,z in speakers.items():
        train=[w for key,w in speakers.items() if key!=n]
        s=z['schedule'];vi=s['vi']
        trials={'current':np.zeros(len(vi))}
        for penalty in (.001,.01,.1):
            weights=fit(train,penalty)
            delta=predict(z['x'],weights)
            for scale in (.5,1.):trials[f'{penalty}/{scale}']=scale*delta
        metrics={}
        for key,shifts in trials.items():
            rate,d=corrected(s,shifts)
            stats=fraction(rate[vi],z['truth'])
            audio=fraction(rate[vi],z['acoustic'])
            metrics[key]=dict(exact_codec_lag=stats,stock_pcm_yin=audio,mean_shift=float(d.mean()),
                              changed_lags=int(np.count_nonzero(np.abs(d)>1e-8)))
            totals[key].append([stats['fraction'],stats['mean_abs_cents'],audio['fraction']])
        rows[n]=dict(words=len(s['coord']),voiced=len(vi),generic=len(s['gi']),reliable_voiced=int(s['reliable'].sum()),
                     direct_archive=z['pin'],stock_pcm=z['stock'],variants=metrics)
    av={k:np.mean(v,axis=0) for k,v in totals.items()}
    ranking=sorted(configs,key=lambda k:(-av[k][0],av[k][1],configs.index(k)))
    select=next(k for k in ranking if k!='current')
    penalty,strength=map(float,select.split('/'))
    weights=fit(list(speakers.values()),penalty)
    np.savez(WORK/'model.npz',**weights,strength=strength)
    gains=np.asarray(totals[select])-np.asarray(totals['current'])
    b=np.random.default_rng(8719).integers(0,16,(2000,16))
    receipt=dict(protocol=REGISTER,donors=DONORS,selector=sha(HERE/'train.py'),estimator=sha(HERE/'model.py'),
                 rows=rows,summary={k:v.tolist() for k,v in av.items()},
                 summary_order=['mean_speaker_codec_within_semitone','mean_speaker_codec_absolute_cents','mean_speaker_waveform_within_semitone'],
                 ranking=ranking,forecast_choice=select,weights=sha(WORK/'model.npz'),
                 paired_speaker_bootstrap_95=np.quantile(gains[b].mean(1),[.025,.975],axis=0).tolist())
    save(WORK/'selection.json',receipt);save(HERE/'selection.json',receipt)
    print(ranking,receipt['summary']['current'],receipt['summary'][select],flush=True)


if __name__=='__main__':run()
