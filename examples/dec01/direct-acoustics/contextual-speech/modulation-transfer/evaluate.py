"""Measure the predeclared modulation treatment on held readers and timed broadcast speech."""
import importlib.util
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.io import wavfile

from forecast import AC, FIELD, HERE, PARENT, PROTOCOL, ROOT, WORK, checked, load_source, read, save, sha

ARMS = ("baseline", "candidate", "reversed")


def summary(rows):
    values = np.array([[row[a] for a in ARMS] for row in rows.values()])
    diff = values[:, 1] - values[:, 0]
    return dict(count=len(rows), mean={a: float(np.mean(values[:, j])) for j, a in enumerate(ARMS)},
                median={a: float(np.median(values[:, j])) for j, a in enumerate(ARMS)},
                paired_median_gain=float(np.median(diff)), paired_mean_gain=float(np.mean(diff)),
                improved=int(np.count_nonzero(diff > 0)), candidate_at_060=int(np.sum(values[:, 1] >= 0.60)))


def main():
    checked(HERE / "protocol.md", PROTOCOL)
    seal = read(WORK / "sealed.json")
    received = read(checked(PARENT / "forecasts.json", seal["previous_registry"]))["sources"]
    spec = importlib.util.spec_from_file_location("protected_evaluation", PARENT / "score.py")
    parent = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(parent)
    engine = parent.former.shared_metric()
    metric = engine.prior_scorer()
    before = read(PARENT / "results.json")
    wave = {}
    for name, meta in seal["forecasts"].items():
        base = load_source(received[name]["candidate"])
        checked(ROOT / received[name]["candidate"]["path"], meta["input"])
        tracks = dict(baseline=base)
        for arm in ARMS[1:]:
            rate, signal = wavfile.read(checked(WORK / f"{name}-{arm}.wav", meta[arm]))
            mask = ~base.reshape(-1, 640).any(axis=1)
            if rate != 32000 or signal.shape != base.shape or signal.reshape(-1, 640)[mask].any():
                raise ValueError("A forecast changed the source clock or filled a gap")
            tracks[arm] = signal
        wave[name] = tracks
    groups = {}
    for name, (subdir, pin, count) in parent.former.READINGS.items():
        folder = FIELD / subdir
        meta = read(checked(folder / "frozen.json", pin))
        row = meta["files"]["stock"]
        stock = engine.load_wave(checked(folder / row["path"], row["sha256"]))
        if len(meta["utterances"]) != count:
            raise ValueError("The registered reading cohort differs")
        rows = {}
        for i, utterance in enumerate(meta["utterances"]):
            sl = slice(utterance["start_sample"], utterance["end_sample"])
            rows[utterance["filename"]] = {a: metric.quality(stock[sl], v[sl], 20261202 + i)["estoi"]
                                           for a, v in wave[name].items()}
        groups[name] = rows
    voices = read(checked(parent.CV / "donor-waveforms/registry.json", parent.CV_REGISTRY))["speakers"]
    groups["common_voice"] = {}
    for i, (name, row) in enumerate(sorted(voices.items())):
        reference = checked(parent.CV / "prepared" / name / "stock.pcm", row["stock_pcm_sha256"])
        stock = np.fromfile(reference, "<i2")
        groups["common_voice"][name] = {a: metric.quality(stock, v, 2026120301 + i)["estoi"] for a, v in wave[name].items()}
    for name, rows in groups.items():
        for key, scores in rows.items():
            if abs(scores["baseline"] - before["groups"][name][key]["candidate"]["estoi"]) > 1e-8:
                raise ValueError(f"The original score changed for {name}/{key}")
    pin = read(checked(ROOT / "examples/receiver-control/estimated-speech/waveform-scores.json", parent.former.RADIO))["am_sha256"]
    radio_am, rate = sf.read(checked(FIELD / "simulcast-validation/comparison/6100.wav", pin))
    if radio_am.ndim != 1 or rate != 12000:
        raise ValueError("Unexpected AM comparison")
    radio = {}
    for a, b in ((57, 76), (95, 114)):
        key = f"{a}-{b}"
        radio[key] = {arm: metric.waveform_quality(v[a*32000:b*32000], radio_am, a*50, 0, -326)
                      for arm, v in wave["nov28"].items()}
        if abs(radio[key]["baseline"]["fixed"] - before["radio"][key]["candidate"]["fixed"]) > 1e-8:
            raise ValueError("Broadcast baseline changed")
    stats = {k: summary(v) for k, v in groups.items()}
    gains = [row["candidate"]["fixed"] - row["baseline"]["fixed"] for row in radio.values()]
    gates = dict(control_means=all(x["paired_mean_gain"] > 0 for x in stats.values()),
                 control_medians=sum(x["paired_median_gain"] >= .003 for x in stats.values()) >= 2,
                 speakers=stats["common_voice"]["improved"] > 6,
                 radio_gain=min(gains) > 0 and float(np.mean(gains)) >= .003,
                 radio_controls=all(v["candidate"]["fixed"] > max(v["reversed"]["fixed"], v["candidate"]["shifted"])
                                    for v in radio.values()))
    save(WORK / "result.json", dict(protocol=PROTOCOL, scorer=sha(Path(__file__)), forecast=sha(WORK / "sealed.json"),
         references=dict(old_scores=sha(PARENT / "results.json"), radio_am=pin), groups=groups, summary=stats, radio=radio, gates=gates))
    print(stats, radio, gates, flush=True)


if __name__ == "__main__":
    main()
