"""Render two source-breadth treatments from received-word inputs without reference audio."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits
from prepare_artists import HERE, ROOT, WORK, digest, write

sys.path.insert(0,str(HERE.parents[1]/'music-pitch/period-trajectory'))
from predict import fit
from estimate_kcbs_speech import observed
import kcbs_music_refinement as refine

BASE=refine.baseline


def inputs():
    for name, src, pin, first, count, _ in fit.inputs():
        if name in ('3205','6140'):
            first,count=2631293280,1320
        p=fit.prior.verified(src,pin)
        coords,words=observed(p)
        selected=(coords>=first)&(coords<first+count)
        if not np.array_equal(coords[selected],np.arange(first,first+count)):
            raise ValueError('incomplete radio or authored coordinates')
        yield name,coords[selected],words[selected],pin
    seal=json.loads((WORK/'held-input/manifest.json').read_bytes())
    for r in seal['sources']:
        src=fit.prior.verified(WORK/'held-input'/r['file'],r['sha256'])
        with np.load(src) as z:
            words=z['words']
        # An identical fixed native origin in all analysis arms.
        yield r['name'],np.arange(90_000_000,90_000_000+len(words)),words,r['sha256']


def stage():
    out=WORK/'held-input'
    out.mkdir(parents=True,exist_ok=False)
    rows=json.loads((WORK/'stock/stock.json').read_bytes())['sources']
    entries=[]
    for r in rows:
        if r['role']!='test':
            continue
        name=f"fma-{r['track_id']:06d}"
        src=fit.prior.verified(WORK/'stock'/f"{r['track_id']:06d}.npz",r['track_sha256'])
        with np.load(src) as z:
            words=z['words']
        p=out/(name+'.npz')
        np.savez_compressed(p,words=words)
        entries.append(dict(name=name,file=p.name,sha256=digest(p)))
    write(out/'manifest.json',dict(sources=entries))


def render(words,coords,base,ref,projections):
    waves={k:np.empty((len(coords),BASE.HOP),'<i2') for k in projections}
    for start in range(0,len(words),512):
        stop=min(len(words),start+512)
        lo=max(0,start-BASE.HALO_FRAMES)
        hi=min(len(words),stop+BASE.HALO_FRAMES)
        for k,x in projections.items():
            v=refine.render_block(words[lo:hi],coords[lo:hi],base,ref,x[lo:hi])
            waves[k][start:stop]=v[start-lo:stop-lo]
    return waves


def predict(out):
    out.mkdir(parents=True,exist_ok=False)
    previous=refine.load_model()
    base=BASE.load_model()
    meta=json.loads((WORK/'fit/fit.json').read_bytes())
    with np.load(fit.prior.verified(WORK/'fit/augmented.npz',meta['weights_sha256'])) as z:
        new={k:z[k] for k in z.files}
    np.testing.assert_array_equal(previous['basis'],new['basis'])
    reports={}
    for name,coords,words,pin in inputs():
        p0=refine.predict_run(words,previous)
        p1=refine.predict_run(words,new)
        waves=render(words,coords,base,previous,dict(seven=p0,augmented=p1,blend=.5*(p0+p1)))
        dest=out/(name+'.npz')
        np.savez_compressed(dest,coordinates=coords,**waves)
        reports[name]=dict(sha256=digest(dest),input_sha256=pin,file=dest.name,words=len(words),
                           rail_samples={k:int(np.isin(v,[-32768,32767]).sum()) for k,v in waves.items()})
        print(name,len(words),flush=True)
    for a,b in [('3205','6140'),('mixed-a','mixed-b'),('fresh-a','fresh-b')]:
        if reports[a]['sha256']!=reports[b]['sha256']:
            raise ValueError('independent RF waves differ')
    write(out/'forecast.json',dict(protocol_sha256=digest(HERE/'protocol.md'),predictor_sha256=digest(Path(__file__)),
                                  fit_sha256=digest(WORK/'fit/fit.json'),forecasts=reports))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage_or_predict',choices=('stage','predict'))
    p.add_argument('--out',type=Path)
    args=p.parse_args()
    if args.stage_or_predict=='stage':
        stage()
    else:
        with threadpool_limits(limits=1):
            predict(args.out)
