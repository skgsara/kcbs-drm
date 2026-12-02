"""Score a sealed single-IQ partial waveform against separate signed receiver audio."""
import argparse
from pathlib import Path
import sys

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from gaps import digest, projection, read, save


def band_db(x):
    energy = np.abs(np.fft.rfft(x/32768,axis=-1))**2 * 2 / (640**2)
    energy[:,[0,-1]] /= 2
    edges = (50,125,250,500,1000,2000,4000,8000,16000)
    hz = np.fft.rfftfreq(640,1/32000)
    b = np.stack([energy[:,(hz>=a)&(hz<b)].sum(axis=1) for a,b in zip(edges[:-1],edges[1:])],axis=1)
    return 10*np.log10(np.maximum(b,1.e-8))


def metrics(x,y):
    if not len(x):
        return dict(words=0)
    error=float(np.sum((x-y)**2)/np.sum(y**2)) if y.any() else None
    dot=np.linalg.norm(x)*np.linalg.norm(y)
    return dict(words=len(x), squared_error_over_silence=error,
                signed_cosine=float(np.sum(x*y)/dot) if dot>0 else None,
                signed_pearson=float(np.corrcoef(x.ravel(),y.ravel())[0,1]) if np.std(x)>0 and np.std(y)>0 else None,
                mean_band_level_error_db=float(np.mean(abs(band_db(x)-band_db(y)))),
                silence_band_level_error_db=float(np.mean(abs(-80-band_db(y)))),
                estimated_rms_counts=float(np.sqrt(np.mean(x**2))), peer_rms_counts=float(np.sqrt(np.mean(y**2))))


def compare(candidate,peer,output):
    seal=read(candidate/'seal.json')
    stage=candidate/'signed.npz'
    assert digest(stage)==seal['signed_sha256']
    with np.load(stage,allow_pickle=False) as z:
        coords=z['native_words']
        estimate=z['signed'].astype(float)
        active=z['input_fields']
    rec,_,pc,pw,pm=projection(peer)
    assert rec['iq_sha256']!=seal['input']
    file,=rec['speech']['files']
    assert digest(peer/file['file'])==file['sha256']
    y,sr=sf.read(peer/file['file'],dtype='int16')
    assert sr==32000
    first=file['first_native_tick']*20+file['first_slot']
    pcm=y.reshape(-1,640)
    rows={}
    for shift in (0,-1,1):
        target=coords+shift
        ix=pc.searchsorted(target)
        found=ix<len(pc)
        found[found]=(pc[ix[found]]==target[found]) & (pm[ix[found]].sum(axis=1)==22)
        found &= (target>=first)&(target<first+len(pcm))
        reference=pcm[target[found]-first].astype(float)
        candidates=estimate[found]
        use=active[found]
        rows[str(shift)]=dict(all_comparable=metrics(candidates,reference),
                              physical_active=metrics(candidates[use],reference[use]))
        if shift==0:
            ref,cand=reference[use],candidates[use]
            nulls=[metrics(cand,np.roll(ref,i,axis=0)) for i in range(1,len(ref))]
    signed=rows['0']['physical_active'].get('squared_error_over_silence')
    shifted=[rows[str(s)]['physical_active'].get('squared_error_over_silence') for s in [-1,1]]
    ok=signed is not None and all(x is not None for x in shifted)
    result=dict(protocol=digest(HERE/'protocol.md'),code=digest(Path(__file__)),candidate=seal['signed_sha256'],
        candidate_input=seal['input'],peer_input=rec['iq_sha256'],peer_signed_speech=file['sha256'],peer_profile=rec['speech']['profile'],
        registered_signed_gate=bool(ok and signed<=.95 and signed<min(shifted)),native_comparisons=rows,
        circular_controls_at_active_words=nulls)
    save(output,result)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('candidate','peer','output'):
        p.add_argument(key,type=Path)
    args=p.parse_args()
    compare(args.candidate,args.peer,args.output)
