"""Render a recording-conditioned spectrum on three cohorts and two authentic broadcasts."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from fresh import HERE, OUT, WORK, digest, write
from library import predict
from forecast_artists import inputs, refine
from artist_runtime import bass_models, checked, model, synthesize
from estimate_kcbs_speech import observed
sys.path.insert(0,str(HERE.parent/'temporal-spectrum'))
from data import features

B=refine.baseline


def corrections(words,baseline,assets,weights):
    _,x,_=features(words,assets[1])
    original=B._analysis(baseline.ravel())
    level=np.log1p(abs(original[:,1:160]))
    phase=B._phase(original[:,1:160])
    w2=B.SCORE_WINDOW**2
    norm=np.zeros((len(original)+1)*B.STEP)
    norm[:-B.STEP]=np.tile(w2[:B.STEP],len(original))
    norm[B.STEP:]+=np.tile(w2[B.STEP:],len(original))
    for label,delta in zip(('baseline','conditioned','shuffled'),(None,*predict(x,weights)),strict=True):
        s=original.copy()
        if delta is not None:
            s[:,1:160]=np.maximum(0.,np.expm1(level+delta))*phase
        pcm=np.clip(np.rint(B._inverse(s,norm)),-32768,32767).astype('<i2').reshape(-1,640)
        if delta is None:
            np.testing.assert_array_equal(pcm,baseline)
        yield label,pcm


def cases(assets):
    directory=WORK/'bass-forecast'
    seal=json.loads((directory/'forecast.json').read_bytes())['forecasts']
    for name,coords,words,source in inputs():
        r=seal[name]
        with np.load(checked(directory/r['file'],r['sha256']),allow_pickle=False) as z:
            baseline=z['augmented_bass']
        yield name,source,words,baseline
    earlier=WORK/'temporal/within-band'
    d=json.loads((earlier/'forecasts.json').read_bytes())['forecasts']['duet']
    with np.load(checked(earlier/'duet.npz',d['sha256']),allow_pickle=False) as z:
        baseline=z['baseline']
    native=WORK.parent/'nov19-received-period/fixed-clock/170940/observed.npz'
    coords,words=observed(checked(native,d['source_sha256']))
    np.testing.assert_array_equal(coords,np.arange(2597253360,2597253660))
    yield 'duet',d['source_sha256'],words,baseline
    for row in json.loads((OUT/'sources.json').read_bytes())['sources']:
        name=f"{row['track_id']:06d}"
        with np.load(checked(OUT/'native'/(name+'.npz'),row['native_sha256']),allow_pickle=False) as z:
            words=z['words']
        coords=np.arange(90_000_000,90_000_000+len(words))
        baseline=np.concatenate(list(synthesize(words,coords,assets)))
        yield 'new-'+name,row['native_sha256'],words,baseline


def run(folder):
    folder.mkdir(parents=True,exist_ok=False)
    fit=json.loads((OUT/'profile.json').read_bytes())
    with np.load(checked(OUT/'profile.npz',fit['weights_sha256']),allow_pickle=False) as z:
        weights={k:z[k] for k in z}
    assets=(B.load_model(),model(),bass_models())
    results={}
    for name,pin,words,baseline in cases(assets):
        y=dict(corrections(words,baseline,assets,weights))
        dest=folder/(name+'.npz')
        np.savez_compressed(dest,**y)
        results[name]=dict(sha256=digest(dest),source_sha256=pin,words=len(words),
                           rail_samples={k:int(np.isin(v,[-32768,32767]).sum()) for k,v in y.items()})
        print(name,flush=True)
    for a,b in [('3205','6140'),('mixed-a','mixed-b'),('fresh-a','fresh-b')]:
        if results[a]['sha256']!=results[b]['sha256']:
            raise ValueError('Independent RF waveforms disagree')
    write(folder/'forecasts.json',dict(protocol_sha256=digest(HERE/'protocol.md'),predictor_sha256=digest(Path(__file__)),
         weights_sha256=fit['weights_sha256'],forecasts=results))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('directory',type=Path)
    with threadpool_limits(limits=1):
        run(p.parse_args().directory)
