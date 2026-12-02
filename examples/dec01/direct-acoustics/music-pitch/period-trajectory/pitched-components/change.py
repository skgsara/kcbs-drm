"""Compare order-sensitive upper-partial movement in the two registered CD excerpts."""
import argparse
from pathlib import Path
import sys

import numpy as np

import partials as p
from score_partials import forecasts
from train import WORK,check,digest,save

PROTO='6a2e3e5f070ed852058848164eb9acf8b5e09267756a067e5a10d5c615649283'


def matrices(x):
    hz,a=p.peaks(x)
    bins=np.zeros((len(hz)//5,p.NB))
    i,j=np.nonzero(hz)
    k=np.clip(np.rint(69+12*np.log2(hz[i,j]/440)).astype(int)-65,0,p.NB-1)
    np.add.at(bins,(i//5,k),a[i,j])
    norm=bins.sum(axis=1)[:,None]
    return np.divide(bins,norm,out=np.zeros_like(bins),where=norm>0)


def correlate(a,b):
    den=np.linalg.norm(a)*np.linalg.norm(b)
    return float(np.sum(a*b)/den) if den else None


def similarity(a,b):
    return dict(centered=correlate(a-a.mean(axis=0),b-b.mean(axis=0)),
                difference=correlate(np.diff(a,axis=0),np.diff(b,axis=0)))


def measure(folder,pin,new):
    check(p.HERE/'change-protocol.md',PROTO)
    waves,_=forecasts(folder,pin)
    sys.path.insert(0,str(p.HERE.parent/'performance'))
    from compare_cd import read_mono
    cd,_=read_mono(WORK.parent/'performance/track01.flac')
    results={}
    for k,start,n in [('main',4072102,600),('next',4072102+416000,500)]:
        truth=matrices(cd[start:start+n*640])
        arms={}
        for arm,y in waves['3205-'+k].items():
            sample=matrices(y)
            wrong=[similarity(truth,np.roll(sample,10*s,axis=0)) for s in [-5,-4,-3,-2,-1,1,2,3,4,5]]
            arms[arm]=dict(correct=similarity(truth,sample),wrong=wrong,
                           max_wrong={g:max(v[g] for v in wrong) for g in wrong[0]})
        results[k]=arms
    save(new,dict(protocol_sha256=PROTO,forecast_sha256=pin,scorer_sha256=digest(Path(__file__)),passages=results))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('forecast',type=Path)
    parser.add_argument('pin')
    parser.add_argument('new_result',type=Path)
    a=parser.parse_args();measure(a.forecast,a.pin,a.new_result)
