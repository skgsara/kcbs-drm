"""Score the sealed continuous authored programme against its independent stock reference."""
import argparse
from hashlib import file_digest, sha256
import json
from pathlib import Path
import warnings

import numpy as np
from pystoi import stoi
from threadpoolctl import threadpool_limits

from selector import HOP, REGISTERED_PROTOCOL, mix


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
WORK = ROOT / "work/dec02-spectrum/programme-selection/controls"
CONTROL = "9a0d0ff1370cc0a235d8aab5d863f9b7db100f63989e3c9d712bb0514d5423d1"
CODE = "6fe542a2b1c7b1da09da1173ec89fd6a0ea23b642165cfa591a5562dc893b7ea"
N = 4440
ARMS = ("mix", "speech", "music")
WINDOW = np.hanning(HOP).astype(np.float32)
FREQ = np.fft.rfftfreq(HOP, 1 / 32000)
LOW = (FREQ >= 50) & (FREQ < 8000)
SEED = 20270116


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def fingerprint(array):
    return sha256(np.ascontiguousarray(array).tobytes()).hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def frozen(work):
    report = load(work / "seal.json")
    arrays = None
    for key in ("a", "b"):
        pin = report["variants"][key]
        archive = work / pin["file"]
        if digest(archive) != pin["sha256"]:
            raise ValueError("wrong prospective PCM archive")
        with np.load(archive, allow_pickle=False) as f:
            data = {name: f[name] for name in ("coords", "words", "speech", "music", "mix", "center_weights")}
        for name, value in data.items():
            if fingerprint(value) != pin["arrays_sha256"][name]:
                raise ValueError("wrong frozen array " + key + "/" + name)
            if arrays is not None:
                np.testing.assert_array_equal(value, arrays[name])
        if (data["words"].shape != (N, 33) or data["words"].dtype != np.uint8 or
                data["coords"].shape != (N,) or not np.all(np.diff(data["coords"]) == 1)):
            raise ValueError("incomplete or discontinuous authored native timeline")
        for k in ARMS:
            if data[k].shape != (N, HOP) or data[k].dtype != np.dtype("<i2"):
                raise ValueError("incomplete signed specialist or mixed PCM")
        candidate, centers = mix(data["words"][:, 0], data["speech"], data["music"])
        np.testing.assert_array_equal(candidate, data["mix"])
        np.testing.assert_array_equal(centers, data["center_weights"])
        arrays = data
    return arrays


def transitions(states, segments):
    changed = np.flatnonzero(states[1:] != states[:-1]) + 1
    records = []
    assigned = set()
    for row in segments[1:]:
        boundary = row["start_word"]
        new = row["kind"] == "music"
        eligible = [int(i) for i in changed if abs(int(i) - boundary) <= 50
                    and len(states[i:i+5]) == 5 and np.all(states[i:i+5] == new)
                    and np.any(states[max(0, i-50):i] != new)]
        best = min(eligible, key=lambda i: (abs(i - boundary), i)) if eligible else None
        if best is not None:
            assigned.add(best)
        records.append(dict(change_at_word=boundary, new_kind=row["kind"], detected_word=best,
                            signed_delay_seconds=(best - boundary) / 50 if best is not None else None))
    return dict(boundaries=records, full_state_changes=[int(i) for i in changed],
                extra_changes=[int(i) for i in changed if i not in assigned],
                captured=sum(r["detected_word"] is not None for r in records))


def estoi(ref, signal, seed):
    np.random.seed(seed)
    with warnings.catch_warnings():
        warnings.filterwarnings("error", message="Not enough STFT frames.*", category=RuntimeWarning)
        try:
            return float(stoi(ref.ravel().astype(float), signal.ravel().astype(float), 32000, extended=True))
        except RuntimeWarning:
            return None


def db_spectra(samples):
    return 20 * np.log10(1 + np.abs(np.fft.rfft(samples.astype(np.float32) * WINDOW, axis=1))[:, LOW])


def block_ci(gains, counts, ordinal):
    gains = np.asarray(gains)
    counts = np.asarray(counts)
    if not len(gains) or not counts.any():
        return None
    rng = np.random.default_rng([SEED, 81, ordinal, len(gains)])
    draws = rng.integers(0, len(gains), (10000, len(gains)))
    den = counts[draws].sum(axis=1)
    return np.quantile(gains[draws].sum(axis=1)[den > 0] / den[den > 0], [.025, .975]).tolist()


def quality(data, target, kind, sl, ordinal):
    ref = target[sl]
    if kind == "speech":
        scores = {k: estoi(ref, data[k][sl], SEED + ordinal) for k in ARMS}
        if any(v is None for v in scores.values()):
            raise ValueError("complete speech segment has insufficient usable speech")
        gains = []
        for i in range(len(ref) // 50):
            block = slice(sl.start + 50*i, sl.start + 50*(i+1))
            own = estoi(target[block], data["speech"][block], SEED + 100*ordinal + i)
            mixed = estoi(target[block], data["mix"][block], SEED + 100*ordinal + i)
            if own is not None and mixed is not None:
                gains.append(mixed - own)
        return dict(metric="ext_STOI", scores=scores, loss_against_correct_specialist=scores["speech"] - scores["mix"],
                    scorable_1s_blocks=len(gains), mixed_minus_speech_1s_mean_95pct=block_ci(gains, np.ones(len(gains)), ordinal))
    active = np.mean(ref.astype(np.float32) ** 2, axis=1) > (32768 * 10 ** (-60 / 20)) ** 2
    original = db_spectra(ref)
    errors = {k: np.sqrt(np.mean((db_spectra(data[k][sl]) - original)**2, axis=1)) for k in ARMS}
    scores = {k: float(np.mean(v[active])) for k, v in errors.items()}
    block = np.arange(len(ref)) // 50
    n_blocks = int(block[-1]) + 1
    diff = errors["mix"].astype(float) - errors["music"]
    sums = np.bincount(block[active], weights=diff[active], minlength=n_blocks)
    counts = np.bincount(block[active], minlength=n_blocks)
    return dict(metric="active_50_8000_Hz_low_band_LSD_dB", scores=scores,
                loss_against_correct_specialist=scores["mix"] - scores["music"], active_words=int(active.sum()),
                scorable_1s_blocks=int(np.count_nonzero(counts)), mixed_minus_music_95pct_db=block_ci(sums, counts, ordinal))


def score(work, output):
    if (digest(HERE / "protocol.md") != REGISTERED_PROTOCOL or digest(HERE / "controls-protocol.md") != CONTROL
            or digest(HERE / "selector.py") != CODE):
        raise ValueError("registered selector or authored recipe changed")
    data = frozen(work)
    label_file = work / "reference.json"
    reference = load(label_file)
    stock_path = work / reference["stock_file"]
    if digest(stock_path) != reference["stock_sha256"]:
        raise ValueError("incorrect stock array")
    target = np.load(stock_path, allow_pickle=False)
    if target.shape != (N,HOP) or target.dtype != np.dtype("<i2") or fingerprint(target) != reference["stock_pcm_sha256"]:
        raise ValueError("wrong decoded comparison or timeline")
    segments = reference["segments"]
    if (len(segments) != 8 or [r["kind"] for r in segments] != ["speech","music"] * 4
            or [r["start_word"] for r in segments] != [0,480,1020,1740,2400,3000,3240,3840]
            or [r["end_word"] for r in segments] != [480,1020,1740,2400,3000,3240,3840,N]):
        raise ValueError("wrong held-out programme schedule")
    states = data["center_weights"] >= .5
    transitions_report = transitions(states, segments)
    results = []
    for i, row in enumerate(segments):
        kind, lo, hi = row["kind"], row["start_word"], row["end_word"]
        center = slice(lo + 25, hi - 25)
        correct = states[center] if kind == "music" else ~states[center]
        results.append(dict(source=row["source"], kind=kind, start_word=lo, end_word=hi,
                            active_transform_word_fraction=float(np.mean(data["words"][lo:hi,0] >= 0xf8)),
                            interior_words=len(correct), correct_interior_words=int(correct.sum()),
                            correct_interior_fraction=float(np.mean(correct)),
                            full_segment=quality(data, target, kind, slice(lo,hi), i),
                            interior=quality(data, target, kind, center, i + 20)))
    summary = {}
    for kind in ("speech", "music"):
        subset = [r for r in results if r["kind"] == kind]
        summary[kind] = dict(
            correct_interior_fraction=sum(r["correct_interior_words"] for r in subset) / sum(r["interior_words"] for r in subset),
            median_full_loss_against_correct_specialist=float(np.median([r["full_segment"]["loss_against_correct_specialist"] for r in subset])))
    gates = dict(interior_speech=summary["speech"]["correct_interior_fraction"] >= .90,
                 interior_music=summary["music"]["correct_interior_fraction"] >= .90,
                 captures_all_transitions=transitions_report["captured"] == 7,
                 median_speech_loss=summary["speech"]["median_full_loss_against_correct_specialist"] <= .010,
                 median_music_loss=summary["music"]["median_full_loss_against_correct_specialist"] <= .50)
    result = dict(protocol_sha256=REGISTERED_PROTOCOL, authored_protocol_sha256=CONTROL, selector_sha256=CODE,
                  forecast_seal_sha256=digest(work / "seal.json"), scoring_reference_sha256=digest(label_file),
                  scorer_sha256=digest(Path(__file__)), words=N, duration_seconds=N/50,
                  identical_modes_and_all_outputs_despite_filler=True, transition=transitions_report,
                  segments=results, summary=summary, gates=gates, passes_authored_gate=all(gates.values()))
    with output.open("x") as f:
        json.dump(result, f, indent=2, allow_nan=False)
        f.write("\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path, default=WORK)
    p.add_argument("--output", type=Path, default=HERE / "mixed-result.json")
    args = p.parse_args()
    with threadpool_limits(limits=1):
        score(args.work, args.output)
