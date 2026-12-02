"""Render four independent phase seeds through the same signed station receiver."""
from hashlib import sha256
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
from scipy.io import wavfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from freeze_transfer import BUNDLE, ROOT, STATION, checked, digest, load, output, prep, rawhash, read, station_baseline
from freeze_station import adjusted, design
from kcbs_harmonic_speech import synthesize
from voiced import frequencies_from_words
AC=STATION.parents[3]
# The historical studies each name their unrelated numerical verifier "evaluate".
previous_evaluate=sys.modules.pop("evaluate",None)
try:
    coord=load("station_seed_carrier",AC/"coordinate-stable-speech/carrier.py")
finally:
    if previous_evaluate is not None:
        sys.modules["evaluate"]=previous_evaluate
SEEDS=(0,1,2,3)


def masked_source(name):
    snapshot=read(HERE.parents[1]/"forecasts.json",BUNDLE)["sources"][name]
    group=read(STATION/"held.json")["files"][name]
    base=snapshot["baseline"]
    return checked(ROOT/group["direct"]["path"],group["direct"]["sha256"]),snapshot["first"],checked(ROOT/base["path"],base["sha256"])


def raw_seeds(native,first,original,engine):
    _,bare=wavfile.read(original,mmap=True)
    count=bare.size//640
    coords,words=coord.shipped.observed(native)
    if bare.dtype!=np.int16 or not np.array_equal(coords,np.arange(count)+first):
        raise ValueError("Study expected a contiguous, fully observed native timeline")
    signals=[np.empty_like(bare) for _ in SEEDS]
    generator=np.random.PCG64
    for start in range(0,count,6000):
        stop=min(count,start+6000)
        left,right=max(0,start-50),min(count,stop+50)
        values=engine.acoustic(words[left:right])
        for j in SEEDS:
            # The stock [20261202, 0] stream restarts at each released synthesis chunk.
            def ordinal(_):
                return generator([20261202,j])
            with patch.object(np.random,"PCG64",ordinal):
                output=engine.waveform(values,0)
            signals[j][640*start:640*stop]=output[start-left:stop-left].ravel()
    if not np.array_equal(bare,signals[0]):
        raise ValueError(f"Released PCM differs on {np.count_nonzero(bare!=signals[0])} samples")
    return signals,words


def rms(x):
    return np.sqrt(np.dot(x,x)/len(x))


def mix_final(waves,mode,pitch):
    keys=[f"seed{j}" for j in SEEDS]
    # Work in float64 only after each branch has produced its own signed station PCM.
    unit={k:w.astype(float) for k,w in zip(keys,waves)}
    active=waves[0].reshape(-1,640).any(axis=1)
    pre_mask_nonzero={k:int(v.reshape(-1,640)[~active].any(axis=1).sum()) for k,v in unit.items()}
    for k in keys:
        unit[k].reshape(-1,640)[~active]=0
    initial_rms={k:float(rms(v)) for k,v in unit.items()}
    for k in keys:
        unit[k]/=initial_rms[k]
    def coherent(a,b,c,d):
        return ((a+b)+(c+d))*.25
    if not np.array_equal(coherent(*[unit["seed0"]]*4),unit["seed0"]):
        raise ValueError("Duplicate seed identity failed")
    unit["mean"]=coherent(*(unit[k] for k in keys))
    contrast=unit["mean"].reshape(-1,640)-unit["seed0"].reshape(-1,640)
    rotated=np.zeros_like(contrast)
    groups=2*mode.astype(int)+pitch
    for g in np.unique(groups[active]):
        which=np.flatnonzero(active&(groups==g))
        rotated[which]=contrast[np.roll(which,len(which)//2)]
    unit["shuffled"]=unit["seed0"]+rotated.ravel()
    diag={}
    for label,mask in (("pitched",active&pitch),("other",active&~pitch)):
        if not mask.any():
            continue
        arrays=[unit[k].reshape(-1,640)[mask].ravel() for k in keys]
        energy=np.mean([np.dot(v,v) for v in arrays])
        average=unit["mean"].reshape(-1,640)[mask].ravel()
        rho=np.corrcoef(arrays)[np.triu_indices(4,k=1)]
        diag[label]=dict(words=int(mask.sum()),mean_pairwise_correlation=float(rho.mean()),
                         mean_power_fraction=float(np.dot(average,average)/energy))
    target=min([initial_rms['seed0']]+[31455.*rms(v)/np.max(abs(v)) for v in unit.values()])
    final={}
    meta={}
    for k,v in unit.items():
        gain=target/rms(v)
        result=np.rint(v*gain).astype('<i2')
        health=dict(pcm=rawhash(result),peak=int(np.abs(result.astype(np.int32)).max()),
                    filled_silent_words=int(result.reshape(-1,640)[~active].any(axis=1).sum()),
                    rms_dbfs=float(20*np.log10(rms(result.astype(float))/32768)))
        if health["peak"]>31456 or health["filled_silent_words"] or abs(health["rms_dbfs"]-20*np.log10(target/32768))>.05:
            raise ValueError(f"Common level or missing-word constraint failed on {k}: {health} target={target}")
        final[k]=result
        meta[k]=health
    return final,dict(coherent_energy=diag,prelevel_seed_rms=initial_rms,common_rms=target,
                      original_silent_words=int((~active).sum()),nonzero_station_words_before_mask=pre_mask_nonzero,arms=meta)


def render(native,first,released,final_hash,folder):
    with TemporaryDirectory(dir=folder) as instance:
        tmp=Path(instance)
        engine=coord.Engine()
        raws,words=raw_seeds(native,first,released,engine)
        cols=np.broadcast_to(coord.receiver.DIRECT,words.shape)
        local=tmp/"words.npz"
        np.savez(local,words=words,observed=cols,coords=np.arange(len(words))+first)
        origin,hz=frequencies_from_words(local)
        reference=np.isfinite(hz)&raws[0].reshape(-1,640).any(axis=1)
        if origin!=first:
            raise ValueError("Harmonic origin changed")
        final=[]; raw_ids=[]; audit=[]
        for j,pcm in enumerate(raws):
            eligible=np.isfinite(hz)&pcm.reshape(-1,640).any(axis=1)
            if not np.array_equal(eligible,reference):
                raise ValueError("Seed changed the eligible harmonic runs")
            source=tmp/"seed.wav"; target=tmp/"harmonic.wav"
            wavfile.write(source,32000,pcm)
            raw_ids.append(rawhash(pcm))
            h=synthesize(source,target,hz,first,tmp/"pitch.raw")
            if not h["harmonic_words"]==int(reference.sum()):
                raise ValueError("Pitch count changed")
            x,active,pitch,_,base=design(target,native,first)
            signed,health=adjusted(x,active,pitch,base,"received")
            del x,active,pitch,base
            if health["rails"] or health["filled_silent_words"]:
                raise ValueError("Seed station branch overflow or missing word")
            if j==0 and rawhash(signed)!=final_hash:
                raise ValueError("Finished station seed zero differs from a priori forecast")
            audit.append(dict(harmonic_gain=h['gain'],station_gain=health['gain'],station_peak=health['peak'],
                              station_pcm=rawhash(signed)))
            final.append(signed)
        waves,receipt=mix_final(final,words[:,0]>>3,reference)
        receipt.update(native=digest(native),first_native_word=first,pitch_schedule_sha256=sha256(hz.tobytes()).hexdigest(),
                eligible_mask_sha256=sha256(reference.tobytes()).hexdigest(),harmonic_words=int(reference.sum()),
                released=raw_ids,station_branches=audit,ordinary_seed_zero_exact=True)
        return waves,receipt
