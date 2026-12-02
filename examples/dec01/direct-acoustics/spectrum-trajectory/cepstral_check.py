"""Independent, reference-only scoring of the fitted 24-dimensional acoustic target."""
from hashlib import sha256
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from scipy import fft
from scipy.io import wavfile
from scipy.signal import resample_poly
from threadpoolctl import threadpool_limits

from fit import AC,HERE,MODEL,PROTO,ROOT,WORK,cepstra,design,mel,predictions,v
# The packaged speech carrier imports its own legacy module named "predict".
from importlib.util import module_from_spec, spec_from_file_location
spec = spec_from_file_location('spectrum_trajectory_predictor',Path(__file__).with_name('predict.py'))
predictor = module_from_spec(spec)
spec.loader.exec_module(predictor)
FIELD, FLEURS = predictor.FIELD, predictor.FLEURS
load_words, trajectory = predictor.load_words, predictor.trajectory

PROTOCOL = '387373ee6cd75a4e230de6056a633ecd72d51a329e9f992a2da40761a55a94b8'


def target_and_projection(source,known,decoder,temp):
    if source in ('kss','fleurs'):
        folder = (FIELD/'kss-readback-labelled' if source=='kss' else FIELD/'korean-readback/bandwidth-control')
        pin = ('288547af2ec4ce8b2689a83cca59fd742bd9a76676802c831bf95d9db313527d' if source=='kss' else FLEURS)
        receipt = v.read(v.checked(folder/'frozen.json',pin))
        row = receipt['files']['stock']
        rate,stock=wavfile.read(v.checked(folder/row['path'],row['sha256']))
        if rate!=32000:
            raise ValueError('different stock sample rate')
        projection=folder/('programme-slots.npz' if source=='kss' else 'a/programme-slots.npz')
        return stock,projection
    row = next(z for z in known if z['source']==source)
    folder = FIELD/'speaker-diversity/holdouts'/source
    stream = v.checked(folder/'speech.192',row['reference_stream_sha256'])
    out = temp/(source+'.pcm')
    subprocess.run([decoder,'-q','32',stream,out],check=True,capture_output=True)
    stock=np.fromfile(v.checked(out,row['reference_pcm_s16le_sha256']),'<i2')
    return stock,folder/'projected.npz'


def score_source(name,sealed,stock,projection,m):
    if v.digest(projection)!=sealed['projection_sha256']:
        raise ValueError('different received projection')
    coords,words=load_words(projection)
    rate,raw=wavfile.read(v.checked(ROOT/sealed['shipped_file'],sealed['shipped_wav_sha256']))
    if rate!=32000 or raw.shape!=stock.shape or len(raw)!=len(coords)*640:
        raise ValueError('test stock clock mismatch')
    mel0=mel(raw)
    base=cepstra(mel0)
    true=cepstra(mel(stock))
    mu=predictions(design(words,base),m)
    def increment(c):
        return .8*np.clip(fft.idct(c,n=100,type=2,axis=1,norm='ortho'),-np.log(4),np.log(4))
    delta=increment(trajectory(mu,m['variance']))
    mode=words[np.minimum(np.arange(len(base))*256//480,len(words)-1),0]
    order=np.arange(len(mode))
    for code in np.unique(mode):
        ii=np.flatnonzero(mode==code)
        order[ii]=np.random.default_rng([20261202,275,int(code)]).permutation(ii)
    audio=resample_poly(stock.astype(float)/32768.,3,4)
    pad=np.pad(audio,(0,(-len(audio))%256))
    windows=np.lib.stride_tricks.sliding_window_view(np.pad(pad,(512,512),mode='reflect'),1024)[::256]
    active=np.einsum('ij,ij->i',windows,windows)/1024 > 10**(-55/10)
    if active.shape!=(len(base),):
        raise ValueError('activity/cepstral clocks differ')
    run=active[1:]&active[:-1]
    def rms(v):
        return float(np.sqrt(np.mean(v**2)))
    rows={}
    for arm,d in [('prior',None),('static',increment(mu[:,:24])),('candidate',delta),('shuffled',delta[order])]:
        residual=(base if d is None else cepstra((mel0+d).astype('f4')))-true
        rows[arm]=dict(coefficient_zero=rms(residual[active,0]),shape=rms(residual[active,1:]),
                       shape_first_difference=rms(np.diff(residual[:,1:],axis=0)[run]))
    return dict(active=int(active.sum()),active_pairs=int(run.sum()),hops=len(base),
                signed_stock_pcm_sha256=sha256(stock.tobytes()).hexdigest(),arms=rows)


def all_scores():
    v.checked(HERE/'cepstral-check.md',PROTOCOL)
    forecast=WORK/'sealed.json'
    seal=v.read(forecast)
    if seal['protocol_sha256']!=PROTO or len(seal['sources'])!=11:
        raise ValueError('all estimates must be sealed before reference evaluation')
    for record in seal['sources'].values():
        for file in record['files'].values():
            v.checked(ROOT/file['path'],file['sha256'])
    refs=v.read(AC/'waveform-speech-objective/level-calibration/fresh-eight.json')
    decoder=v.checked(ROOT/'work/evs_gcc_independent/EVS_dec',refs['decoder_sha256'])
    with np.load(v.checked(MODEL,seal['model_sha256']),allow_pickle=False) as z:
        model={k:z[k] for k in z.files}
    result={}
    with TemporaryDirectory() as t:
        for n,row in seal['sources'].items():
            if n=='nov28':
                continue
            stock,projection=target_and_projection(n,refs['sources'],decoder,Path(t))
            result[n]=score_source(n,row,stock,projection,model)
    return dict(protocol_sha256=PROTOCOL,primary_protocol_sha256=PROTO,seal_sha256=v.digest(forecast),
                code_sha256=v.digest(Path(__file__)),sources=result)


if __name__=='__main__':
    with threadpool_limits(limits=1):
        v.write(HERE/'cepstral.json',all_scores())
