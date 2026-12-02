"""Check IQ-derived speech pitch against the two independent AM sidebands."""
import importlib.util
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly

from forecast import AC, FIELD, HERE, PANELS, PROTOCOL, RX, WORK, checked, read, save, sha


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


YIN = load_module("original_pitch_study", HERE.parent / "check.py")
ALL = slice(None)


def frequencies(windows):
    raw = 12800 / YIN.measure_period(windows)
    raw[(raw < 65) | (raw > 400)] = np.nan
    return raw


def calibration():
    centers = np.arange(4, 198) * 256 + 224
    t = np.arange(4 * 12800) / 12800.
    cases = {}
    for f, slope in ((90, 0), (140, 0), (220, 0), (330, 0), (85, 35), (225, -35)):
        phase = 2 * np.pi * (f*t + .5*slope*t*t)
        signal = np.sin(phase) + .65 * np.sin(2*phase) + .27 * np.sin(3*phase)
        measured = frequencies(np.lib.stride_tricks.sliding_window_view(signal, 512)[centers - 256])
        ref = f + slope*t[centers]
        cents = 1200 * np.abs(np.log2(measured / ref))
        cases[f"{f}_{slope}"] = dict(frames=len(ref), within_25c=int(np.count_nonzero(cents <= 25)),
                                     median_abs_cents=float(np.nanmedian(cents)))
        if cases[f"{f}_{slope}"]["within_25c"] < .95*len(ref):
            raise ValueError("Pitch detector failed synthetic registration")
    if np.isfinite(frequencies(np.zeros((1,512)))).any():
        raise ValueError("A silent control produced a pitch")
    return cases


def count(query, ref):
    error = 1200 * np.log2(query / ref)
    use = np.isfinite(error)
    err = error[use]
    return dict(n=len(err), within50=int((np.abs(err) <= 50).sum()), within100=int((np.abs(err) <= 100).sum()),
                octave_up=int((np.abs(err - 1200) <= 100).sum()), octave_down=int((np.abs(err + 1200) <= 100).sum()),
                median_abs_cents=float(np.median(np.abs(err))) if len(err) else None)


def evaluate(query, ref):
    n = len(query)
    late, early = np.full(n,np.nan), np.full(n,np.nan)
    late[:-50] = ref[50:]
    early[50:] = ref[:-50]
    common = np.isfinite(query) & np.isfinite(ref) & np.isfinite(late) & np.isfinite(early)
    aligned = count(query,ref)
    controls = {k: count(query[common], v[common]) for k,v in (("correct",ref),("early",early),("late",late))}
    rows = controls["correct"]["n"]
    passes = (aligned["n"] >= 75 and aligned["within100"] > .4 * aligned["n"] and rows >= 30
              and controls["correct"]["within100"] - max(controls["early"]["within100"], controls["late"]["within100"]) >= .15*rows)
    return dict(available=int(np.isfinite(query).sum()), observed=aligned, common_displacements=controls, passes=passes)


def directions(query, ref):
    valid = np.isfinite(query[10:]+query[:-10]+ref[10:]+ref[:-10])
    x = 1200*np.log2(query[10:][valid]/query[:-10][valid])
    y = 1200*np.log2(ref[10:][valid]/ref[:-10][valid])
    return dict(rising=int((y>100).sum()), falling=int((y < -100).sum()),
                rising_correct=int(((y>100)&(x>50)).sum()), falling_correct=int(((y < -100)&(x < -50)).sum()))


def main():
    checked(HERE / "protocol.md", PROTOCOL)
    calibration_result = calibration()
    seal = read(WORK / "sealed.json")
    with np.load(checked(WORK/"pitch.npz", seal["pitch"]), allow_pickle=False) as d:
        family, query = d["family"], d["hz"]
    tracks = {}
    for name, path, pin in (("tone", WORK/"pitch.wav",seal["tone"]), ("speech", RX/"speech-001.wav",seal["speech"])):
        rate, wave = wavfile.read(checked(path,pin))
        if rate != 32000 or len(wave) != len(family)*640:
            raise ValueError("Signed waveform and native coordinates differ")
        tracks[name] = resample_poly(wave.astype(float),2,5)
    comparator = load_module("verified_am", AC/"simulcast-validation/sideband-reference/listening/compare.py")
    am = comparator.sidebands()
    results = {}
    saved = {}
    motion = {}
    for a,b in PANELS:
        n = (b-a)*50
        key = f"{a}-{b}"
        loc = (a*50+np.arange(n))*256 + 224
        # Each 512-sample reference window is centered on the fourth 5 ms subframe.
        am_index = a*12000 - 63120 - 326*15/16 + (np.arange(n*256+512)-256)*15/16
        start,end = int(np.floor(am_index[0])), int(np.ceil(am_index[-1]))+1
        pitches = {}
        for side in ("upper","lower"):
            src = np.interp(am_index, np.arange(start,end), am[side][start:end])
            part = np.lib.stride_tricks.sliding_window_view(src,512)[224+np.arange(n)*256]
            pitches[side] = frequencies(part)
        ref = np.sqrt(pitches["upper"] * pitches["lower"])
        ref[np.abs(1200*np.log2(pitches["upper"]/pitches["lower"])) > 50] = np.nan
        native = query[a*50:b*50]
        cls = family[a*50:b*50]
        compare = dict(native=native)
        for name, signal in tracks.items():
            measured = frequencies(np.lib.stride_tricks.sliding_window_view(signal,512)[loc-256])
            compare[name] = np.where(cls != 0, measured, np.nan)
        results[key] = dict(words=n,agreeing_am=int(np.isfinite(ref).sum()), **{k:evaluate(v,ref) for k,v in compare.items()})
        for label, tag in (("VOICED",1),("GENERIC_unique",2)):
            results[key][label] = count(native[cls==tag], ref[cls==tag])
        motion[key] = directions(native,ref)
        for label, data in {**pitches, **compare, "reference":ref}.items():
            saved[f"{key}_{label}"] = data
    combined = {k: sum(motion[f"{a}-{b}"][k] for a,b in PANELS[:2]) for k in motion["57-76"]}
    for v in (combined,):
        balanced = .5*(v["rising_correct"]/max(1,v["rising"]) + v["falling_correct"]/max(1,v["falling"]))
        v.update(balanced_accuracy=balanced, passes=min(v["rising"],v["falling"])>=20 and balanced > .70)
    np.savez_compressed(WORK/"measurements.npz", **saved)
    save(WORK/"result.json",dict(protocol=PROTOCOL,seal=sha(WORK/"sealed.json"),scorer=sha(Path(__file__)),
         am=sha(FIELD/"simulcast-validation/6100-12k.cf32"),calibration=calibration_result,panels=results,
         directions=motion,primary_directions=combined,measurements=sha(WORK/"measurements.npz")))


if __name__ == "__main__":
    main()
