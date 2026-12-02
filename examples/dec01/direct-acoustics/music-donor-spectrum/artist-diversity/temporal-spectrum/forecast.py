"""Render signed held-out waveforms using only received symbols and frozen numeric resources."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy import special
from threadpoolctl import threadpool_limits

from data import HERE, OUT, WORK, checked, digest, features, model, refine, write
from forecast_artists import inputs
import artist_runtime as artist

BASE = refine.baseline


def linear(x, weights, bias):
    return x @ weights[:,:,0].T + bias


def infer(tokens, continuous, weights):
    w = weights
    x = np.clip((continuous-w['mean'])/w['scale'],-6.,6.)
    embeddings = w['symbols.weight'][(16*np.arange(44))+tokens].reshape(len(tokens),-1)
    h = linear(np.column_stack((embeddings,x)),w['project.weight'],w['project.bias'])
    for i, d in enumerate((1,2,4,8,16)):
        stem = f'context.{i}.'
        kernel = w[stem+'0.weight']
        pad = np.pad(h,((d,d),(0,0)))
        conv = sum(pad[j:j+len(h)] @ kernel[:,:,k].T for k,j in enumerate((0,d,2*d))) + w[stem+'0.bias']
        h = h + linear(conv*special.ndtr(conv),w[stem+'2.weight'],w[stem+'2.bias'])
    return linear(h,w['output.weight'],w['output.bias'])


def waves(words, coords, models):
    base, regression, temporal, period, bass = models
    t, x, prior = features(words,regression)
    net = prior + infer(t,x,temporal)
    _, bands = BASE._predict_bands(words,base)
    spectrum = BASE._analysis(BASE._prior_wave(bands,coords))
    magnitude,phase = abs(spectrum),BASE._phase(spectrum)
    coarse = np.log1p(magnitude[:,1:160]) @ base['projector']
    projected = refine.predict_run(words,regression) @ regression['basis'].T
    coarse[1::2] += .65*(np.clip(projected-coarse[1::2],-np.log(4),np.log(4)) @ base['projector'])
    coarse[2:-1:2] = .5*(coarse[1:-2:2]+coarse[3::2])
    adjustment = np.clip(net.reshape(-1,159)-coarse[1:],-np.log(4),np.log(4)).reshape(len(words),2,159)
    f = artist.period.HZ[artist.period.infer(words,period)[0]]
    target = artist.bass.predict(words,bass)
    window = BASE.SCORE_WINDOW**2
    norm = np.zeros((len(spectrum)+1)*BASE.STEP)
    norm[:-BASE.STEP] = np.tile(window[:BASE.STEP],len(spectrum))
    norm[BASE.STEP:] += np.tile(window[BASE.STEP:],len(spectrum))
    for key,delta in [('baseline',None),('temporal',adjustment),('shifted',np.roll(adjustment,100,axis=0))]:
        level = coarse.copy()
        if delta is not None:
            level[1:-1] += .65*delta.reshape(-1,159)[:-1]
        mag = magnitude.copy()
        mag[:,1:160] = np.maximum(0.,np.expm1(level))
        p = phase.copy()
        for _ in range(BASE.GL_ITERATIONS):
            p = BASE._phase(BASE._analysis(BASE._inverse(mag*p,norm)))
        broadband = np.clip(np.rint(BASE._inverse(mag*p,norm)),-32768,32767).astype('<i2')
        render = np.concatenate([v for _,v,_ in artist.bass.chunks(broadband,f,target)])
        yield key,render


def load():
    fit = json.loads((OUT/'model/fit.json').read_bytes())
    with np.load(checked(OUT/'model/weights.npz',fit['weights_sha256']),allow_pickle=False) as z:
        temporal = {k:z[k] for k in z}
    return BASE.load_model(),model(),temporal,*artist.bass_models()


def run(out):
    out.mkdir(parents=True,exist_ok=False)
    models = load()
    sealed = json.loads((WORK/'bass-forecast/forecast.json').read_bytes())['forecasts']
    results = {}
    for name,coords,words,pin in inputs():
        y = dict(waves(words,coords,models))
        row = sealed[name]
        with np.load(checked(WORK/'bass-forecast'/row['file'],row['sha256']),allow_pickle=False) as z:
            np.testing.assert_array_equal(y['baseline'],z['augmented_bass'])
        file = out/(name+'.npz')
        np.savez_compressed(file,**y)
        results[name] = dict(source_sha256=pin,sha256=digest(file),words=len(words),
                             signed_rail_samples={k:int(np.isin(v,[-32768,32767]).sum()) for k,v in y.items()})
        print(name,flush=True)
    for a,b in [('3205','6140'),('mixed-a','mixed-b'),('fresh-a','fresh-b')]:
        if results[a]['sha256'] != results[b]['sha256']:
            raise ValueError('Two independent native receptions disagree')
    write(out/'forecasts.json',dict(protocol_sha256=digest(HERE/'protocol.md'),renderer_sha256=digest(Path(__file__)),
                                    model_sha256=digest(OUT/'model/weights.npz'),forecasts=results))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('directory',type=Path)
    with threadpool_limits(limits=1):
        run(p.parse_args().directory)
