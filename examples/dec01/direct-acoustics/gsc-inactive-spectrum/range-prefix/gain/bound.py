"""Enclose the good-frame group-five difference excitation along a certified unit axis."""
from functools import lru_cache
import json
from pathlib import Path
import sys

import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from certify import codebook,features
from probe import HERE as PREFIX,OUT as EARLIER,PARAMS,engine,prefix,ranks,digest
from read import ROOT,read
from receive import STREAMS
sys.path.insert(0,str(ROOT/'scripts'))
from evs_gsc_codebooks import LOW_SHAPE_2,BAND_MEANS,MEAN_OFFSET,MEAN_CODEBOOK

OUT=EARLIER/'gain'
OUT.mkdir(parents=True,exist_ok=True)
REG='87e6ca46858fa503147f1fefcdff954c94a50305d771e5d189902023963492e7'


def gain(w,m):
    if not m[9]:
        allmeans=MEAN_CODEBOOK
    else:
        allmeans=MEAN_CODEBOOK[[int(w[9])>>2]]
    rows=np.arange(32)
    if m[11]:
        rows=rows[rows%2==int(w[11])>>7]
    # Banded dequantization follows the public float signal path.
    shape=LOW_SHAPE_2[rows,2]+BAND_MEANS[6]
    absolute=shape[:,None]+((allmeans+MEAN_OFFSET[0])-np.float32(6)*np.float32(3.5/20)/16)[None,:]
    return float(10.**float(absolute.min())),float(10.**float(absolute.max()))


@lru_cache(maxsize=3072)
def shape_bound(lead,rankbytes):
    allowed=np.frombuffer(rankbytes,'<i4')
    u0=features(3,2736,lead,rankbytes)['affine']
    length=np.linalg.norm(u0)
    if length<1e-7:
        return None
    axis=u0/length
    raw=codebook(3,2736)[lead,allowed].astype(np.int64)
    squares=raw**2
    energy=squares.sum(axis=1)
    u=raw/np.sqrt(energy[:,None])
    radius=.35*np.repeat(2*squares.reshape(-1,8,2).sum(axis=2)<energy[:,None],2,axis=1)
    num_center=u@axis
    assert np.max(abs(num_center-length))<1e-10
    span=radius@abs(axis)
    numerator_low,numerator_high=num_center-span,num_center+span
    norm_low=np.sqrt(.01+np.sum(np.maximum(abs(u)-radius,0.)**2,axis=1))
    norm_high=np.sqrt(.01+np.sum((abs(u)+radius)**2,axis=1))
    lower=np.maximum(-1,numerator_low/np.where(numerator_low>=0,norm_high,norm_low))
    upper=np.minimum(1,numerator_high/np.where(numerator_high>=0,norm_low,norm_high))
    return axis,float(lower.min()),float(upper.max()),float(numerator_low.min())


def project(w,m,coords,data):
    rs,low,mask,sign,flags=data
    rows=[]; axes=[]; intervals=[]; numerators=[]; allowed_sizes=[]
    for i,row in enumerate(rs):
        lead=int(sign[i,3])
        if lead<0:
            continue
        allowed,fb=ranks(flags[i,1],low[i,3],mask[i,3],4,2736)
        result=shape_bound(lead,allowed.astype('<i4').tobytes())
        if result is None:
            continue
        a,lo,hi,num=result
        gmin,gmax=gain(w[row],m[row])
        rounding=2.**-15*gmax
        bounds=(lo*(gmin if lo>=0 else gmax)-rounding,hi*(gmax if hi>=0 else gmin)+rounding)
        rows.append(row);axes.append(a);intervals.append(bounds);numerators.append(num);allowed_sizes.append(len(allowed))
    rows=np.asarray(rows,int)
    return dict(row=rows,native=coords[rows],axis=np.asarray(axes).reshape(-1,16),
                interval=np.asarray(intervals).reshape(-1,2),numerator_floor=np.asarray(numerators),
                candidates=np.asarray(allowed_sizes,np.int16))


def freeze():
    assert digest(HERE/'protocol.md')==REG
    seal=json.loads((PREFIX/'sealed.json').read_bytes())
    sr=STREAMS['nov28-cf32']
    report=json.loads((sr/'report.json').read_bytes())
    p=sr/report['direct_slots']['file']
    with np.load(p) as z:
        w=z['direct_octets'].reshape(-1,33);m=z['direct_octet_mask'].reshape(-1,33)
        coords=(20*z['ticks'].astype(np.int64)[:,None]+np.arange(20)).ravel()
    cert=EARLIER/'nov28-certified.npz'
    assert digest(cert)==seal['archive']
    stage=read(w,m)
    rem=stage['start']==98
    with np.load(EARLIER/'nov28-prefixes.npz') as saved:
        keys=[saved['98_3_'+k] for k in ('native','low','mask','sign','flags')]
        rows=np.searchsorted(coords,keys[0])
        np.testing.assert_array_equal(rows,stage['row'][rem])
        arr=[np.zeros((len(rows),5),int) for _ in range(3)]
        for j in range(3):
            arr[j][:,3]=keys[1+j]
        high=np.zeros((len(rows),3,258),np.uint8)
        high[:,1]=keys[-1]
        f=project(w,m,coords,(rows,*arr,high))
    with np.load(cert) as z:
        v=z['98_3_full_affine']
        keep=np.linalg.norm(v,axis=1)>1e-7
        np.testing.assert_array_equal(z['98_3_native'][keep],f['native'])
        np.testing.assert_allclose(v[keep]/np.linalg.norm(v[keep],axis=1,keepdims=True),f['axis'],atol=1e-10)
    out=OUT/'nov28.npz'
    np.savez_compressed(out,**f)
    ints=f['interval']
    summary=dict(protocol_sha256=REG,implementation_sha256=digest(Path(__file__)),prior_sha256=digest(cert),
                 archive_sha256=digest(out),words=len(ints),positive=int((ints[:,0]>0).sum()),crossing=int((ints[:,0]<=0).sum()),
                 numerical_minimum_lower=float(ints[:,0].min()),numerical_maximum_upper=float(ints[:,1].max()),
                 median_width=float(np.median(ints[:,1]-ints[:,0])))
    (HERE/'sealed.json').write_text(json.dumps(summary,indent=2)+'\n')


if __name__=='__main__':
    freeze()
