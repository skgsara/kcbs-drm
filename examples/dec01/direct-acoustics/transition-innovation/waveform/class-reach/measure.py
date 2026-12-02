"""Measure whole-reading reach of class-local intact stock EVS substitution."""
import json
from pathlib import Path
import sys

import numpy as np
from scipy.io import wavfile
from pystoi import stoi

HERE = Path(__file__).resolve().parent
AC = HERE.parents[2]
TRANSFER = AC / "voiced-pitch/broadcast-prosody/bundled-harmonics/station-transfer"
sys.path.insert(0, str(TRANSFER))
from freeze_transfer import ROOT, FIELD, adjusted, checked, digest, native, rawhash, read
from estimate import observation
from evs_transition_innovation import _MODE_CLASSES
from score_mix import COHORT, PANELS

ARMS = ("baseline", "transition", "tcx", "union", "displaced_stock", "shifted_positions", "stock")
RAMP = 80


def masks(inputs, count):
    meta = inputs["direct"]
    words, visible, _ = observation(checked(ROOT / meta["path"], meta["sha256"]), inputs["first"], count)
    known = visible[:, 0]
    transition = known & np.isin(words[:, 0], list(_MODE_CLASSES))
    tcx = known & (words[:, 0] >= 0xfc)
    return known, transition, tcx


def counts(known, transition, tcx):
    return {k: int(np.count_nonzero(v)) for k, v in
            (("mode_seen", known), ("transition", transition), ("tcx", tcx), ("union", transition | tcx))}


def oracle(base, stock, mask):
    wave = base.copy()
    edges = np.diff(np.r_[False, mask, False].astype(np.int8))
    for start, end in zip(np.flatnonzero(edges == 1), np.flatnonzero(edges == -1)):
        weight = np.ones(end - start)
        n = min(RAMP, (end - start) // 2)
        if n:
            edge = .5 - .5 * np.cos(np.pi * np.arange(1, n + 1) / (n + 1))
            weight[:n], weight[-n:] = edge, edge[::-1]
        span = slice(start, end)
        wave[span] = np.rint((1 - weight) * base[span] + weight * stock[span]).astype(np.int16)
    assert np.array_equal(wave[~mask], base[~mask])
    return wave


def measure_reading(base, reference, known, transition, tcx, index):
    stock = reference.astype(float)
    gain = min(np.linalg.norm(base.astype(float)) / np.linalg.norm(stock),
               31456 / np.max(np.abs(stock)))
    stock = np.rint(gain * stock).astype(np.int16)
    union = transition | tcx
    shift = len(union) // 2
    arms = {"baseline": base, "stock": stock}
    for label, mask in (("transition", transition), ("tcx", tcx), ("union", union)):
        arms[label] = oracle(base, stock, mask)
    arms["displaced_stock"] = oracle(base, np.roll(stock, shift), union)
    arms["shifted_positions"] = oracle(base, stock, np.roll(union, shift))
    scores = {}
    for k in ARMS:
        np.random.seed(20261202 + index)
        scores[k] = float(stoi(reference.astype(float) / 32768., arms[k].astype(float),
                               32000, extended=True))
    return dict(scores=scores, samples=len(base), class_samples=counts(known, transition, tcx),
                shifted_overlap_samples=int((union & np.roll(union, shift)).sum()), stock_gain=gain,
                pcm={k:rawhash(v) for k,v in arms.items()})


def cohort(name, seal, seed_scores):
    x, active, pitch, carrier, inputs = native(name)
    base, _ = adjusted(x, active, pitch, carrier, "received")
    del x, active, pitch, carrier
    expected = seal["native_sources"][name]
    assert rawhash(base) == expected["arms"]["received"]["pcm"] and inputs == expected["inputs"]
    known, transition, tcx = masks(inputs, len(base) // 640)
    directory, pin, count = COHORT[name]
    doc = read(checked(FIELD / directory / "frozen.json", pin))
    target = doc["files"]["stock"]
    rate, stock = wavfile.read(checked(FIELD / directory / target["path"], target["sha256"]), mmap=True)
    assert rate == 32000 and stock.shape == base.shape and stock.dtype == np.int16
    rows = {}
    for i, item in enumerate(doc["utterances"]):
        label = item["filename"]
        a, b = item["start_sample"], item["end_sample"]
        positions = np.arange(a, b) // 640
        row = measure_reading(base[a:b], stock[a:b], known[positions], transition[positions], tcx[positions], i)
        assert abs(row["scores"]["baseline"] - seed_scores[name][label]["seed0"]) < 1e-10
        rows[label] = row
    assert len(rows) == count
    scores = {k: np.array([r["scores"][k] for r in rows.values()]) for k in ARMS}
    summary = {k: dict(median=float(np.median(v)), paired_gain=float(np.median(v-scores["baseline"])),
                       at_060=int((v >= .60).sum()), improved=int((v > scores["baseline"]).sum()))
               for k, v in scores.items()}
    return dict(stock=target, baseline_pcm=rawhash(base), direct=inputs["direct"], first=inputs["first"],
                timeline_words=len(known), words=counts(known, transition, tcx), summary=summary, readings=rows)


def main():
    seal = read(TRANSFER / "forecasts.json")
    seeds = read(TRANSFER / "seed-average/held.json")
    radio = seal["native_sources"]["nov28"]
    count = radio["arms"]["received"]["samples"] // 640
    seen, transition, tcx = masks(radio["inputs"], count)
    panels = {f"{start}-{end}": counts(*(z[start*50:end*50] for z in (seen, transition, tcx)))
              for start, end in PANELS}
    records = {}
    for name in COHORT:
        records[name] = cohort(name, seal, seeds["scores"])
        print(name, records[name]["summary"], flush=True)
    passed = all(v["summary"]["union"]["at_060"] * 2 >= len(v["readings"]) for v in records.values())
    report = dict(protocol=digest(HERE / "protocol.md"), code=digest(Path(__file__)),
                  station_forecasts=digest(TRANSFER / "forecasts.json"),
                  baseline_score_witness=digest(TRANSFER / "seed-average/held.json"),
                  cohort_gate=passed, cohorts=records, radio=dict(panels=panels, direct=radio["inputs"]["direct"]))
    (HERE / "result.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
