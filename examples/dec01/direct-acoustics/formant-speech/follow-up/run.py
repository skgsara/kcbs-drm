"""Donor-only fit and blind whole-timeline forecasts with control of local subband power."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import sys

import numpy as np
from scipy.io import wavfile
from scipy.linalg import solve
from threadpoolctl import threadpool_limits

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import study as prior
from envelope import acoustic_features,spectrum
from local_power import designs,render

PROTOCOL='4de56889a3ea62f5ab84cd9e4718e1420a7eeefaa39b7e80cd02ea11dc816f0c'
WORK=prior.WORK/'follow-up'
KSS=prior.BASE/'kss-readback-labelled'
KSS_SEAL='288547af2ec4ce8b2689a83cca59fd742bd9a76676802c831bf95d9db313527d'
ALL=(*prior.ALL,'kss')
ARMS=('prior','previous','static','mode','candidate','shuffled')


def code():
    return {p:prior.sha(HERE/p) for p in ('run.py','local_power.py')}


def weighted_ridge(x,target,weight):
    n=weight.sum()
    center=weight @ x/n
    x=x-center
    scale=np.sqrt(weight @ (x*x)/n)
    scale[scale<1e-8]=1.
    x/=scale
    intercept=weight @ target/n
    w=solve(x.T @ (weight[:,None]*x)+.01*n*np.eye(x.shape[1]),
            x.T @ (weight[:,None]*(target-intercept)),assume_a='pos')
    return dict(center=center,scale=scale,weight=w,intercept=intercept)


def fit():
    pin=prior.read(prior.checked(HERE.parent/'results.json','d8b0eaeff6c1db34c2c69871fd331ac9f984665abdd9dcfa2d4fa111ce72752d'))
    old=prior.read(prior.checked(prior.WORK/'fit.json',pin['fit_sha256']))
    if tuple(old['sources'])!=prior.DONORS or old['implementation']!=prior.code_hashes():
        raise ValueError('old donor inputs differ')
    xx,yy,ww,alpha_w=[],[],[],[]
    for name in prior.DONORS:
        path=prior.checked(prior.WORK/(name+'-donor.npz'),old['sources'][name]['cache_sha256'])
        with np.load(path,allow_pickle=False) as z:
            x,y=z['x'],z['labels']
        _,_,onset=designs(x)
        xx.append(x);yy.append(y);ww.append(onset/onset.sum())
        alpha_w.append(np.full(len(y),1./len(y)))
    x,y,w,aw=np.vstack(xx),np.vstack(yy),np.concatenate(ww),np.concatenate(alpha_w)
    if len(x)!=old['donor_subframes']:
        raise ValueError('donor frame counts changed')
    dev=x[:,6:12]
    alpha=np.clip(-(aw[:,None]*dev*y).sum(0)/(aw[:,None]*dev**2).sum(0),0,1)
    residual=y+dev*alpha
    small,full,_=designs(x)
    params=dict(alpha=alpha)
    for name,feat in [('mode',small),('candidate',full)]:
        params.update({name+'_'+k:v for k,v in weighted_ridge(feat,residual,w).items()})
    dest=WORK/'weights.npz'
    with dest.open('xb') as f:
        np.savez(f,**params)
    prior.save(WORK/'fit.json',dict(protocol_sha256=PROTOCOL,implementation=code(),old_fit_sha256=pin['fit_sha256'],
                                    weights_sha256=prior.sha(dest),donors=list(prior.DONORS),training_subframes=len(x),
                                    total_static_weight=float(aw.sum()),total_onset_weight=float(w.sum()),
                                    static_smoothing=alpha.tolist()))


def inputs(name):
    if name!='kss':
        return prior.inputs(name)
    from estimate_kcbs_speech import observed
    r=prior.read(prior.checked(KSS/'frozen.json',KSS_SEAL))
    q=prior.checked(KSS/'programme-slots.npz',r['projection_sha256'])
    coords,words=observed(q)
    pin=r['files']['waveform']
    wave=prior.pcm(KSS/pin['path'],pin['sha256'])
    if not np.all(np.diff(coords)==1) or len(wave)!=len(words)*640 or len(wave)!=r['samples']:
        raise ValueError('KSS has discontinuous receive positions or PCM')
    prior.checked(KSS/'challenge.wav',r['iq_sha256'])
    return words,wave,dict(iq_sha256=r['iq_sha256'],projection_sha256=r['projection_sha256'],input_wave_sha256=pin['sha256'])


def forecast(name):
    fit_info=prior.read(WORK/'fit.json')
    if fit_info['implementation']!=code() or fit_info['protocol_sha256']!=PROTOCOL:
        raise ValueError('donor fit code differs')
    words,wave,sources=inputs(name)
    x,take=acoustic_features(words,spectrum(wave))
    small,full,_=designs(x)
    with np.load(prior.checked(WORK/'weights.npz',fit_info['weights_sha256']),allow_pickle=False) as z:
        static=-x[:,6:12]*z['alpha']
        proposed={'static':np.clip(static,-.8,.8)}
        for a,feat in [('mode',small),('candidate',full)]:
            proposal=static+(feat-z[a+'_center'])/z[a+'_scale'] @ z[a+'_weight']+z[a+'_intercept']
            proposed[a]=np.clip(proposal,-.8,.8)
    dest=WORK/name
    dest.mkdir(exist_ok=False)
    assign=np.arange(len(words))
    rng=np.random.default_rng(2026120217)
    for mode in np.unique(words[:,0]):
        idx=np.flatnonzero(words[:,0]==mode)
        assign[idx]=rng.permutation(idx)
    inc=(proposed['candidate']-proposed['mode']).reshape(len(words),4,6)
    proposed['shuffled']=np.clip(proposed['mode']+inc[assign].reshape(-1,6),-.8,.8)
    with np.load(prior.checked(prior.WORK/'weights.npz','1eb1527b917a0558456eeb5f0e255b9324eeba409107dfa72d81a5d0bc5c054b'),allow_pickle=False) as z:
        proposed['previous']=.5*np.clip((x-z['mean'])/z['scale'] @ z['weight']+z['intercept'],-.55,.55)
    previous_pins=prior.read(HERE.parent/'results.json')['sources']
    arms={}
    denominator=np.mean(wave.astype(float)**2)
    clip_indices={}
    for a in ARMS:
        if a=='prior':
            estimate,clipped,error=wave,np.empty(0,np.int64),0.
        else:
            proposed[a][~take]=0
            estimate,clipped,error=render(wave,proposed[a],take,old=(a=='previous'))
        p=dest/(a+'.wav')
        with p.open('xb') as f:
            wavfile.write(f,32000,estimate)
        h=prior.sha(p)
        if name in previous_pins and a in ('prior','previous'):
            original='prior' if a=='prior' else 'ordered'
            if h!=previous_pins[name]['arms'][original]['wav_sha256']:
                raise ValueError('earlier IQ-only waveform not reproduced')
        arms[a]=dict(wav_sha256=h,rms_change_db=float(10*np.log10(np.mean(estimate.astype(float)**2)/denominator)),
                     additional_rounded_clip=len(clipped),max_eligible_group_band_relative_power_error=error)
        clip_indices[a]=clipped
    cp=dest/'clip-indices.npz'
    with cp.open('xb') as f:
        np.savez(f,**clip_indices)
    print('sealed',name,flush=True)
    return name,dict(**sources,words=len(words),eligible_words=int(take.sum())//4,clipping_indices_sha256=prior.sha(cp),arms=arms)


def seal(workers):
    with ProcessPoolExecutor(max_workers=workers) as pool:
        rows=dict(pool.map(forecast,ALL))
    prior.save(WORK/'sealed.json',dict(protocol_sha256=PROTOCOL,fit_sha256=prior.sha(WORK/'fit.json'),
                                       implementation=code(),sources=rows))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=['fit','seal'])
    parser.add_argument('--workers',type=int,choices=(1,2,3),default=2)
    args=parser.parse_args()
    prior.checked(HERE/'protocol.md',PROTOCOL)
    WORK.mkdir(exist_ok=True,parents=True)
    with threadpool_limits(limits=1):
        fit() if args.stage=='fit' else seal(args.workers)
