"""Measure both released station waveforms on the frozen Nov 28 speech windows."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy.io import wavfile

HERE = Path(__file__).resolve().parent
PROSODY = HERE.parents[1]
ROOT = PROSODY.parents[4]
sys.path.insert(0, str(PROSODY))
from voiced_score import estoi
sys.path.insert(0, str(ROOT / "scripts"))
from kcbs_station_speech import apply_received, digest
from evaluate import load_module

RATE = 32000
SEARCH = (5, 10)
FIELD = ROOT / "work/dec02-spectrum"
STATION = PROSODY / "envelope-diagnostic/station-adaptation"
BUNDLED = PROSODY / "bundled-harmonics/station-transfer"


def read(path):
    return json.loads(path.read_bytes())


def signals():
    graph = read(STATION / "isolated/results.json")["outputs"]["speech"]
    bundled = read(BUNDLED / "isolated.json")
    source = read(STATION / "held.json")["files"]["nov28"]
    origin = graph["first_native_word"]
    assert graph["received_ranges"] == [[0, 14840]]
    assert bundled["received_words"] == 14840
    radio = (ROOT / source["direct"]["path"]).parents[1]
    with TemporaryDirectory() as scratch:
        row = dict(file=str(ROOT / source["baseline"]["path"]), sha256=source["baseline"]["sha256"],
                   first_native_tick=origin // 20, first_slot=origin % 20, samples=graph["samples"])
        apply_received(radio, Path(scratch), [row])
        assert row["sha256"] == graph["sha256"]
        rate, graph_pcm = wavfile.read(Path(scratch) / row["file"])
    bundle_path = FIELD / "broadcast-prosody/bundled-harmonics/station-transfer/nov28.wav"
    assert digest(bundle_path) == bundled["signed_wav"]
    bundle_rate, bundle_pcm = wavfile.read(bundle_path)
    assert rate == bundle_rate == RATE
    assert bundle_pcm.shape == graph_pcm.shape == (9497600,)
    assert sha256(bundle_pcm.astype("<i2").tobytes()).hexdigest() == bundled["signed_pcm"]
    assert sha256(graph_pcm.astype("<i2").tobytes()).hexdigest() == graph["pcm_sha256"]
    return {"graph": graph_pcm, "bundled": bundle_pcm}, origin


def levels(signal):
    return np.sqrt((signal.astype(float).reshape(-1, 640) ** 2).mean(axis=1))


def measure(wave, windows, panels, references):
    all_signals = {"listener": wave, **references}
    level = {k: levels(x[:114 * RATE]) for k, x in all_signals.items()}
    threshold = {k: np.percentile(np.concatenate([v[50*a:50*b] for a, b in panels]), 95) * 10**(-25/20)
                 for k, v in level.items()}

    def scores(start, end, delta, sides):
        src = wave[RATE*start:RATE*end]
        return {k: estoi(references[k][RATE*(start+delta):RATE*(end+delta)], src) for k in sides}

    rows = []
    for previous in windows:
        start, end = previous["start"], previous["end"]
        span = slice(50*start, 50*end)
        active = np.logical_and.reduce([level[k][span] > threshold[k] for k in ("listener", "lower", "upper")])
        candidate = scores(start, end, 0, ("lower", "upper"))
        displaced = {delta: scores(start, end, delta, ("lower", "upper")) for delta in SEARCH}
        rows.append(dict(start=start, end=end, joint_active_cells=int(active.sum()),
                         qualified=bool(active.sum() >= 75 and previous["reference"]["reliable"]),
                         scores=candidate, displaced=displaced))
    return dict(windows=rows, sixty_seconds={d: scores(54, 114, d, references) for d in (0, *SEARCH)},
                thresholds=threshold, any_side_over_cutoff=sum(max(r["scores"].values()) >= .6 for r in rows),
                qualified_both_over_cutoff=sum(r["qualified"] and min(r["scores"].values()) >= .6 for r in rows))


def main():
    waves, origin = signals()
    query = read(HERE.parent / "query.json")
    original = read(HERE.parent / "results.json")
    assert query["native_origin"] == origin and len(original["windows"]) == 37
    for row, seal in zip(original["windows"], query["windows"], strict=True):
        assert seal["received"] == 100 and row["start"] == seal["start"] and row["end"] == seal["end"]
    panels = sorted(set(tuple(v["parent"]) for v in original["windows"]))
    # The physical time mapping has a negative offset at IQ time zero.
    # Only samples from six seconds onward enter a score or threshold.
    compare = load_module("station_window_am", PROSODY.parents[1] /
                          "simulcast-validation/sideband-reference/listening/compare.py")
    signal = compare.sidebands()
    refs = {k: np.pad(compare.aligned(x, 6, (124-6)*RATE), (6*RATE, 0)) for k, x in signal.items()}
    out = {k: measure(x, original["windows"], panels, refs) for k, x in waves.items()}
    result = dict(iq=query["iq"], protocol=digest(HERE / "protocol.md"), previous_query=digest(HERE.parent / "query.json"),
                  original_results=digest(HERE.parent / "results.json"), code=digest(Path(__file__)), sources={
                      "graph": digest(STATION / "isolated/results.json"), "bundled": digest(BUNDLED / "isolated.json")},
                  profiles=out)
    (HERE / "results.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
