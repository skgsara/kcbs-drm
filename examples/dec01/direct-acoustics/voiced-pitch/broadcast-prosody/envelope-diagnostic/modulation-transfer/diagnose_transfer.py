"""Measure the modulation written to signed sound against its independent target."""
from pathlib import Path
import sys

import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfiltfilt

from forecast_fields import HERE, PRIOR, ROOT, checked, example, levels, powers, predict, read, save, sha
from evaluate import load_module
from forecast import AC, FIELD, PANELS
from score_mix import COHORT

FILTER = butter(4, [2, 16], fs=100., btype="bandpass", output="sos")


def measure(baseline, candidate, target, profile):
    series = [levels(powers(a)) for a in (baseline, candidate, target)]
    base, new, ref = series
    assert base.shape == profile.shape == new.shape == ref.shape
    projected, rendered, desired = [sosfiltfilt(FILTER, a, axis=0)[64:-64].ravel()
                                    for a in (profile, new-base, ref-base)]
    assert len(desired) > 0
    return np.array([projected@projected, rendered@rendered, desired@desired,
                     rendered@projected, rendered@desired], float)


def metrics(sums):
    p, a, t, ap, at = sums
    return dict(actual_vs_requested=float(ap / np.sqrt(a*p)), actual_vs_reference=float(at/np.sqrt(a*t)),
                reference_error_reduction=float((2*at-a)/t), actual_to_reference_rms=float(np.sqrt(a/t)))


def held(name, wave, new, gains):
    directory, pin, _ = COHORT[name]
    folder = FIELD / directory
    receipt = read(checked(folder / "frozen.json", pin))
    stock = receipt["files"]["stock"]
    target, rate = sf.read(checked(folder/stock["path"], stock["sha256"]), dtype="int16")
    assert rate == 32000
    rows = {}
    for speech in receipt["utterances"]:
        a = (speech["start_sample"]+319)//320
        b = speech["end_sample"]//320
        sl = slice(320*a, 320*b)
        rows[speech["filename"]] = measure(wave[sl], new[sl], target[sl], gains[a:b+1])
    return dict(pooled=metrics(sum(rows.values())), utterances={k:metrics(v) for k,v in rows.items()},
                median={k:float(np.median([metrics(v)[k] for v in rows.values()])) for k in metrics(sum(rows.values()))})


def air(wave, new, gains):
    sys.path.append(str(FIELD/"open-speech/python"))
    am = load_module("modulation_signal_check", AC/"simulcast-validation/sideband-reference/listening/compare.py")
    info = read(ROOT/"examples/receiver-control/estimated-speech/waveform-scores.json")
    complete, rate = sf.read(checked(FIELD/"simulcast-validation/comparison/6100.wav", info["am_sha256"]))
    assert rate == 12000
    results = {}
    for arm, source in (("full", complete), ("lower", am.sidebands()["lower"])):
        rows = []
        for a,b in PANELS:
            sl = slice(a*32000,b*32000)
            target = am.aligned(source, a, (b-a)*32000)
            rows.append(measure(wave[sl], new[sl], target, gains[a*100:b*100+1]))
        results[arm] = dict(primary_pooled=metrics(sum(rows[:2])), secondary_pooled=metrics(sum(rows[2:])),
                            panels={f"{a}-{b}":metrics(v) for (a,b),v in zip(PANELS,rows,strict=True)})
    return results


def main():
    forecast = read(HERE/"forecasts.json")
    results = {}
    with np.load(checked(HERE/"model.npz",forecast["model"])) as model:
        for name,row in forecast["files"].items():
            wave,env,fields,live=example(row["baseline"],row["direct"],row["first"])
            gains,_=predict(env, fields, live, model)
            correction=row["arms"]["received"]
            new,rate=sf.read(checked(ROOT/correction["path"],correction["sha256"]), dtype="int16")
            assert rate==32000 and new.shape==wave.shape
            results[name]=air(wave,new,gains) if name=="nov28" else held(name,wave,new,gains)
    save(HERE/"diagnostic.json", dict(protocol=sha(HERE/"diagnostic-protocol.md"), forecast=sha(HERE/"forecasts.json"),
         scorer=sha(Path(__file__)), data=results))


if __name__=="__main__":
    main()
