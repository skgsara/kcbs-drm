"""Cross-source acoustic synthesis from directly observed octets and codec fields."""
import argparse
from dataclasses import dataclass
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

import numpy as np
from pystoi import stoi
from scipy import sparse
from scipy.signal.windows import hann
from sklearn.linear_model import Ridge

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
BASELINE = ROOT / "work/dec01-iq/a1-baseline"
sys.path.insert(0, str(ROOT / "scripts"))
from evs_direct_acoustics import generic_midframe_pitch, scaled_innovation_energy

# Reuse the isolated A1 source preparation and stream generator.
PREPARER = HERE.parent / "score.py"
spec = importlib.util.spec_from_file_location("envelope_score", PREPARER)
envelope = importlib.util.module_from_spec(spec)
spec.loader.exec_module(envelope)
RATE, HOP, WIDTH, BANDS = 32000, 640, 1280, 32
WINDOW = np.sqrt(hann(WIDTH, sym=False))
BIN_MEL = 2595 * np.log10(1 + np.fft.rfftfreq(WIDTH, 1 / RATE) / 700)
EDGES = np.linspace(BIN_MEL[0], BIN_MEL[-1], BANDS + 1)
CENTERS = (EDGES[1:] + EDGES[:-1]) / 2
BAND_ID = np.clip(np.searchsorted(EDGES, BIN_MEL, side="right") - 1, 0, BANDS - 1)


@dataclass
class Source:
    name: str
    inputs: sparse.csr_matrix
    labels: np.ndarray
    pcm: np.ndarray
    hashes: dict


def acoustic_features(direct, mask):
    # Fixed integer column offsets implement exact one-hot encoding without fitting a vocabulary.
    mode = direct[:, 0].astype(np.int32)
    family = mode >> 3
    columns = []
    width = 0

    def add(values, classes):
        nonlocal width
        columns.append(np.asarray(values, dtype=np.int32) + width)
        width += classes

    add(mode, 256)
    add(family, 32)
    for k in range(1, 33):
        if k % 3 == 1:
            continue
        for nibble in (direct[:, k] >> 4, direct[:, k] & 15):
            add(nibble, 16)
            add(16 * family + nibble, 32 * 16)

    energy, _ = scaled_innovation_energy(direct, mask)
    _, _, pitch = generic_midframe_pitch(direct, mask)
    add(energy.astype(np.int32) + 1, 33)
    bucket = np.zeros(len(direct), dtype=np.int32)
    known = np.isfinite(pitch)
    bucket[known] = 1 + np.clip(np.floor(6 * np.log2(pitch[known] / 40)), 0, 47).astype(np.int32)
    add(bucket, 49)
    array = np.stack(columns, axis=1)
    positions = np.arange(len(direct))
    context = np.concatenate([array[np.clip(positions + offset, 0, len(direct) - 1)] + i * width
                              for i, offset in enumerate((-1, 0, 1))], axis=1)
    row_ptr = np.arange(len(direct) + 1, dtype=np.int32) * context.shape[1]
    return sparse.csr_matrix((np.ones(context.size, dtype=np.float32), context.ravel(), row_ptr),
                             shape=(len(direct), 3 * width))


def spectral_labels(pcm):
    # An unnormalized float64 FFT in int16 sample units as registered.
    padded = np.pad(pcm, (HOP // 2, HOP // 2))
    framed = np.lib.stride_tricks.sliding_window_view(padded, WIDTH)[::HOP]
    power = np.abs(np.fft.rfft(framed * WINDOW)) ** 2
    assert np.bincount(BAND_ID, minlength=BANDS).min() > 0
    return np.stack([np.log(np.maximum(np.sqrt(power[:, BAND_ID == i].mean(axis=1)), 1))
                     for i in range(BANDS)], axis=1).astype(np.float32)


def prepare(ordinal, baseline, binaries):
    name, filename, seconds = envelope.SOURCES[ordinal]
    reference = json.loads((baseline / (name + ".json")).read_text())
    source = baseline / "sources" / name / filename
    input_hash = envelope.sha256(source)
    if input_hash != reference["input_sha256"]:
        raise ValueError("A1 source input changed")
    with tempfile.TemporaryDirectory() as temp:
        temp = Path(temp)
        stream = envelope.create_stream(source, seconds, binaries / "EVS_cod", temp)
        stream_hash = envelope.sha256(stream)
        if stream_hash != reference["encoder_stream_sha256"]:
            raise ValueError("A1 encoded stream mismatch")
        stock_pcm = temp / "stock.raw"
        subprocess.run([binaries / "EVS_dec", "-q", "32", stream, stock_pcm], capture_output=True, check=True)
        pcm_hash = envelope.sha256(stock_pcm)
        pcm = np.fromfile(stock_pcm, dtype="<i2")
        rows = np.fromfile(stream, dtype="<u2").reshape(-1, 266)
        if len(rows) != reference["frames"] or len(pcm) != len(rows) * HOP:
            raise ValueError("A1 reference or duration mismatch")
        if not (np.all(rows[:, 0] == 0x6b21) and np.all(rows[:, 1] == 264)):
            raise ValueError("expected all-good 264-bit G.192 words")
        # Only select columns before packing bytes. Opaque payload bits never enter the feature matrix.
        visible = np.arange(33) % 3 != 1
        bit_columns = np.repeat(visible, 8)
        direct = np.zeros((len(rows), 33), dtype=np.uint8)
        direct[:, visible] = np.packbits(rows[:, 2:][:, bit_columns] == 0x81, axis=1)
        mask = np.broadcast_to(visible, direct.shape)
        feats = acoustic_features(direct, mask)
    return Source(name, feats, spectral_labels(pcm), pcm,
                  dict(source_sha256=input_hash, stream_sha256=stream_hash, pcm_sha256=pcm_hash))


def synthesize(logmag, ordinal):
    n = len(logmag)
    phases = np.random.Generator(np.random.PCG64([20261202, ordinal]))
    out = np.zeros(n * HOP + HOP)
    norm = np.zeros_like(out)
    for i, bands in enumerate(logmag):
        magnitude = np.exp(np.interp(BIN_MEL, CENTERS, bands))
        phase = phases.uniform(-np.pi, np.pi, len(BIN_MEL))
        phase[[0, -1]] = np.where(phase[[0, -1]] >= 0, 0, np.pi)
        frame = np.fft.irfft(magnitude * np.exp(1j * phase))
        win = slice(i * HOP, i * HOP + WIDTH)
        out[win] += frame * WINDOW
        norm[win] += WINDOW ** 2
    take = slice(HOP // 2, HOP // 2 + n * HOP)
    return out[take] / norm[take]


def measure(sources, target_index):
    target = sources[target_index]
    donors = [s for i, s in enumerate(sources) if i != target_index]
    training = sparse.vstack([s.inputs for s in donors], format="csr")
    labels = np.concatenate([s.labels for s in donors])
    # Keep only columns observed in the donors; unused columns have zero ridge coefficient.
    keep = np.bincount(training.indices, minlength=training.shape[1]) > 0
    model = Ridge(alpha=50., solver="lsqr", tol=1e-5, max_iter=500)
    model.fit(training[:, keep], labels)
    estimated = np.clip(model.predict(target.inputs[:, keep]), labels.min(axis=0), labels.max(axis=0))
    order = np.random.Generator(np.random.PCG64([20261203, target_index])).permutation(len(estimated))
    result = {}
    for label, band_frames in (("observed", estimated), ("shuffled", estimated[order])):
        # Ridge is applied independently to each complete contextual row, so shuffling its predictions
        # is identical to shuffling the contextual input rows before applying this model.
        audio = synthesize(band_frames, target_index)
        if audio.shape != target.pcm.shape or not np.isfinite(audio).all():
            raise ValueError("invalid synthesized audio")
        result[label] = float(stoi(target.pcm.astype(np.float64), audio, RATE, extended=True))
    return dict(target=target.name, donors=[s.name for s in donors], frames=target.inputs.shape[0],
                samples=len(target.pcm), donor_frames=training.shape[0], active_columns=int(keep.sum()),
                max_solver_iterations=int(max(model.n_iter_)), **target.hashes, estoi=result,
                difference=result["observed"] - result["shuffled"])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--baseline", type=Path, default=BASELINE)
    p.add_argument("--output", type=Path, default=HERE / "receipt.json")
    args = p.parse_args()
    binaries = ROOT / "work/evs_gcc_independent"
    inputs = [prepare(i, args.baseline, binaries) for i in range(len(envelope.SOURCES))]
    records = []
    for i in range(len(inputs)):
        started = time.monotonic()
        records.append(measure(inputs, i))
        print(inputs[i].name, "scored in", round(time.monotonic() - started), "seconds", flush=True)
    median = float(np.median([r["estoi"]["observed"] for r in records]))
    gain = float(np.median([r["difference"] for r in records]))
    passed = median >= .60 and gain >= .05 and all(r["difference"] > 0 for r in records)
    hashes = {str(path.relative_to(ROOT)): envelope.sha256(path) for path in
              (HERE / "protocol.md", Path(__file__), PREPARER, ROOT / "scripts/evs_direct_acoustics.py",
               binaries / "EVS_dec", binaries / "EVS_cod")}
    payload = dict(method="Leave-one-source-out direct-acoustic regression and noise vocoder",
                   hashes=hashes, folds=records, median_estoi=median, median_paired_difference=gain,
                   broadcast_demonstration_eligible=passed)
    args.output.write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
