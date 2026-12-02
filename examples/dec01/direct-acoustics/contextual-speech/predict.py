"""Fit acoustic regressions on donor speech and reconstruct the target spectral envelope."""
import argparse

import numpy as np
from scipy import fft, linalg
from scipy.io import wavfile
from scipy.ndimage import uniform_filter1d
from scipy.signal import resample_poly

from features import DONORS, HERE, OUT, REGISTRY, ROOT, ctc, inputs, v

MODEL = OUT/'coefficients.npz'
STRENGTHS = (.25,.50,.75,1.0)
ARMS = ('vocos','local','contextual','shifted')


def mel(pcm):
    audio = resample_poly(pcm.astype(float)/32768,3,4)
    spectrum = v.transform(audio)
    return np.log(np.maximum(np.abs(spectrum).astype('f4')@v.filterbank(),1e-7))


def cepstra(logmel):
    return fft.dct(logmel,type=2,axis=1,norm='ortho')[:,:24]


def align(features, n):
    # The acoustic input receptive field is about 25 ms wide. Mel hops have centered zero padding.
    clock = (np.arange(n)*v.HOP/24000-(ctc.RECEPTIVE-1)/32000)*16000/ctc.HOP
    clock = np.clip(clock,0,len(features)-1)
    lo = clock.astype(int)
    fraction = (clock-lo)[:,None].astype('f4')
    return (1-fraction)*features[lo]+fraction*features[np.minimum(lo+1,len(features)-1)]


def design(mels,features):
    c = cepstra(mels)
    local = np.concatenate((c,uniform_filter1d(c,size=5,axis=0,mode='nearest')),axis=1)
    context = align(features,len(c))
    return local, context


def load_features(name,record):
    return np.load(ctc.checked(OUT/'features'/(name+'.npy'),record['features_sha256']),allow_pickle=False)


def infer(x,model,arm):
    return (x-model[arm+'_mean'])/model[arm+'_scale']@model[arm+'_coef']+model[arm+'_offset']


def delta(coefs):
    return np.clip(fft.idct(coefs,n=100,type=2,axis=1,norm='ortho'),-np.log(4),np.log(4))


def fit():
    registry = ctc.read(ctc.checked(DONORS,REGISTRY))['sources']
    extracted = ctc.read(OUT/'donor-features.json')
    if set(extracted['sources'])!={'donor-'+s for s in registry}:
        raise ValueError('missing or unexpected training speaker')
    train_x,train_y,dev_x,dev_y = [],[],[],[]
    for name,row in registry.items():
        item = extracted['sources']['donor-'+name]
        rate,pcm = wavfile.read(ctc.checked(ROOT/row['waveform']['path'],item['wav_sha256']),mmap=True)
        y = np.memmap(ctc.checked(ROOT/row['stock']['path'],row['stock']['sha256']),dtype='<i2',mode='r')
        n = item['samples']
        if rate!=32000 or n!=rate*52:
            raise ValueError('unexpected donor clock')
        m,reference = mel(pcm[:n]),mel(y[:n])
        local,hidden = design(m,load_features('donor-'+name,item))
        x = np.concatenate((local,hidden),axis=1)
        diff = reference-m
        times = np.arange(len(m))*256/24000
        tr = np.flatnonzero((times>=4)&(times<40))[::2]
        ev = np.flatnonzero((times>=44)&(times<50))
        train_x.append(x[tr]); train_y.append(cepstra(diff[tr]))
        dev_x.append(x[ev]); dev_y.append(diff[ev])
    all_x=np.concatenate(train_x).astype(float)
    target=np.concatenate(train_y).astype(float)
    validation=np.concatenate(dev_x)
    desired=np.concatenate(dev_y)
    model={}
    summary={}
    for arm,width in [('local',48),('contextual',304)]:
        x=all_x[:,:width]
        mean=x.mean(axis=0)
        scale=np.maximum(.001,x.std(axis=0))
        x=(x-mean)/scale
        offset=target.mean(axis=0)
        gram=x.T@x
        gram.flat[::len(gram)+1]+=.03*len(x)
        coef=linalg.solve(gram,x.T@(target-offset),assume_a='pos')
        for key,z in [('mean',mean),('scale',scale),('coef',coef),('offset',offset)]:
            model[arm+'_'+key]=z.astype('f4')
        pred=delta(infer(validation[:,:width],model,arm))
        losses=[float(np.mean((s*pred-desired)**2)) for s in STRENGTHS]
        model[arm+'_strength']=np.float32(STRENGTHS[int(np.argmin(losses))])
        summary[arm]=dict(selection_scores=losses,strength=float(model[arm+'_strength']))
    with MODEL.open('xb') as fp:
        np.savez_compressed(fp,**model)
    ctc.save(OUT/'fit.json',dict(protocol_sha256=ctc.digest(HERE/'protocol.md'),train_registry_sha256=REGISTRY,
                                 feature_manifest_sha256=ctc.digest(OUT/'donor-features.json'),train_rows=len(all_x),
                                 validation_rows=len(validation),model_sha256=ctc.digest(MODEL),selection=summary))


def power(magnitude):
    return uniform_filter1d(np.sum(magnitude.astype(float)**2,axis=1),size=129,mode='nearest')


def forecast():
    model_receipt=ctc.read(OUT/'fit.json')
    with np.load(ctc.checked(MODEL,model_receipt['model_sha256']),allow_pickle=False) as z:
        model={k:z[k] for k in z.files}
    feat=ctc.read(OUT/'features.json')
    session=v.engine()
    result={}
    for name,(source,pin,_) in inputs().items():
        if name.startswith('donor-'):
            continue
        item=feat['sources'][name]
        rate,pcm=wavfile.read(ctc.checked(source,pin))
        if rate!=32000 or len(pcm)!=item['samples'] or pin!=item['wav_sha256']:
            raise ValueError('source/feature mismatch')
        m=mel(pcm)
        local,hidden=design(m,load_features(name,item))
        shift=round(2*24000/v.HOP)
        forecast_x={'local':local,'contextual':np.column_stack((local,hidden)),
                    'shifted':np.column_stack((local,np.roll(hidden,shift,axis=0)))}
        spectrum=v.predict(session,m,512)
        amp=np.abs(spectrum)
        direction=np.divide(spectrum,amp,out=np.ones_like(spectrum),where=amp!=0)
        energy=power(amp)
        target=OUT/'out'/name
        target.mkdir(parents=True,exist_ok=False)
        entries={'source':dict(path=str(source.relative_to(ROOT)),sha256=pin,samples=len(pcm))}
        for arm in ARMS:
            if arm=='vocos':
                current=spectrum
            else:
                predictor='contextual' if arm=='shifted' else arm
                correction=delta(infer(forecast_x[arm],model,predictor))*model[predictor+'_strength']
                alternate=np.abs(v.predict(session,(m+correction).astype('f4'),512))
                gain=np.sqrt(np.maximum(energy,1e-10)/np.maximum(power(alternate),1e-10))
                current=alternate*np.clip(gain,.25,4)[:,None]*direction
            normalized=resample_poly(v.inverse(current,len(pcm)*3//4),4,3)
            raw=np.rint(normalized*32768)
            if raw.shape!=pcm.shape or not np.isfinite(raw).all():
                raise ValueError('invalid receiver output')
            bounded=np.clip(raw,-32768,32767).astype('<i2')
            path=target/(arm+'.wav')
            wavfile.write(path,32000,bounded)
            entries[arm]=dict(path=str(path.relative_to(ROOT)),sha256=ctc.digest(path),samples=len(pcm),
                              clipped=int(((raw>32767)|(raw< -32768)).sum()))
        result[name]=entries
        print('sealed',name,flush=True)
    ctc.save(OUT/'forecasts.json',dict(protocol_sha256=ctc.digest(HERE/'protocol.md'),model_sha256=ctc.digest(MODEL),
                                       features_sha256=ctc.digest(OUT/'features.json'),sources=result))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('fit','forecast'))
    args=parser.parse_args()
    if args.action=='fit':
        fit()
    else:
        forecast()
