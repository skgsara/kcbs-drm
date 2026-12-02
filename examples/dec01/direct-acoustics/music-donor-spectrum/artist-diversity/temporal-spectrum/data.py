"""Prepare source-separated 10 ms spectral targets and direct-only music predictors."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from artist_runtime import checked, model, refine
from prepare_artists import WORK, digest, write

OUT = WORK/'temporal'
SEED = 2026120231


def features(words, artist):
    if words.dtype != np.uint8 or words.shape[1] != 33 or np.any(words[:,~refine.VISIBLE]):
        raise ValueError('Expected a directly observed 22-octet stream')
    values = words[:,refine.VISIBLE]
    tokens = np.stack([values >> 4, values & 15], axis=-1).reshape(len(words),44)
    flags, fields = refine.frames(words)
    coarse = refine.predict_run(words,artist)
    x = np.column_stack([np.nan_to_num(flags),np.nan_to_num(fields),np.isfinite(fields),coarse]).astype('f4')
    envelope = (coarse @ artist['basis'].T).astype('f4')
    mid = .5*(envelope + np.vstack([envelope[1:],envelope[-1:]]))
    return tokens, x, np.column_stack([envelope,mid])


def prepare(out):
    out.mkdir(parents=True, exist_ok=False)
    roster = json.loads((WORK/'stock/stock.json').read_bytes())['sources']
    rows = sorted([r for r in roster if r['role']=='training'],key=lambda r:r['track_id'])
    reserved = {next(r['track_id'] for r in rows if r['genre']==g) for g in {r['genre'] for r in rows}}
    original = WORK.parent/'music-donor-spectrum/donors'
    previous = json.loads((original/'manifest.json').read_bytes())['sources']
    sources = [(name,checked(original/r['file'],r['sha256']),'training') for name,r in previous.items()]
    for r in rows:
        name = f"{r['track_id']:06d}"
        path = checked(WORK/'stock'/(name+'.npz'),r['track_sha256'])
        sources.append((name,path,'development' if r['track_id'] in reserved else 'training'))
    artist = model()
    records = []
    for name,path,role in sources:
        with np.load(path,allow_pickle=False) as src:
            words, pcm = src['words'], src['stock'].astype(np.float32)
        token, x, prior = features(words, artist)
        samples = np.pad(pcm.ravel(),(0,320))
        grid = np.lib.stride_tricks.sliding_window_view(samples,640)[::320]
        target = np.log1p(np.abs(np.fft.rfft(grid*refine.baseline.SCORE_WINDOW,axis=1)[:,1:160])).astype('f4')
        good = np.mean(grid**2,axis=1) > (32768*10**(-60/20))**2
        delta = target.reshape(-1,318)-prior
        dest = out/(name+'.npz')
        np.savez(dest,token=token,x=x,delta=delta,good=good.reshape(-1,2))
        records.append(dict(name=name,role=role,words=len(words),source_sha256=digest(path),prepared_sha256=digest(dest)))
    write(out/'manifest.json',dict(protocol_sha256=digest(HERE/'protocol.md'),features_sha256=digest(Path(__file__)),sources=records))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('directory',type=Path)
    with threadpool_limits(limits=1):
        prepare(p.parse_args().directory)
