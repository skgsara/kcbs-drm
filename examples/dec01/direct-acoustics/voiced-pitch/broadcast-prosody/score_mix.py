"""Score the frozen studio-selected harmonic waveform against held stock speech and AM."""
from pathlib import Path

import numpy as np
import soundfile as sf
from pystoi import stoi
from scipy.io import wavfile

from forecast import AC, FIELD, HERE, PANELS, ROOT, WORK, checked, read, save, sha
from select_mix import PIN
from voiced_score import accuracy, estoi, word_pitch

COHORT = {
    "kss": ("kss-readback-labelled", "288547af2ec4ce8b2689a83cca59fd742bd9a76676802c831bf95d9db313527d", 32),
    "fleurs": ("korean-readback/bandwidth-control", "4f22ca97c7f4c2ab8d85587b61bffd30acfe362aa8632feccdfe24b72afc3e59", 24),
}


def readings(name, waves):
    directory, pin, count = COHORT[name]
    folder = FIELD / directory
    cohort = read(checked(folder / "frozen.json", pin))
    stock = cohort["files"]["stock"]
    target, rate = sf.read(checked(folder / stock["path"], stock["sha256"]))
    if rate != 32000 or len(cohort["utterances"]) != count:
        raise ValueError("Unexpected stock cohort or clock")
    rows = {}
    for i, reading in enumerate(cohort["utterances"]):
        cut = slice(reading["start_sample"], reading["end_sample"])
        scores = {}
        for arm, values in waves.items():
            np.random.seed(20261202 + i)
            scores[arm] = float(stoi(target[cut], values[cut].astype(float), rate, extended=True))
        rows[reading["filename"]] = scores
    gain = [r["received"] - r["baseline"] for r in rows.values()]
    return dict(estoi=rows, paired_median=float(np.median(gain)), improved=int(np.sum(np.array(gain) > 0)),
                at_060=sum(row["received"] >= .60 for row in rows.values()), count=count)


def broadcast(waves):
    info = read(ROOT / "examples/receiver-control/estimated-speech/waveform-scores.json")
    am, rate = sf.read(checked(FIELD / "simulcast-validation/comparison/6100.wav", info["am_sha256"]))
    if rate != 12000:
        raise ValueError("Unexpected AM clock")
    prior = read(WORK / "result.json")
    sealed = read(WORK / "sealed.json")
    with np.load(checked(WORK / "pitch.npz", sealed["pitch"])) as data:
        hz = data["hz"]
    positions = np.flatnonzero(np.isfinite(hz))
    derived = {arm: word_pitch(wave, positions) for arm, wave in waves.items()}
    radio = {}
    with np.load(checked(WORK / "measurements.npz", prior["measurements"])) as measurements:
        for start, end in PANELS:
            k = f"{start}-{end}"
            within = (positions >= 50 * start) & (positions < 50 * end)
            ref = measurements[k + "_reference"][positions[within] - 50 * start]
            pitch = accuracy({arm: f[within] for arm, f in derived.items()}, ref)
            at = start * 12000 - 63120 - 326*15/16 + np.arange((end-start)*32000)*3/8
            lo, stop = int(np.floor(at[0])), int(np.ceil(at[-1])) + 1
            reference = np.interp(at, np.arange(lo, stop), am[lo:stop])
            score = {arm: estoi(reference, wav[start*32000:end*32000]) for arm, wav in waves.items()}
            radio[k] = dict(seconds=end-start, pitch=pitch, estoi=score, gain=score["received"]-score["baseline"])
    return radio


def main():
    checked(HERE / "harmonic-protocol.md", PIN)
    frozen = read(WORK / "mix-seal.json")
    if frozen["protocol"] != PIN or frozen["selection_digest"] != sha(WORK / "mix-selection.json"):
        raise ValueError("Different forecasts")
    sources = read(AC / "contextual-speech/waveform-objective/headroom/forecasts.json")["sources"]
    cohorts, levels = {}, {}
    radio = None
    for name, row in frozen["files"].items():
        base = checked(ROOT / sources[name]["candidate"]["path"], row["source"])
        waves = {"baseline": wavfile.read(base)[1]}
        silent = ~waves["baseline"].reshape(-1, 640).any(axis=1)
        levels[name] = {}
        for arm, meta in row["arms"].items():
            path = checked(WORK / f"{name}-selected-{arm}.wav", meta["sha256"])
            fs, wave = wavfile.read(path)
            if fs != 32000 or wave.shape != waves["baseline"].shape:
                raise ValueError("Changed signed sample timeline")
            waves[arm] = wave
            levels[name][arm] = dict(peak=int(np.max(np.abs(wave.astype(int)))),
                rails=int(np.count_nonzero((wave == -32768) | (wave == 32767))), original_silent_words=int(silent.sum()),
                filled_silent_words=int(wave.reshape(-1,640)[silent].any(axis=1).sum()),
                rms_dbfs=float(20 * np.log10(np.sqrt(np.mean((wave.astype(float)/32768)**2)))), gain_db=meta["gain_db"])
        if name == "nov28":
            radio = broadcast(waves)
        else:
            cohorts[name] = readings(name, waves)
    primary = ["57-76", "95-114"]
    secondary = ["6-12", "38-51", "54-57", "76-95"]
    controls = [radio[k]["pitch"] for k in [*primary, "38-51", "76-95"]]
    gates = dict(held_medians=all(c["paired_median"] > 0 for c in cohorts.values()),
        primary=bool(min(radio[k]["gain"] for k in primary) >= 0 and np.mean([radio[k]["gain"] for k in primary]) >= .005),
        other_passages=sum(radio[k]["gain"]*radio[k]["seconds"] for k in secondary) > 0,
        signed_pitch=all(p["received"]["hits"] - p[a]["hits"] >= .10*p[a]["denominator"]
                         for p in controls for a in ("baseline", "rotated")),
        headroom=all(v["rails"] == v["filled_silent_words"] == 0 and v["peak"] <= 31456
                     for group in levels.values() for v in group.values()))
    save(WORK / "mix-results.json", dict(protocol=PIN, seal=sha(WORK/"mix-seal.json"), scorer=sha(Path(__file__)),
        radio=radio, cohorts=cohorts, levels=levels, gates=gates))


if __name__ == "__main__":
    main()
