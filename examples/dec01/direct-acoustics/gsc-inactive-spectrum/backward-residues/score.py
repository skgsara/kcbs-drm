"""Compare backward-residue predictions against public stock outputs and the fixed-time AM."""
import json
from pathlib import Path

import numpy as np
from scipy.fft import dct
from scipy.signal import resample_poly
import soundfile as sf

from build import HERE, OUT, SIZES, LAYOUT, PROTOCOL, digest
from freeze import tables,project
from stock import authored_words, file_map, KNOWN
from receive import WORK as PARENT

AM_SHA='c9215072c875deea703b21b0ea4a9072ccbb3ec09ab720e87a7fda404207049a'


def unit(x):
    norms=np.linalg.norm(x,axis=1,keepdims=True)
    return np.divide(x,norms,out=np.zeros_like(x,dtype=float),where=norms>1e-14)


def measures(mu,profile,truth,time=None):
    if not len(truth):
        return dict(words=0)
    normalized=unit(truth)
    use=np.linalg.norm(truth,axis=1)>1e-14
    result=dict(words=len(truth),nonzero=int(use.sum()))
    for label,model,ref in (('signed',unit(mu),normalized),('magnitude',profile,normalized**2)):
        x,y=model[use],ref[use]
        if not len(x):
            continue
        matched=float((x*y).sum(axis=1).mean())
        rotated=float((np.roll(x,len(x)//2,axis=0)*y).sum(axis=1).mean())
        data=dict(matched=matched,half=rotated)
        if label=='signed':
            data['flipped']=-matched
        if time is not None:
            xx=x-x.mean(axis=0);yy=y-y.mean(axis=0)
            perm=np.array([(np.roll(xx,i,axis=0)*yy).sum()/len(xx) for i in range(len(xx))])
            data.update(centered=float(perm[0]),permutation_count=len(perm),
                        tail=float((perm>=perm[0]-1e-14).mean()))
        result[label]=data
    return result


def authored(library,name):
    w,m,trace=authored_words(name)
    packed=project(w,m,np.arange(len(w)),library)
    actual={}
    maps={tag:{int(n):i for i,n in enumerate(f['native'])} for tag,f in packed.items()}
    specs={(start,group):(k,width) for start,group,k,pos,width in LAYOUT}
    inputs={k:np.memmap(OUT/f'k{k}.i8',np.int8,'r',shape=(2,SIZES[k],16)) for k in SIZES}
    vectors={tag:{} for tag in packed}
    core={tag:{} for tag in packed}
    mapped={tag:{} for tag in packed}
    missing={tag:0 for tag in packed}
    for line in trace.open():
        if line.startswith('B '):
            t=line.split()
            actual[int(t[1])]=int(t[2])
        elif line.startswith('V '):
            t=line.split()
            n,g,k,dim,size,rank,lead=map(int,t[1:8])
            start=actual[n]
            if (start,g) not in specs:
                continue
            tag=f'{start}_{g}'
            assert n in maps[tag]
            i=maps[tag][n]
            expected_k,width=specs[start,g]
            assert k==expected_k and dim==16 and size==SIZES[k] and lead==packed[tag]['lead'][i]
            suffix=rank% (1<<width)
            if suffix!=packed[tag]['residue'][i]:
                assert rank==0
                missing[tag]+=1
            vec=np.asarray(t[13:],int)
            np.testing.assert_array_equal(vec,inputs[k][lead,rank])
            first=np.flatnonzero(vec)[0]
            assert np.sign(vec[first])==1-2*lead
            directions=vec/np.linalg.norm(vec)
            a=packed[tag]['affine'][i]
            assert abs((directions-a)@a)<1e-6
            vectors[tag][n]=directions
        elif line.startswith(('M ','E ')):
            t=line.split()
            n=int(t[1])
            for start,g,k,pos,width in LAYOUT:
                tag=f'{start}_{g}'
                if actual[n]!=start or n not in maps[tag]:
                    continue
                values=np.asarray([float.fromhex(h) for h in t[2+16*g:2+16*g+16]])
                if t[0]=='M':
                    np.testing.assert_allclose(values/np.linalg.norm(values),vectors[tag][n],atol=2e-6)
                    mapped[tag][n]=True
                else:
                    core[tag][n]=values
    _,base,options=file_map(name)
    pcm=base if options==['32'] else PARENT.parent/'gsc-spectral-pulses'/f'{name}-compensated.pcm'
    samples=resample_poly(np.fromfile(pcm,'<i2').astype(float),2,5)
    spec=dct(samples.reshape(-1,256),axis=1,type=4,norm='ortho')
    result={}
    for tag,record in packed.items():
        index=record['native']
        g=int(tag.split('_')[1])
        assert len(mapped[tag])==len(index)==len(vectors[tag])
        native=np.asarray([vectors[tag][n] for n in index]).reshape(-1,16)
        final=np.asarray([core[tag][n] for n in index]).reshape(-1,16)
        result[tag]=dict(receipts=len(index),fallback_zero=missing[tag],stages={
            s:measures(record['mean'],record['power'],obs)
            for s,obs in (('innovation',native),('core',final),('pcm',spec[index,16*g:16*g+16]))})
    return result


def corrected(rows,metric):
    values=[]
    for tag,r in rows.items():
        z=r['fixed']
        if z['nonzero']>=10:
            values.append((z[metric]['tail'],tag))
    running=0.0
    for j,(p,tag) in enumerate(sorted(values)):
        r=rows[tag]
        running=max(running,(len(values)-j)*p)
        z=r['fixed'][metric]
        z['holm_tail']=min(running,1.)
        z['passes']=bool(z['holm_tail']<=.05 and z['centered']>0 and z['matched']>z['half']
                         and z['matched']>r['late'][metric]['matched'] and (metric!='signed' or z['matched']>0))


def radio(meta):
    path=PARENT.parent/'simulcast-validation/comparison/6100.wav'
    assert digest(path)==AM_SHA
    y,rate=sf.read(path)
    assert rate==12000 and y.ndim==1
    y=resample_poly(y,16,15)
    source=OUT/'nov28-cf32.npz'
    assert digest(source)==meta['archive_sha256']
    result={}
    with np.load(source) as z:
        for a,b in ((57,76),(95,114)):
            sub={}
            for start,g,k,pos,width in LAYOUT:
                tag=f'{start}_{g}'
                native=z[tag+'_native']-meta['origin']
                sel=(native>=50*a)&(native<50*b)
                t=native[sel]*256-round(5.26*12800)-326
                mu,p=z[tag+'_mean'][sel],z[tag+'_power'][sel]
                sub[tag]={}
                for label,offset in (('fixed',0),('late',64000)):
                    real=dct(y[t[:,None]+offset+np.arange(256)],axis=1,type=4,norm='ortho')[:,16*g:16*g+16]
                    sub[tag][label]=measures(mu,p,real,True)
            for metric in ('signed','magnitude'):
                corrected(sub,metric)
            result[f'{a}-{b}']=sub
    return result


def main():
    source=HERE/'sealed.json'
    seal=json.loads(source.read_bytes())
    assert seal['protocol_sha256']==PROTOCOL and digest(HERE/'freeze.py')==seal['freeze_sha256']
    library,_=tables()
    held={n:authored(library,n) for n in KNOWN}
    windows=radio(seal['sources']['nov28-cf32'])
    passed={metric:[tag for tag in windows['57-76'] if all(w[tag]['fixed'][metric]['passes'] for w in windows.values())]
            for metric in ('signed','magnitude')}
    result=dict(sealed_sha256=digest(source),scorer_sha256=digest(Path(__file__)),am_sha256=AM_SHA,
                authored=held,windows=windows,both_window_families_passed=passed)
    (HERE/'results.json').write_text(json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
