"""Cross-source intelligibility test for the physical LSF residual centroids."""
import argparse
from dataclasses import replace
import importlib.util
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy.signal import lfilter, resample_poly
from threadpoolctl import threadpool_limits

from check import public_words
from estimate import HERE, ROOT, observations, tables


BASE = HERE.parent / 'pulse-lpc-waveform'
spec = importlib.util.spec_from_file_location('causal_filter', BASE/'evaluate.py')
causal = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = causal
spec.loader.exec_module(causal)


def prepare_features(source, stream, books):
    words, mask = public_words(stream)
    layout, residual, _ = observations(words, mask, books)
    np.testing.assert_array_equal(np.flatnonzero(layout >= 0), source.slots)
    # Each earlier frame contributes only if it belongs to this contiguous eligible run.
    history = []
    consecutive = layout >= 0
    for lag in range(3):
        rows = source.slots-lag
        available = consecutive[source.slots] & (rows >= 0)
        values = np.zeros((len(rows), 16))
        values[available] = residual[rows[available],1]
        history.append(values)
        consecutive = consecutive & np.r_[False,consecutive[:-1]]
    return np.column_stack(history)


def run(output):
    cache = ROOT/'work/dec01-iq/issue4-acelp/run1'
    traces = ROOT/'work/dec01-iq/speech-endpoint-control'
    pin = json.loads((BASE/'result.json').read_bytes())
    folds = json.loads((HERE.parent/'speech-endpoint-control/receipt.json').read_bytes())['folds']
    sources = [causal.prepare(f,i,cache,traces) for i,f in enumerate(folds)]
    with TemporaryDirectory() as folder:
        work = Path(folder)
        books = tables(work)
        extra = [prepare_features(s,cache/s.name/'speech.192',books) for s in sources]
        augmented = [replace(s, features=np.column_stack([s.features, e])) for s,e in zip(sources,extra,strict=True)]
        render = causal.native_render(work)
        records = []
        for i,s in enumerate(sources):
            idx = [j for j in range(len(sources)) if j != i]
            baseline = causal.predict([sources[j] for j in idx],s.features)
            perm = causal.permutations(s.mode[s.slots],i,818)
            targets = np.vstack([augmented[i].features,np.column_stack([s.features,extra[i][perm]])])
            good, shuffled = np.split(causal.predict([augmented[j] for j in idx],targets),2)
            arms = {}
            for name, chosen in [('baseline',baseline),('centroid',good),('within_mode_shuffle',shuffled)]:
                coefficients = np.zeros((len(s.mode),4,17))
                coefficients[...,0] = 1
                coefficients[s.slots] = chosen
                wave = resample_poly(lfilter([1.],[1.,-.68],render(s.excitation,coefficients)),5,2)
                if wave.shape != s.pcm.shape or not np.all(np.isfinite(wave)):
                    raise ValueError('nonfinite synthesis')
                np.random.seed(20261202+i)
                arms[name] = dict(estoi=float(causal.stoi(s.pcm.astype(float),wave,32000,extended=True)),
                                  wave_sha256=causal.wave_hash(wave))
            old = pin['folds'][i]['arms']['predicted']
            if arms['baseline']['wave_sha256'] != old['wave_sha256']:
                raise ValueError('baseline waveform differs')
            records.append(dict(source=s.name,**s.hashes,eligible_frames=len(s.slots),arms=arms))
            print(s.name,{k:round(v['estoi'],5) for k,v in arms.items()},flush=True)
    score = {k:np.array([r['arms'][k]['estoi'] for r in records]) for k in records[0]['arms']}
    diffs = {k:score['centroid']-v for k,v in score.items() if k!='centroid'}
    gain = {k:float(np.median(a)) for k,a in diffs.items()}
    median = {k:float(np.median(a)) for k,a in score.items()}
    material = all(np.all(a>0) and np.median(a)>=.02 for a in diffs.values())
    files = [HERE/f for f in ('protocol.md','estimate.py','check.py','tables.c','waveform.py')]
    files += [BASE/f for f in ('evaluate.py','result.json','all_pole.c')]
    receipt = dict(folds=records,median_estoi=median,median_paired_gain=gain,
                   material=bool(material),demonstration=bool(material and median['centroid']>=.6 and score['centroid'][0]>=.6),
                   hashes={str(p.relative_to(ROOT)):causal.file_hash(p) for p in files})
    with output.open('x') as f:
        json.dump(receipt,f,indent=2,allow_nan=False)
        f.write('\n')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    with threadpool_limits(limits=1):
        run(p.parse_args().output)
