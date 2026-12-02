"""Evaluate the sealed single-IQ periods on fixed independent audio clocks."""
from importlib.util import module_from_spec, spec_from_file_location
from math import gcd
from pathlib import Path

import numpy as np
from scipy.ndimage import median_filter
from scipy.signal import firwin2, oaconvolve, resample_poly, welch
import soundfile as sf

from seal import HERE, ROOT, WORK, PROTO, read, save, sha

RATE = 12800
AC = ROOT/"examples/dec01/direct-acoustics"
spec = spec_from_file_location("evs_yin_control", AC/"voiced-pitch/check.py")
yin = module_from_spec(spec)
spec.loader.exec_module(yin)
DISPLACEMENTS = (-20, -5, 0, 5, 20)


def audio(path, pin):
    assert sha(path) == pin
    with sf.SoundFile(path) as source:
        fs = source.samplerate
        data = source.read(always_2d=True).mean(axis=1)
    d = gcd(RATE, fs)
    return resample_poly(data, RATE//d, fs//d)


def whiten(data):
    # Median spectrum on one-second Hann frames. Suppress stationary narrow
    # peaks relative to their local background while preserving sample time.
    f, p = welch(data, fs=RATE, nperseg=RATE, noverlap=0, average="median")
    db = 10*np.log10(np.maximum(p, 1e-24))
    excess = np.maximum(db - median_filter(db, size=41) - 6., 0.)
    coeff = firwin2(8193, f, 10**(-excess/20), fs=RATE)
    return oaconvolve(data, coeff, mode="same")


def f0(samples, times):
    starts = np.rint(times * RATE).astype(np.int64)-256
    if starts.min() < 0 or starts.max()+512 > len(samples):
        raise ValueError("Pitch observation outside the reference")
    windows = np.lib.stride_tricks.sliding_window_view(samples, 512)
    hz = RATE/yin.measure_period(windows[starts])
    return np.where((hz >= 65) & (hz <= 400), hz, np.nan)


def references(data, clock, times, offsets):
    result = {}
    for method, samples in (("raw", data), ("whitened", whiten(data))):
        anchors = np.vstack([times+clock+i for i in offsets])
        points, index = np.unique(anchors.ravel(), return_inverse=True)
        found = f0(samples, points)[index].reshape(anchors.shape)
        result[method] = {i: row for i, row in zip(offsets, found, strict=True)}
    return result


def counts(ref, target, use):
    good = np.isfinite(ref) & use
    hits = abs(1200*np.log2(ref/target)) <= 100
    n = int(use.sum())
    return dict(eligible=n, measured=int(good.sum()), hits=int((hits & good).sum()),
                all_rate=float(hits[use].mean()), measured_rate=float(hits[good].mean()) if good.any() else None), hits


def compare(refs, hz, times, midpoint, positive_control=False):
    true = refs.pop("0")
    models = {"ordered": (true, hz), **{k:(v, hz) for k,v in refs.items()},
              "rotated_received":(true,np.roll(hz, len(hz)//2))}
    regions = (np.ones(len(times),bool), times < midpoint, times >= midpoint)
    result = {}
    binary = {}
    for name,(ref, target) in models.items():
        full, binary[name] = counts(ref, target, regions[0])
        result[name] = {**full, "halves":[counts(ref, target, mask)[0] for mask in regions[1:]]}
    strongest = max((key for key in result if key!="ordered"),key=lambda k:result[k]["hits"])
    observed = result["ordered"]
    delta = binary["ordered"].astype(int) - binary[strongest].astype(int)
    blocks = np.floor(times/10).astype(int)
    nb = int(np.ceil((2*midpoint)/10)) if not positive_control else int(blocks.max()+1)
    weights = np.bincount(blocks,minlength=nb)
    sums = np.bincount(blocks,weights=delta,minlength=nb)
    ix = np.random.default_rng(32051115).integers(0,nb,(5000,nb))
    total = weights[ix].sum(1)
    boot = sums[ix].sum(1)[total>0]/total[total>0]
    ci = np.quantile(boot,[.025,.975]).tolist()
    if positive_control:
        passed = observed["measured"] >= 25 and delta.sum()>0
    else:
        passed = (observed["measured"] >= 75 and (observed["measured_rate"] or 0) >= .25
                  and delta.mean() >= .05 and min(delta[r].sum() for r in regions[1:]) > 0 and ci[0] > 0)
    return dict(scores=result,strongest_control=strongest,all_rate_difference=float(delta.mean()),
                paired_10s_95ci=ci,passes=bool(passed))


def main():
    seal = read(HERE/"queries.json")
    assert seal["protocol"] == sha(HERE/"protocol.md") == PROTO
    assert seal["archive"] == sha(HERE/"queries.npz") and seal["code"] == sha(HERE/"seal.py")
    with np.load(HERE/"queries.npz", allow_pickle=False) as z:
        data = {k:z[k] for k in z.files}
    synth = {}
    t = np.arange(2*RATE)/RATE
    for f in (90,140,220,330):
        signal = np.sin(2*np.pi*f*t) + .65*np.sin(4*np.pi*f*t)
        values = f0(signal,np.arange(.1,1.9,.02))
        err = 1200*np.abs(np.log2(values/f))
        assert np.all(err<25)
        synth[str(f)] = float(err.max())
    assert np.isnan(f0(np.zeros(len(t)),np.array([1.]))).all()
    am = WORK/"simulcast-validation/comparison/6100.wav"
    pin = "c9215072c875deea703b21b0ea4a9072ccbb3ec09ab720e87a7fda404207049a"
    ix = data["control_word"]
    supported = ((ix>=57*50)&(ix<76*50)) | ((ix>=95*50)&(ix<114*50))
    t = ix[supported]/50+.0175
    hz = data["control_hz"][supported]
    am_ref = references(audio(am,pin),-5.28546875,t,DISPLACEMENTS)
    positive = {method:compare({str(k):v for k,v in rows.items()},hz,t,85.5,True) for method,rows in am_ref.items()}
    status = all(row["passes"] for row in positive.values())
    save(HERE/"control.json",dict(seal=sha(HERE/"queries.json"),code=sha(Path(__file__)),am=pin,
                                  synthetic_max_cents=synth,results=positive,passes=status))
    meta = read(HERE.parent/"reference.json")["windows"]
    times = data["original_word"]/50+.0175
    hz = data["original_hz"]
    refs = {k:{} for k in ("raw","whitened")}
    pins = {}
    for name in ("kst","utc","kst-hourly","utc-hourly","170940","173139"):
        if name in meta:
            path = WORK/"original-nov15-reference"/meta[name]["mono"]["file"]
            pin = meta[name]["mono"]["sha256"]
            clock = 84.75
        else:
            path = WORK/"nov19-received-period/reference"/(name+"-audio.wav")
            pin = {"170940":"5e328208aba100fa72ccf8a752cd02c034fb6154b651ffd168e596212fca6e18",
                   "173139":"201767fd7f877f1561dea1c0a0794fbe331fca0eb1cdbf674445fc95ec7cf7be"}[name]
            clock = 10
        result = references(audio(path,pin),clock,times,DISPLACEMENTS if name=="kst" else (0,))
        for method, rows in result.items():
            refs[method].update({str(k) if name=="kst" else name:v for k,v in rows.items()})
        pins[name] = pin
    measurement = {m:compare(row,hz,times,98.4) for m,row in refs.items()}
    save(HERE/"results.json",dict(seal=sha(HERE/"queries.json"),scorer=sha(Path(__file__)),
                     positive=sha(HERE/"control.json"),reference_wavs=pins,clock=84.75,results=measurement,
                     passes=bool(status and all(row["passes"] for row in measurement.values()))))


if __name__ == "__main__":
    main()
