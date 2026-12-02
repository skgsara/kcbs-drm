"""Bound every possible second PVQ rank and verify their common signed component."""
from functools import lru_cache
import json
from pathlib import Path
import sys

import numpy as np
from scipy.fft import dct
from scipy.signal import resample_poly

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from check import KNOWN, MASK, STOCK, WORK, file_map, native_observations, measure
from reader import digest, extract, table
from broadcast import FILES

U0,U1=(1<<24)-1,(1<<24)-2


def range_sets(words,known):
    bit=np.unpackbits(words,axis=1)[:,182:222]
    available=np.repeat(known,8,axis=1)[:,182:222]
    low=np.packbits(bit & available,axis=1).astype(np.int64)
    high=np.packbits(bit | ~available,axis=1).astype(np.int64)
    a,b,c,d,e=low.T
    A,B,C,D,E=high.T
    lower=(b<<16)+(c<<8)+d+a
    upper=(B<<16)+(C<<8)+D+A
    result=[]
    for lo,hi,x,y in zip(lower,upper,e,E):
        ranks=set()
        for carry in range(lo//U0,hi//U0+1):
            l=max(lo,carry*U0)-carry*U0
            h=min(hi,(carry+1)*U0-1)-carry*U0
            i=((l<<8)+x)//U1
            j=((h<<8)+y)//U1
            ranks.update(range(max(0,i),min(255,j)+1))
        result.append(tuple(sorted(ranks)))
    return result


@lru_cache(maxsize=512)
def invariant(ranks):
    if not ranks:
        raise AssertionError('no lawful range ranks')
    code,unit,_=table()
    possible=code[0,list(ranks)]
    first=(possible!=0).argmax(axis=1)
    later=possible.copy()
    later[:,np.unique(first)]=0
    p=np.zeros(16)
    if np.all(np.abs(later).sum(axis=1)==1):
        coordinates=np.abs(later).argmax(axis=1)
        signs=later[np.arange(len(later)),coordinates]
        for j in np.unique(coordinates):
            options=np.unique(signs[coordinates==j])
            if len(options)>1:
                break
            p[j]=options[0]
        else:
            p/=np.sqrt(2)*np.count_nonzero(p)
            return p
    return np.zeros(16)


def recover(words,known):
    f=extract(words,known)
    rows=f['row']
    ranks=range_sets(words[rows],known[rows])
    p=np.array([invariant(options) for options in ranks]).reshape(-1,16)
    singleton=np.array([len(r)==1 for r in ranks],bool)
    old=f['band1_shape_mask']
    assert np.all(singleton[old])
    for i in np.flatnonzero(old):
        assert ranks[i]==(f['band1_rank'][i],)
        expected=f['band1_signed_pulses'][i]/np.linalg.norm(f['band1_magnitudes'][i])
        np.testing.assert_allclose(p[i],expected,atol=1e-14)
    nonzero=p.any(axis=1)
    increment=nonzero & ~old
    hist={str(int(k)):int((np.sum(p[increment]!=0,axis=1)==k).sum())
          for k in np.unique(np.sum(p[increment]!=0,axis=1))}
    summary=dict(layout=len(rows),old_signed_nonzero=int(f['band1_signed_pulses'].any(axis=1).sum()),
                 common_signed=int(nonzero.sum()),additional=int(increment.sum()),new_support_size=hist,
                 new_exact_ranks=int((singleton & ~old).sum()))
    return rows,ranks,p,increment,summary


def table_checks(actual_sets):
    code,unit,_=table()
    assert np.array_equal(code,np.fromfile(WORK/'both.i8','i1').reshape(code.shape))
    max_error=0.
    for ranks in actual_sets | {(r,) for r in range(256)} | {(r,(r+1)%256) for r in range(256)}:
        q=invariant(ranks)
        X=unit[:,list(ranks)].reshape(-1,16)
        delta=X[1:]-X[0]
        native=X[0]-np.linalg.pinv(delta)@(delta@X[0])
        max_error=max(max_error,float(np.max(np.abs(q-native))))
        np.testing.assert_allclose(q,native,atol=2e-12)
    return max_error


def main():
    authored={};on_air={};sets=set()
    for name in KNOWN:
        source,_,options=file_map(name)
        raw=np.fromfile(source,'<u2').reshape(-1,266)
        words=np.zeros((len(raw),33),'B')
        words[:,MASK]=np.packbits(raw[:,2:][:,np.repeat(MASK,8)]==0x81,axis=1)
        rows,ranks,p,inc,res=recover(words,np.broadcast_to(MASK,words.shape))
        sets.update(ranks)
        rec,pcm=native_observations(name,source,options)
        if options!=['32']:
            pcm=WORK/(name+'-compensated.pcm')
        err=0.
        for i,n in enumerate(rows):
            assert rec[n][1][2] in ranks[i]
            v=rec[n]['M'][16:32]/4
            err=max(err,abs((v-p[i])@p[i]))
        assert err<2e-7
        res['max_native_projection_error']=float(err)
        if inc.any():
            t=rows[inc]
            y=resample_poly(np.fromfile(pcm,'<i2').astype(float),2,5)
            spectra=dct(y.reshape(-1,256),type=4,norm='ortho',axis=1)
            res['final_core']=measure(p[inc],np.stack([rec[n]['E'][16:32] for n in t]),True)
            res['final_pcm']=measure(p[inc],spectra[t,16:32],True)
        authored[name]=res
    for name,folder in FILES.items():
        rep=json.loads((folder/'report.json').read_bytes())
        path=folder/((rep.get('diversity',{}).get('direct_slots') or rep['direct_slots'])['file'])
        with np.load(path) as z:
            words,m=(z[k].reshape(-1,33) for k in ['direct_octets','direct_octet_mask'])
        rows,ranks,p,inc,res=recover(words,m)
        sets.update(ranks)
        on_air[name]=res
    result=dict(protocol_sha256=digest(HERE/'protocol.md'),audited_unique_rank_sets=len(sets),
                max_projection_error_vs_independent_complete_codebook=table_checks(sets),
                authored=authored,broadcast=on_air)
    s=json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+'\n'
    (HERE/'results.json').write_text(s)
    (WORK/'adjacent/results.json').write_text(s)


if __name__=='__main__':
    main()
