"""Fit the registered source-balanced logistic model and all single-recording exclusions."""
import argparse
from hashlib import file_digest,sha256
import json
from math import gcd
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
from scipy.optimize import minimize
from scipy.signal import resample_poly
import soundfile as sf
from threadpoolctl import threadpool_limits

import classifier as c

ROOT=c.ROOT
AC=c.HERE.parents[1]
SPECTRUM=ROOT/'work/dec02-spectrum'
WORK=SPECTRUM/'programme-selection/source-trained'
SEOUL=('s01','s06','s07','s12','s16','s17','s21','s22','s26','s31','s32','s37')
BOOKS=('librivox-ko-hyun-01',*(f'librivox-en-spc160-{s}' for s in ('duringmusic','withaflower','anticipation')))
A1_MUSIC=('librosa-brahms','librosa-fishin','librosa-vibeace')
PREVIOUS_MUSIC={
 'choice':('admiralbob77_-_Choice_-_Drum-bass.hq.ogg','57b4d95473b92a8441c1d3ab20f836a3e0cbf501bf3afe1ce7a5d0d98d7d4576'),
 'trumpet':('sorohanro_-_solo-trumpet-06.hq.ogg','beb954ae2c9c16919b5ca6973d6d5196cdcb196b46a3c2a201dd8861e7e324de'),
 'drese':('drese-midi.hq.ogg','65eef9fa6eee0e3d5e3a0e78ab41e52e4ff312ed89505ed6b99b1ec7dd87b90b'),
 'choir':('Ave_Verum_Corpus_-_Morriston_Orpheus_Male_Voice_Choir.ogg','6a9974b74a11afaed7e13fc4a049271b0ebafce567e2ed8ad288dca32cdb1788')}
MUSIC=(*A1_MUSIC,*PREVIOUS_MUSIC)
SPEECH=(*BOOKS,*SEOUL)
SOURCES=(*MUSIC,*SPEECH)


def digest(path):
    with path.open('rb') as f:
        return file_digest(f,'sha256').hexdigest()


def check(path,sha):
    if digest(path)!=sha:
        raise ValueError('incorrect donor '+str(path))
    return path


def read(path):
    return json.loads(path.read_bytes())


def raw(x):
    return sha256(np.ascontiguousarray(x).tobytes()).hexdigest()


def words(stream):
    frame=np.memmap(stream,mode='r',dtype='<u2').reshape(-1,266)
    if not np.all(frame[:,:2]==[0x6b21,264]):
        raise ValueError('not a contiguous primary-rate G.192 stream')
    visible=frame[:,2:][:,np.repeat(c.VISIBLE,8)]
    if not np.isin(visible,[0x7f,0x81]).all():
        raise ValueError('invalid directly observed bits')
    packed=np.zeros((len(frame),33),dtype=np.uint8)
    packed[:,c.VISIBLE]=np.packbits(visible==0x81,axis=1)
    return packed


def previous_music(name):
    filename,pin=PREVIOUS_MUSIC[name]
    path=check(SPECTRUM/'programme-selection/controls/sources'/filename,pin)
    pcm,sr=sf.read(path,dtype='float64',always_2d=True)
    g=gcd(sr,32000)
    pcm=resample_poly(pcm.mean(axis=1),32000//g,sr//g)
    gain=min(.1/np.sqrt(np.mean(pcm**2)),10**(-1/20)/np.max(np.abs(pcm)))
    signed=np.clip(np.rint(gain*pcm*32768),-32768,32767).astype('<i2')
    pad=(-len(signed))%640
    signed=np.pad(signed,(0,pad))
    encoder=check(ROOT/'work/evs_gcc_independent/EVS_cod','3e266c30e60fb953a05e1ab66d814f725e750df136da65ce398ff55a0b4123f7')
    with TemporaryDirectory() as tmp:
        src=Path(tmp)/'input.pcm'
        stream=Path(tmp)/'music.192'
        signed.tofile(src)
        subprocess.run([encoder,'-q','-max_band','SWB','13200','32',src,stream],capture_output=True,check=True)
        received=words(stream)
        if len(received)*640!=len(signed):
            raise ValueError('incorrect encoder duration')
        meta=dict(original_sha256=pin,original_file=filename,source_hz=sr,tail_zero_samples=pad,
                  input_pcm_sha256=digest(src),stream_sha256=digest(stream),encoder_sha256=digest(encoder))
    return received,meta


def load_donor(name):
    if name in PREVIOUS_MUSIC:
        return previous_music(name)
    if name in A1_MUSIC:
        r=SPECTRUM/'music-waveform-training/input'
        pins=read(check(r/'manifest.json','d05fe668b98dee48cf8bcaeb4da798b07700c8aef5641ec46f60f4619ebd7f37'))
        f=A1_MUSIC.index(name)
        pin=next(x for x in pins['predictions'] if x['source']==name and str(x['fold'])==str(f))
        path=check(r/pin['file'],pin['sha256'])
        with np.load(path,allow_pickle=False) as z:
            received=z['words']
            np.testing.assert_array_equal(z['coords'],np.arange(len(received)))
        return received,dict(direct_input_archive_sha256=pin['sha256'])
    if name in SEOUL:
        r=SPECTRUM/'low-band-categorical/donors'
        pins=read(check(r/'manifest.json','16ab30092b2a51885ef4d94a176cc4ad9ae8d51f8fddecc522c922474c453c60'))
        pin=pins['sources'][name]['stream_sha256']
        path=check(ROOT/'work/dec01-iq/seoul-speech/prepared'/name/'speech.192',pin)
    elif name in BOOKS:
        rows=read(AC/'voiced-pitch/trajectory/waveform/result.json')['folds']
        pin=next(x['stream_sha256'] for x in rows if x['recording']==name)
        path=check(ROOT/'work/dec01-iq/issue4-acelp/run1'/name/'speech.192',pin)
    else:
        raise ValueError('unregistered training voice')
    return words(path),dict(stream_sha256=pin)


def train(src,selected):
    names=[name for name in SOURCES if name!=selected]
    counts={k:sum((n in MUSIC)==k for n in names) for k in (False,True)}
    chunks=[src[n] for n in names]
    x=np.concatenate(chunks)
    y=np.concatenate([np.full(len(v),n in MUSIC,float) for n,v in zip(names,chunks,strict=True)])
    w=np.concatenate([np.full(len(v),.5/counts[n in MUSIC]/len(v)) for n,v in zip(names,chunks,strict=True)])
    mean=w@x
    x=x-mean
    scale=np.maximum(.05,np.sqrt(w@(x**2)))
    x=np.clip(x/scale,-6,6)
    def objective(params):
        beta=params[:-1]
        q=x@beta+params[-1]
        value=w@(np.logaddexp(0.,q)-y*q)+.01*(beta@beta)
        grad=w*(c.expit(q)-y)
        return value,np.r_[grad@x+.02*beta,grad.sum()]
    fit=minimize(objective,np.zeros(x.shape[1]+1),jac=True,method='L-BFGS-B',
                 options=dict(maxiter=600,ftol=1e-12,gtol=1e-7))
    if not fit.success or not np.isfinite(fit.fun):
        raise ValueError(f'logistic fit failed: {fit.message}')
    model=dict(mean=mean,scale=scale,beta=fit.x[:-1],intercept=float(fit.x[-1]))
    return model,dict(excluded=selected,donors=names,rows=len(x),class_weight=dict(music=.5,speech=.5),
                 iterations=int(fit.nit),objective=float(fit.fun),max_abs_grad=float(np.max(np.abs(fit.jac))))


def run(work):
    check(c.HERE/'classifier-protocol.md',c.PROTOCOL)
    work.mkdir(parents=True,exist_ok=True)
    if (work/'models.npz').exists() or (work/'fit.json').exists():
        raise FileExistsError('use a new fit directory')
    cache=work/'classifier-donors'
    cache.mkdir(exist_ok=True)
    provenance={}
    train_x={}
    for n in SOURCES:
        rec,meta=load_donor(n)
        if np.any(rec[:,~c.VISIBLE]) or len(rec)<=80 or (n in SEOUL and len(rec)!=12000):
            raise ValueError('incorrect donor length or byte mask')
        x=c.features(rec)
        train_x[n]=x[40:len(x)-40:5].copy()
        file=cache/(n+'.npy')
        with file.open('xb') as f:
            np.save(f,x,allow_pickle=False)
        provenance[n]=dict(kind='music' if n in MUSIC else 'speech',words=len(rec),training_centers=len(train_x[n]),
             directly_received_words_sha256=raw(rec),features_sha256=raw(x),file_sha256=digest(file),**meta)
    print('All 23 donor feature matrices verified',flush=True)
    labels=('global',*SOURCES)
    fits=[]
    models=[]
    validation={}
    for label in labels:
        m,receipt=train(train_x,None if label=='global' else label)
        models.append(m)
        fits.append(receipt)
        if label!='global':
            full=np.load(cache/(label+'.npy'),allow_pickle=False)
            p=c.probability(full,m)
            correct=(p>=.5)==(label in MUSIC)
            validation[label]=dict(source_words=len(p),correct=int(correct.sum()),accuracy=float(correct.mean()),
                 interior_accuracy=float(correct[40:-40].mean()),music_probability_mean=float(p.mean()))
        print('Fit completed '+label,flush=True)
    path=work/'models.npz'
    with path.open('xb') as f:
        np.savez_compressed(f,protocol=c.PROTOCOL,models=np.array(labels),feature_names=np.array(c.NAMES),
               **{k:np.asarray([m[k] for m in models]) for k in ('mean','scale','beta','intercept')})
    for label in labels:
        reread=c.load_model(path,None if label=='global' else label)
        for k in reread:
            np.testing.assert_array_equal(reread[k],models[labels.index(label)][k])
    class_means={k:float(np.mean([validation[n]['accuracy'] for n in ns])) for k,ns in [('speech',SPEECH),('music',MUSIC)]}
    out=dict(protocol_sha256=c.PROTOCOL,classifier_sha256=digest(Path(c.__file__)),training_sha256=digest(Path(__file__)),
         weights_sha256=digest(path),features=len(c.NAMES),source_count=len(SOURCES),training_sources=provenance,
         source_fits=fits,loso_per_source=validation,loso_class_mean_accuracy=class_means,
         loso_balanced_accuracy=float(np.mean(list(class_means.values()))),maximum_lookahead_seconds=.86)
    with (work/'fit.json').open('x') as f:
        json.dump(out,f,indent=2,allow_nan=False)
        f.write('\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work',type=Path,default=WORK)
    args=p.parse_args()
    with threadpool_limits(limits=1):
        run(args.work)
