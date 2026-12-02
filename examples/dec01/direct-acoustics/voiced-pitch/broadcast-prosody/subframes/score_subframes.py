"""Compare both sealed trajectories with the final-period source and independent targets."""
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly

from forecast_subframes import AC, HERE, OUT, PIN, WORK, checked, read, save, sha
from evaluate import frequencies, load_module
from forecast import PANELS
from score_mix import broadcast, readings
from voiced_score import accuracy


def subframe_pitch(wave, indices):
    values = resample_poly(wave.astype(float),2,5)
    frames = np.lib.stride_tricks.sliding_window_view(values,512)
    centers = indices[:,None]*256 + np.arange(4)*64 + 32
    return frequencies(frames[centers.ravel()-256]).reshape(-1,4)


def compare_pitch(waves, native):
    sides = load_module("pitch_subframe_reference",AC/"simulcast-validation/sideband-reference/listening/compare.py").sidebands()
    out = {}
    for a,b in PANELS:
        words = native[a*50:b*50]
        changed = np.isfinite(words).all(axis=1) & np.any(words != words[:,3:4],axis=1)
        rel = np.flatnonzero(changed)
        if not len(rel):
            raise ValueError("No eligible varying trajectory")
        centers = rel[:,None]*256 + np.arange(4)*64 + 32
        at = a*12000 - 63120 - 326*15/16 + (np.arange((b-a)*12800+512)-256)*15/16
        lo, hi = int(np.floor(at[0])), int(np.ceil(at[-1]))+1
        estimates = []
        for key in ("upper","lower"):
            y = np.interp(at,np.arange(lo,hi),sides[key][lo:hi])
            frames = np.lib.stride_tricks.sliding_window_view(y,512)[centers.ravel()]
            estimates.append(frequencies(frames))
        upper,lower = estimates
        ref = np.sqrt(upper*lower)
        ref[np.abs(1200*np.log2(upper/lower)) > 50] = np.nan
        query = {k:subframe_pitch(x,a*50+rel).ravel() for k,x in waves.items()}
        out[f"{a}-{b}"] = accuracy(query,ref)
    return out


def main():
    checked(HERE/"protocol.md",PIN)
    seal = read(OUT/"seal.json")
    assert seal["protocol"] == PIN
    held = {}
    for name,meta in seal["files"].items():
        waves = {"baseline":wavfile.read(checked(WORK/f"{name}-selected-received.wav",meta["last_only"]))[1]}
        for arm in ("forward","reversed"):
            waves[arm] = wavfile.read(checked(OUT/f"{name}-{arm}.wav",meta["arms"][arm]["sha256"]))[1]
        # The earlier evaluators use the keys received and rotated for a candidate and control.
        ordinary = dict(baseline=waves["baseline"], received=waves["forward"], rotated=waves["reversed"])
        if name == "nov28":
            radio = broadcast(ordinary)
            with np.load(checked(OUT/"nov28-schedule.npz",meta["schedule"])) as z:
                pitch = compare_pitch(waves,z["hz"])
        else:
            held[name] = readings(name,ordinary)
    main_keys = ("57-76","95-114")
    gains = [radio[k]["gain"] for k in main_keys]
    gates = dict(held=all(d["paired_median"]>0 for d in held.values()),
        primary=min(gains)>=0 and sum(gains)/2>=.003,
        other=sum(d["gain"]*d["seconds"] for k,d in radio.items() if k not in main_keys)>0,
        reversed=sum(radio[k]["estoi"]["received"]-radio[k]["estoi"]["rotated"] for k in main_keys)>0,
        pitch=all(pitch[k]["forward"]["denominator"]>=40 and pitch[k]["forward"]["hits"]>
                  max(pitch[k][arm]["hits"] for arm in ("baseline","reversed")) for k in main_keys))
    save(OUT/"results.json",dict(protocol=PIN,seal=sha(OUT/"seal.json"),scorer=sha(Path(__file__)),
        cohorts=held,radio=radio,pitch=pitch,gates=gates))


if __name__ == "__main__":
    main()
