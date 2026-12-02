"""Intersect actually received 56-bit forward masks with the backwards MPVQ digits."""
import ctypes
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
from numpy.ctypeslib import ndpointer

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'backward-residues'))
from build import OUT as PRIOR, SRC, digest
from receive import STREAMS
from read import read

OUT=PRIOR.parent/'range-prefix'
OUT.mkdir(parents=True,exist_ok=True)
PROTOCOL='49d7374a74264946dd3747e2b9589e1424cb16beeb17d0ea2d2ccf76298ea658'
# group, K, codebook size, bit position of leading sign, backward suffix width
PARAMS={74:((7,1,16,232,0),(6,3,2736,231,4),(4,4,22016,226,7),(3,5,142544,218,10),(5,5,142544,207,10)),
        98:((7,1,16,232,0),(6,2,256,231,0),(4,4,22016,230,7),(5,3,2736,222,4),(3,5,142544,217,10))}


def engine():
    subprocess.run(['gcc','-O3','-std=c99','-fPIC','-shared',HERE/'prefix.c','-o',OUT/'prefix.so'],check=True)
    fn=ctypes.CDLL(str(OUT/'prefix.so')).prefixes
    ptr=ndpointer(dtype=np.int32,ndim=1,flags='C_CONTIGUOUS')
    fn.argtypes=[ctypes.c_uint64,ctypes.c_uint64,ctypes.c_int,ptr,ptr,ndpointer(dtype=np.uint8,ndim=2,flags='C_CONTIGUOUS')]
    fn.restype=None
    return fn


def prefix(w,m,starts,rows,fn):
    kb=np.repeat(m,8,axis=1)
    bits=np.unpackbits(w,axis=1)&kb
    all_data={}
    for st,params in PARAMS.items():
        row=rows[starts==st]
        pos=st+np.arange(56)
        bh=kb[row[:,None],pos]
        # A fully received EF0201 mask leaves eighteen unresolved of these 56 bits.
        usable=(56-bh.sum(axis=1))<=18
        r=row[usable]
        powers=1<<np.arange(55,-1,-1,dtype=np.int64)
        pattern=bits[r[:,None],pos]@powers
        unknown=(~bh[usable])@powers
        low=np.zeros((len(r),5),np.int32)
        high=np.zeros_like(low)
        fixed=np.zeros_like(low)
        sign=np.zeros_like(low)
        for j,(_,k,size,p,width) in enumerate(params):
            digit=np.arange(p-width,p)
            weights=1<<np.arange(width-1,-1,-1,dtype=np.int64)
            low[:,j]=bits[r[:,None],digit]@weights
            fixed[:,j]=kb[r[:,None],digit]@weights
            high[:,j]=low[:,j]|((~fixed[:,j])&((1<<width)-1))
            sign[:,j]=np.where(kb[r,p],bits[r,p].astype(np.int32),-1)
            assert np.isin(sign[:,j],[-1,0,1]).all()
        flags=np.zeros((len(r),3,258),np.uint8)
        for i in range(len(r)):
            fn(int(pattern[i]),int(unknown[i]),int(st==98),low[i],high[i],flags[i])
        all_data[st]=(r,low,fixed,sign,flags)
    return all_data


def ranks(f,pattern,mask,width,size):
    suffix=np.arange(1<<width)
    suffix=suffix[(suffix&mask)==pattern]
    high=np.flatnonzero(f[:257])
    values=((high[:,None]<<width)|suffix).ravel()
    use_fallback=bool(f[257] or (values>=size).any())
    values=values[values<size]
    if use_fallback and 0 not in values:
        values=np.insert(values,0,0)
    return values,int(use_fallback)


def preflight():
    assert digest(HERE/'protocol.md')==PROTOCOL
    fn=engine()
    folder=STREAMS['nov28-cf32']
    report=json.loads((folder/'report.json').read_bytes())
    zpath=folder/report['direct_slots']['file']
    with np.load(zpath) as z:
        w=z['direct_octets'].reshape(-1,33);m=z['direct_octet_mask'].reshape(-1,33)
        native=(20*z['ticks'].astype(np.int64)[:,None]+np.arange(20)).ravel()
    seen=read(w,m)
    data=prefix(w,m,seen['start'],seen['row'],fn)
    result={}
    full={}
    for st,(rs,low,mask,sign,flags) in data.items():
        for j,(_,k,size,p,width) in enumerate(PARAMS[st][2:],2):
            counts=[]
            tag=f'{st}_{j}'
            for i in range(len(rs)):
                allowed,fb=ranks(flags[i,j-2],low[i,j],mask[i,j],width,size)
                pre,_=ranks(np.ones(258,np.uint8),low[i,j],mask[i,j],width,size)
                counts.append((len(allowed),len(pre),fb))
            ct=np.array(counts)
            result[tag]=dict(eligible=len(rs),smaller=int((ct[:,0]<ct[:,1]).sum()),
                             before_median=float(np.median(ct[:,1])),after_median=float(np.median(ct[:,0])),
                             after_min=int(ct[:,0].min()),after_max=int(ct[:,0].max()),fallback=int(ct[:,2].sum()))
            for name,x in [('native',native[rs]),('low',low[:,j]),('mask',mask[:,j]),('sign',sign[:,j]),('flags',flags[:,j-2])]:
                full[tag+'_'+name]=x
    out=OUT/'nov28-prefixes.npz'
    np.savez_compressed(out,**full)
    receipt=dict(protocol_sha256=PROTOCOL,prefix_sha256=digest(HERE/'prefix.c'),probe_sha256=digest(HERE/'probe.py'),
                 native_projection_sha256=digest(zpath),origin=int(native[0]),native_prefix_archive=digest(out),fields=result)
    (HERE/'prefixes.json').write_text(json.dumps(receipt,indent=2)+'\n')


if __name__=='__main__':
    preflight()
