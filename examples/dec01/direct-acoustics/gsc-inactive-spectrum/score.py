"""Read references only after the native projection seal and report fixed signed comparisons."""
import json
from pathlib import Path
import sys

import numpy as np
from scipy.fft import dct
from scipy.io import wavfile
from scipy.signal import resample_poly
import soundfile as sf

from receive import HERE,ROOT,WORK,digest,read
from check import KNOWN,MASK,file_map


def raw_measures(spec,idx,sign):
    window=spec.reshape(len(idx),16,16)
    bands=window[np.arange(len(sign)),idx//16]
    norm=np.linalg.norm(bands,axis=1)
    ok=norm>1e-14
    ratio=sign[ok]*bands[ok,idx[ok]%16]/norm[ok]
    return dict(nonzero_reference_words=int(ok.sum()),zero_reference_words=int((~ok).sum()),
                signed=float(ratio.mean()) if len(ratio) else None,
                magnitude=float(np.abs(ratio).mean()) if len(ratio) else None)


def compare(spec,idx,sign):
    return dict(words=len(idx),matched=raw_measures(spec,idx,sign),
                half=raw_measures(spec,np.roll(idx,len(idx)//2),np.roll(sign,len(sign)//2)))


def authored(name):
    path,baseline,options=file_map(name)
    r=np.fromfile(path,'<u2').reshape(-1,266)
    w=np.zeros((len(r),33),'B')
    w[:,MASK]=np.packbits(r[:,2:][:,np.repeat(MASK,8)]==0x81,axis=1)
    f=read(w,np.broadcast_to(MASK,w.shape))
    exact=f['pulse']!=0
    idx=f['physical_bin'][exact]
    sign=f['pulse'][exact]
    frames=f['row'][exact]
    row={n:i for i,n in enumerate(f['row'])}
    records={}
    trace=WORK/(name+'.trace')
    for line in trace.open():
        label,sep,rest=line.partition(' ')
        if label not in ('B','V','M','E'):
            continue
        t=rest.split();n=int(t[0])
        if n not in row:
            continue
        i=row[n]
        if label=='B':
            start,total,count,_=map(int,t[1:5])
            alloc=np.asarray(t[5:],int).reshape(-1,2)
            assert (start,total,count)==(f['start'][i],233-f['start'][i],8)
            assert np.array_equal(alloc[:7,0],np.arange(7))
            assert alloc[7,1]==48 and np.all(alloc[:7,1]>48)
            if f['group'][i]>=0:
                assert alloc[7,0]==f['group'][i]
            records[n]={}
        elif label=='V' and int(t[1])==7:
            assert [int(t[j]) for j in (2,3,4,7,8,11)]==[1,16,16,233,232,4294967295]
            rank,lead=map(int,t[5:7]);vec=np.asarray(t[12:],int)
            assert np.abs(vec).sum()==1 and vec[rank]==1-2*lead
            if f['rank'][i]>=0:
                assert rank==f['rank'][i]
            if exact[i]:
                assert 1-2*lead==int(f['pulse'][i])
            records[n]['rank']=rank
        elif label=='M' and exact[i]:
            pos=int(f['physical_bin'][i])
            selected=np.array(list(map(float.fromhex,t[1+(pos//16)*16:1+(pos//16+1)*16])))
            expected=np.zeros(16);expected[pos%16]=4*f['pulse'][i]
            np.testing.assert_allclose(selected,expected,atol=2e-6)
        elif label=='E' and exact[i]:
            records[n]['core']=np.array(list(map(float.fromhex,t[1:])))
    assert sorted(records)==f['row'].tolist()
    assert all('rank' in v for v in records.values())
    observed=WORK/(name+'.pcm')
    assert digest(observed)==digest(baseline)
    pcm=baseline if options==['32'] else WORK.parent/'gsc-spectral-pulses'/f'{name}-compensated.pcm'
    signal=resample_poly(np.fromfile(pcm,'<i2').astype(float),2,5)
    y=dct(signal.reshape(-1,256),type=4,norm='ortho',axis=1)
    core=np.asarray([records[n]['core'] for n in frames]).reshape(len(frames),256)
    return dict(input_sha256=digest(path),stock_passive_sha256=digest(observed),stock_compensated_sha256=digest(pcm),
                layout=len(row),exact=len(frames),signed_mapped_stock_fields_match=True,
                final_core=compare(core,idx,sign),
                final_pcm=compare(y[frames],idx,sign))


def audition(name,source):
    native=source['native'];exact=source['pulse']!=0
    indices=np.flatnonzero(exact)
    runs=np.split(indices,np.flatnonzero(np.diff(native[indices])!=1)+1)
    use=max(runs,key=len)
    q=np.zeros((len(use),256))
    q[np.arange(len(use)),source['physical_bin'][use]]=source['pulse'][use]
    wave=np.rint(.8*32767*dct(q,type=4,norm='ortho',axis=1)).astype('<i2')
    path=HERE/(name+'-signed-innovation.wav')
    wavfile.write(path,12800,wave.ravel())
    return dict(first_native=int(native[use[0]]),last_native=int(native[use[-1]]),words=len(use),seconds=len(use)/50,
                file=path.name,sha256=digest(path),peak=int(abs(wave).max()))


def main():
    seal=WORK/'sealed.json'
    if digest(seal)!='236b68d71b7dd217858549fc4e61c90ff2ef8b2a798aa4a06cbd20ea895d2ffe':
        raise ValueError('source seal changed')
    sources=json.loads(seal.read_bytes())['sources']
    for n,r in sources.items():
        assert r['output_sha256']==digest(WORK/(n+'.npz'))
    published=json.loads(seal.read_bytes())
    assert published['reader_sha256']==digest(HERE/'read.py') and published['scoring_sha256']==digest(HERE/'scoring.md')
    am=WORK.parent/'simulcast-validation/comparison/6100.wav'
    assert digest(am)=='c9215072c875deea703b21b0ea4a9072ccbb3ec09ab720e87a7fda404207049a'
    wave,fs=sf.read(am);assert fs==12000 and wave.ndim==1
    y=resample_poly(wave,16,15)
    timing={}
    name='nov28-cf32'
    with np.load(WORK/(name+'.npz')) as f:
        local=f['native']-sources[name]['native_origin']
        for a,b in ((57,76),(95,114)):
            k=(local>=a*50)&(local<b*50)&(f['pulse']!=0)
            times=local[k]*256-round(5.26*12800)-326
            assert k.sum()>=10 and min(times)>=0 and max(times)+256+5*12800<=len(y)
            frames=times[:,None]+np.arange(256)
            idx,sign=f['physical_bin'][k],f['pulse'][k]
            spec=dct(y[frames],type=4,norm='ortho',axis=1)
            shifted=dct(y[frames+5*12800],type=4,norm='ortho',axis=1)
            gs,ct=np.unique(idx//16,return_counts=True)
            timing[f'{a}-{b}']=dict(**compare(spec,idx,sign),five_seconds_late=raw_measures(shifted,idx,sign),
                                     groups={str(n):int(c) for n,c in zip(gs,ct)})
    examples={}
    for name in ('6140-diversity','nov28-cf32'):
        with np.load(WORK/(name+'.npz')) as f:
            examples[name]=audition(name,f)
    results=dict(seal_sha256=digest(seal),fixed_am_reference_sha256=digest(am),fixed_am=timing,
                 authored={n:authored(n) for n in KNOWN},audition=examples)
    data=json.dumps(results,sort_keys=True,indent=2,allow_nan=False)+'\n'
    (HERE/'results.json').write_text(data)
    (WORK/'results.json').write_text(data)


if __name__=='__main__':
    main()
