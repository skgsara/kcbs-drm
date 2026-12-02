"""Compare continuous adaptive feedback with registered pulse-only speech phase."""
import argparse
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

for env in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "BLIS_NUM_THREADS",
            "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[env] = "1"
if hasattr(os, "sched_setaffinity"):
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})

import numpy as np
from pystoi import stoi

HERE = Path(__file__).resolve().parent
PRIOR = HERE.parent / "pulse-synthesis"
sys.path.insert(0, str(PRIOR))
import evaluate as previous
from evs_direct_adaptive_filter import adaptive_excitation_filter
from evs_direct_gains import joint_gains
from evs_direct_subframe_pitch import subframe_pitch
from evs_direct_pulses import fixed_codebook_pulses

original = previous.original


@dataclass
class Feedback:
    lag: np.ndarray
    gain: np.ndarray
    selector: np.ndarray
    gain_source: np.ndarray
    enabled: np.ndarray


def observed_inputs(words, known):
    """The field extractor receives the direct projection and its receipt mask."""
    impulses, tracks = fixed_codebook_pulses(words, known)
    carrier = previous.Carrier(impulses.reshape(-1, 256), tracks.any(axis=(1, 2)), words[:, 0].copy())
    _, lag, _ = subframe_pitch(words, known)
    _, pitch_gain, _ = joint_gains(words, known)
    selector = adaptive_excitation_filter(words, known)
    source = np.where(np.isfinite(pitch_gain), np.arange(4), -1)
    source = np.maximum.accumulate(source, axis=1)
    gain = np.take_along_axis(pitch_gain, np.maximum(source, 0), axis=1)
    gain[source < 0] = np.nan
    enabled = np.isfinite(lag) & (selector >= 0) & (source >= 0) & carrier.eligible[:, None]
    return carrier, Feedback(lag, gain, selector, source, enabled)


def prepare(ordinal, baseline, scratch, prior):
    name, filename, seconds = original.envelope.SOURCES[ordinal]
    source = baseline / "sources" / name / filename
    sha = original.envelope.sha256
    if name != prior["target"] or sha(source) != prior["source_sha256"]:
        raise ValueError("A1 source differs")
    binaries = original.ROOT / "work/evs_gcc_independent"
    with tempfile.TemporaryDirectory(dir=scratch) as tmp:
        tmp = Path(tmp)
        stream = original.envelope.create_stream(source, seconds, binaries / "EVS_cod", tmp)
        if sha(stream) != prior["stream_sha256"]:
            raise ValueError("A1 encoded stream differs")
        rows = np.fromfile(stream, "<u2").reshape(-1, 266)
        if not ((rows[:, 0] == 0x6b21).all() and (rows[:, 1] == 264).all()):
            raise ValueError("expected 264-bit received words")
        visible = np.arange(33) % 3 != 1
        words = np.zeros((len(rows), 33), dtype=np.uint8)
        words[:, visible] = np.packbits(rows[:, 2:][:, np.repeat(visible, 8)] == 0x81, axis=1)
        known = np.broadcast_to(visible, words.shape)
        carrier, feedback = observed_inputs(words, known)
        features = original.acoustic_features(words, known)
        # Score and donor labels are on the unchanged stock timeline.
        stock = tmp / "reference.pcm"
        subprocess.run([binaries / "EVS_dec", "-q", "32", stream, stock], capture_output=True, check=True)
        if sha(stock) != prior["pcm_sha256"]:
            raise ValueError("stock reference differs")
        pcm = np.fromfile(stock, "<i2")
    if len(pcm) != len(words) * 640:
        raise ValueError("duration mismatch")
    record = original.Source(name, features, original.spectral_labels(pcm), pcm,
                             {k: prior[k] for k in ("source_sha256", "stream_sha256", "pcm_sha256")})
    return record, carrier, feedback


def shuffle_feedback(f, modes, ordinal):
    shuffled = Feedback(f.lag.copy(), f.gain.copy(), f.selector.copy(), f.gain_source.copy(), f.enabled.copy())
    for sub in range(4):
        for mode in np.unique(modes[f.enabled[:, sub]]):
            at_mode = f.enabled[:, sub] & (modes == mode)
            for source in np.unique(f.gain_source[at_mode, sub]):
                idx = np.flatnonzero(at_mode & (f.gain_source[:, sub] == source))
                rng = np.random.Generator(np.random.PCG64([20261206, ordinal, int(mode), sub, int(source)]))
                perm = rng.permutation(idx)
                for field in ("lag", "gain", "selector"):
                    getattr(shuffled, field)[idx, sub] = getattr(f, field)[perm, sub]
    changed = f.enabled & ((shuffled.lag != f.lag) | (shuffled.gain != f.gain) | (shuffled.selector != f.selector))
    return shuffled, int(changed.sum())


def resynthesize(carrier, f):
    """Use prior combined excitation at the observed fractional lag as the feedback signal."""
    raw = carrier.pulses.reshape(-1, 64)
    output = np.empty(raw.shape, dtype=np.float64)
    history = np.zeros(512)
    head = 0
    for idx, pulse in enumerate(raw):
        frame, sub = divmod(idx, 4)
        if not f.enabled[frame, sub]:
            output[idx] = pulse
            history[head:head+64] = pulse  # each 64-sample block starts on a multiple of 64
            head = (head + 64) % len(history)
            continue
        lag = f.lag[frame, sub]
        if not (2 <= lag < len(history)-2):
            raise ValueError("feedback delay outside available history")
        integer = int(lag)
        frac = lag - integer
        gain = float(f.gain[frame, sub])
        lowpass = f.selector[frame, sub] == 0
        for j, excitation in enumerate(pulse):
            center = head - integer
            delayed = (1-frac)*history[center % 512] + frac*history[(center-1) % 512]
            if lowpass:
                left = (1-frac)*history[(center-1) % 512] + frac*history[(center-2) % 512]
                right = (1-frac)*history[(center+1) % 512] + frac*history[center % 512]
                delayed = .18*left + .64*delayed + .18*right
            history[head] = float(excitation) + gain*delayed
            output[idx, j] = history[head]
            head = (head + 1) % len(history)
    if not np.isfinite(output).all():
        raise ValueError("non-finite carrier")
    return previous.Carrier(output.reshape(-1, 256), carrier.eligible, carrier.mode)


def array_hash(values, dtype):
    return hashlib.sha256(np.ascontiguousarray(values, dtype=dtype).tobytes()).hexdigest()


def coverage(f, changed):
    sub = np.arange(4)
    enabled = f.enabled
    return dict(all_subframes=int(enabled.size), exact_lags=int(np.isfinite(f.lag).sum()),
                feedback_subframes=int(enabled.sum()), frames_with_feedback=int(enabled.any(axis=1).sum()),
                from_current_gain=int((enabled & (f.gain_source == sub)).sum()),
                held_gain_by_age_subframes={str(age): int((enabled & (sub - f.gain_source == age)).sum())
                                            for age in (1, 2, 3)},
                lowpass=int((enabled & (f.selector == 0)).sum()), unfiltered=int((enabled & (f.selector == 1)).sum()),
                changed_by_within_stratum_shuffle=changed)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True, help="new result path; scratch is under its parent")
    p.add_argument("--baseline", type=Path, default=original.BASELINE)
    args = p.parse_args()
    args.out.parent.mkdir(exist_ok=True, parents=True)
    sha = original.envelope.sha256
    if sha(HERE / "protocol.md") != (HERE / "protocol.sha256").read_text().split()[0]:
        raise ValueError("protocol hash mismatch")
    prior = json.loads((PRIOR / "receipt.json").read_bytes())["folds"]
    pairs = [prepare(i, args.baseline, args.out.parent, fold) for i,fold in enumerate(prior)]
    folds = []
    for i, (target, carrier, params) in enumerate(pairs):
        donors = [s for j, (s, _, _) in enumerate(pairs) if i != j]
        bands = previous.predict_spectra(donors, target.inputs)
        band_sha = array_hash(bands, "<f4")
        if band_sha != prior[i]["spectrum_sha256"]:
            raise ValueError("prior predicted bands differ")
        shuffled, changed = shuffle_feedback(params, carrier.mode, i)
        arms = {"pulse_only": carrier, "adaptive": resynthesize(carrier, params),
                "shuffled_feedback": resynthesize(carrier, shuffled)}
        scores, render_counts, carrier_hash, audio_hash = {}, {}, {}, {}
        for name, arm in arms.items():
            wave, render_counts[name] = previous.render(bands, arm, i)
            if len(wave) != len(target.pcm):
                raise ValueError("output duration changed")
            np.random.seed(20261201 + i)
            scores[name] = float(stoi(target.pcm.astype(np.float64), wave, 32000, extended=True))
            carrier_hash[name] = array_hash(arm.pulses, "<f8")
            audio_hash[name] = array_hash(wave, "<f8")
        if abs(scores["pulse_only"] - prior[i]["estoi"]["ordered"]) > 1e-7:
            raise ValueError("registered pulse-only score differs")
        delta = {name: scores["adaptive"] - scores[name] for name in ("pulse_only", "shuffled_feedback")}
        folds.append(dict(target=target.name, donors=[d.name for d in donors], **target.hashes,
                          input_band_f32le_sha256=band_sha, frames=len(bands), samples=len(target.pcm),
                          coverage=coverage(params, changed), render_counts=render_counts, estoi=scores,
                          adaptive_minus=delta, carrier_f64le_sha256=carrier_hash, waveform_f64le_sha256=audio_hash))
        print(target.name, scores, delta, flush=True)
    median = {field: {k: float(np.median([f[field][k] for f in folds])) for k in folds[0][field]}
              for field in ("estoi", "adaptive_minus")}
    passed = (median["estoi"]["adaptive"] >= .60 and min(median["adaptive_minus"].values()) >= .02
              and all(min(f["adaptive_minus"].values()) > 0 for f in folds))
    scripts = original.ROOT / "scripts"
    files = [Path(__file__), HERE/"protocol.md", PRIOR/"evaluate.py", PRIOR/"receipt.json",
             original.HERE/"score.py", original.PREPARER, *[scripts/(name+".py") for name in
             ("evs_direct_acoustics", "evs_direct_pulses", "evs_direct_adaptive_filter", "evs_direct_subframe_pitch",
              "evs_direct_gains")], original.ROOT/"work/evs_gcc_independent/EVS_cod",
             original.ROOT/"work/evs_gcc_independent/EVS_dec"]
    with args.out.open("x") as out:
        json.dump(dict(folds=folds, medians=median, passed_development_criterion=passed,
                       sha256={str(f.relative_to(original.ROOT)): sha(f) for f in files}), out,
                  indent=2, allow_nan=False)
        out.write("\n")


if __name__ == "__main__":
    main()
