"""Find and verify a direction guaranteed positive after normal EVS noise fill."""
from functools import lru_cache
import json
from pathlib import Path

import numpy as np
from scipy.fft import dct
from scipy.io import wavfile
from scipy.optimize import linprog

from bound import HERE, EARLIER, OUT, STREAMS, codebook, ranks, gain, digest

REG='5d99a25ed01bf181c22f7dbf55042fbf87543f9d6de3e9e4c80378ceb01ff748'


@lru_cache(maxsize=4096)
def robust(lead,packed):
    rr=np.frombuffer(packed,'<i4')
    raw=codebook(3,2736)[lead,rr].astype(np.int64)
    sq=raw**2
    e=sq.sum(axis=1)
    u=raw/np.sqrt(e[:,None])
    radial=.35*np.repeat(2*sq.reshape(-1,8,2).sum(axis=2)<e[:,None],2,axis=1)
    mat=np.column_stack([-(u-radial), -(-u-radial), np.ones(len(rr))])
    mat=np.vstack([mat,np.r_[np.ones(32),0]])
    sol=linprog(np.r_[np.zeros(32),-1],A_ub=mat,b_ub=np.r_[np.zeros(len(rr)),1],
                bounds=[(0,None)]*32+[(None,None)],method='highs')
    if not sol.success:
        raise RuntimeError(sol.message)
    axis=sol.x[:16]-sol.x[16:32]
    margin=float((u@axis-radial@abs(axis)).min())
    # Any convex weighting gives this independent upper bound by duality.
    weights=np.maximum(0,-sol.ineqlin.marginals[:-1])
    assert abs(weights.sum()-1)<1e-7
    weights/=weights.sum()
    dual=max(0.,float((abs(weights@u)-weights@radial).max()))
    assert sum(abs(axis))<1+1e-8 and -1e-8<dual-margin<1e-7
    if margin<=2**-15:
        return None,(margin,dual)
    axis/=np.linalg.norm(axis)
    # Verify every box's numerator minimum directly at an attainable box corner.
    worst=u-radial*np.sign(axis)
    low=np.sum(worst*axis,axis=1)
    high=(u+radial*np.sign(axis))@axis
    assert np.all(low>2**-15)
    norm_low=np.sqrt(.01+np.sum(np.maximum(abs(u)-radial,0.)**2,axis=1))
    norm_high=np.sqrt(.01+np.sum((abs(u)+radial)**2,axis=1))
    return (axis,float((low/norm_high).min()),min(1.,float((high/norm_low).max()))),(margin,dual)


def extract(w,m,coords,pre):
    rows,lo,mask,sign,flags=pre
    native=[];axis=[];limits=[];margin=[];reject=0;gap=0.
    for i,n in enumerate(rows):
        lead=int(sign[i,3])
        if lead<0:
            continue
        rr,_=ranks(flags[i,1],lo[i,3],mask[i,3],4,2736)
        solution,(primal,dual)=robust(lead,rr.astype('<i4').tobytes())
        gap=max(gap,abs(dual-primal))
        if solution is None:
            reject+=1
            continue
        a,l,h=solution
        g0,g1=gain(w[n],m[n])
        bounds=(l*g0-2**-15*g1,h*g1+2**-15*g1)
        if bounds[0]<=0:
            reject+=1
            continue
        native.append(coords[n]);axis.append(a);limits.append(bounds);margin.append(primal)
    return dict(native=np.asarray(native,np.int64),axis=np.asarray(axis).reshape(-1,16),
                bounds=np.asarray(limits).reshape(-1,2),margin=np.asarray(margin)),reject,gap


def main():
    assert digest(HERE/'robust-protocol.md')==REG
    rx=STREAMS['nov28-cf32']
    rep=json.loads((rx/'report.json').read_bytes())
    p=rx/rep['direct_slots']['file']
    with np.load(p) as z:
        w=z['direct_octets'].reshape(-1,33);m=z['direct_octet_mask'].reshape(-1,33)
        coords=(20*z['ticks'].astype(np.int64)[:,None]+np.arange(20)).ravel()
    with np.load(EARLIER/'nov28-prefixes.npz') as z:
        rs=np.searchsorted(coords,z['98_3_native'])
        low,mask,sign=(np.zeros((len(rs),5),int) for _ in range(3))
        low[:,3],mask[:,3],sign[:,3]=(z['98_3_'+key] for key in ('low','mask','sign'))
        flags=np.zeros((len(rs),3,258),np.uint8);flags[:,1]=z['98_3_flags']
    fields,rejected,gap=extract(w,m,coords,(rs,low,mask,sign,flags))
    dest=OUT/'nov28-robust.npz'
    np.savez_compressed(dest,**fields)
    examples={}
    for a,b in ((57,76),(95,114),(76,95),(6,12)):
        offset=fields['native']-coords[0]-50*a
        use=(offset>=0)&(offset<50*(b-a))
        f=np.zeros((50*(b-a),256))
        f[offset[use],80:96]=fields['axis'][use]*fields['bounds'][use,:1]
        wave=np.rint(dct(f,type=4,norm='ortho',axis=1))
        assert abs(wave).max()<32768
        if use.any():
            path=HERE/f'nov28-{a}-{b}-guaranteed-difference.wav'
            wavfile.write(path,12800,wave.astype('<i2').ravel())
            examples[path.name]=dict(sha256=digest(path),active_words=int(use.sum()),peak=int(abs(wave).max()))
    bounds=fields['bounds']
    record=dict(protocol_sha256=REG,reader=digest(Path(__file__)),native_projection_sha256=digest(p),
                prefix_receipt=digest(EARLIER/'nov28-prefixes.npz'),fixed_bounds_code=digest(HERE/'bound.py'),archive_sha256=digest(dest),
                words=len(rs),strictly_positive=len(bounds),rejected=rejected,maximum_primal_dual_gap=gap,
                min_positive_bound=float(bounds[:,0].min()) if len(bounds) else None,
                max_positive_bound=float(bounds[:,0].max()) if len(bounds) else None,
                median_positive_bound=float(np.median(bounds[:,0])) if len(bounds) else None,examples=examples)
    (HERE/'robust-seal.json').write_text(json.dumps(record,indent=2)+'\n')


if __name__=='__main__':
    main()
