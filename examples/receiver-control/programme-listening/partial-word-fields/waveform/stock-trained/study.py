"""Train and test fixed complete-stock responses for actual sparse broadcast masks."""
import argparse
from hashlib import sha256
from pathlib import Path
import sys

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parents[1])]
from gaps import ROOT, digest, read, save
from predict import carriers
from score import metrics

WORK = ROOT / "work/dec02-spectrum"
OUT = WORK / "partial-stock-trained"
EARLIER = HERE.parent / "stock-control"
ESTIMATOR = ROOT / "examples/dec01/direct-acoustics/voiced-pitch/broadcast-prosody/envelope-diagnostic/estimator"
PROTOCOL = "965c41f58e8fe353bbf981df9cf1edbb65bf65b30bee55c6fb9bfec477de5d2c"
STUDIO = "9910ea48d696ed9a50f259b5cdac9ddd20d2a132798742b054f65bbd721bc265"
REGISTRY = "e3a5e553fb755e580123020a759cdddfd770008f088cde5ac1b16d2645201eb7"
HELD = "531f8e83381b1a6e88d0f11e0ae5dee2df5040730198e1fef9458a3687092c8e"
COHORTS = {"kss":"kss-readback-labelled", "fleurs":"korean-readback/bandwidth-control"}


def checked(path, pin):
    if digest(path) != pin:
        raise ValueError(f"Unexpected file digest for {path}")
    return path


def registered(pin, name):
    return read(checked(ESTIMATOR / name, pin))


def direct(info, n):
    rec = info["direct"]
    with np.load(checked(ROOT/rec["path"],rec["sha256"]),allow_pickle=False) as data:
        coords = (20*data["ticks"][:,None] + np.arange(20)).ravel()
        words, mask = (data[k].reshape(-1,33) for k in ("direct_octets","direct_octet_mask"))
    first = info["first"]
    use = (coords >= first) & (coords < first+n)
    assert np.array_equal(coords[use],first+np.arange(n))
    return words[use], mask[use]


def geometry():
    seal = read(checked(EARLIER/"seal.json",REGISTRY))
    rows = seal["cohorts"]["kss"]["geometry"]
    return [(r["mode"],r["columns"]) for r in rows], seal


def fit():
    shapes,_ = geometry()
    corpus = registered(STUDIO,"studio.json")["sources"]
    assert sorted(corpus) == [f"s{x:02d}" for x in range(5,41,5)]
    voices = {}
    for name,entry in corpus.items():
        n = entry["words"]
        w, mask = direct(entry,n)
        stock = entry["stock"]
        wave, sr = sf.read(checked(ROOT/stock["path"],stock["sha256"]),dtype="int16")
        assert sr == 32000 and wave.size == n*640
        assert sha256(wave.astype("<i2").tobytes()).hexdigest() == entry["stock_pcm_s16le_sha256"]
        voices[name] = (w,mask,wave.reshape(n,640))
    weights, counts = {}, []
    for geom,(mode,columns) in enumerate(shapes):
        indices = {name:np.flatnonzero((w[:,0]&252 == mode) & (m.sum(1)==22)) for name,(w,m,_) in voices.items()}
        count = min(512,min(map(len,indices.values())))
        assert count >= 1
        mask = np.zeros(33,dtype=bool)
        mask[columns] = True
        gram = np.zeros((321,3,3),dtype=complex)
        rhs = np.zeros((321,3,2),dtype=complex)
        active = {}
        for name,(w,m,y) in voices.items():
            ids = indices[name][np.linspace(0,len(indices[name])-1,count).astype(int)]
            assert np.all(m[ids][:,columns])
            x = carriers(np.where(mask,w[ids],0),np.broadcast_to(mask,(count,33)))
            active[name] = int(np.any(x != 0,axis=(1,2)).sum())
            x = np.fft.rfft(x,axis=1)
            target = np.fft.rfft(y[ids].astype(float),axis=1)
            gram += np.einsum("nfk,nfl->fkl",x.conj(),x)
            rhs += np.einsum("nfk,nfa->fka",x.conj(),np.stack([target,np.roll(target,count//2,axis=0)],axis=2))
        n = count*len(voices)
        gram, rhs = gram/n, rhs/n
        scale = np.sqrt(np.maximum(gram.diagonal(axis1=1,axis2=2).real,0))
        good = scale > scale.max(axis=0,keepdims=True)*1e-10
        inv = np.divide(1.,scale,out=np.zeros_like(scale),where=good)
        gram *= inv[:,:,None]*inv[:,None,:]
        rhs *= inv[:,:,None]
        h = np.linalg.solve(gram + .1*np.eye(3)[None],rhs)*inv[:,:,None]
        weights[f"h{geom}"] = h
        counts.append(dict(mode=mode,columns=columns,selected_per_voice=count,active=active,available={k:len(v) for k,v in indices.items()}))
    path = HERE/"weights.npz"
    np.savez_compressed(path,**weights)
    save(HERE/"fit.json",dict(model=digest(path),protocol=PROTOCOL,studio=STUDIO,code=digest(Path(__file__)),
                             fields=digest(HERE.parent/"predict.py"),geometries=counts))


def forecast():
    fit_seal = read(HERE/"fit.json")
    assert fit_seal["code"] == digest(Path(__file__))
    shapes, registry = geometry()
    held = registered(HELD,"forecasts.json")["files"]
    arrays,ledger = {},{}
    OUT.mkdir(exist_ok=True)
    with np.load(checked(HERE/"weights.npz",fit_seal["model"]),allow_pickle=False) as weights, np.load(checked(WORK/"partial-stock-controls/forecasts.npz",registry["forecasts"]),allow_pickle=False) as prior:
        for name in COHORTS:
            n = held[name]["words"]
            w,m = direct(held[name],n)
            ids = prior[name+"_indices"]
            active = prior[name+"_features"]
            mode_registry = prior[name+"_mode"]
            shape_registry = prior[name+"_geometry"]
            assert np.unique(ids).size == len(ids) == 1280
            waves = np.zeros((len(ids),640,2),dtype="<i2")
            seen = np.zeros(len(ids),bool)
            mode_count = {}
            rows = []
            for i,(mode,columns) in enumerate(shapes):
                within = mode_count.get(mode,0)
                take = np.flatnonzero((mode_registry==mode) & (shape_registry==within))
                mode_count[mode] = within+1
                selected = ids[take]
                assert len(take) and not seen[take].any() and np.all(m[selected][:,columns]) and np.all(w[selected,0]&252 == mode)
                seen[take] = True
                mask = np.zeros(33,bool)
                mask[columns] = True
                x = carriers(np.where(mask,w[selected],0),np.broadcast_to(mask,(len(take),33)))
                physical = np.any(x != 0,axis=(1,2))
                assert np.array_equal(physical,active[take])
                y = np.fft.irfft(np.einsum("nfk,fka->nfa",np.fft.rfft(x,axis=1),weights[f"h{i}"]),axis=1)
                assert np.all(np.isfinite(y)) and not y[~physical].any()
                rails = np.sum(np.abs(y)>=32767.5,axis=(0,1))
                peak = np.max(np.abs(y),axis=(0,1))
                waves[take] = np.clip(np.rint(y),-32767,32767).astype("<i2")
                rows.append(dict(mode=mode,geometry=within,columns=columns,words=len(take),active=int(physical.sum()),
                                 preconversion_rails=rails.tolist(),absolute_peak=peak.tolist()))
            assert seen.all() and not waves[~active].any()
            arrays.update({name+"_indices":ids,name+"_active":active,name+"_waves":waves,
                           name+"_modes":mode_registry,name+"_masks":shape_registry})
            ledger[name] = dict(direct=held[name]["direct"],geometry=rows)
    path = OUT/"forecasts.npz"
    np.savez_compressed(path,**arrays)
    save(HERE/"seal.json",dict(protocol=PROTOCOL,fit=digest(HERE/"fit.json"),registry=REGISTRY,
                              code=digest(Path(__file__)),forecasts=digest(path),sources=ledger))


def score():
    seal = read(HERE/"seal.json")
    assert seal["code"] == digest(Path(__file__))
    result = {}
    with np.load(checked(OUT/"forecasts.npz",seal["forecasts"]),allow_pickle=False) as z:
        for name,location in COHORTS.items():
            folder = WORK/location
            frozen = read(folder/"frozen.json")
            rec = frozen["files"]["stock"]
            truth,sr = sf.read(checked(folder/rec["path"],rec["sha256"]),dtype="int16")
            assert sr==32000 and len(truth)==frozen["samples"]
            truth = truth.reshape(-1,640).astype(float)
            ids,active,x,modes,masks = (z[name+"_"+k] for k in ("indices","active","waves","modes","masks"))
            arms = {"model":x[:,:,0].astype(float),"shuffled":x[:,:,1].astype(float),"inverted":-x[:,:,0].astype(float)}
            scores = {}
            for arm,wave in arms.items():
                scores[arm] = {}
                for shift in (0,-1,1):
                    y = truth[ids+shift]
                    scores[arm][str(shift)] = dict(all_words=metrics(wave,y),active=metrics(wave[active],y[active]))
            geom = []
            for row in seal["sources"][name]["geometry"]:
                use = active & (modes==row["mode"]) & (masks==row["geometry"])
                geom.append(dict(mode=row["mode"],geometry=row["geometry"],active_words=int(use.sum()),
                                 forecast=metrics(arms["model"][use],truth[ids[use]])))
            err = lambda arm,clock:scores[arm][str(clock)]["active"]["squared_error_over_silence"]
            mse = err("model",0)
            rails = sum(r["preconversion_rails"][0] for r in seal["sources"][name]["geometry"])
            passed = bool(active.sum()>=32 and not rails and mse<=.95 and mse<min(err("model",-1),err("model",1),err("shuffled",0),err("inverted",0)))
            result[name] = dict(iq=frozen["iq_sha256"],stock=rec["sha256"],passed=passed,geometry=geom,scores=scores)
            print(name, active.sum(), mse, err("shuffled",0), err("inverted",0), err("model",-1), err("model",1), passed)
    save(HERE/"results.json",dict(seal=digest(HERE/"seal.json"),results=result))


if __name__ == "__main__":
    checked(HERE/"protocol.md",PROTOCOL)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage",choices=["fit","forecast","score"])
    stages = {"fit": fit, "forecast": forecast, "score": score}
    stages[parser.parse_args().stage]()
