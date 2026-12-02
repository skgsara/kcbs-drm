"""Render source-disjoint cepstral trajectories from one received projection at a time."""
import argparse
from functools import partial
from io import BytesIO
from pathlib import Path
import sys
import wave

import numpy as np
from scipy import fft,linalg
from scipy.ndimage import uniform_filter1d
from scipy.signal import resample_poly
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

from fit import AC,DIRECT,HERE,MODEL,PROTO,ROOT,WORK,cepstra,design,mel,predictions,v

FIELD=WORK.parent
sys.path.insert(0,str(ROOT/'scripts'))
import estimate_kcbs_speech as shipped
sys.path.insert(0,str(AC/'intelligibility-training'))
from receiver import estimate as synthesize_shipped

BASELINE='52427896e52a201fc24e92c77e39af4b3505937cddef15d255d28a98f8f28ab6'
FLEURS='4f22ca97c7f4c2ab8d85587b61bffd30acfe362aa8632feccdfe24b72afc3e59'
ORACLE='ddeb02a2c5ebad3eb092cd2aef8c0ee482980348b18ad2cb37c9ed60b0296500'
NAMES=('kss','fleurs','nov28','s05','s10','s15','s20','s25','s30','s35','s40')
ARMS=('prior','static','candidate','shuffled')


def trajectory(mu,variance):
    n=len(mu)
    if n<3 or mu.shape!=(n,72) or variance.shape!=(3,24) or np.any(variance<=0):
        raise ValueError('invalid conditional observations or duration')
    a,vv,aa=np.split(mu,3,axis=1)
    answer=np.zeros_like(a)
    for k,(p,q,r) in enumerate((1/variance).T):
        band=np.zeros((3,n))
        diag,first,second=band
        diag[:]=p
        rhs=p*a[:,k]
        diag[:-1]+=q
        diag[1:]+=q
        first[:-1]-=q
        rhs[:-1]-=q*vv[:-1,k]
        rhs[1:]+=q*vv[:-1,k]
        diag[:-2]+=r
        diag[1:-1]+=4*r
        diag[2:]+=r
        first[:-2]-=2*r
        first[1:-1]-=2*r
        second[:-2]+=r
        curvature=r*aa[1:-1,k]
        rhs[:-2]+=curvature
        rhs[1:-1]-=2*curvature
        rhs[2:]+=curvature
        answer[:,k]=linalg.solveh_banded(band,rhs,lower=True,check_finite=False)
    return answer


def selfcheck():
    rng=np.random.default_rng(2026120275)
    n=13
    mu=rng.normal(size=(n,72))
    vari=np.exp(rng.normal(size=(3,24)))
    found=trajectory(mu,vari)
    d0=np.eye(n)
    d1=np.diff(d0,axis=0)
    d2=np.diff(d0,n=2,axis=0)
    ref=np.zeros_like(found)
    for k in range(24):
        p,q,r=1/vari[:,k]
        gram=p*d0+q*(d1.T@d1)+r*(d2.T@d2)
        rhs=p*mu[:,k]+q*(d1.T@mu[:-1,k+24])+r*(d2.T@mu[1:-1,k+48])
        ref[:,k]=linalg.solve(gram,rhs)
    np.testing.assert_allclose(found,ref,atol=1e-12,rtol=1e-12)
    return float(np.max(np.abs(found-ref)))


def load_words(path):
    with np.load(path,allow_pickle=False) as data:
        if 'words' in data:
            words = data['words']
            coords = data['coords']
            if not np.array_equal(data['observed'],np.broadcast_to(DIRECT,words.shape)):
                raise ValueError('missing or speculative visible byte')
        else:
            coords,words = shipped.observed(path)
    if (words.shape!=(len(coords),33) or words.dtype!=np.uint8 or not len(words)
            or np.any(words[:,~DIRECT]) or np.any(np.diff(coords)!=1)):
        raise ValueError('need contiguous physically observed words')
    return coords,words


def shipped_pcm(words):
    profile,profile_pin=shipped.load_waveform_profile()
    predictor=partial(synthesize_shipped,spectrum_profile=profile)
    target=BytesIO()
    with wave.open(target,'wb') as out:
        out.setparams((1,2,32000,0,'NONE','not compressed'))
        clipped=shipped.write_run(out,words,predictor)
    target.seek(0)
    rate,pcm=wavfile.read(target)
    if rate!=32000 or pcm.dtype!=np.int16 or pcm.shape!=(len(words)*640,):
        raise ValueError('inherited carrier or clock differs')
    return pcm,clipped,profile_pin


def program(projection,out,model,session):
    # Every input to the emitted PCM is the fixed runtime or observed words.
    coords,words=load_words(projection)
    pcm,released_clipped,profile=shipped_pcm(words)
    mels=mel(pcm)
    coeff=cepstra(mels)
    mu=predictions(design(words,coeff),model)
    path=trajectory(mu,model['variance'])
    def correction(cep):
        return .8*np.clip(fft.idct(cep,n=100,type=2,axis=1,norm='ortho'),-np.log(4),np.log(4))
    aligned=correction(path)
    slots=np.minimum(np.arange(len(mels))*256//480,len(words)-1)
    mode=words[slots,0]
    order=np.arange(len(mode))
    for m in np.unique(mode):
        pick=np.flatnonzero(mode==m)
        rng=np.random.default_rng([20261202,275,int(m)])
        order[pick]=rng.permutation(pick)
    np.testing.assert_array_equal(mode,mode[order])
    source_spectrum=v.predict(session,mels,512)
    amplitude=np.abs(source_spectrum)
    direction=np.divide(source_spectrum,amplitude,out=np.ones_like(source_spectrum),where=amplitude!=0)
    def power(a):
        return uniform_filter1d(np.sum(a.astype(float)**2,axis=1),size=129,mode='nearest')
    base_power=power(amplitude)
    out.mkdir(exist_ok=False,parents=True)
    released=out/'released.wav'
    wavfile.write(released,32000,pcm)
    data={}
    for arm,change in [('prior',None),('static',correction(mu[:,:24])),('candidate',aligned),('shuffled',aligned[order])]:
        if change is None:
            s=source_spectrum
        else:
            alternate=np.abs(v.predict(session,(mels+change).astype('f4'),512))
            gain=np.sqrt(np.maximum(1e-10,base_power)/np.maximum(1e-10,power(alternate)))
            s=alternate*np.clip(gain,.25,4.)[:,None]*direction
        delivered=resample_poly(v.inverse(s,len(pcm)*3//4),4,3)
        raw=np.rint(delivered*32768)
        if raw.shape!=pcm.shape or not np.isfinite(raw).all():
            raise ValueError('altered duration or nonfinite samples')
        signed=np.clip(raw,-32768,32767).astype('<i2')
        file=out/(arm+'.wav')
        wavfile.write(file,32000,signed)
        data[arm]=dict(path=str(file.relative_to(ROOT)),sha256=v.digest(file),samples=len(pcm),
                       saturated_samples=int(np.sum((raw < -32768)|(raw>32767))),
                       rail_samples=int(np.sum((signed==-32768)|(signed==32767))))
    return dict(projection_sha256=v.digest(projection),words=len(words),first_word=int(coords[0]),last_word=int(coords[-1]),
                rate=32000,shipped_profile_sha256=profile,shipped_preclip=released_clipped,
                shipped_file=str(released.relative_to(ROOT)),shipped_wav_sha256=v.digest(released),files=data)


def forecast():
    v.checked(HERE/'protocol.md',PROTO)
    fit=v.read(WORK/'fit.json')
    base=v.read(v.checked(FIELD/'neural-vocoder/sealed.json',BASELINE))['sources']
    oracle=v.read(v.checked(FIELD/'vocoder-spectrum/information/sealed.json',ORACLE))['sources']
    fleurs_meta=v.read(v.checked(FIELD/'korean-readback/bandwidth-control/frozen.json',FLEURS))
    session=v.engine()
    result={}
    dense_error=selfcheck()
    with np.load(v.checked(MODEL,fit['weights_sha256']),allow_pickle=False) as z:
        m={k:z[k] for k in z.files}
    for src in NAMES:
        if src=='kss':
            path=FIELD/'kss-readback-labelled/programme-slots.npz'
        elif src=='fleurs':
            path=FIELD/'korean-readback/bandwidth-control/a/programme-slots.npz'
        elif src=='nov28':
            path=FIELD/'simulcast-validation/receiver-waveform/transport/direct-slots.npz'
        else:
            path=FIELD/'speaker-diversity/holdouts'/src/'projected.npz'
        output=WORK/'out'/src
        item=program(path,output,m,session)
        raw=base[src]['files']['source'] if src!='fleurs' else fleurs_meta['files']['waveform']
        reference_source=ROOT/raw['path'] if src!='fleurs' else FIELD/'korean-readback/bandwidth-control'/raw['path']
        _,expected=wavfile.read(v.checked(reference_source,raw['sha256']),mmap=True)
        _,actual=wavfile.read(ROOT/item['shipped_file'],mmap=True)
        np.testing.assert_array_equal(actual,expected,err_msg='IQ-only stage has different starting waveform')
        prior=(oracle['fleurs']['files']['predicted'] if src=='fleurs' else base[src]['files']['vocos'])
        if item['files']['prior']['sha256']!=prior['sha256']:
            raise ValueError('unmodified Vocos does not reproduce the published IQ waveform')
        item.update(source_pcm_matches=True,published_source_wav_sha256=raw['sha256'])
        result[src]=item
        print('Sealed',src,flush=True)
    v.write(WORK/'sealed.json',dict(protocol_sha256=PROTO,code_sha256=v.digest(Path(__file__)),fit_sha256=v.digest(WORK/'fit.json'),
                model_sha256=fit['weights_sha256'],baseline_seal_sha256=BASELINE,oracle_control_seal_sha256=ORACLE,
                max_abs_error_banded_vs_dense=dense_error,sources=result))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=('forecast','solver-check'))
    a=p.parse_args()
    with threadpool_limits(limits=1):
        if a.action=='forecast':forecast()
        else:print(selfcheck())
