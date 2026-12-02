"""Compare a fixed TCX residual-coordinate correction on the open music controls and Nov27 IQ."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np
from sklearn.linear_model import Ridge

from bounds import HERE, ROOT, REGISTRATION, digest, project, public_tables
from observe import BEGIN, KNOWN, ORIGINAL, load

sys.path.insert(0,str(HERE.parent/"tcx-harmonic-carrier"))
from holdout import DONORS, fit_spectrum, model, prepare, stock_pcm, synthesize
from evaluate import lsd, reference, START, STOP


def evidence(w,m,c,tables):
    idx,box,_,_=project(w,m,c,tables)
    # Projection never produces a point quantizer index or LPC endpoint.
    return idx,np.column_stack([box.mean(axis=1),box[:,1]-box[:,0]])/1000


def baseline(bundle,x):
    ridge,used,low,high=bundle
    return np.clip(ridge.predict(x[:,used]),low,high)


def fit(pool,features,labels):
    bundle=fit_spectrum(pool)
    xx,yy=[],[]
    for s in pool:
        idx,values=features[s.name]
        base=baseline(bundle,s.features)[idx]
        delta=labels[s.name][idx]-base
        xx.append(values); yy.append(delta-delta.mean(axis=1,keepdims=True))
    return bundle,Ridge(alpha=1.).fit(np.concatenate(xx),np.concatenate(yy))


def predict(bundle, correction, w, c, x, ev, select):
    idx,values=ev
    base=baseline(bundle,x)
    delta=correction.predict(values)
    shuffle=delta.copy()
    rng=np.random.default_rng(2026120231)
    interior=np.isin(idx,select)
    for mode in np.unique(w[idx[interior],0]):
        rows=np.flatnonzero(interior & (w[idx,0]==mode))
        shuffle[rows]=delta[rng.permutation(rows)]
    signals={}
    runs=np.split(np.arange(len(c)),np.flatnonzero(np.diff(c)!=1)+1)
    for name,add in (("baseline",None),("ordered",delta),("within_mode_shuffle",shuffle)):
        bands=base.copy()
        if add is not None:
            bands[idx]=np.clip(base[idx]+add,bundle[2],bundle[3])
        wave=np.empty((len(c),640))
        for run in runs:
            wave[run]=synthesize(bands[run],c[run])
        signals[name]=np.clip(np.rint(wave[select]),-32768,32767).astype("<i2")
    return signals


def score(signals,pcm,prior):
    result={}
    for name,x in signals.items():
        loss,active=lsd(x,pcm)
        result[name]=dict(lsd_db=loss, active_frames=active, waveform_sha256=sha256(x.tobytes()).hexdigest())
    if result["baseline"]["waveform_sha256"]!=prior:
        raise ValueError("baseline no longer matches prior registered renderer")
    return result


def main(out, ready):
    if digest(HERE/"protocol.md")!=REGISTRATION:
        raise ValueError("registration differs")
    out.mkdir(parents=True,exist_ok=False)
    tables=public_tables(out)
    previous=json.loads((HERE.parent/"tcx-filter-envelope/result.json").read_bytes())
    with TemporaryDirectory(dir=out) as temp:
        pool=[prepare(n,f,model.BASELINE,Path(temp)/n) for n,f in DONORS]
        pcm={s.name:stock_pcm(s) for s in pool}
        labels={s.name:model.spectral_labels(pcm[s.name].ravel()) for s in pool}
        features={s.name:evidence(s.words,np.broadcast_to(KNOWN,s.words.shape),np.arange(len(s.words)),tables) for s in pool}
        folds={}
        for s in pool:
            c=np.arange(len(s.words))
            base,reg=fit([d for d in pool if d is not s],features,labels)
            y=predict(base,reg,s.words,c,s.features,features[s.name],c)
            folds[s.name]=score(y,pcm[s.name],previous["folds"][s.name]["arms"]["baseline"]["waveform_sha256"])
        base,reg=fit(pool,features,labels)
        receivers={}
        for ch,expected in ORIGINAL.items():
            path=ROOT/"work/dec01-iq/nov27-research"/("rf-"+ch)/"transport/direct-slots.npz"
            if digest(path)!=expected:
                raise ValueError("different native IQ")
            w,m,c=load(path)
            rows=m[:,KNOWN].all(axis=1)
            w,m,c=w[rows],m[rows],c[rows]
            select=np.flatnonzero((c>=BEGIN)&(c<BEGIN+600))
            if not np.array_equal(c[select],np.arange(BEGIN,BEGIN+600)) or np.any(np.diff(c)!=1):
                raise ValueError("this measurement requires consecutive context")
            x=model.acoustic_features(w,m)
            signals=predict(base,reg,w,c,x,evidence(w,m,c,tables),select)
            receivers[ch]=signals
        hashes={ch:{a:sha256(y.tobytes()).hexdigest() for a,y in arms.items()} for ch,arms in receivers.items()}
        (out/"frozen.json").write_text(json.dumps(hashes,indent=2)+"\n")
        if ready:
            print("FROZEN",digest(out/"frozen.json"),flush=True)
            for ch,arms in receivers.items():
                np.savez_compressed(out/(ch+".npz"),**arms)
    ids,classes,total,_,_,info=reference()
    if not np.array_equal(ids[START:STOP],np.arange(BEGIN,BEGIN+600)):
        raise ValueError("target start changed")
    air={ch:score(y,total.reshape(-1,640)[START:STOP],previous["receivers"][ch]["arms"]["baseline"]["waveform_sha256"])
         for ch,y in receivers.items()}
    all_rows=[*folds.values(),*air.values()]
    success=all(r["ordered"]["lsd_db"]<min(r["baseline"]["lsd_db"],r["within_mode_shuffle"]["lsd_db"]) for r in all_rows)
    with (out/"acoustic.json").open("x") as f:
        json.dump(dict(protocol_sha256=REGISTRATION,estimates_sha256=digest(out/"frozen.json"),public_holdouts=folds,
                  broadcast=air,reference=info,all_thresholds_met=success),f,indent=2,allow_nan=False)
        f.write("\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("out",type=Path);p.add_argument("--save-waveforms",action="store_true")
    a=p.parse_args(); main(a.out,a.save_waveforms)
