"""Measure a playback gain independently of the registered partial waveform targets."""
import argparse
from pathlib import Path
import numpy as np
import soundfile as sf
from score import HERE, digest, projection, read, save, metrics


def normal(delivery):
    rec,_,coords,_,m=projection(delivery)
    file,=rec['speech']['files']
    assert digest(delivery/file['file'])==file['sha256']
    v,sr=sf.read(delivery/file['file'],dtype='int16')
    assert sr==32000
    return rec['iq_sha256'],coords[m.sum(axis=1)==22],file['first_native_tick']*20+file['first_slot'],v.reshape(-1,640)


def compare(src,peer,arm):
    source, native, start, x = normal(src)
    other, positions, first, y = normal(peer)
    seal=read(arm/'seal.json')
    assert source==seal['input'] and source!=other and digest(arm/'signed.npz')==seal['signed_sha256']
    with np.load(arm/'signed.npz',allow_pickle=False) as z:
        c,v,active=z['native_words'],z['signed'].astype(float),z['input_fields']
    n=np.intersect1d(native,positions)
    guard=np.unique(c//60)
    usable=~np.isin(n//60,np.unique(np.concatenate([guard-1,guard,guard+1])))
    n=n[usable]
    a=np.sqrt(np.mean(x[n-start].astype(float)**2,axis=1))
    b=np.sqrt(np.mean(y[n-first].astype(float)**2,axis=1))
    positive=(a>0)&(b>0)
    gain=float(np.exp(np.median(np.log(b[positive])-np.log(a[positive]))))
    coords=np.isin(c,positions)
    mask=coords&active
    return dict(source=source,peer=other,seal=seal['signed_sha256'],common_full_words=int(len(n)),
        nonzero_full_words=int(positive.sum()),gain=gain,all_scaled=metrics(v[coords]*gain,y[c[coords]-first].astype(float)),
        active_scaled=metrics(v[mask]*gain,y[c[mask]-first].astype(float)))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('output',type=Path)
    args=p.parse_args()
    cases={'matched-earlier':('fade-recovery/delivered/edogawa','programme-listening/member-centered','edogawa'),
        'earlier-vs-current':('fade-recovery/delivered/edogawa','narrow-runtime/member','edogawa'),
        'matched-current':('independent-harmonic-playback/edogawa-default','narrow-runtime/member','edogawa-current')}
    data={k:compare(args.work/a,args.work/b,HERE/z) for k,(a,b,z) in cases.items()}
    save(args.output,dict(protocol=digest(HERE/'level-control.md'),script=digest(Path(__file__)),cases=data))
