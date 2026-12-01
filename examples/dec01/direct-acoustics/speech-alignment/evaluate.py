"""Separate stock codec timing, frozen spectral prediction, and phase on A1 development speech."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np
from pystoi import stoi
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "speech-generalization")]
import compare as augmentation
from prepare_korean import direct_words
from scipy import sparse
from sklearn.linear_model import Ridge

prior = augmentation.original
RATE = prior.RATE
HOP = prior.HOP
ENCODER_SKIP = 310
DECODER_TRIM = 74


def run(command):
    subprocess.run(command, check=True, capture_output=True)


def encoder_control(binaries, scratch):
    # A deterministic authored excitation; no measured signal or codec timing is used to create it.
    t = np.arange(5 * RATE) / RATE
    rng = np.random.default_rng(20261206)
    source = np.round(5000 * np.sin(2 * np.pi * (120 * t + 190 * t * t))
                      + 1500 * rng.uniform(-1, 1, len(t))).astype("<i2")
    plain, trimmed = scratch / "input.pcm", scratch / "suffix.pcm"
    source.tofile(plain)
    source[ENCODER_SKIP:].tofile(trimmed)
    a, b = scratch / "normal.192", scratch / "suffix.192"
    run([binaries / "EVS_cod", "-q", "-max_band", "SWB", "13200", "32", plain, a])
    run([binaries / "EVS_cod", "-q", "-no_delay_cmp", "-max_band", "SWB", "13200", "32", trimmed, b])
    expected_sha, actual_sha = prior.envelope.sha256(a), prior.envelope.sha256(b)
    if expected_sha != actual_sha:
        raise ValueError("encoder skip identity failed")
    return dict(author_samples=len(source), encoder_skip_samples=ENCODER_SKIP, input_sha256=prior.envelope.sha256(plain),
                normal_encoded_sha256=expected_sha, uncompensated_suffix_encoded_sha256=actual_sha)


def advance(x, samples):
    out = np.zeros_like(x)
    if samples > 0:
        out[:-samples] = x[samples:]
    elif samples < 0:
        out[-samples:] = x[:samples]
    else:
        out[:] = x
    return out


def check_target(root, fold, envelope_fold, binaries, scratch):
    folder = root / fold["target"]
    stream, ref = folder / "speech.192", folder / "clean.pcm"
    if prior.envelope.sha256(stream) != fold["stream_sha256"] or prior.envelope.sha256(ref) != fold["pcm_sha256"]:
        raise ValueError(f"{fold['target']}: source differs from A1")
    raw = scratch / "uncompensated.pcm"
    run([binaries / "EVS_dec", "-q", "-no_delay_cmp", "32", stream, raw])
    uncompensated = np.fromfile(raw, dtype="<i2")
    pcm = np.fromfile(ref, dtype="<i2")
    if len(pcm) != fold["held_out_samples"] or not np.array_equal(advance(uncompensated, DECODER_TRIM), pcm):
        raise ValueError(f"{fold['target']}: stock decoder trim identity failed")
    if prior.envelope.sha256(raw) != envelope_fold["pcm_sha256"]:
        raise ValueError("uncompensated decode differs from the previous measured reference")
    words = direct_words(stream)
    mask = np.broadcast_to(np.arange(33) % 3 != 1, words.shape)
    info = dict(samples=len(pcm), uncompensated_sha256=envelope_fold["pcm_sha256"],
                normal_sha256=fold["pcm_sha256"], encoded_sha256=fold["stream_sha256"], sample_mismatches=0)
    return prior.Source(fold["target"], prior.acoustic_features(words, mask), prior.spectral_labels(pcm), pcm, info)


def predictions(donors, test_features, extra):
    x = sparse.vstack([s.inputs for s in donors] + [extra[0]], format="csr")
    y = np.concatenate([s.labels for s in donors] + [extra[1]])
    keep = np.bincount(x.indices, minlength=x.shape[1]) > 0
    model = Ridge(alpha=50., solver="lsqr", tol=1e-5, max_iter=500)
    model.fit(x[:, keep], y)
    return np.clip(model.predict(test_features[:, keep]), y.min(axis=0), y.max(axis=0))


def phase_controls(predicted, target):
    """Reference phases only enter these diagnostic branches; use native nominal grid."""
    pcm = target.pcm.astype(np.float64)
    padded = np.pad(pcm, (HOP // 2, HOP // 2))
    out = {k: np.zeros_like(padded) for k in ("true_bins", "predicted_bands", "true_bands")}
    norm = np.zeros_like(padded)
    for i, (estimate, truth) in enumerate(zip(predicted, target.labels, strict=True)):
        region = slice(HOP * i, HOP * i + prior.WIDTH)
        spectrum = np.fft.rfft(padded[region] * prior.WINDOW)
        # The entire complex spectrum is retained for the identity control.
        out["true_bins"][region] += np.fft.irfft(spectrum) * prior.WINDOW
        phasor = np.exp(1j * np.angle(spectrum))
        for key, bands in (("predicted_bands", estimate), ("true_bands", truth)):
            mag = np.exp(np.interp(prior.BIN_MEL, prior.CENTERS, bands))
            out[key][region] += np.fft.irfft(phasor * mag) * prior.WINDOW
        norm[region] += prior.WINDOW ** 2
    central = slice(HOP // 2, HOP // 2 + len(pcm))
    return {key: audio[central] / norm[central] for key, audio in out.items()}


def difference_profile(predicted, truth):
    pred = np.diff(predicted.astype(np.float64), axis=0)
    ref = np.diff(truth.astype(np.float64), axis=0)[1:-1]
    denominator_ref = np.linalg.norm(ref)
    scores = {}
    for shift in (-1, 0, 1):
        start = 1 + shift
        part = pred[start:start + len(ref)]
        den = denominator_ref * np.linalg.norm(part)
        scores[str(shift)] = float(np.sum(part * ref) / den) if den else None
    return scores


def evaluate_fold(target, predicted, ordinal, published, oracle):
    def estoi(audio):
        np.random.seed(20261206 + ordinal)
        return float(stoi(target.pcm.astype(np.float64), audio, RATE, extended=True))

    noise = prior.synthesize(predicted, ordinal)
    shifted = {str(s): estoi(advance(noise, s)) for s in (0, DECODER_TRIM, -DECODER_TRIM, HOP, -HOP)}
    if abs(shifted["0"] - published["augmented"]["ordered"]["estoi"]) > 1e-8:
        raise ValueError("frozen nominal eSTOI not reproduced")
    reference_phase = phase_controls(predicted, target)
    identity_error = float(np.max(np.abs(reference_phase["true_bins"] - target.pcm)))
    if identity_error >= 1e-7:
        raise ValueError("reference phase/magnitude overlap-add identity failed")
    scores = dict(predicted_bands_noise_phase=shifted["0"], predicted_bands_reference_phase=estoi(reference_phase["predicted_bands"]),
                  true_bands_noise_phase=estoi(prior.synthesize(target.labels, ordinal)),
                  true_bands_reference_phase=estoi(reference_phase["true_bands"]),
                  true_bins_reference_phase=estoi(reference_phase["true_bins"]))
    if abs(scores["true_bands_noise_phase"] - oracle["oracle_bands_estoi"]) > 1e-8:
        raise ValueError("registered true-band noise score changed")
    window = 6 * RATE // HOP
    local = [difference_profile(predicted[i:i + window], target.labels[i:i + window])
             for i in range(0, len(predicted) - window + 1, window)]
    defined = [r for r in local if all(v is not None for v in r.values())]
    return dict(source=target.name, frames=len(predicted), stock=target.hashes,
                max_ola_identity_error_int16_units=identity_error, estoi_by_waveform_advance_samples=shifted,
                primary_advance_minus_nominal=shifted[str(DECODER_TRIM)] - shifted["0"], phase_controls_estoi=scores,
                band_derivative_cosine_by_prediction_advance_frames=difference_profile(predicted, target.labels),
                six_second_windows=len(local), six_second_windows_defined=len(defined),
                six_second_windows_preferring_zero=sum(r["0"] > max(r["-1"], r["1"]) for r in defined),
                predicted_spectra_sha256=hashlib.sha256(predicted.astype("<f4").tobytes()).hexdigest())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=augmentation.DEFAULT_MANIFEST)
    parser.add_argument("--development", type=Path, default=prior.ROOT / "work/dec01-iq/issue4-acelp/run1")
    parser.add_argument("--output", type=Path, default=HERE / "receipt.json")
    args = parser.parse_args()
    registered = augmentation.HERE / "receipt.json"
    oracle_path = prior.HERE / "oracle_bands_receipt.json"
    uncomp_path = HERE.parent / "envelope.json"
    published = json.loads(registered.read_bytes())
    oracle = json.loads(oracle_path.read_bytes())["folds"]
    uncomp = json.loads(uncomp_path.read_bytes())["sources"]
    binaries = prior.ROOT / "work/evs_gcc_independent"
    with threadpool_limits(limits=1), tempfile.TemporaryDirectory() as temp:
        scratch = Path(temp)
        enc = encoder_control(binaries, scratch)
        dev = [check_target(args.development, f, u, binaries, scratch) for f, u in zip(published["folds"], uncomp, strict=True)]
        extra = augmentation.read_extra(args.manifest)
        if extra[2]["manifest_sha256"] != published["extra"]["manifest_sha256"]:
            raise ValueError("training corpus differs from registered augmentation")
        folds = []
        for i, target in enumerate(dev):
            predicted = predictions([s for j,s in enumerate(dev) if i != j], target.inputs, extra)
            folds.append(evaluate_fold(target, predicted, i, published["folds"][i], oracle[i]))
            print(target.name, "complete", flush=True)
    files = [HERE / "protocol.md", Path(__file__), augmentation.HERE / "compare.py", augmentation.HERE / "prepare_korean.py",
             registered, oracle_path, uncomp_path, prior.HERE / "score.py", prior.PREPARER, binaries / "EVS_cod", binaries / "EVS_dec"]
    receipt = dict(encoder_control=enc, stock_decoder_trim_samples=DECODER_TRIM, sample_rate=RATE,
                   model="registered RAVDESS-augmented Ridge", training_manifest_sha256=extra[2]["manifest_sha256"],
                   folds=folds, median_primary_estoi_delta=float(np.median([f["primary_advance_minus_nominal"] for f in folds])),
                   medians={k:float(np.median([f["phase_controls_estoi"][k] for f in folds])) for k in folds[0]["phase_controls_estoi"]},
                   hashes={str(f.relative_to(prior.ROOT)): prior.envelope.sha256(f) for f in files})
    args.output.write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
