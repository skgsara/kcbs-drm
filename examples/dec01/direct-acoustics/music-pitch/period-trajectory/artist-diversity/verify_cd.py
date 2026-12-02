"""Independently count November 27 period hits by direct time-domain dot products."""
import argparse
import json
from math import gcd
from pathlib import Path

import numpy as np
from scipy.signal import resample_poly
import soundfile as sf
from threadpoolctl import threadpool_limits
import runtime as r

def periods(s):
    x=resample_poly(np.ravel(s).astype('f8'),2,5)
    blocks=np.lib.stride_tricks.sliding_window_view(x,768)[::256]
    level=np.r_[0,np.sqrt(np.mean(blocks**2,axis=1)),0]
    y=blocks-blocks.mean(1,keepdims=True)
    corr=[]
    for lag in range(29,232):
        a,b=y[:,lag:],y[:,:-lag]
        denominator=np.sqrt(np.einsum('ij,ij->i',a,a)*np.einsum('ij,ij->i',b,b))
        corr.append(np.divide(np.einsum('ij,ij->i',a,b),denominator,out=np.zeros(len(a)),where=denominator>0))
    corr=np.asarray(corr)
    idx=corr.argmax(axis=0)
    freq=np.r_[0,12800/(29+idx),0]
    active=(np.r_[0,corr.max(axis=0),0]>=.55)&(level>level.max()*10**(-50/20))
    return freq,active

def run():
    folder=r.WORK/'forecasts'
    seal=json.loads((folder/'forecasts.json').read_bytes())
    if seal['protocol_sha256']!=r.PROTOCOL:
        raise ValueError('Incorrect forecast protocol')
    for k,row in seal['forecast_roster'].items():
        r.checked(folder/(k+'.npz'),row['sha256'])
    j=json.loads((r.WORK/'results.json').read_bytes())
    if j['forecasts_sha256']!=r.digest(folder/'forecasts.json'):
        raise ValueError('Wrong main scorer seal')
    cd=r.BASE/'music-period-trajectory/performance'
    registration=r.read(cd/'results.json','c475b01f11c58e4610224dcd9289c4e050770ad88fecee869413eb4e8d2aa212')
    y,rate=sf.read(r.checked(cd/'track01.flac',registration['cd_sha256']),always_2d=True)
    divisor=gcd(32000,rate)
    pcm=32768*resample_poly(y.mean(1),32000//divisor,rate//divisor)
    results={}
    with np.load(folder/'3205.npz',allow_pickle=False) as z:
        for key,off,origin in [('primary',120,127.2531875),('second',720,139.2531875)]:
            start=round(origin*32000)
            truth,active=periods(pcm[start:start+384000])
            ref=truth[active]
            data={}
            for arm in ('deployed','diverse','matched','shifted'):
                modes={'sequence':r.physical.HZ[z[arm+'_sequence'][off:off+600]],'broadband':periods(z[arm+'_audio'][off:off+600])[0],
                       'oscillator':periods(z[arm+'_tone'][off:off+600])[0]}
                hits={k:int(np.sum(np.abs(1200*np.log2(p[active]/ref))<=100)) for k,p in modes.items()}
                if any(j['radio'][key]['arms'][arm]['reliable'][k]['hits']!=v for k,v in hits.items()):
                    raise ValueError(f'Independent direct-autocorrelation counts differ at {key}/{arm}')
                data[arm]=hits
            results[key]={'reliable':int(active.sum()),'hits':data}
    return dict(protocol_sha256=r.PROTOCOL,forecast_sha256=r.digest(folder/'forecasts.json'),
                evaluator_sha256=r.digest(Path(__file__)),evaluation_sha256=r.digest(r.WORK/'results.json'),origins='fixed original 32k CD clock',
                method='direct normalized autocorrelation independently evaluated at each integer lag',radio=results)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('new_output',type=Path)
    with threadpool_limits(1):
        r.write(p.parse_args().new_output,run())
