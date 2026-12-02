"""Compare the registered TCX lattice acoustic correction with the prior field renderer."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np
from threadpoolctl import threadpool_limits

from filter_model import TOKENS, corrections, fit_correction, shift_within_mode

HERE = Path(__file__).resolve().parent
MUSIC = HERE.parent / "on-air-music-quality"
HARMONIC = HERE.parent / "tcx-harmonic-carrier"
sys.path[:0] = [str(HARMONIC), str(MUSIC)]
from holdout import DONORS, VISIBLE, digest, fit_spectrum, model, prepare, stock_pcm, synthesize
from predict import PROJECTIONS
import evaluate as score_module
LOW = 700 * np.expm1(np.log(10) * model.CENTERS / 2595) < 6400


def base_prediction(bundle, features):
    ridge, used, lo, hi = bundle
    return np.clip(ridge.predict(features[:, used]), lo, hi)


def train(donors, bands):
    base = fit_spectrum(donors)
    train_baselines = [base_prediction(base, source.features) for source in donors]
    return base, fit_correction(donors, train_baselines, [bands[s.name] for s in donors], LOW)


def render(base_rows, words, runs, coordinates, fit):
    delta = corrections(fit, words, runs)
    shuffled = shift_within_mode(delta, words[:, 0])
    outputs = {}
    for name, shape in (("baseline", None), ("ordered", delta), ("within_mode_shuffle", shuffled)):
        bands = base_rows.copy()
        if shape is not None:
            bands[:, LOW] += shape
        wave = np.empty((len(words), model.HOP), np.float64)
        for run in runs:
            wave[run] = synthesize(bands[run], coordinates[run])
        outputs[name] = (bands, np.clip(np.rint(wave), -32768, 32767).astype("<i2"))
    return outputs


def native(bundle, path):
    base, fit = bundle
    with np.load(path, allow_pickle=False) as archive:
        ticks = archive["ticks"].astype(np.int64)
        w, m = archive["direct_octets"], archive["direct_octet_mask"]
        available = m[:, :, VISIBLE].all(axis=2)
        coords = (ticks[:, None] * 20 + np.arange(20))[available]
        words = np.where(VISIBLE, w[available], np.uint8(0))
    if not len(coords) or np.any(np.diff(coords) <= 0):
        raise ValueError("invalid receiver timeline")
    runs = np.split(np.arange(len(coords)), np.flatnonzero(np.diff(coords) != 1) + 1)
    baseline = np.empty((len(coords), model.BANDS), np.float32)
    full_context = np.zeros(len(coords), bool)
    for run in runs:
        x = model.acoustic_features(words[run], np.broadcast_to(VISIBLE, words[run].shape))
        baseline[run] = base_prediction(base, x)
        full_context[run[2:-2]] = True
    return coords, full_context, words[:, 0], render(baseline, words, runs, coords, fit)


def measure(arms, indices, modes, pcm, bands, calibration):
    metrics = {}
    tcx = modes[indices] >= 0xfc
    if not np.any(tcx):
        raise ValueError("no comparable TCX frames")
    for name, (prediction, signal) in arms.items():
        wave = signal[indices]
        low_error = prediction[indices][:, LOW] - bands[:, LOW]
        low_error -= low_error.mean(axis=1, keepdims=True)
        shape_rmse = np.sqrt(np.mean(low_error[tcx].astype(float)**2, axis=-1)).mean()
        loss, active = score_module.lsd(wave, pcm)
        metrics[name] = dict(active_frames=active, lsd_50_to_8000_hz_db=loss,
                             mean_tcx_centered_low_band_rmse_db=float((20/np.log(10))*shape_rmse),
                             equivalent_erasure_percent=">75" if loss > calibration[-1] else
                             float(np.interp(loss, calibration, score_module.PERCENT)),
                             waveform_sha256=sha256(wave.tobytes()).hexdigest(),
                             spectrum_sha256=sha256(prediction[indices].astype("<f4").tobytes()).hexdigest())
    values = [metrics[k]["lsd_50_to_8000_hz_db"] for k in ("baseline", "ordered", "within_mode_shuffle")]
    return dict(scored_frames=len(indices), eligible_tcx_frames=int(tcx.sum()), arms=metrics,
                benefit_vs_baseline_db=values[0]-values[1], benefit_vs_shuffle_db=values[2]-values[1],
                erasure_percent=list(score_module.PERCENT), stock_erasure_curve_db=calibration)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--a1", type=Path, default=model.BASELINE)
    p.add_argument("--native", type=Path, default=model.ROOT / "work/dec01-iq/nov27-research")
    p.add_argument("--work", type=Path, required=True)
    args = p.parse_args()
    if digest(HERE / "protocol.md") != (HERE / "protocol.sha256").read_text().split()[0]:
        raise ValueError("protocol hash mismatch")
    args.work.mkdir(parents=True, exist_ok=True)
    # Only previous public holdout results are needed for these calibration curves.
    previous = json.loads((HARMONIC / "holdout-result.json").read_bytes())["folds"]
    with TemporaryDirectory(dir=args.work) as tmp, threadpool_limits(limits=1):
        pool = [prepare(name, file, args.a1, Path(tmp) / name) for name, file in DONORS]
        pcm = {s.name:stock_pcm(s) for s in pool}
        bands = {name:model.spectral_labels(signal.ravel()) for name, signal in pcm.items()}
        folds = {}
        for target, prior in zip(pool, previous, strict=True):
            if target.name != prior["target"]:
                raise ValueError("holdout source order differs")
            donor = [s for s in pool if s is not target]
            base, fit = train(donor, bands)
            coords = np.arange(len(target.words))
            arms = render(base_prediction(base, target.features), target.words, [coords], coords, fit)
            row = measure(arms, coords, target.words[:, 0], pcm[target.name], bands[target.name],
                          prior["lsd_low_erasure_curve_db"])
            if row["arms"]["baseline"]["waveform_sha256"] != prior["arms"]["noise"]["waveform_sha256"]:
                raise ValueError(f"{target.name}: published noise waveform differs")
            row["donors"] = [s.name for s in donor]
            folds[target.name] = row
            print(target.name, row["benefit_vs_baseline_db"], row["benefit_vs_shuffle_db"], flush=True)
        bundle = train(pool, bands)
        estimates = {}
        for ch, (iq_hash, projection_hash) in PROJECTIONS.items():
            iq = args.native / f"KCBS2_20261127T061722Z_{ch}kHz_IQ.wav"
            z = args.native / f"rf-{ch}/transport/direct-slots.npz"
            if digest(iq) != iq_hash or digest(z) != projection_hash:
                raise ValueError(f"{ch}: on-air input hash mismatch")
            estimates[ch] = native(bundle, z)
    # No historical programme PCM, labels or word stream enters either receiver estimate.
    ids, classes, full_pcm, _, _, ref_info = score_module.reference()
    excerpt = np.arange(score_module.START, score_module.STOP)
    refs = model.spectral_labels(full_pcm)[excerpt]
    wave = full_pcm.reshape(-1, model.HOP)[excerpt]
    previous_air = json.loads((MUSIC / "receipt.json").read_bytes())["receivers"]
    results = {}
    for ch, (coords, interior, modes, arms) in estimates.items():
        select = np.searchsorted(coords, ids[excerpt])
        if not np.array_equal(coords[select], ids[excerpt]) or not interior[select].all():
            raise ValueError("incomplete receiver excerpt or disjoint context")
        prior = previous_air[ch]
        calibration = [prior["erasure_curve_lsd_db"][str(i)]["mean"] for i in score_module.PERCENT]
        row = measure(arms, select, modes, wave, refs, calibration)
        if row["arms"]["baseline"]["waveform_sha256"] != prior["arms"]["ordered"]["in_memory_waveform_sha256"]:
            raise ValueError(f"{ch}: published noise waveform differs")
        row["reference_evidence"] = dict(Counter(classes[excerpt]))
        row["iq_and_projection_sha256"] = PROJECTIONS[ch]
        results[ch] = row
    metrics = ("benefit_vs_baseline_db", "benefit_vs_shuffle_db")
    medians = {k:float(np.median([f[k] for f in folds.values()])) for k in metrics}
    passed = all(results["3205"][k] >= 0.10 and medians[k] >= 0.10 and
                 all(f[k]>0 for f in folds.values()) for k in metrics)
    paths = (HERE / "protocol.md", Path(__file__), HERE / "filter_model.py",
             HARMONIC / "holdout.py", HARMONIC / "holdout-result.json", MUSIC / "receipt.json",
             MUSIC / "predict.py", MUSIC / "evaluate.py", model.HERE / "score.py")
    study = dict(registered_endpoint_met=passed, public_holdout_median=medians, folds=folds,
                 receivers=results, historical_reference=ref_info, visible_limb_tokens=TOKENS,
                 donor_hashes={s.name:s.provenance for s in pool},
                 hashes={str(path.relative_to(model.ROOT)):digest(path) for path in paths})
    (args.work / "result.json").write_text(json.dumps(study, indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
