"""Certify common subspaces and seal before evaluating independent analog speech."""
from functools import lru_cache
import json
from pathlib import Path
import subprocess

import numpy as np
from scipy.fft import dct
from scipy.io import wavfile

from probe import HERE, OUT, PRIOR, SRC, PARAMS, PROTOCOL, digest,ranks


def build4():
    units=[SRC/'lib_com'/(n+'.c') for n in ('index_pvq_opt','tools','rom_com','basop_util','basop32','enh1632')]
    subprocess.run(['gcc','-std=gnu99','-O1','-ffunction-sections','-fdata-sections',
        *['-I'+str(SRC/d) for d in ('lib_com','lib_enc','lib_dec')],HERE/'table4.c',
        *(p for p in units if p.exists()),'-Wl,--gc-sections','-lm','-o',OUT/'table4'],check=True)
    with (OUT/'k4.i8').open('wb') as out:
        subprocess.run([OUT/'table4'],stdout=out,check=True)


@lru_cache(maxsize=3)
def codebook(k,size):
    p=(OUT if k==4 else PRIOR)/f'k{k}.i8'
    return np.memmap(p,np.int8,'r',shape=(2,size,16))


@lru_cache(maxsize=1536)
def features(k,size,sign,packed):
    rank=np.frombuffer(packed,'<i4')
    table=codebook(k,size)
    x=(table[:,rank].reshape(-1,16) if sign<0 else table[sign,rank]).astype(float)
    unit=x/np.linalg.norm(x,axis=1,keepdims=True)
    d=unit-unit[0]
    _,basis=np.linalg.eigh(d.T@d)
    orth=np.max(abs(d@basis),axis=0)<1e-7
    shared=basis[:,orth]@(basis[:,orth].T@unit[0])
    shared[abs(shared)<1e-7]=0
    assert np.max(abs(unit@shared-shared@shared))<1e-6
    low,high=x.min(axis=0),x.max(axis=0)
    return dict(mean=unit.mean(axis=0),energy=(unit**2).mean(axis=0),affine=shared,
                possible=(x!=0).any(axis=0),required=(x!=0).all(axis=0),
                shared=(x[0]*(low==high)).astype(np.int8),signed=((low>0).astype(np.int8)-(high<0).astype(np.int8)))


def derive(pr):
    result={}
    for label,p in pr.items():
        st,j=map(int,label.split('_'))
        group,k,size,_,width=PARAMS[st][j]
        n=len(p['native'])
        fields=dict(native=p['native'])
        for mode in ('back','full'):
            for field,dtype in (('mean',float),('energy',float),('affine',float),('possible',bool),
                                ('required',bool),('shared',np.int8),('signed',np.int8)):
                fields[mode+'_'+field]=np.empty((n,16),dtype)
        for i in range(n):
            for mode,flag in (('full',p['flags'][i]),('back',np.ones(258,np.uint8))):
                allowed,_=ranks(flag,p['low'][i],p['mask'][i],width,size)
                vals=features(k,size,int(p['sign'][i]),allowed.astype('<i4').tobytes())
                for field,v in vals.items():
                    fields[mode+'_'+field][i]=v
        result[label]=fields
    return result


def load_prefix(z):
    return {f'{st}_{j}':{key:z[f'{st}_{j}_{key}'] for key in ('native','flags','low','mask','sign')}
            for st in PARAMS for j in range(2,5)}


def run():
    build4()
    rec=json.loads((HERE/'prefixes.json').read_bytes())
    assert digest(HERE/'protocol.md')==rec['protocol_sha256']==PROTOCOL
    p=OUT/'nov28-prefixes.npz'
    assert digest(p)==rec['native_prefix_archive']
    with np.load(p,allow_pickle=False) as z:
        native=derive(load_prefix(z))
    path=OUT/'nov28-certified.npz'
    np.savez_compressed(path,**{tag+'_'+key:v for tag,row in native.items() for key,v in row.items()})
    result={}
    for tag,row in native.items():
        per={}
        for mode in ('back','full'):
            def z(key):
                return row[mode+'_'+key]
            lengths=np.sum(z('affine')**2,axis=1)
            per[mode]=dict(excluded_slots=int((~z('possible')).any(axis=1).sum()),excluded_bins=int((~z('possible')).sum()),
                       required_slots=int(z('required').any(axis=1).sum()),
                       sign_definite_slots=int(z('signed').any(axis=1).sum()),fixed_nonzero_slots=int(z('shared').any(axis=1).sum()),
                       affine_nonzero_slots=int((lengths>1e-10).sum()), mean_projection_energy=float(lengths.mean()),
                       max_projection_energy=float(lengths.max()))
        result[tag]=per
    renders={}
    for a,b in ((57,76),(95,114)):
        spec=np.zeros(((b-a)*50,256))
        for tag,row in native.items():
            st,j=map(int,tag.split('_'))
            g=PARAMS[st][j][0]
            ix=row['native']-rec['origin']-a*50
            keep=(ix>=0)&(ix<len(spec))
            spec[ix[keep],16*g:16*g+16]=row['full_affine'][keep]
        wave=np.rint(.8*32767*dct(spec,type=4,norm='ortho',axis=1))
        assert abs(wave).max()<32768
        target=HERE/f'nov28-{a}-{b}-exact-shape.wav'
        wavfile.write(target,12800,wave.astype('<i2').ravel())
        renders[target.name]=dict(sha256=digest(target),active_words=int((np.linalg.norm(spec,axis=1)>1e-7).sum()),
                                   peak=int(abs(wave).max()))
    seal=dict(prefix_receipt=digest(HERE/'prefixes.json'),certificate_code=digest(Path(__file__)),
              archive=digest(path),fields=result,renders=renders)
    (HERE/'sealed.json').write_text(json.dumps(seal,indent=2)+'\n')


if __name__=='__main__':
    run()
