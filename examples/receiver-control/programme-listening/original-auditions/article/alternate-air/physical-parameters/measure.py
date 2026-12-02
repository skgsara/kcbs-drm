"""Test two fixed archive epochs against sealed original 3205 pitch and high-band queries."""
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import warnings

import numpy as np
from scipy.signal import resample_poly
import soundfile as sf

HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parents[2] / "nov15-reference"
sys.path.insert(0, str(PREVIOUS / "pitch"))
import seal as query

ROOT = query.ROOT
ARCHIVE = query.WORK / "original-nov15-reference"
PROTOCOL = "0367e50641ad366d8a56d2876f823bd386cf4202803e5b06dfcb593d66dfa25c"
EPOCHS = {"candidate": 31376.54, "seven_hours": 56576.54}
PANELS = {
    "complete": (0., 196.8), "first_half": (0., 98.4), "second_half": (98.4, 196.8),
    "unexposed": (0., 109.16), "before_nomination": (109.16, 169.16),
    "article_60_70": (169.16, 179.16),
}


def checked(path, expected):
    assert query.sha(path) == expected, path
    return path


def module(name, path, pin):
    spec = importlib.util.spec_from_file_location(name, checked(path, pin))
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


pitch = module("original_fixed_pitch_score", PREVIOUS / "pitch/score.py",
               "6a954b8b7a8b3879b3df0a94a755101390225764f2e259638f3433fcb2396f35")
bwe = module("original_fixed_bwe_measure", PREVIOUS / "high-band/measure.py",
             "8eedb0b2be163eb6b0488343551af6ed9da7fbaa466f8181b6878e0460d992a9")


def decoded_clip(path, epoch):
    command = ["ffmpeg", "-nostdin", "-v", "error", "-ss", f"{epoch-84.75:.2f}",
               "-i", str(path), "-map", "0:a:0", "-t", "400",
               "-af", "pan=mono|c0=0.5*c0+0.5*c1", "-ar", "48000", "-f", "f32le", "-"]
    raw = subprocess.check_output(command)
    clip = np.frombuffer(raw, dtype="<f4")
    assert len(clip) == 400*48000 and np.all(np.isfinite(clip))
    return clip, sha256(raw).hexdigest()


def put_pitch(result, name, data, times, clock, offsets):
    estimates = pitch.references(data, clock, times, offsets)
    for method, by_shift in estimates.items():
        for offset, value in by_shift.items():
            key = str(offset) if name == "candidate" else name
            result[method][key] = value


def get_references(times, high_words):
    filename = "kcbs2.2026-11-15.04_15_01.complete.m4a"
    source = checked(ARCHIVE/filename, "53ca50936ea5d5d3bdae71e2600a88840f8a285573a4b1d25076f8879e3f96f4")
    hashes = {"archive": query.sha(source)}
    pitches = {"raw": {}, "whitened": {}}
    levels = {}
    for name, epoch in EPOCHS.items():
        clip, hashes[name] = decoded_clip(source, epoch)
        shifts = pitch.DISPLACEMENTS if name == "candidate" else (0,)
        put_pitch(pitches, name, resample_poly(clip.astype(float), 4, 15), times, 84.75, shifts)
        for shift in shifts:
            key = str(shift) if name == "candidate" else name
            levels[key] = bwe.energy(clip, 48000, high_words, 84.75+shift)
        del clip
    meta = query.read(PREVIOUS / "reference.json")["windows"]
    for name in ("kst", "utc", "kst-hourly", "utc-hourly"):
        row = meta[name]
        mono, stereo = row["mono"], row["stereo"]
        put_pitch(pitches, name, pitch.audio(ARCHIVE/mono["file"], mono["sha256"]), times, 84.75, (0,))
        with sf.SoundFile(checked(ARCHIVE/stereo["file"], stereo["sha256"])) as src:
            assert src.samplerate == 48000 and src.channels == 2
            clip = src.read(dtype="float32").mean(axis=1)
        levels[name] = bwe.energy(clip, 48000, high_words, 84.75)
        hashes[name] = {"mono": mono["sha256"], "stereo": stereo["sha256"]}
        del clip
    for name, pin in (("170940", "5e328208aba100fa72ccf8a752cd02c034fb6154b651ffd168e596212fca6e18"),
                      ("173139", "201767fd7f877f1561dea1c0a0794fbe331fca0eb1cdbf674445fc95ec7cf7be")):
        path = query.WORK / "nov19-received-period/reference" / f"{name}-audio.wav"
        put_pitch(pitches, name, pitch.audio(path, pin), times, 10, (0,))
        hashes[name] = pin
    return hashes, pitches, levels


def high_band(data, power, keep):
    results = {}
    for name, values in power.items():
        results[name] = bwe.compare(data["levels"][keep], values[keep], data["classes"][keep],
                                    data["word"][keep], name == "0")
    observed = results["0"]
    strongest = max((name for name in results if name != "0"), key=lambda name: results[name]["mean"])
    margin = observed["mean"]-results[strongest]["mean"]
    passed = (observed["words"] >= 50 and observed["mean"] >= .15 and margin >= .05 and observed["p"] <= .01)
    return dict(scores=results, strongest_control=strongest, margin=margin, passes=passed)


def pitch_panel(refs, hz, times, duration):
    # A short nominated passage can have no exactly received pitch in one half.
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="Mean of empty slice", category=RuntimeWarning)
        with np.errstate(invalid="ignore"):
            result = pitch.compare(refs, hz, times, duration/2)
    for arm in result["scores"].values():
        for half in arm["halves"]:
            if half["eligible"] == 0:
                half["all_rate"] = None
    return result


def main():
    checked(HERE / "protocol.md", PROTOCOL)
    pitch_seal = checked(PREVIOUS/"pitch/queries.json", "a77d5715cf42fa5945617bf56f3f2a8bb90999049acd7d7fc418be299d6214d2")
    high_seal = checked(PREVIOUS/"high-band/query.json", "b8304fe4553c0ee8681fabd7d6f8e52e3c2e88c50fbae716e9244dd6e6313507")
    pitch_positive = checked(PREVIOUS/"pitch/control.json", "4a1f4d178189bddd94ec3769d61e745c14f2cce3ee1c064a63506f273f649409")
    high_positive = checked(PREVIOUS/"high-band/control.json", "b2532ce128024a9dad1b3af341c87929d15b6f067ffa8e2e528ba92ae9d3529d")
    positive = dict(pitch=query.read(pitch_positive)["passes"], high_band=query.read(high_positive)["passes"])
    with np.load(checked(PREVIOUS/"pitch/queries.npz", query.read(pitch_seal)["archive"])) as z:
        times, hz = z["original_word"]/50+.0175, z["original_hz"]
    high, _ = bwe.source("original")
    assert len(times) == 697 and len(high["word"]) == 1302
    hashes, pitches, power = get_references(times, high["word"])
    results = {}
    for name, (start, stop) in PANELS.items():
        keep = (times >= start) & (times < stop)
        by_method = {}
        for method, by_source in pitches.items():
            refs = {key: val[keep] for key, val in by_source.items()}
            by_method[method] = pitch_panel(refs, hz[keep], times[keep]-start, stop-start)
        high_keep = (high["word"]/50 >= start) & (high["word"]/50 < stop)
        results[name] = dict(native_seconds=[start, stop], pitch=by_method,
                             high_band=high_band(high, power, high_keep))
    qualified = dict(pitch=positive["pitch"] and all(r["passes"] for r in results["complete"]["pitch"].values()),
                     high_band=positive["high_band"] and all(results[k]["high_band"]["passes"] for k in ("first_half", "second_half")))
    data = dict(protocol=PROTOCOL, code=query.sha(Path(__file__)), epochs=EPOCHS, decoded_sha256=hashes,
                query=dict(pitch=query.sha(pitch_seal), high_band=query.sha(high_seal)),
                independent_controls=dict(pitch=query.sha(pitch_positive), high_band=query.sha(high_positive)),
                positive_control_passes=positive, panels=results, qualified=qualified)
    (HERE/"results.json").write_text(json.dumps(data, indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
