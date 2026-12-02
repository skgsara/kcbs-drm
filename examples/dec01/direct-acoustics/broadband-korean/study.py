"""Measure and fit low-order spectral shape from an observed A00002 word projection."""
import argparse
from collections import Counter
from functools import partial
from hashlib import file_digest, sha256
from io import BytesIO
import json
from math import gcd
from pathlib import Path
import subprocess
import sys
import wave

import numpy as np
from scipy import fft
from scipy.io import wavfile
from scipy.signal import resample_poly
import soundfile as sf
from threadpoolctl import threadpool_limits

import recurrent

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
FIELD = ROOT/'work/dec02-spectrum'
WORK = FIELD/'broadband-korean'
PROTO = 'b0560ea8df68c22dd3b3963df3bbad87bfc0a09b7098f94a0e05102c02b08e60'
NAMES = ('kss','fleurs','nov28','s05','s10','s15','s20','s25','s30','s35','s40')
sys.path[:0] = [str(HERE.parent/'vocoder-spectrum'), str(HERE.parent/'speech-generalization')]
from prepare_seoul import bandwidth_table, estimate, speech
from physical_features import DIRECT, physical_features

RATE, WINDOW, HOP, NFFT = 32000, 1280, 320, 2048
WIN = np.sqrt(np.hanning(WINDOW+1)[:-1])
FREQ = fft.rfftfreq(NFFT, 1/RATE)


def digest(path):
    with path.open('rb') as stream:
        return file_digest(stream,'sha256').hexdigest()


def save(path, obj):
    with path.open('x') as stream:
        json.dump(obj,stream,indent=2,allow_nan=False)
        stream.write('\n')


def checked(path, checksum):
    if digest(path)!=checksum:
        raise ValueError(f'Unexpected file {path}')
    return path


def filterbank():
    erb = lambda f: 21.4*np.log10(1+.00437*f)
    hz = lambda e: (10**(e/21.4)-1)/.00437
    c = np.linspace(erb(150),erb(5200),24)
    edges = hz(np.r_[c[0]-(c[1]-c[0]),c,c[-1]+(c[1]-c[0])])
    w = np.stack([np.maximum(0,np.minimum((FREQ-lo)/(mid-lo),(hi-FREQ)/(hi-mid)))
                  for lo,mid,hi in zip(edges,edges[1:],edges[2:])],axis=1)
    return edges[1:-1],w


CENTERS, BANK = filterbank()
INTERP = np.stack([np.interp(FREQ, np.r_[70,CENTERS,6500], np.r_[0,c,0], left=0,right=0)
                   for c in np.eye(24)])
DCT = fft.dct(np.eye(24),type=2,axis=1,norm='ortho')[:,1:12]
BANDS = np.array(bandwidth_table())
SWB = (BANDS=='SWB')
SEED = 2026120281


def spectra(pcm):
    if pcm.dtype != np.int16 or pcm.ndim!=1 or len(pcm)%640:
        raise ValueError('expected exact mono PCM16 coding-frame extent')
    padded = np.pad(pcm.astype(float)/32768., (WINDOW//2,WINDOW//2), mode='constant')
    view = np.lib.stride_tricks.sliding_window_view(padded,WINDOW)[::HOP][:-1]
    for start in range(0,len(view),256):
        block=view[start:start+256]
        yield start,fft.rfft(block*WIN,n=NFFT,axis=1)


def logbands(pcm):
    norm = 2/(NFFT*np.sum(WIN**2))
    return np.vstack([.5*np.log(np.maximum((np.abs(s)**2*norm)@BANK,1e-8))
                      for _,s in spectra(pcm)]).astype('f4')


def features(words, raw):
    if words.dtype!=np.uint8 or words.shape!=(len(raw)//2,33) or np.any(words[:,~DIRECT]):
        raise ValueError('predictor requires zero-filled incomplete words with all 22 direct octets')
    cols = physical_features(words,np.broadcast_to(DIRECT,words.shape))
    i = np.arange(len(raw))
    return np.column_stack((raw,cols[i//2,:32],cols[i//2,198:],i%2)).astype('f4')


def waveform(words):
    stream = BytesIO()
    profile,_ = speech.load_waveform_profile()
    with wave.open(stream,'wb') as out:
        out.setparams((1,2,RATE,0,'NONE','not compressed'))
        rail = speech.write_run(out,words,partial(estimate,spectrum_profile=profile))
    stream.seek(0)
    rate,pcm=wavfile.read(stream)
    assert rate==RATE and len(pcm)==len(words)*640
    return pcm,int(rail)


def modify(pcm, correction):
    if correction.shape!=(len(pcm)//HOP,11):
        raise ValueError('wrong correction clock')
    output=np.zeros(len(pcm)+WINDOW)
    weight=np.zeros_like(output)
    for start,sp in spectra(pcm):
        shape=correction[start:start+len(sp)]@DCT.T
        alt=sp*np.exp(np.clip(.65*(shape@INTERP),-np.log(2),np.log(2)))
        old=np.sum(np.abs(sp)**2,axis=1)
        new=np.sum(np.abs(alt)**2,axis=1)
        scale=np.sqrt(np.divide(old,new,out=np.ones_like(old),where=new>0))
        frame=fft.irfft(alt*scale[:,None],n=NFFT,axis=1)[:,:WINDOW]*WIN
        for i,f in enumerate(frame,start):
            sl=slice(i*HOP,i*HOP+WINDOW)
            output[sl]+=f
            weight[sl]+=WIN**2
    center=slice(WINDOW//2,WINDOW//2+len(pcm))
    raw=np.rint(32768.*output[center]/weight[center])
    if not np.isfinite(raw).all():raise ValueError('nonfinite PCM')
    return np.clip(raw,-32768,32767).astype('<i2'),int(((raw < -32768)|(raw>32767)).sum())


def direct_words(path):
    rows=np.memmap(path,dtype='<u2',mode='r').reshape(-1,266)
    if not np.all(rows[:,:2]==[0x6b21,264]):
        raise ValueError('invalid authored word stream')
    bits=rows[:,2:][:,np.repeat(DIRECT,8)]
    if not np.isin(bits,[0x7f,0x81]).all():
        raise ValueError('malformed observed G.192 symbols')
    words=np.zeros((len(rows),33),dtype=np.uint8)
    words[:,DIRECT]=np.packbits(bits==0x81,axis=1)
    return words


def projection(name):
    if name=='kss':path=FIELD/'kss-readback-labelled/programme-slots.npz'
    elif name=='fleurs':path=FIELD/'korean-readback/bandwidth-control/a/programme-slots.npz'
    elif name=='nov28':path=FIELD/'simulcast-validation/receiver-waveform/transport/direct-slots.npz'
    else:path=FIELD/'speaker-diversity/holdouts'/name/'projected.npz'
    with np.load(path,allow_pickle=False) as arrays:
        if 'words' in arrays:
            words=arrays['words']; coords=arrays['coords']
            np.testing.assert_array_equal(arrays['observed'],np.broadcast_to(DIRECT,words.shape))
        else:
            coords,words=speech.observed(path)
    if not len(words) or not np.all(np.diff(coords)==1) or np.any(words[:,~DIRECT]):
        raise ValueError('noncontiguous or speculative projected words')
    return path,words


def prepare(manifest,forced):
    corpus=json.loads(manifest.read_text())['speakers']
    output=WORK/'prepared'
    output.mkdir(parents=True,exist_ok=False)
    results={}
    binaries=ROOT/'work/evs_gcc_independent'
    stock=binaries/'EVS_cod'
    encoder=FIELD/'korean-readback/bandwidth-control/forced/EVS_cod' if forced else stock
    decoder=binaries/'EVS_dec'
    for name,entries in sorted(corpus.items()):
        dest=output/name
        dest.mkdir()
        clips=[]
        for e in entries:
            path=checked(ROOT/e['path'],e['sha256'])
            y,r=sf.read(path,always_2d=True)
            y=np.mean(y,axis=1)
            g=gcd(r,RATE)
            x=resample_poly(y,RATE//g,r//g)
            clips.extend([x,np.zeros(RATE//5)])
        pcm=np.concatenate(clips[:-1])[:120*RATE]
        pcm=np.clip(np.rint(32768*pcm[:len(pcm)//640*640]),-32768,32767).astype('<i2')
        pcm.tofile(dest/'input.pcm')
        def code(tool,stream):
            subprocess.run([tool,'-q','-max_band','SWB','13200','32',dest/'input.pcm',stream],check=True,
                           stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            return direct_words(stream)
        words=code(encoder,dest/'speech.192')
        natural=code(stock,dest/'natural.192') if forced else words
        subprocess.run([decoder,'-q','32',dest/'speech.192',dest/'stock.pcm'],check=True,
                       stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        target=np.fromfile(dest/'stock.pcm',dtype='<i2')
        released,_=waveform(words)
        if target.shape!=released.shape or len(target)!=len(pcm):
            raise ValueError('different stock and shipping clocks')
        raw=logbands(released); correct=(logbands(target)-raw)@DCT
        x=features(words,raw); modes=np.repeat(words[:,0],2)
        np.savez_compressed(dest/'learning.npz',x=x,y=correct.astype('f4'),mode=modes)
        freq=Counter(BANDS[natural[:,0]>>3])
        results[name]=dict(hops=len(x),natural_bandwidth=dict(freq),natural_swb=float(np.mean(SWB[natural[:,0]>>3])),
                           fit_swb=float(np.mean(SWB[words[:,0]>>3])),input_sha256=digest(dest/'input.pcm'),
                           observed_sha256=sha256(words[:,DIRECT].tobytes()).hexdigest(),stock_sha256=digest(dest/'stock.pcm'),
                           feature_sha256=digest(dest/'learning.npz'))
        print('prepared',name,results[name]['natural_swb'],flush=True)
    save(output/'manifest.json',dict(sources=results,source_manifest_sha256=digest(manifest),forced=forced,
                                    encoder_sha256=digest(encoder),decoder_sha256=digest(decoder),protocol_sha256=PROTO))


def train():
    source=WORK/'prepared/manifest.json'
    rows=json.loads(source.read_text())
    xs=[];ys=[];ms=[]
    for name,record in sorted(rows['sources'].items()):
        with np.load(checked(WORK/'prepared'/name/'learning.npz',record['feature_sha256']),allow_pickle=False) as z:
            xs.append(z['x']);ys.append(z['y']);ms.append(z['mode'])
    y=np.concatenate(ys);m=np.concatenate(ms)
    avg=y.mean(axis=0,dtype=float)
    conditional=np.array([(y[m==mode].sum(axis=0,dtype=float)+50*avg)/((m==mode).sum()+50)
                          for mode in range(256)]).astype('f4')
    w=recurrent.fit(xs,[v-conditional[k] for v,k in zip(ys,ms,strict=True)],seed=SEED)
    w['conditional']=conditional
    dest=WORK/'weights.npz'
    with dest.open('xb') as f:np.savez_compressed(f,**w)
    save(WORK/'fit.json',dict(protocol_sha256=PROTO,prepared_sha256=digest(source),weights_sha256=digest(dest),
                             recurrent_sha256=digest(Path(recurrent.__file__)),study_sha256=digest(Path(__file__)),
                             train_huber=w['training_huber'].tolist(),clips_per_donor=int(w['clips_per_donor']),
                             speakers=len(xs),hops=len(m)))


def forecast():
    fit=json.loads((WORK/'fit.json').read_text())
    d=WORK/'out'
    d.mkdir()
    with np.load(checked(WORK/'weights.npz',fit['weights_sha256']),allow_pickle=False) as a:
        w=dict(a)
    records={}
    for name in NAMES:
        path,words=projection(name); original,clipped=waveform(words)
        raw=logbands(original);x=features(words,raw)
        mode=np.repeat(words[:,0],2)
        static=w['conditional'][mode]
        dyn=recurrent.predict(x,w)
        order=np.arange(len(mode))
        groups=2*mode.astype(np.int32)+(order%2)
        rng=np.random.default_rng(SEED)
        for g in np.unique(groups):
            loc=np.flatnonzero(groups==g)
            order[loc]=rng.permutation(loc)
        np.testing.assert_array_equal(groups,groups[order])
        on=SWB[mode>>3,None]
        target=d/name;target.mkdir()
        rows={}
        for arm,coef in [('source',None),('static',static),('candidate',static+dyn),('shuffled',static+dyn[order])]:
            y,sat=(original,clipped) if coef is None else modify(original,coef*on)
            file=target/(arm+'.wav');wavfile.write(file,RATE,y)
            rows[arm]=dict(sha256=digest(file),saturated_samples=sat)
        records[name]=dict(arms=rows,projection_sha256=digest(path),direct_seconds=len(words)/50,
                           signalled_swb_fraction=float(on.mean()))
        print('sealed',name,flush=True)
    save(d/'seal.json',dict(protocol_sha256=PROTO,source_sha256=digest(Path(__file__)),
                           weights_sha256=fit['weights_sha256'],sources=records))


def selfcheck():
    rng=np.random.default_rng(12)
    y=rng.integers(-32768,32768,640*91,dtype=np.int16)
    np.testing.assert_array_equal(y,modify(y,np.zeros((182,11)))[0])
    np.testing.assert_allclose(DCT.T@DCT,np.eye(11),rtol=0,atol=1e-14)
    assert logbands(y).shape==(182,24)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['prepare','train','forecast','selfcheck'])
    p.add_argument('--manifest',type=Path,default=WORK/'donors/sources.json')
    p.add_argument('--forced',action='store_true',help='use the registered bandwidth-control encoder on donors')
    args=p.parse_args()
    checked(HERE/'protocol.md',PROTO)
    with threadpool_limits(limits=1):
        if args.action=='prepare':prepare(args.manifest,args.forced)
        elif args.action=='train':train()
        elif args.action=='forecast':forecast()
        else:selfcheck()
