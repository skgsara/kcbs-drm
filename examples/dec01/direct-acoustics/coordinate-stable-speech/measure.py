"""Verify independently frozen same-IQ estimates, then score registered reference intervals."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from pystoi import stoi
import soundfile as sf
from threadpoolctl import threadpool_limits

from freeze import BASE, HERE, NAMES, PROTO, ROOT, WORK, checked, digest, read, save
sys.path.insert(0, str(HERE.parent/"simulcast-validation/extended"))
from check_pcm import waveform_quality


def wave(path, pin):
    values, rate = sf.read(checked(path, pin), dtype="int16")
    if rate != 32000 or values.ndim != 1:
        raise ValueError("Unexpected acoustic clock")
    return values


def quality(stock, y, seed):
    np.random.seed(seed)
    a, b = stock.astype(float), y.astype(float)
    return dict(estoi=float(stoi(a,b,32000,extended=True)),
                level_db=float(10*np.log10(np.mean(b**2)/np.mean(a**2))),
                rail_samples=int(np.count_nonzero(np.abs(y.astype(np.int32))>=32767)), samples=len(y))


def peer_baseline(folder, ids):
    pin = read(folder/"estimated-speech/report.json")
    result, seen = np.empty((len(ids),640),"<i2"), np.zeros(len(ids), bool)
    for entry in pin["files"]:
        start = 20*entry["first_native_tick"] + entry["first_slot"]
        audio = checked(folder/"estimated-speech"/entry["file"], entry["sha256"])
        with sf.SoundFile(audio) as f:
            for first, n in entry["received_ranges"]:
                a = int(np.searchsorted(ids, start+first))
                b = int(np.searchsorted(ids, start+first+n))
                if a == b: continue
                np.testing.assert_array_equal(ids[a:b], np.arange(ids[a], ids[a]+b-a))
                f.seek(640*int(ids[a]-start))
                result[a:b] = f.read(640*(b-a),dtype="int16").reshape(-1,640)
                seen[a:b] = True
    if not seen.all(): raise ValueError("Unrepresented original samples")
    return result


def interior(ids):
    ok = np.zeros(len(ids), bool)
    for run in np.split(np.arange(len(ids)), np.flatnonzero(np.diff(ids)!=1)+1):
        if len(run) > 100:
            ok[run[50:-50]] = True
    return ok


def metrics(x,y):
    dx,dy=x.astype(float).ravel(),y.astype(float).ravel()
    return dict(words=len(x), samples=dx.size, identical_words=int((x==y).all(1).sum()),
                identical_samples=int((x==y).sum()), correlation=float(np.corrcoef(dx,dy)[0,1]),
                rms_difference=float(np.sqrt(np.mean((dx-dy)**2))), max_difference=int(np.max(np.abs(dx-dy))))


def peers():
    data={}
    for name,folder in [("member","nov28-3205-long"),("peer","edogawa-6140")]:
        with np.load(WORK/name/"forecast.npz") as z: data[name]={k:z[k] for k in z.files}
        np.testing.assert_array_equal(peer_baseline(BASE/folder/"receiver",data[name]["coords"]),data[name]["original"])
    x,y = data["member"],data["peer"]
    shared,i,j=np.intersect1d(x["coords"],y["coords"],assume_unique=True,return_indices=True)
    keep=interior(shared)
    if len(shared)!=6319 or keep.sum()!=3887: raise ValueError("Original paired coverage differs")
    shifted=np.intersect1d(shared[keep]+250,y["coords"][interior(y["coords"])])
    a=np.searchsorted(x["coords"],shifted-250);b=np.searchsorted(y["coords"],shifted)
    result={}
    for key in ("original","phase_only","stable"):
        result[key]=dict(all=metrics(x[key][i],y[key][j]),interior=metrics(x[key][i[keep]],y[key][j[keep]]),
                         shifted=metrics(x[key][a],y[key][b]))
    original=read(ROOT/"examples/receiver-control/long-broadcast/peer.json")["estimates"]["estimated_speech"]
    for key in ("all","interior"):
        if abs(original[key]["waveform_correlation"]-result["original"][key]["correlation"])>1e-12:
            raise ValueError("Published peer correlations differ")
    return result


def forecast(name):
    with np.load(WORK/name/"forecast.npz",allow_pickle=False) as z:
        if np.any(np.diff(z["coords"])!=1):
            raise ValueError("Discontinuous evaluation interval")
        return z["stable"].ravel()


def both(stock, baseline, stable, seed, expected):
    a,b = quality(stock,baseline,seed), quality(stock,stable,seed)
    if abs(a["estoi"]-expected)>1e-10: raise ValueError("Shipping eSTOI differs")
    return dict(baseline=a, stable=b, delta=b["estoi"]-a["estoi"])


def summary(rows):
    d=[r["delta"] for r in rows]
    return dict(observations=len(d), improved=int(np.sum(np.asarray(d)>0)),
                median_paired_delta=float(np.median(d)),
                median_baseline=float(np.median([r["baseline"]["estoi"] for r in rows])),
                median_stable=float(np.median([r["stable"]["estoi"] for r in rows])))


def score():
    seal=read(WORK/"seal.json")
    if seal["protocol_sha256"]!=PROTO or set(seal["sources"])!=set(NAMES):
        raise ValueError("Incomplete seal")
    for n,r in seal["sources"].items(): checked(WORK/n/"forecast.npz", r["forecast_sha256"])
    paired=peers()
    seoul,kss,radio={},{},{}
    fresh=read(HERE.parent/"waveform-speech-objective/level-calibration/fresh-eight.json")
    decoder=checked(ROOT/"work/evs_gcc_independent/EVS_dec","e07384175dad995379fb738a79e949cd2d25b002f65ad0fa6bda6b8f7a1f0184")
    with TemporaryDirectory() as tmp:
        for r in fresh["sources"]:
            n=r["source"]; arm=r["arms"]["waveform"]
            stream=checked(BASE/"speaker-diversity/holdouts"/n/"speech.192",r["reference_stream_sha256"])
            output=Path(tmp)/(n+".pcm")
            subprocess.run([decoder,"-q","32",stream,output],check=True,capture_output=True)
            stock=np.fromfile(checked(output,r["reference_pcm_s16le_sha256"]),"<i2")
            baseline=wave(BASE/"waveform-speech-objective/level-calibration/fresh-eight"/n/"waveform.wav",arm["wav_sha256"])
            seoul[n]=both(stock,baseline,forecast(n),r["estoi_seed"],arm["pcm16_estoi"])
    folder=BASE/"kss-readback-labelled"
    info=read(HERE.parent/"kss-readback/rf.json")["files"]
    stok=wave(folder/info["stock"]["path"], info["stock"]["sha256"])
    base=wave(folder/info["waveform"]["path"], info["waveform"]["sha256"])
    stable=forecast("kss")
    ledger=read(HERE.parent/"kss-readback/scores.json")
    for i,r in enumerate(ledger["utterances"]):
        s=slice(r["start_sample"],r["end_source_sample"])
        kss[r["filename"]]=both(stok[s],base[s],stable[s],20261202+i,r["arms"]["waveform"]["estoi_vs_stock"])
    prev=read(ROOT/"examples/receiver-control/estimated-speech/waveform-scores.json")
    folder=BASE/"simulcast-validation"
    base=wave(folder/"receiver-waveform/estimated-speech/estimate-001.wav",prev["wav_sha256"])
    am,sr=sf.read(checked(folder/"comparison/6100.wav",prev["am_sha256"]))
    if sr!=12000:raise ValueError("AM rate")
    stable=forecast("nov28")
    for r in prev["intervals"]:
        if not r["primary"]: continue
        a,b=r["seconds"]
        arms={key:waveform_quality(y[a*32000:b*32000],am,a*50,0,-326) for key,y in [("baseline",base),("stable",stable)]}
        if abs(arms["baseline"]["fixed"]-r["fixed_estoi"])>1e-10 or abs(arms["baseline"]["shifted"]-r["shifted_estoi"])>1e-10:
            raise ValueError("Published AM scores differ")
        for name,pcm in (("baseline",base),("stable",stable)):
            portion=pcm[a*32000:b*32000]
            arms[name]["rail_samples"]=int(np.count_nonzero(np.abs(portion.astype(np.int32))>=32767))
            arms[name]["samples"]=len(portion)
        arms["delta"]=arms["stable"]["fixed"]-arms["baseline"]["fixed"]
        radio[f"{a}-{b}"]=arms
    rail={}
    for n in NAMES:
        with np.load(WORK/n/"forecast.npz") as z: y=z["stable"]
        count=int(np.count_nonzero(np.abs(y.astype(np.int32))>=32767))
        rail[n]=dict(samples=y.size, rails=count, fraction=count/y.size)
    summary_s, summary_k = summary(list(seoul.values())),summary(list(kss.values()))
    gates=dict(identical_interiors=paired["stable"]["interior"]["identical_words"]==3887,
               seoul=summary_s["median_paired_delta"]>=-.005,kss=summary_k["median_paired_delta"]>=-.005,
               both_am=all(r["delta"]>=-.005 for r in radio.values()),
               positive_timing=all(r["stable"]["fixed"]>r["stable"]["shifted"] for r in radio.values()),
               within_six_db=all(abs(r["stable"]["level_db"])<=6 for r in seoul.values()),
               whole_wave_clipping=all(r["fraction"]<.01 for r in rail.values()))
    spans = {**seoul, **kss, **radio}
    rail_spans = {n:{arm:r[arm]["rail_samples"]/r[arm]["samples"] for arm in ("baseline","stable")}
                  for n,r in spans.items() if any(r[arm]["rail_samples"]/r[arm]["samples"]>=.01 for arm in ("baseline","stable"))}
    return dict(protocol_sha256=PROTO, seal_sha256=digest(WORK/"seal.json"), peer=paired, seoul_summary=summary_s,
                kss_summary=summary_k, radio=radio, seoul=seoul, kss=kss, rail=rail, gates=gates, passes_whole_waveform_screen=all(gates.values()),
                scored_spans_at_or_above_one_percent_rails=rail_spans,
                passes_with_per_span_rail_guard=all(gates.values()) and not any(r["stable"]>=.01 for r in rail_spans.values()))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("out",type=Path);a=p.parse_args()
    with threadpool_limits(limits=1):save(a.out,score())
