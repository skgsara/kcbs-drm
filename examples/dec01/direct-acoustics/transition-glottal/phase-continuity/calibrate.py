"""Forecast fundamental phase from a measured glottal onset without reading acoustic references."""
from pathlib import Path
from hashlib import sha256
import argparse

import numpy as np
from scipy.io import wavfile

from inventory import AC, EST, FIELD, HERE, ROOT, checked, observation, read, save, sha
from evs_generic_pitch import generic_pitch_pairs
from evs_pitch_trajectory import estimate_trajectory
from evs_transition_glottal import transition_glottal
from evs_voiced_pitch_bounds import voiced_pitch_bounds

WORK=FIELD/"glottal-phase-continuity"
def wrap(x): return np.angle(np.exp(1j*x))

def freeze():
    prior=read(HERE/"coverage.json")["sources"]
    arrays={}
    inputs={}
    for name,studio in read(EST/"studio.json")["sources"].items():
        row=prior[name]
        words,m,coords=observation(checked(ROOT/row["input"]["path"],row["input"]["sha256"]),row["first_native_word"],row["words"])
        l,h,_=voiced_pitch_bounds(words,m)
        active=np.isfinite(l).all(1)
        hz=np.full(len(m),np.nan)
        hz[active]=12800/estimate_trajectory(coords[active],l[active],h[active])[:,-1]
        g=generic_pitch_pairs(words,m)[:,:,-1]
        fixed=np.isfinite(g).all(1)&(g[:,0]==g[:,1])
        hz[fixed]=12800/g[fixed,0]
        onset=np.array([a["onset"] for a in row["events"]],int)
        events=transition_glottal(words,m)
        idx=np.searchsorted(events["source_row"],onset)
        assert np.array_equal(onset,events["source_row"][idx])
        proto=events["prototype"][idx]
        f=hz[onset+1]
        assert np.isfinite(f).all()
        # Phase of a complex Fourier projection referenced to the next word's center.
        basis=np.exp(-2j*np.pi*f[:,None]*np.arange(64)/12800)
        advance=2*np.pi*f*.030
        aligned=wrap(np.angle(np.sum(proto*basis,axis=1))+advance)
        rotated=wrap(np.angle(np.sum(np.roll(proto,len(proto)//2,axis=0)*basis,axis=1))+advance)
        seed=(((coords[onset+1]*2654435761)%65536)/65536)
        baseline=wrap(2*np.pi*(seed+f*.010)-np.pi/2)
        for k,v in (("onset",onset),("f",f),("aligned",aligned),("rotated",rotated),("baseline",baseline)):
            arrays[name+"_"+k]=v
        inputs[name]=row["input"]["sha256"]
    np.savez_compressed(HERE/"phase-queries.npz",**arrays)
    save(HERE/"phase-seal.json",dict(queries=sha(HERE/"phase-queries.npz"),protocol=sha(HERE/"estimated-protocol.md"),
        code=sha(Path(__file__)),inputs=inputs))

def score():
    seal=read(HERE/"phase-seal.json")
    assert seal["code"]==sha(Path(__file__))
    raw={}
    with np.load(checked(HERE/"phase-queries.npz",seal["queries"])) as z:
        for name,studio in read(EST/"studio.json")["sources"].items():
            data={k:z[name+"_"+k] for k in ("onset","f","aligned","rotated","baseline")}
            rate,pcm=wavfile.read(checked(ROOT/studio["stock"]["path"],studio["stock"]["sha256"]),mmap=True)
            assert rate==32000
            x=pcm.reshape(-1,640)[data["onset"]+1]
            basis=np.exp(-2j*np.pi*data["f"][:,None]*(np.arange(640)/32000-.010))*np.hanning(640)
            coeff=(x*basis).sum(1)
            assert np.all(abs(coeff)>1e-10)
            raw[name]=dict(aligned=wrap(np.angle(coeff)-data["aligned"]),
                           rotated=wrap(np.angle(coeff)-data["rotated"]),
                           baseline=wrap(np.angle(coeff)-data["baseline"]))
    rows={}
    pooled={a:[] for a in ("aligned","rotated","baseline","inverted")}
    def evaluate(x):
        return dict(mean_cosine=float(np.mean(np.cos(x))),within_45=int(np.sum(abs(wrap(x))<=np.pi/4)),count=len(x))
    for name,ref in raw.items():
        corrections={k:np.angle(np.exp(1j*np.concatenate([v[k] for n,v in raw.items() if n!=name])).sum())
                     for k in ("aligned","rotated")}
        err={k:wrap(ref[k]-offset) for k,offset in corrections.items()}
        err["baseline"]=ref["baseline"]
        err["inverted"]=wrap(err["aligned"]+np.pi)
        for k,v in err.items():pooled[k].append(v)
        rows[name]=dict(calibration_radians=corrections,metrics={a:evaluate(v) for a,v in err.items()})
    result={a:evaluate(np.concatenate(v)) for a,v in pooled.items()}
    improve=sum(s["metrics"]["aligned"]["mean_cosine"]>max(s["metrics"][a]["mean_cosine"] for a in ("rotated","baseline")) for s in rows.values())
    advantage=result["aligned"]["mean_cosine"]-max(result[a]["mean_cosine"] for a in ("rotated","baseline"))
    accepted=(result["aligned"]["count"]>=100 and improve>=6 and result["aligned"]["mean_cosine"]>=.25 and advantage>=.10)
    save(HERE/"phase-calibration.json",dict(seal=sha(HERE/"phase-seal.json"),sources=rows,pooled=result,
         speakers_improving_over_both=int(improve),pooled_advantage=float(advantage),qualified=bool(accepted)))

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("action",choices=("freeze","score"));args=p.parse_args()
    (freeze if args.action=="freeze" else score)()
