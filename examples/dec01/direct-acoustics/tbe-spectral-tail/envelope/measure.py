"""Compute bounds from single-IQ projections. Score independently traced authored stock endpoints separately."""
import argparse
import ctypes
from hashlib import file_digest
import json
from pathlib import Path
import subprocess
import tempfile

import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
WORK = ROOT/'work/dec02-spectrum'
OUT = WORK/'tbe-spectral-envelope'
PROTOCOL = '01b8bf3984a87fb46d63328119cfbcc5702eca204aa60dbfc4b8e8fbab41633c'
PATHS = {
    'kss': WORK/'kss-readback-labelled/programme-slots.npz',
    'fleurs': WORK/'korean-readback/bandwidth-control/a/programme-slots.npz',
    **{f'{freq}_{kind}': ROOT/'work/dec01-iq'/f'midpoint-receiver-{freq}'/folder/'transport/direct-slots.npz'
       for freq in (3205,6140) for kind,folder in [('primary',''),('diversity','diversity')]}
}


def digest(path):
    with path.open('rb') as f:
        return file_digest(f,'sha256').hexdigest()


def save(path, obj):
    with path.open('x') as f:
        f.write(json.dumps(obj,indent=2,sort_keys=True,allow_nan=False)+'\n')


def projection(words, mask):
    if words.dtype!=np.uint8 or mask.dtype!=np.bool_ or words.shape!=mask.shape or words.shape[-1]!=33:
        raise ValueError('Expected direct word octets and matching receipt evidence')
    x=words.reshape(-1,33)
    ok=mask.reshape(-1,33)
    present=ok[:,0] & np.isin(x[:,0]&0xfc,[0x50,0x58,0x98])
    selected=np.flatnonzero(present & ok[:,30] & ok[:,32])
    a,b=x[selected,30],x[selected,32]
    key=np.column_stack(((a>>1)&15,a&1,b>>7,(b>>4)&7,(b>>2)&3,b&3))
    return present,selected,key


def physical_bounds(fn, key):
    if key.dtype!=np.uint8 or key.ndim!=2 or key.shape[1]!=6:
        raise ValueError('Expected validated direct acoustic controls')
    u,which=np.unique(key,axis=0,return_inverse=True)
    u=np.ascontiguousarray(u)
    lo=np.empty((len(u),10),np.float32);hi=np.empty_like(lo)
    fn(len(u),u,lo,hi)
    if (not np.isfinite(lo).all() or not np.isfinite(hi).all() or np.any(lo>hi) or
            np.any(lo<0) or np.any(hi>.5) or np.any(np.diff(lo)<.02349) or np.any(np.diff(hi)<.02349)):
        raise ValueError('Invalid spaced LSF endpoints')
    return lo[which],hi[which]


def forecast(out):
    if digest(HERE/'protocol.md')!=PROTOCOL:
        raise ValueError('Changed registration')
    out.mkdir(parents=True,exist_ok=True)
    report={}
    with tempfile.TemporaryDirectory() as temp:
        dll=Path(temp)/'bounds.so'
        subprocess.run(['cc','-std=c99','-shared','-fPIC','-O2','-ffp-contract=off','-Wall','-Werror',
                        str(HERE/'bounds.c'),'-o',str(dll)],check=True)
        lib=ctypes.CDLL(str(dll))
        fn=lib.spectral_bounds
        fn.argtypes=[ctypes.c_size_t,np.ctypeslib.ndpointer(np.uint8, ndim=2,flags='C'),
                     np.ctypeslib.ndpointer(np.float32, ndim=2,flags='C'),np.ctypeslib.ndpointer(np.float32, ndim=2,flags='C')]
        fn.restype=None
        for name,path in PATHS.items():
            with np.load(path,allow_pickle=False) as z:
                words=z['direct_octets']; mask=z['direct_octet_mask'];ticks=z['ticks']
            if np.any(np.diff(ticks)<=0) or (name in ('kss','fleurs') and
                    not np.array_equal(ticks,4500000+np.arange(len(ticks)))):
                raise ValueError('Unexpected receiver clock')
            eligible, idx,key=projection(words,mask)
            # Non-consumed bytes and non-consumed bits of octet 30 cannot change any forecast.
            filler=np.bitwise_not(words)
            for octet,bit_mask in ((0,0xff),(30,0x1f),(32,0xff)):
                filler[...,octet]=(filler[...,octet] & (0xff ^ bit_mask)) | (words[...,octet] & bit_mask)
            for a,b in zip((eligible,idx,key),projection(filler,mask)):
                np.testing.assert_array_equal(a,b)
            for pos in (0,30,32):
                copy=mask.copy()
                copy[...,pos]=False
                if projection(words,copy)[1].size:
                    raise ValueError('Missing required octet yielded an endpoint')
            lo,hi=physical_bounds(fn,key)
            modes=words.reshape(-1,33)[idx,0]
            native=ticks[idx//20]*20+idx%20
            file=out/f'{name}.npz'
            with file.open('xb') as f:
                np.savez_compressed(f,slots=native,ordinal=idx,mode=modes,lower=lo,upper=hi)
            widths=(hi-lo)*16000
            report[name]=dict(input_path=str(path.relative_to(ROOT)),input_sha256=digest(path),
                slots_with_mode=int(mask[...,0].sum()),eligible=int(eligible.sum()),complete=len(idx),file_sha256=digest(file),
                distinct_direct_signatures=len(np.unique(key,axis=0)),width_hz_median=np.median(widths,axis=0).tolist(),
                width_hz_90th=np.percentile(widths,90,axis=0).tolist(),zero_width_per_lsf=(lo==hi).sum(axis=0).tolist(),
                total_exact_components=int((lo==hi).sum()),slots_with_any_exact=int((lo==hi).any(axis=1).sum()))
    save(out/'bounds.json',dict(protocol_sha256=PROTOCOL,bounds_c_sha256=digest(HERE/'bounds.c'),
                                sources=report,units='cycles/sample, 16 kHz internal filter grid',
                                omitted_octet_invariant=True,missing_input_octet_rejected=True))


def centered_response(lsfs):
    """All-pole amplitude from line spectral frequencies, divided by its geometric mean."""
    # Evaluate P and Q directly on the unit circle. P has the additional
    # root -1, Q has root +1. Separating real and imaginary terms removes
    # the common linear phase before obtaining |A|.
    omega=np.pi*(np.arange(128)+.5)/128
    freq=np.cos(2*np.pi*np.asarray(lsfs,dtype=float))
    differences=2*(np.cos(omega)[None,:,None]-freq[:,None,:])
    p=np.cos(.5*omega)*np.prod(differences[...,::2],axis=-1)
    q=np.sin(.5*omega)*np.prod(differences[...,1::2],axis=-1)
    h=-10*np.log10(np.maximum(p*p+q*q,1e-20))
    return h-h.mean(axis=1,keepdims=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('task',choices=['forecast'])
    p.add_argument('--out',type=Path,default=OUT)
    args=p.parse_args()
    forecast(args.out)
