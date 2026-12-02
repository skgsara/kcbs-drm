"""Fit the acoustic correction on 12 permitted donor IQs; seal nine independent forecasts and score."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import file_digest,sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy.io import wavfile
from scipy.linalg import solve
from threadpoolctl import threadpool_limits

from envelope import DIRECT,ROOT,RATE,acoustic_features,deviation,render,spectrum

HERE = Path(__file__).resolve().parent
BASE = ROOT/'work/dec02-spectrum'
WORK = BASE/'formant-speech'
RF = BASE/'simulcast-validation'
DONORS = ('s01','s06','s07','s12','s16','s17','s21','s22','s26','s31','s32','s37')
HELD = tuple(f's{i:02d}' for i in range(5,41,5))
ALL = (*HELD,'nov28')
ARMS = ('prior','ordered','shuffled')
PROTOCOL = '4fa1a2a67cd8fe72ee8b986bcca576e60ccaf975525aae9c12ef9be7f30b58c8'
QUERY = HERE.parent/'waveform-speech-objective/level-calibration/fresh-eight.json'
SOURCE = HERE.parent/'korean-word-rf/waveform/result.json'
RELEASE = ROOT/'examples/receiver-control/estimated-speech'
DEC_SHA = 'e07384175dad995379fb738a79e949cd2d25b002f65ad0fa6bda6b8f7a1f0184'
HOLDOUTS = BASE/'speaker-diversity/holdouts'
sys.path.insert(0,str(HERE.parent/'intelligibility-training'))


def sha(path):
    with path.open('rb') as stream:
        return file_digest(stream,'sha256').hexdigest()


def checked(path,pin):
    if sha(path)!=pin:
        raise ValueError(f'changed source {path}')
    return path


def read(path):
    return json.loads(path.read_bytes())


def save(path,value):
    with path.open('x') as f:
        json.dump(value,f,indent=2,allow_nan=False)
        f.write('\n')


def code_hashes():
    return {p:sha(HERE/p) for p in ('envelope.py','study.py')}


def pcm(wav,pin):
    rate,y = wavfile.read(checked(wav,pin))
    if rate!=RATE or y.dtype!=np.int16 or y.ndim!=1:
        raise ValueError('invalid PCM path')
    return y


def stock(path,stream_sha,pcm_sha):
    decoder = checked(ROOT/'work/evs_gcc_independent/EVS_dec',DEC_SHA)
    with TemporaryDirectory() as tmp:
        out = Path(tmp)/'stock.pcm'
        subprocess.run([decoder,'-q','32',checked(path,stream_sha),out],check=True,capture_output=True)
        return np.fromfile(checked(out,pcm_sha),'<i2')


def donor(name):
    from receiver import estimate
    from estimate_kcbs_speech import load_waveform_profile,MODEL,MODEL_SHA
    from score_seoul import read_test_projection
    registry = read(checked(SOURCE,'f0af5ba98152ca1c355d3a0ee8b944201ab43da156372949c2af5b8ee6f1675a'))
    info = registry['speakers'][name]
    folder = BASE/'korean-word-wave'/name
    checked(folder/'challenge.wav',info['iq_sha256'])
    native = folder/'rx/native'
    checked(native/'direct-slots.npz',info['native_projection_sha256'])
    _,words = read_test_projection(native)
    if len(words)!=12000:
        raise ValueError('unexpected length')
    words = words[:3000]
    profile,profile_sha = load_waveform_profile()
    y,audit = estimate(words,checked(MODEL,MODEL_SHA),spectrum_profile=profile)
    prior = np.clip(np.rint(y*audit['gain']),-32767,32767).astype('<i2')
    target = stock(ROOT/'work/dec01-iq/seoul-speech/prepared'/name/'speech.192',
                   info['source_stream_sha256'],info['stock_pcm_sha256'])[:len(prior)]
    bands = spectrum(prior)
    x,take = acoustic_features(words,bands)
    label = np.clip(deviation(spectrum(target)-bands),-1,1)
    out = WORK/(name+'-donor.npz')
    with out.open('xb') as f:
        np.savez(f,x=x[take],labels=label[take])
    receipt = {k:info[k] for k in ('iq_sha256','native_projection_sha256','source_stream_sha256','stock_pcm_sha256')}
    receipt.update(receiver_model_sha256=profile_sha,supported_subframes=int(take.sum()),word_count=len(words),
                   delivered_pcm_sha256=sha256(prior.tobytes()).hexdigest(),cache_sha256=sha(out))
    print('prepared donor',name,flush=True)
    return name,receipt


def fit(workers):
    if set(DONORS)&set(HELD):
        raise ValueError('overlapping training and evaluation')
    with ProcessPoolExecutor(max_workers=workers) as pool:
        donors = dict(pool.map(donor,DONORS))
    features,labels = [],[]
    for name in DONORS:
        p = checked(WORK/(name+'-donor.npz'),donors[name]['cache_sha256'])
        with np.load(p,allow_pickle=False) as z:
            features.append(z['x']); labels.append(z['labels'])
    x,y = np.vstack(features),np.vstack(labels)
    mean,scale = x.mean(0),x.std(0)
    scale[scale<1e-8] = 1.
    x = (x-mean)/scale
    intercept = y.mean(0)
    matrix = x.T @ x + .01*len(x)*np.eye(x.shape[1])
    weight = solve(matrix,x.T @ (y-intercept),assume_a='pos')
    dest = WORK/'weights.npz'
    with dest.open('xb') as f:
        np.savez(f,mean=mean,scale=scale,intercept=intercept,weight=weight)
    save(WORK/'fit.json',dict(protocol_sha256=PROTOCOL,implementation=code_hashes(),weights_sha256=sha(dest),
                              donor_subframes=len(x),donor_seconds=60*len(DONORS),sources=donors))


def held_info():
    info = read(checked(QUERY,'e68fc3087233acac3928ea90a538a969c98328057c833d4a3ea442c674a83249'))
    return {r['source']:r for r in info['sources']}


def radio_info():
    scores = read(checked(RELEASE/'waveform-scores.json','1218b4054f60ef0aa36ae3848dde5c5412f448597b24e2207c0542aa6defc4d1'))
    replay = read(checked(RELEASE/'waveform-replays.json',scores['replay_ledger_sha256']))['nov28']
    return scores,replay


def inputs(name):
    if name=='nov28':
        from estimate_kcbs_speech import observed
        _,item = radio_info()
        checked(RF/'6140-iq.wav',item['source_sha256'])
        src = RF/'receiver-waveform/transport/direct-slots.npz'
        ticks,words = observed(checked(src,item['projection_sha256']))
        file, = item['files']
        prior = pcm(RF/'receiver-waveform/estimated-speech'/file['file'],file['sha256'])
        if ticks[0]!=file['first_tick']*20+file['first_slot'] or not np.all(np.diff(ticks)==1):
            raise ValueError('gapped radio recording')
        return words,prior,dict(iq_sha256=item['source_sha256'],projection_sha256=sha(src),input_wave_sha256=file['sha256'])
    info = held_info()[name]
    folder = HOLDOUTS/name
    reg = read(checked(HOLDOUTS/'manifest.json','e5cf9265badd31ead450bf26d54213f6a37080fd7332a9c08feed2b2dc177976'))
    pins = read(checked(folder/'manifest.json',reg['receipts'][name]))
    checked(folder/'challenge.wav',info['receiver']['iq_sha256'])
    path = checked(folder/'projected.npz',pins['files']['projected.npz'])
    with np.load(path,allow_pickle=False) as z:
        words = z['words']
        np.testing.assert_array_equal(z['coords'],np.arange(3000))
        np.testing.assert_array_equal(z['observed'],np.broadcast_to(DIRECT,words.shape))
    wav = BASE/'waveform-speech-objective/level-calibration/fresh-eight'/name/'waveform.wav'
    prior = pcm(wav,info['arms']['waveform']['wav_sha256'])
    return words,prior,dict(iq_sha256=info['receiver']['iq_sha256'],projection_sha256=sha(path),input_wave_sha256=sha(wav))


def forecast(name):
    fit = read(WORK/'fit.json')
    weights = checked(WORK/'weights.npz',fit['weights_sha256'])
    words,prior,sources = inputs(name)
    if len(prior)!=len(words)*640:
        raise ValueError('receiver time grids differ')
    x,take = acoustic_features(words,spectrum(prior))
    with np.load(weights,allow_pickle=False) as z:
        delta = .5*np.clip((x-z['mean'])/z['scale'] @ z['weight']+z['intercept'],-.55,.55)
    delta[~take] = 0
    changes = delta.reshape(len(words),4,6)
    rng = np.random.default_rng(2026120216)
    order = np.arange(len(words))
    for mode in np.unique(words[:,0]):
        ix = np.flatnonzero(words[:,0]==mode)
        order[ix] = rng.permutation(ix)
    dest = WORK/name
    dest.mkdir(exist_ok=False)
    arms = {}
    for arm,correction in (('prior',np.zeros_like(delta)),('ordered',delta),('shuffled',changes[order].reshape(-1,6))):
        wave,n = render(prior,correction)
        if arm=='prior':
            np.testing.assert_array_equal(prior,wave)
        path = dest/(arm+'.wav')
        with path.open('xb') as f:
            wavfile.write(f,RATE,wave)
        arms[arm] = dict(wav_sha256=sha(path),rounded_over_rails=n,preclip_fraction=n/len(wave),
                         correction_sha256=sha256(np.ascontiguousarray(correction).tobytes()).hexdigest())
    print('sealed',name,flush=True)
    return name,dict(**sources,words=len(words),eligible_words=int(take.sum())//4,arms=arms)


def seal(workers):
    fit = read(WORK/'fit.json')
    if fit['protocol_sha256']!=PROTOCOL or fit['implementation']!=code_hashes():
        raise ValueError('fit provenance differs')
    with ProcessPoolExecutor(max_workers=workers) as pool:
        cases = dict(pool.map(forecast,ALL))
    save(WORK/'sealed.json',dict(protocol_sha256=PROTOCOL,implementation=code_hashes(),fit_sha256=sha(WORK/'fit.json'),sources=cases))


def evaluate(name,receipt):
    from pystoi import stoi
    pins = receipt[name]
    waves = {a:pcm(WORK/name/(a+'.wav'),pins['arms'][a]['wav_sha256']).astype(float) for a in ARMS}
    if name!='nov28':
        row = held_info()[name]
        ref = stock(HOLDOUTS/name/'speech.192',row['reference_stream_sha256'],row['reference_pcm_s16le_sha256']).astype(float)
        arms = {}
        for arm,w in waves.items():
            np.random.seed(row['estoi_seed'])
            score = float(stoi(ref,w,RATE,extended=True))
            arms[arm] = dict(estoi=score,rms_db=float(10*np.log10(np.mean(w**2)/np.mean(ref**2))),**pins['arms'][arm])
        if abs(arms['prior']['estoi']-row['arms']['waveform']['pcm16_estoi'])>1e-10:
            raise ValueError('published Seoul score differs')
        return dict(arms=arms,iq=pins['iq_sha256'],eligible_words=pins['eligible_words'],words=pins['words'],
                    reference_pcm_sha256=row['reference_pcm_s16le_sha256'],seed=row['estoi_seed'])
    import soundfile as sf
    release,_ = radio_info()
    am,rate = sf.read(checked(RF/'comparison/6100.wav',release['am_sha256']))
    if rate!=12000:
        raise ValueError('unexpected AM sample rate')
    results = []
    for (start,end),prev in zip([(57,76),(95,114)],release['intervals']):
        if not prev['primary'] or prev['seconds']!=[start,end]:
            raise ValueError('wrong radio window')
        coord = start*12000 - 63120 - 326*15/16 + np.arange((end-start)*RATE)*3/8
        ref = np.interp(coord,np.arange(len(am)),am)
        scores = {}
        for a,w in waves.items():
            segment = w[start*RATE:end*RATE]/32768.
            scores[a] = {}
            for key,target in [('fixed',ref),('shifted',np.roll(ref,5*RATE))]:
                np.random.seed(20261202)
                scores[a][key] = float(stoi(target,segment,RATE,extended=True))
                if a=='prior' and abs(scores[a][key]-prev[key+'_estoi'])>1e-10:
                    raise ValueError('published AM score differs')
        results.append(dict(seconds=[start,end],arms=scores))
    return dict(arms=pins['arms'],iq=pins['iq_sha256'],eligible_words=pins['eligible_words'],words=pins['words'],
                reference_am_sha256=release['am_sha256'],intervals=results,seed=20261202)


def score():
    sealed = read(WORK/'sealed.json')
    if (tuple(sealed['sources'])!=ALL or sealed['implementation']!=code_hashes() or
            sealed['protocol_sha256']!=PROTOCOL or sealed['fit_sha256']!=sha(WORK/'fit.json')):
        raise ValueError('incomplete or changed waveform set')
    for name,pin in sealed['sources'].items():
        for a in ARMS:
            checked(WORK/name/(a+'.wav'),pin['arms'][a]['wav_sha256'])
    cases = {}
    for name in ALL:
        cases[name] = evaluate(name,sealed['sources'])
        print('scored',name,flush=True)
    def paired(other):
        return np.array([cases[n]['arms']['ordered']['estoi']-cases[n]['arms'][other]['estoi'] for n in HELD])
    prior,shuffled = paired('prior'),paired('shuffled')
    levels = all(abs(cases[n]['arms']['ordered']['rms_db'])<=6 and
                 cases[n]['arms']['ordered']['preclip_fraction']<.01 for n in HELD)
    air = [q['arms'] for q in cases['nov28']['intervals']]
    gates = dict(median_vs_prior=float(np.median(prior)),median_vs_shuffled=float(np.median(shuffled)),
                 speakers_above_prior=int((prior>0).sum()),level_and_clipping=levels,
                 am_fixed_gains=[x['ordered']['fixed']-x['prior']['fixed'] for x in air])
    gates['passed'] = bool(min(np.median(prior),np.median(shuffled))>=.005 and (prior>0).sum()>=6 and levels and
                           min(gates['am_fixed_gains'])>=.002 and all(x['ordered']['fixed']>max(x['shuffled']['fixed'],x['ordered']['shifted']) for x in air))
    fit = read(WORK/'fit.json')
    save(WORK/'results.json',dict(protocol_sha256=PROTOCOL,implementation=code_hashes(),weights_sha256=fit['weights_sha256'],
                                  fit_sha256=sha(WORK/'fit.json'),seal_sha256=sha(WORK/'sealed.json'),
                                  training_sources=fit['sources'],sources=cases,gates=gates))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage',choices=['fit','seal','score'])
    p.add_argument('--workers',type=int,choices=(1,2,3),default=2)
    a=p.parse_args()
    checked(HERE/'protocol.md',PROTOCOL)
    WORK.mkdir(exist_ok=True,parents=True)
    with threadpool_limits(limits=1):
        if a.stage=='fit':
            fit(a.workers)
        elif a.stage=='seal':
            seal(a.workers)
        else:
            score()
