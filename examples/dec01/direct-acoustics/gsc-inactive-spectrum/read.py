"""Read the first, single-pulse PVQ vector of two directly recognizable INACTIVE layouts."""
from pathlib import Path
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
sys.path.insert(0,str(ROOT/'scripts'))
from evs_direct_gsc_envelope import gsc_envelope


def read(words,known):
    if words.shape!=known.shape or words.ndim!=2 or words.shape[1]!=33 or words.dtype!=np.uint8 or known.dtype!=bool or known[:,1::3].any():
        raise ValueError('expected directly observed received word octets and matching masks')
    header=words[:,5]
    pitch=header&15
    eligible=known[:,0]&known[:,5]&((words[:,0]&252)==0x74)&((pitch==0)|((pitch<=10)&((header&16)==0)))
    rows=np.flatnonzero(eligible)
    w,k,h=words[rows],known[rows],header[rows]
    start=np.where(pitch[rows]==0,74,98)
    bits=np.unpackbits(w,axis=1)
    kb=np.repeat(k,8,axis=1)
    idx=start[:,None]+np.arange(32)
    value=np.take_along_axis(bits,idx,axis=1)
    observed=np.take_along_axis(kb,idx,axis=1)
    powers=1<<np.arange(31,-1,-1,dtype=np.int64)
    unit=(1<<28)-1
    lo=((value & observed)@powers)//unit
    hi=np.minimum(((value | ~observed)@powers)//unit,15)
    fixed=(lo==hi)&(lo<16)

    _,energy=gsc_envelope(w,k)
    # bands_and_bit_alloc() indexes physical band j with quantized energy j+1.
    # Its seven already selected physical inputs have all been set to the signed
    # integer -10. Native maximum takes the first index in a tie.
    multi=(h>>5)<=1
    candidates=np.where(np.arange(4)[None,:] < np.where(multi,4,2)[:,None],energy[:,8:12],-np.inf)
    mappable=~np.any(np.isnan(candidates),axis=1)
    values=np.full((len(rows),5),-np.inf)
    values[:,0]=-10
    finite=np.isfinite(candidates)
    temp=values[:,1:]
    temp[finite]=np.trunc(candidates[finite]*np.float32(4096)+np.float32(.5))
    if np.any(abs(temp[finite])>=32768):
        raise ValueError('signed energy exceeds stock quantizer range')
    group=np.asarray([0,7,8,9,10])[values.argmax(axis=1)]
    certain=fixed&mappable&k[:,29]
    return dict(row=rows,start=start,rank=np.where(fixed,lo,-1),group=np.where(mappable,group,-1),
                physical_bin=np.where(certain,group*16+lo,-1),
                pulse=np.where(certain,np.where(w[:,29]>>7,-1,1),0).astype(np.int8))
