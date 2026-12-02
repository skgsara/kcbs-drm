"""Test phase from directly transmitted EVS innovation pulses on four speech development sources."""
import argparse
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np
from pystoi import stoi
from scipy import sparse
from scipy.signal import resample_poly
from sklearn.linear_model import Ridge

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "synthesis"))
import score as original
from evs_direct_pulses import fixed_codebook_pulses


@dataclass
class Carrier:
    pulses: np.ndarray
    eligible: np.ndarray
    mode: np.ndarray


def prepare_pair(ordinal, source_cache, scratch_root, prior):
    """Only masked, observed octets enter either inference representation."""
    name, filename, seconds = original.envelope.SOURCES[ordinal]
    source = source_cache / "sources" / name / filename
    binaries = original.ROOT / "work/evs_gcc_independent"
    digest = original.envelope.sha256
    if prior["target"] != name or digest(source) != prior["source_sha256"]:
        raise ValueError(f"{name}: source differs from original registered evaluation")
    with tempfile.TemporaryDirectory(dir=scratch_root) as tmp:
        tmp = Path(tmp)
        stream = original.envelope.create_stream(source, seconds, binaries / "EVS_cod", tmp)
        if digest(stream) != prior["stream_sha256"]:
            raise ValueError(f"{name}: different encoded stream")
        stock = tmp / "stock.pcm"
        subprocess.run([binaries / "EVS_dec", "-q", "32", stream, stock], check=True, capture_output=True)
        if digest(stock) != prior["pcm_sha256"]:
            raise ValueError(f"{name}: different reference PCM")
        pcm = np.fromfile(stock, dtype="<i2")
        rows = np.fromfile(stream, dtype="<u2").reshape(-1, 266)
        if len(pcm) != len(rows) * original.HOP or len(rows) != prior["frames"]:
            raise ValueError(f"{name}: wrong number of samples or frames")
        visible = np.arange(33) % 3 != 1
        words = np.zeros((len(rows), 33), dtype=np.uint8)
        words[:, visible] = np.packbits(rows[:, 2:][:, np.repeat(visible, 8)] == 0x81, axis=1)
        mask = np.broadcast_to(visible, words.shape)
        pulses, tracks = fixed_codebook_pulses(words, mask)
        acoustic = original.Source(name, original.acoustic_features(words, mask), original.spectral_labels(pcm),
                                   pcm, {k: prior[k] for k in ("source_sha256", "stream_sha256", "pcm_sha256")})
    return acoustic, Carrier(pulses.reshape(-1, 256), tracks.any(axis=(1, 2)), words[:, 0])


def predict_spectra(donors, target_features):
    """Reapply the exact frozen ../synthesis/score.py ridge fit."""
    training = sparse.vstack([s.inputs for s in donors], format="csr")
    labels = np.concatenate([s.labels for s in donors])
    keep = np.bincount(training.indices, minlength=training.shape[1]) > 0
    model = Ridge(alpha=50., solver="lsqr", tol=1e-5, max_iter=500)
    model.fit(training[:, keep], labels)
    return np.clip(model.predict(target_features[:, keep]), labels.min(axis=0), labels.max(axis=0))


def shuffle_pulses(carrier, ordinal):
    shuffled = carrier.pulses.copy()
    for mode in np.unique(carrier.mode[carrier.eligible]):
        index = np.flatnonzero((carrier.mode == mode) & carrier.eligible)
        rng = np.random.Generator(np.random.PCG64([20261204, ordinal, int(mode)]))
        shuffled[index] = carrier.pulses[rng.permutation(index)]
    return Carrier(shuffled, carrier.eligible, carrier.mode)


def render(bands, carrier, ordinal):
    width, hop = original.WIDTH, original.HOP
    upsampled = resample_poly(carrier.pulses.ravel().astype(np.float64), 5, 2)
    if len(upsampled) != len(bands) * hop:
        raise ValueError("carrier and predicted spectra differ in duration")
    wave = np.pad(upsampled, (hop // 2, hop // 2))
    frames = np.lib.stride_tricks.sliding_window_view(wave, width)[::hop]
    rng = np.random.Generator(np.random.PCG64([20261202, ordinal]))
    out = np.zeros(len(wave))
    norm = np.zeros_like(out)
    freq = np.fft.rfftfreq(width, 1 / original.RATE)
    low = (freq > 0) & (freq <= 6000)
    bins_used = 0
    for i, log_bands in enumerate(bands):
        mag = np.exp(np.interp(original.BIN_MEL, original.CENTERS, log_bands))
        phase = rng.uniform(-np.pi, np.pi, len(original.BIN_MEL))
        phase[[0, -1]] = np.where(phase[[0, -1]] >= 0, 0, np.pi)
        if carrier.eligible[i]:
            spectrum = np.fft.rfft(original.WINDOW * frames[i])
            amplitude = np.abs(spectrum)
            use = low & (amplitude > max(1e-9, amplitude.max() * 1e-6))
            bins_used += int(use.sum())
            phase[use] = np.angle(spectrum[use])
        segment = np.fft.irfft(mag * np.exp(1j * phase))
        win = slice(i * hop, i * hop + width)
        out[win] += segment * original.WINDOW
        norm[win] += original.WINDOW ** 2
    take = slice(hop // 2, hop // 2 + len(upsampled))
    coverage = dict(eligible_frames=int(carrier.eligible.sum()), frames=len(bands), pulse_phase_bins=bins_used,
                    all_bins=len(bands) * len(freq), core_band_bins=len(bands) * int(low.sum()))
    return out[take] / norm[take], coverage


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--baseline", type=Path, default=original.BASELINE)
    p.add_argument("--workdir", type=Path, default=original.ROOT / "work/dec01-iq/direct-pulse-synthesis")
    p.add_argument("--output", type=Path, default=HERE / "receipt.json")
    args = p.parse_args()
    args.workdir.mkdir(exist_ok=True, parents=True)
    prior_path = original.HERE / "receipt.json"
    prior = json.loads(prior_path.read_text())
    pairs = [prepare_pair(i, args.baseline, args.workdir, r) for i, r in enumerate(prior["folds"])]
    records = []
    for i, (s, carrier) in enumerate(pairs):
        donors = [other for j, (other, _) in enumerate(pairs) if j != i]
        bands = predict_spectra(donors, s.inputs)
        ref = s.pcm.astype(np.float64)
        baseline = float(stoi(ref, original.synthesize(bands, i), original.RATE, extended=True))
        if abs(baseline - prior["folds"][i]["estoi"]["observed"]) > 1e-8:
            raise ValueError(f"{s.name}: original no longer reproduces")
        scores, coverage = {}, {}
        for label, variant in (("ordered", carrier), ("shuffled", shuffle_pulses(carrier, i))):
            audio, counts = render(bands, variant, i)
            if audio.shape != ref.shape or not np.isfinite(audio).all():
                raise ValueError("invalid rendered samples")
            coverage[label] = counts
            scores[label] = float(stoi(ref, audio, original.RATE, extended=True))
        records.append(dict(target=s.name, donors=[d.name for d in donors], **s.hashes,
                            spectrum_sha256=hashlib.sha256(bands.astype("<f4").tobytes()).hexdigest(),
                            coverage=coverage, estoi=dict(original=baseline, **scores),
                            delta_vs_original=scores["ordered"] - baseline,
                            delta_vs_shuffled=scores["ordered"] - scores["shuffled"]))
        print(s.name, "finished", flush=True)
    ordered = float(np.median([r["estoi"]["ordered"] for r in records]))
    d_base = float(np.median([r["delta_vs_original"] for r in records]))
    d_shuf = float(np.median([r["delta_vs_shuffled"] for r in records]))
    eligible = (ordered >= .60 and d_base >= .02 and d_shuf >= .02 and
                all(min(r["delta_vs_original"], r["delta_vs_shuffled"]) > 0 for r in records))
    tracked = [HERE / "protocol.md", Path(__file__), prior_path, original.HERE / "score.py", original.PREPARER,
               original.ROOT / "scripts/evs_direct_pulses.py", original.ROOT / "scripts/evs_direct_acoustics.py",
               original.ROOT / "work/evs_gcc_independent/EVS_cod", original.ROOT / "work/evs_gcc_independent/EVS_dec"]
    receipt = dict(method="Directly received pre-shaping pulse phase and frozen predicted band magnitudes",
                   folds=records, median_ordered_estoi=ordered, median_gain_over_original=d_base,
                   median_gain_over_shuffled=d_shuf, broadcast_demonstration_eligible=eligible,
                   hashes={str(f.relative_to(original.ROOT)): original.envelope.sha256(f) for f in tracked})
    args.output.write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
