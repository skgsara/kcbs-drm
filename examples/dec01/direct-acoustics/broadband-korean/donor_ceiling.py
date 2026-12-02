"""Test the stock envelope correction as a fixed-filter ceiling on the eight training voices."""
import argparse
from pathlib import Path
import json
import numpy as np
from pystoi import stoi
from threadpoolctl import threadpool_limits
import study


def run(out):
    manifest=study.WORK/'prepared/manifest.json'
    sources=json.loads(manifest.read_text())['sources']
    fit=json.loads((study.WORK/'fit.json').read_text())
    with np.load(study.checked(study.WORK/'weights.npz',fit['weights_sha256']),allow_pickle=False) as a:
        weights=dict(a)
    rows={}
    site=slice(30*32000,50*32000)
    hops=slice(30*100,50*100)
    for i,(name,row) in enumerate(sorted(sources.items())):
        base=study.WORK/'prepared'/name
        target=np.fromfile(study.checked(base/'stock.pcm',row['stock_sha256']),dtype='<i2')
        words=study.direct_words(base/'speech.192')
        shipped,_=study.waveform(words)
        with np.load(study.checked(base/'learning.npz',row['feature_sha256']),allow_pickle=False) as a:
            x,y,m=a['x'],a['y'],a['mode']
        active=study.SWB[m>>3,None]
        dyn=study.recurrent.predict(x,weights)+weights['conditional'][m]
        ind=np.arange(len(y))
        group=2*m.astype(int)+ind%2
        rng=np.random.default_rng(study.SEED)
        for g in np.unique(group):
            idx=np.flatnonzero(group==g);ind[idx]=rng.permutation(idx)
        result={}
        ref=study.logbands(target)[hops]@study.DCT
        for arm,shape in [('shipping',None),('learned',dyn),('true',y),('shuffled_true',y[ind])]:
            wav=shipped if shape is None else study.modify(shipped,shape*active)[0]
            np.random.seed(study.SEED+i)
            e=float(stoi(target[site].astype(float),wav[site].astype(float),32000,extended=True))
            delta=ref-study.logbands(wav)[hops]@study.DCT
            rms=float(20/np.log(10)*np.sqrt(np.mean(np.sum(delta**2,axis=1))/24))
            result[arm]=dict(estoi=e,shape_rms_db=rms)
        rows[name]=result
        print(name,result['true']['estoi']-result['shipping']['estoi'],flush=True)
    summary={}
    for arm in ['learned','true','shuffled_true']:
        d=np.array([v[arm]['estoi']-v['shipping']['estoi'] for v in rows.values()])
        summary[arm]=dict(median_paired_estoi=float(np.median(d)),improved=int((d>0).sum()))
    study.save(out,dict(protocol_sha256=study.digest(study.HERE/'donor-ceiling.md'),programme_seconds=[30,50],
               model_sha256=fit['weights_sha256'],sources=rows,summary=summary))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('output',type=Path)
    with threadpool_limits(limits=1):run(p.parse_args().output)
