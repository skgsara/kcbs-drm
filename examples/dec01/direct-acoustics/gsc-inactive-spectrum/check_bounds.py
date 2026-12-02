"""Compare every interval against directly observed stock vectors on the eight authored controls."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

from receive import HERE,ROOT,WORK,STREAMS,digest,read
from check import KNOWN,MASK,file_map
from evs_direct_gsc_inactive import gsc_inactive_pulses
from evs_gsc_codebooks import MEAN_CODEBOOK,MEAN_OFFSET,BAND_MEANS,HIGH_SHAPE_1


def reference(name,full):
    source,stock,options=file_map(name)
    r=np.fromfile(source,'<u2').reshape(-1,266)
    w=np.zeros((len(r),33),'B')
    w[:,MASK]=np.packbits(r[:,2:][:,np.repeat(MASK,8)]==0x81,axis=1)
    f=gsc_inactive_pulses(w,np.broadcast_to(MASK,w.shape))
    ref=read(w,np.broadcast_to(MASK,w.shape))
    for key in ('row','rank','group','physical_bin','pulse'):
        np.testing.assert_array_equal(f[key],ref[key])
    idx=np.full(len(r),-1);idx[f['row']]=np.arange(len(f['row']))
    trace=WORK/(name+'.trace')
    if full:
        trace=WORK/(name+'-gain.trace')
        decoded=WORK/(name+'-gain.pcm')
        if not trace.is_file() or not decoded.is_file():
            with trace.open('w') as log:
                subprocess.run([WORK/'gain-build/observe','-q',*options,source,decoded],
                               stderr=log,stdout=subprocess.DEVNULL,check=True)
        assert digest(decoded)==digest(stock)
    counts=dict(difference=0,core=0)
    for line in trace.open():
        label,_,rest=line.partition(' ')
        if label not in ('D','E'):
            continue
        num,_,values=rest.partition(' ')
        i=idx[int(num)]
        if i<0 or not f['difference_bound_mask'][i] or (label=='E' and not f['final_core_bound_mask'][i]):
            continue
        pos=f['physical_bin'][i]
        actual=float.fromhex(values.split()[pos])
        low,high=f['difference_bounds'][i]
        if not low<=actual<=high:
            raise ValueError((name,num,label,int(pos),float(low),actual,float(high)))
        counts['difference' if label=='D' else 'core']+=1
    assert counts['core']==int(f['final_core_bound_mask'].sum())
    if full:
        assert counts['difference']==int(f['difference_bound_mask'].sum())
    return counts


def main(full):
    # Exhaust the 64 mean and 32 shape choices even when their combination is uncommon.
    rel=HIGH_SHAPE_1+BAND_MEANS[8:12]
    tilt=np.arange(8,12,dtype=np.float32)*np.float32(3.5/20)/16
    energy=rel[None,:,:]+((MEAN_OFFSET[0]+MEAN_CODEBOOK)[:,None]-tilt)[:,None,:]
    quant=np.trunc(energy*4096+.5)
    assert quant.min()>=-32768 and quant.max()<=32767
    with ThreadPoolExecutor(3) as pool:
        refs=dict(zip(KNOWN,pool.map(lambda n:reference(n,full),KNOWN)))
    rf={}
    for n,folder in STREAMS.items():
        rep=json.loads((folder/'report.json').read_bytes())
        q=rep.get('diversity',{}).get('direct_slots') or rep['direct_slots']
        with np.load(folder/q['file']) as z:
            w,m=(z[k].reshape(-1,33) for k in ('direct_octets','direct_octet_mask'))
        f=gsc_inactive_pulses(w,m)
        with np.load(WORK/(n+'.npz')) as old:
            for key in ('pulse','rank','group','physical_bin'):
                np.testing.assert_array_equal(old[key],f[key])
        rf[n]=dict(difference=int(f['difference_bound_mask'].sum()),core=int(f['final_core_bound_mask'].sum()))
    results=dict(gain_protocol_sha256=digest(HERE/'gain-bounds.md'),authored=refs,broadcast=rf,
                 high_shape_mean_combinations=int(np.prod(quant.shape[:2])),
                 signed_cast_extrema=[int(quant.min()),int(quant.max())],
                 stock_allocator_checks=384,full_difference_traced=full)
    print(json.dumps(results))
    if full:
        (HERE/'bounds-results.json').write_text(json.dumps(results,sort_keys=True,indent=2)+'\n')


if __name__=='__main__':
    main('--full' in sys.argv[1:])
