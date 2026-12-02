"""Learn a direct-field log-mel correction on isolated donors and synthesize sealed IQ forecasts."""
import argparse
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys

import numpy as np
from scipy import fft, linalg
from scipy.io import wavfile
from scipy.signal import resample_poly
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
spec = spec_from_file_location('pinned_vocos',HERE.parent/'neural-vocoder/render.py')
vocos = module_from_spec(spec)
spec.loader.exec_module(vocos)
sys.path.insert(0,str(HERE.parent/'speech-generalization'))
from physical_features import DIRECT, physical_features

ROOT,FIELD = vocos.ROOT,vocos.FIELD
WORK = FIELD/'vocoder-spectrum'
PROTOCOL = 'd7bb7bcb031c05679d7f5269a6c912eacbff55c4ef70eeacd01b2efbda6f03ff'
MODEL = WORK/'weights.npz'


def mel_analysis(pcm):
    audio = resample_poly(pcm.astype(float)/32768.,3,4)
    spectrum = vocos.transform(audio)
    mel = np.log(np.maximum(np.abs(spectrum).astype('f4')@vocos.filterbank(),1e-7))
    return audio,mel


def checked_words(words,n):
    if words.dtype!=np.uint8 or words.shape!=(n,33) or words[:,~DIRECT].any():
        raise ValueError('expected 22 received octets on the full EVS clock')
    return words


def features(words,mel):
    physical = physical_features(words,np.broadcast_to(DIRECT,words.shape))
    # 176 received bits, then 22 presence flags. All 22 are present in this run.
    fields = physical[:,198:]
    t = np.arange(len(mel))*256
    slot = np.minimum(t//480,len(words)-1)
    words_at = words[slot,0]
    i = np.arange(len(mel))
    near = np.minimum(np.maximum(i[:,None]+[-3,0,3],0),len(mel)-1)
    cepstra = fft.dct(mel,type=2,norm='ortho',axis=1)[:,:20]
    side = (fields[(slot-1).clip(0)] + fields[(slot+1).clip(max=len(words)-1)])*.5
    phase = 2*np.pi*(t%480)/480
    x = np.column_stack((cepstra[near].reshape(len(mel),60),physical[slot,:176],fields[slot],side,np.sin(phase),np.cos(phase)))
    return x.astype('f4'),words_at


def donor(row):
    item = lambda k:vocos.checked(ROOT/row[k]['path'],row[k]['sha256'])
    words = checked_words(np.load(item('words'),allow_pickle=False),row['frames'])
    rate,pcm = wavfile.read(item('waveform'))
    stock = np.fromfile(item('stock'),'<i2')
    if rate!=32000 or stock.shape!=pcm.shape or len(stock)!=len(words)*640 or pcm.dtype!=np.int16:
        raise ValueError('different speech forecast, stock or word clocks')
    _,mel = mel_analysis(pcm)
    audio,truth = mel_analysis(stock)
    x,_ = features(words,mel)
    aligned = np.pad(audio,(0,(-len(audio))%256))
    windows = np.lib.stride_tricks.sliding_window_view(np.pad(aligned,(512,512),mode='reflect'),1024)[::256]
    active = np.einsum('ij,ij->i',windows,windows) > 1024*10**(-55/10)
    y = fft.dct(truth-mel,type=2,norm='ortho',axis=1)[:,:24]
    return x[active],y[active]


def predictors(x,mean,scale,random_weights,bias):
    z = np.clip((x-mean)/scale,-5,5)
    return np.column_stack((z,np.tanh(z@random_weights+bias)))


def fit():
    manifest = WORK/'donors/manifest.json'
    rows = vocos.read(manifest)['sources']
    if len(rows)!=12 or sum(r['cohort']=='kss' for r in rows.values())!=4:
        raise ValueError('expected four KSS programmes and eight independently recorded Seoul donors')
    records = {n:donor(row) for n,row in rows.items()}
    kss_count = sum(len(records[n][0]) for n,r in rows.items() if r['cohort']=='kss')
    mass = {n:(len(records[n][0])/(3*kss_count) if r['cohort']=='kss' else 1/12) for n,r in rows.items()}
    if abs(sum(mass.values())-1)>1e-12:
        raise ValueError('incorrect source-balancing weights')
    mean = sum(mass[n]*x.mean(axis=0,dtype=float) for n,(x,y) in records.items())
    variance = sum(mass[n]*np.mean((x-mean)**2,axis=0) for n,(x,y) in records.items())
    scale = np.maximum(np.sqrt(variance),.1)
    rng = np.random.default_rng(2026120269)
    random_weights = rng.normal(size=(len(mean),128))/np.sqrt(len(mean))
    bias = .5*rng.normal(size=128)
    width = len(mean)+128
    gram = np.zeros((width,width))
    cross = np.zeros((width,24))
    center = np.zeros(width)
    intercept = np.zeros(24)
    for n,(x,y) in records.items():
        z = predictors(x,mean,scale,random_weights,bias)
        w = mass[n]/len(z)
        center += w*z.sum(axis=0)
        intercept += w*y.sum(axis=0,dtype=float)
        gram += w*(z.T@z)
        cross += w*(z.T@y)
    gram -= np.outer(center,center)
    cross -= np.outer(center,intercept)
    gram.flat[::width+1] += .01
    coefficients = linalg.solve(gram,cross,assume_a='pos')
    with MODEL.open('xb') as file:
        np.savez_compressed(file,mean=mean,scale=scale,weights=random_weights,bias=bias,center=center,
                            intercept=intercept,coeff=coefficients)
    vocos.write(WORK/'fit.json',dict(protocol_sha256=PROTOCOL,model_sha256=vocos.digest(MODEL),
               donor_manifest_sha256=vocos.digest(manifest),features=len(mean),nonlinear=128,
               active_hops={n:len(x[0]) for n,x in records.items()},source_mass=mass,
               swb_fractions={n:r['swb_fraction'] for n,r in rows.items()},normal_equation_max_error=float(abs(gram@coefficients-cross).max())))


def get_words(name):
    if name.startswith('s'):
        path = FIELD/'speaker-diversity/holdouts'/name/'projected.npz'
        fresh = vocos.read(HERE.parent/'waveform-speech-objective/level-calibration/fresh-eight.json')
        expected = next(r for r in fresh['sources'] if r['source']==name)['receiver']['direct_words_sha256']
        with np.load(path,allow_pickle=False) as z:
            words,mask,coords = z['words'],z['observed'],z['coords']
    else:
        if name=='kss':
            path = FIELD/'kss-readback-labelled/programme-slots.npz'
            receipt = vocos.read(HERE.parent/'kss-readback/rf.json')
            vocos.checked(path,receipt['projection_sha256'])
        elif name=='nov28':
            path = FIELD/'simulcast-validation/receiver-waveform/transport/direct-slots.npz'
        else:
            raise ValueError('unknown reception')
        expected = None
        with np.load(path,allow_pickle=False) as z:
            words = z['direct_octets'].reshape(-1,33)
            mask = z['direct_octet_mask'].reshape(-1,33)
            coords = (z['ticks'][:,None]*20+np.arange(20)).reshape(-1)
    if np.any(np.diff(coords)!=1) or not np.array_equal(mask,np.broadcast_to(DIRECT,words.shape)):
        raise ValueError('the selected test reception must have complete direct coverage')
    if expected and sha256(words.tobytes()).hexdigest()!=expected:
        raise ValueError('received speech octets differ from the held-out transmission')
    return words,path


def correction(cepstra):
    magnitudes = fft.idct(cepstra,n=100,type=2,norm='ortho',axis=-1)
    return .75*np.clip(magnitudes,-np.log(3),np.log(3))


def render_case(name,case,model,session):
    ref = case['files']['source']
    rate,pcm = wavfile.read(vocos.checked(ROOT/ref['path'],ref['sha256']))
    words,path = get_words(name)
    if rate!=32000 or pcm.dtype!=np.int16 or len(pcm)!=640*len(words):
        raise ValueError('mismatched source clocks')
    checked_words(words,len(words))
    audio,mel = mel_analysis(pcm)
    x,modes = features(words,mel)
    z = predictors(x,model['mean'],model['scale'],model['weights'],model['bias'])
    delta = correction((z-model['center'])@model['coeff']+model['intercept'])
    order = np.arange(len(modes))
    for mode in np.unique(modes):
        select = np.flatnonzero(modes==mode)
        rng = np.random.default_rng([20261202,269,int(mode)])
        order[select] = rng.permutation(select)
    folder = WORK/name
    folder.mkdir(exist_ok=False)
    files = {}
    arms = {'prior':None,'static':correction(model['intercept']),'candidate':delta,'shuffled':delta[order]}
    for arm,change in arms.items():
        spec = vocos.predict(session,mel if change is None else mel+change,512)
        sample = resample_poly(vocos.inverse(spec,len(audio)),4,3)
        raw = np.rint(sample*32768)
        if not np.isfinite(raw).all() or raw.shape!=pcm.shape:
            raise ValueError('incorrect waveform length or values')
        file=folder/(arm+'.wav')
        delivered = np.clip(raw,-32768,32767).astype('<i2')
        wavfile.write(file,32000,delivered)
        pin = vocos.digest(file)
        if arm=='prior' and pin!=case['files']['vocos']['sha256']:
            raise ValueError('unmodified Vocos output differs from frozen waveform')
        files[arm] = dict(path=str(file.relative_to(ROOT)),sha256=pin,samples=len(pcm),
                          saturated_samples=int(np.sum((raw< -32768)|(raw>32767))),
                          rail_samples=int(np.sum((delivered== -32768)|(delivered==32767))))
    print('sealed',name,flush=True)
    return dict(projection_sha256=vocos.digest(path),word_sha256=sha256(words.tobytes()).hexdigest(),files=files)


def forecast():
    fit = vocos.read(WORK/'fit.json')
    with np.load(vocos.checked(MODEL,fit['model_sha256']),allow_pickle=False) as archive:
        model = {k:archive[k] for k in archive.files}
    base = vocos.read(vocos.WORK/'sealed.json')
    session = vocos.engine()
    sources = {n:render_case(n,c,model,session) for n,c in base['sources'].items()}
    vocos.write(WORK/'sealed.json',dict(protocol_sha256=PROTOCOL,fit_sha256=vocos.digest(WORK/'fit.json'),
                predictor_sha256=vocos.digest(Path(__file__)),baseline_seal_sha256=vocos.digest(vocos.WORK/'sealed.json'),sources=sources))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('fit','forecast'))
    args=parser.parse_args()
    vocos.checked(HERE/'protocol.md',PROTOCOL)
    with threadpool_limits(limits=1):
        (fit if args.action=='fit' else forecast)()
