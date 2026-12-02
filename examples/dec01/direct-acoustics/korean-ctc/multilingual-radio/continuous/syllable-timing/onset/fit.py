"""Fit first-phone delay to donor spectra and seal the forecasts for eight new voices and IQ."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import sys
from zipfile import ZipFile

import numpy as np
import soundfile as sf

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import detect as d
from read_continuous import DRM

PIN='463bb68b8a90403c516f1fe94cfc9053a449490d5ded3d6cee45c44a2ef4e2cf'
WORK=d.WORK/'onset'
NEW=('s05','s10','s15','s20','s25','s30','s35','s40')
HOLD=d.raw.FIELD/'speaker-diversity/holdouts'
MANIFEST='e5cf9265badd31ead450bf26d54213f6a37080fd7332a9c08feed2b2dc177976'


def features(track):
    old=d.events(track,(7,1.5,-30)); peaks=old['nucleus'];rise=old['onset'];ip=np.rint(peaks*100).astype('i8')
    bands=track[np.clip(ip[:,None]+np.arange(-15,4),0,len(track)-1)]-track[ip,None]
    intervals=np.minimum(.5,np.diff(peaks,prepend=0))*1000
    x=np.column_stack((intervals,(peaks-rise)*1000,bands)).astype(float)
    return dict(nuc=peaks,old=rise,x=x)


def cases(obs,labels):
    true=labels['nucleus']; pred=obs['nuc']; ab=d.pairs(true,pred,.060)
    target=np.searchsorted(true,ab[:,0]); candidate=np.searchsorted(pred,ab[:,1]);
    return obs['x'][candidate],1000*(pred[candidate]-labels['onset'][target])


def learn(group,penalty):
    xs,ys=zip(*group);x=np.concatenate(xs);y=np.concatenate(ys)
    center=x.mean(axis=0); scale=x.std(axis=0);scale[scale<1e-6]=1
    z=(x-center)/scale
    weight=np.linalg.solve(z.T@z+penalty*np.eye(x.shape[1]),z.T@(y-y.mean()))
    return dict(center=center.tolist(),scale=scale.tolist(),weight=weight.tolist(),bias=float(y.mean()))


def predict(obs,typ,value,model,duration):
    if typ=='fixed_ms':
        onset=obs['nuc']-value/1000
    elif typ=='old_shift_ms':
        onset=obs['old']+value/1000
    else:
        z=(obs['x']-model['center'])/model['scale']
        y=z@model['weight']+model['bias'];onset=obs['nuc']-np.clip(y,-30,170)/1000
    return np.sort(np.clip(onset,0,duration-1e-9))


def new_sources():
    ver=d.strong.read(d.raw.checked(HOLD/'manifest.json',MANIFEST))['receipts']
    return {s:d.strong.read(d.raw.checked(HOLD/s/'manifest.json',ver[s])) for s in NEW}


def main():
    d.raw.checked(HERE/'protocol.md',PIN)
    WORK.mkdir(parents=True,exist_ok=True)
    provenance=d.strong.read(d.PROVENANCE)['provenance']; gold=d.annotations(d.DEV,provenance)
    observations={s:features(d.donor(s,provenance)) for s in d.DEV}
    train={s:cases(obs,gold[s]) for s,obs in observations.items()}
    trials=[]
    candidates=[('fixed_ms',i) for i in range(0,121,10)]+[('old_shift_ms',i) for i in range(-60,61,10)]+[('ridge',p) for p in (.01,.1,1.,10.,100.)]
    for typ,parameter in candidates:
        scores={}
        for s,obs in observations.items():
            model=learn([v for who,v in train.items() if who!=s],parameter) if typ=='ridge' else None
            times=predict(obs,typ,parameter,model,240); hyp=d.masked(times,gold[s]['regions']);ref=gold[s]['onset']
            scores[s]=2*len(d.pairs(ref,hyp,.05))/(len(ref)+len(hyp))
        trials.append(dict(kind=typ,value=parameter,mean_f1=float(np.mean(list(scores.values()))),scores=scores))
    c=max(trials,key=lambda row:row['mean_f1']);typ=c['kind'];value=c['value']
    model=learn(train.values(),value) if typ=='ridge' else None
    d.strong.save(WORK/'fit.json',dict(protocol=PIN,code=d.raw.digest(Path(__file__)),trials=trials,
                  winner=c,model=model,training_pairs={s:len(group[1]) for s,group in train.items()}))
    points={};inputs={}
    def record(name,x,rate,pin):
        obs=features(d.envelope(x,rate));points[name+'_old']=obs['old'];points[name+'_onset']=predict(obs,typ,value,model,len(x)/rate)
        points[name+'_nucleus']=obs['nuc'];inputs[name]=pin
    voices=new_sources()
    with ZipFile(d.CORPUS/'sound-flac.zip') as archive:
        for s,source in voices.items():
            blob=archive.read(source['recording']+'.flac');pin=sha256(blob).hexdigest()
            if pin!=source['flac_sha256']:raise ValueError('Different voice '+s)
            with sf.SoundFile(BytesIO(blob)) as f:
                if f.samplerate!=22050 or f.channels!=1 or len(f)<240*22050:raise ValueError('Wrong donor grid')
                record(s,f.read(240*22050,dtype='float64'),22050,pin)
    folder=d.raw.FIELD/'broadcast-prosody'
    mix=d.strong.read(d.raw.checked(folder/'mix-seal.json','a7b11fa96d37e66ae49b1f429d2367e805752226fe75841517ff05c40cd53a8c'))['files']['nov28']['arms']
    files={'untreated':(DRM,d.strong.SOURCE),**{k:(folder/f'nov28-selected-{k}.wav',v['sha256']) for k,v in mix.items()}}
    for k,(p,pin) in files.items(): record(k,d.strong.waveform(p,pin),32000,pin)
    np.savez_compressed(WORK/'events.npz',**points)
    d.strong.save(WORK/'seal.json',dict(protocol=PIN,code=d.raw.digest(Path(__file__)),fit=d.raw.digest(WORK/'fit.json'),
                       inputs=inputs,events=d.raw.digest(WORK/'events.npz'),landmarks={k:len(v) for k,v in points.items()}))


if __name__=='__main__':main()
