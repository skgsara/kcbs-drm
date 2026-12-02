"""Measure the frozen upper-band correction on all 24 new Korean readings, on their native clock."""
from pathlib import Path
import sys

import numpy as np
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

from importlib.util import module_from_spec, spec_from_file_location
from fit import HERE, PROTOCOL, SELECT, WORK, corrected, data, original

spec = spec_from_file_location('upper_speech_evaluation',HERE/'evaluate.py')
evaluation = module_from_spec(spec)
spec.loader.exec_module(evaluation)
ARMS,metric = evaluation.ARMS,evaluation.metric

ROOT = HERE.parents[3]
SOURCE = ROOT/'work/dec02-spectrum/korean-readback'
OUTPUT = WORK/'readback'
sys.path.insert(0,str(ROOT/'scripts'))
import estimate_kcbs_speech as released
sys.path.insert(0,str(HERE.parent/'intelligibility-training'))
from receiver import carrier_from_iq, estimate, fusion, waveform_spectrum


def freeze():
    data.check(HERE/'protocol.md',PROTOCOL)
    if not data.read(WORK/'results.json')['passes_development']:
        raise ValueError('development threshold missed')
    fixture = data.read(data.check(SOURCE/'frozen.json','5ec487bea2c0cbea52978615e5a422ab416ceab6b94d15da78098d5585444248'))
    coordinates,words = released.observed(data.check(SOURCE/'programme-slots.npz',fixture['projection_sha256']))
    if np.any(np.diff(coordinates)!=1) or len(words)*640!=fixture['samples']:
        raise ValueError('the challenge must have a continuous packet timeline')
    profile,_ = released.load_waveform_profile()
    identity = dict(profile,adapter_waveform=np.zeros_like(profile['adapter_waveform']))
    fit = data.read(WORK/'fit.json')
    with np.load(data.check(WORK/'weights.npz',fit['model_sha256'])) as z:
        weights = {arm:z[arm] for arm in ('weighted','equal')}
    outputs = {arm:np.zeros(fixture['samples'],dtype='<i2') for arm in ARMS}
    levels = {arm:[] for arm in ARMS}
    chunks = []
    delta = np.zeros((len(words),3))
    for start in range(0,len(words),6000):
        stop = min(start+6000,len(words))
        left,right = max(0,start-50),min(len(words),stop+50)
        section = words[left:right]
        _,_,base = estimate(section,released.MODEL,return_bands=True,spectrum_profile=identity)
        x = original.design(data.context(base),section[:,0],profile['adapter_mean'],profile['adapter_scale'],np.float32)
        initial = waveform_spectrum(base,section[:,0],profile)
        bands = {arm:corrected(x,initial,w)[0] for arm,w in weights.items()}
        bands['prior'] = initial
        with np.load(released.MODEL) as z:
            carrier,eligible = carrier_from_iq(section,z)
        owned = slice(start-left,stop-left)
        delta[start:stop] = (bands['weighted']-initial)[owned,SELECT]
        chunks.append((start,stop,left,right,bands,carrier,eligible))
    rng = np.random.default_rng([20261202,1251,93])
    ids = np.arange(len(words))
    for mode in np.unique(words[:,0]):
        subset = np.flatnonzero(words[:,0]==mode)
        ids[subset] = rng.permutation(subset)
    for start,stop,left,right,bands,carrier,eligible in chunks:
        bands['shuffled'] = bands['prior'].copy()
        bands['shuffled'][:,SELECT] = np.clip(bands['prior'][:,SELECT]+delta[ids[left:right]],0,20)
        for arm,b in bands.items():
            level = fusion.synthesize(b,carrier,eligible,0)[0]['normalized']*profile['gain']
            raw = level[(start-left)*640:(stop-left)*640]
            output = np.clip(np.rint(raw),-32767,32767).astype('<i2')
            outputs[arm][start*640:stop*640] = output
            levels[arm].append((int((abs(raw)>32767).sum()),float(raw @ raw)))
    OUTPUT.mkdir(exist_ok=False)
    files = {}
    for arm,pcm in outputs.items():
        path = OUTPUT/(arm+'.wav')
        wavfile.write(path,32000,pcm)
        if arm=='prior' and data.digest(path)!=fixture['files']['waveform']['sha256']:
            raise ValueError('different packaged speech waveform')
        files[arm] = dict(sha256=data.digest(path),samples=len(pcm),preclip=sum(x[0] for x in levels[arm]),
                          raw_rms=float(np.sqrt(sum(x[1] for x in levels[arm])/len(pcm))))
    data.write(OUTPUT/'sealed.json',dict(protocol_sha256=PROTOCOL,model_sha256=fit['model_sha256'],files=files))


def score():
    fixture = data.read(SOURCE/'frozen.json')
    seal = data.read(OUTPUT/'sealed.json')
    stock = fixture['files']['stock']
    ref = wavfile.read(data.check(SOURCE/stock['path'],stock['sha256']))[1].astype(float)
    waves = {a:wavfile.read(data.check(OUTPUT/(a+'.wav'),v['sha256']))[1].astype(float) for a,v in seal['files'].items()}
    scores = data.read(HERE.parent/'korean-readback/acoustics.json')
    rows = []
    for i,r in enumerate(fixture['utterances']):
        a,b = r['start_sample'],r['end_sample']
        arms = {}
        for arm,w in waves.items():
            known = scores['utterances'][i]['arms']['waveform']['estoi'] if arm=='prior' else None
            m = metric.contributions(ref[a:b],w[a:b],20261202+i,known)
            arms[arm] = dict(estoi=m['whole'],top=m['by_center'][-1],rms_db=float(10*np.log10(np.mean(w[a:b]**2)/np.mean(ref[a:b]**2))),
                             rail=int(np.sum(abs(w[a:b])>=32767)))
        rows.append(dict(filename=r['filename'],arms=arms))
    comparisons = {}
    for other in ('prior','equal','shuffled'):
        comparisons[other] = {}
        for which in ('estoi','top'):
            diffs = np.array([r['arms']['weighted'][which]-r['arms'][other][which] for r in rows])
            comparisons[other][which] = dict(median_change=float(np.median(diffs)),improved=int(np.sum(diffs>0)))
    data.write(OUTPUT/'scores.json',dict(protocol_sha256=PROTOCOL,waveform_seal_sha256=data.digest(OUTPUT/'sealed.json'),
                                       comparisons=comparisons,utterances=rows))


if __name__=='__main__':
    with threadpool_limits(limits=1):
        freeze()
        score()
