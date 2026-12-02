"""Measure speech-band envelope modulation unique to the received excitation fields."""
from pathlib import Path
import sys

import numpy as np
from scipy.io import wavfile

HERE = Path(__file__).resolve().parent
PRIOR = HERE.parent / "estimator"
sys.path.insert(0, str(PRIOR))
from estimate import levels, observation, powers, waveform
from diagnose import taper
from forecast import ROOT, WORK, checked, read, save, sha
from evs_direct_acoustics import scaled_innovation_energy
from evs_direct_fec import generic_fec_class
from evs_direct_gain_bounds import joint_gain_bounds

OUT = WORK / "conditional-excitation-modulation"
RATES = np.fft.rfftfreq(128, .01)
GROUPS = tuple((RATES >= a) & (RATES < b) for a, b in ((2,4),(4,8),(8,16)))
TAPER = np.sin(np.pi * (np.arange(128)+.5) / 128)

def trace(words, masks):
    g = joint_gain_bounds(words, masks)
    _, db = scaled_innovation_energy(words, masks)
    fec = generic_fec_class(words, masks)
    numeric = []
    # A 100 Hz point uses the two 5 ms gain entries in their original order.
    for x in (g.pitch_mean, np.log(np.maximum(g.correction_mean, 1e-10)),
              g.pitch_max - g.pitch_min, np.log(np.maximum(g.correction_max, 1e-10)) -
              np.log(np.maximum(g.correction_min, 1e-10)), g.visible_bits / 6):
        q = x.reshape(-1,2)
        valid = np.isfinite(q)
        mean = np.sum(np.where(valid,q,0),axis=1) / np.maximum(1,valid.sum(1))
        mean[~valid.any(1)] = np.nan
        numeric.append(mean)
    numeric.append(np.repeat(db,2))
    fields = np.column_stack(numeric)
    flags = np.repeat((fec[:,None] == np.arange(4)).astype(float),2,axis=0)
    fields = np.column_stack((fields, flags))
    return np.vstack((fields,fields[-1:]))

def example(baseline, direct, first, target=None):
    rate, x = wavfile.read(checked(ROOT/baseline["path"], baseline["sha256"]), mmap=True)
    assert rate == 32000 and x.dtype == np.int16
    n = len(x)//640
    w,m,_ = observation(checked(ROOT/direct["path"],direct["sha256"]),first,n)
    f = trace(w,m)
    env = levels(powers(x))
    live = x.reshape(-1,640).any(1)
    assert not np.any(live & ~m.any(1))
    if target is None:
        return x, env, f, live
    rate, ref = wavfile.read(checked(ROOT/target["path"],target["sha256"]), mmap=True)
    assert rate==32000 and ref.shape==x.shape
    return env,f,levels(powers(ref))-env

def norm(f, mean, sd):
    ok = np.isfinite(f)
    return np.column_stack((np.where(ok, (f-mean)/sd, 0), ok.astype(float)))

def spectrum(x):
    tail = (-len(x))%64
    padded = np.pad(x,((64,64+tail),(0,0)),mode="edge")
    for i in range(0,len(padded)-127,64):
        segment=padded[i:i+128]
        yield i,np.fft.rfft(TAPER[:,None]*(segment-segment.mean(0)),axis=0)

def ridge(x,y):
    gram=x.conj().T @ x
    penalty=.1 * gram.trace().real/len(gram)
    return np.linalg.solve(gram+np.eye(len(gram))*max(penalty,1e-12),x.conj().T@y)

def fit(examples):
    joined=np.concatenate([f for _,f,_ in examples])
    mean=np.nanmean(joined,axis=0)
    sd=np.maximum(np.nanstd(joined,axis=0),1e-6)
    envs=np.concatenate([e for e,_,_ in examples])
    scale=np.maximum(envs.std(0),1.)
    eeg=[[] for _ in GROUPS]
    ffg=[[] for _ in GROUPS]
    yyg=[[] for _ in GROUPS]
    for e,f,y in examples:
        for (_,ex),(_,fx),(_,yx) in zip(spectrum(e/scale),spectrum(norm(f,mean,sd)),spectrum(y),strict=True):
            for j,mask in enumerate(GROUPS):
                eeg[j].append(ex[mask])
                ffg[j].append(fx[mask])
                yyg[j].append(yx[mask])
    carrier,phys=[],[]
    for er,fr,yr in zip(eeg,ffg,yyg,strict=True):
        e,f,y=map(np.concatenate,(er,fr,yr))
        project=ridge(e,f)
        carrier.append(project)
        phys.append(ridge(f-e@project, y-e@ridge(e,y)))
    return dict(mean=mean,sd=sd,scale=scale,project=np.array(carrier),weight=np.array(phys))

def gains(e, f, model):
    size=len(e)
    out=np.zeros((size+256,e.shape[1]))
    overlap=np.zeros(len(out))
    for (i,ex),(_,fx) in zip(spectrum(e/model['scale']),spectrum(norm(f,model['mean'],model['sd'])),strict=True):
        residual=np.zeros_like(ex)
        for j,select in enumerate(GROUPS):
            residual[select]=(fx[select]-ex[select]@model['project'][j])@model['weight'][j]
        out[i:i+128]+=np.fft.irfft(residual,n=128,axis=0)*TAPER[:,None]
        overlap[i:i+128]+=TAPER*TAPER
    return np.clip(.5*out[64:64+size]/overlap[64:64+size,None],-6,6)

def predict(env, fields, live, model):
    profile=np.zeros_like(env)
    for a,b in np.flatnonzero(np.diff(np.r_[False,live,False])).reshape(-1,2):
        sl=slice(2*a,2*b+1)
        profile[sl]=gains(env[sl],fields[sl],model)
    active=np.r_[np.repeat(live,2),live[-1]]
    profile[~active]=0
    return profile,active

def main():
    OUT.mkdir(exist_ok=True,parents=True)
    studio=read(PRIOR/"studio.json")["sources"]
    examples=[]
    for record in studio.values():
        examples.append(example(record["carrier"],record["direct"],record["first"],record["stock"]))
    model=fit(examples)
    np.savez_compressed(HERE/"model.npz",**model)
    first=next(iter(studio.values()))
    _,env,f,live=example(first["carrier"],first["direct"],first["first"])
    test,active=predict(env,f,live,model)
    shifted,_=predict(env,np.roll(f,len(f)//2,axis=0),live,model)
    delta=float(np.mean(abs((shifted-test)[active])))
    assert delta > 0
    inputs=read(PRIOR/"forecasts.json")["files"]
    files={}
    for name,row in inputs.items():
        x,env,f,live=example(row["baseline"],row["direct"],row["first"])
        profile,active=predict(env,f,live,model)
        rotate=profile.copy()
        rotate[active]=np.roll(rotate[active],active.sum()//2,axis=0)
        item=dict(baseline=row["baseline"],direct=row["direct"],first=row["first"],
                  measured_words=int(live.sum()),active_hops=int(active.sum()),arms={})
        for label,adjust in (("received",profile),("rotated",rotate)):
            signed,health=waveform(x,adjust,active)
            path=OUT/f"{name}-{label}.wav"
            wavfile.write(path,32000,signed)
            item["arms"][label]=dict(path=str(path.relative_to(ROOT)),sha256=sha(path),**health)
        files[name]=item
    save(HERE/"forecasts.json",dict(code=sha(HERE/"forecast_fields.py"),protocol=sha(HERE/"protocol.md"),
         studio=sha(PRIOR/"studio.json"),model=sha(HERE/"model.npz"),baseline=sha(PRIOR/"forecasts.json"),
         authored_field_shift_mean_gain_change_db=delta,files=files))

if __name__=="__main__":
    main()

