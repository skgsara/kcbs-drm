"""Generate the predeclared synthetic stock-EVS laboratory bank."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy.signal import lfilter


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from score import ROOT, fingerprint, stock_words


PROTOCOL = "42891fdc34e4cdef6cc83af588c0fd7c688a23554a54c67f71e71cc7ff330274"
RADII = (25, 50, 100)
ANCHORS = (250, 500, 750, 900, 950, 975, 1000, 1025, 1050, 1100, 1250, 1500, 2000, 2500, 3000, 3500)
LAGS = (1, 2, 5, 10)


def descriptors(words, positions=None):
    """Single two-second window. Pair bit changes at exact native slot spacings."""
    if positions is None:
        positions = np.arange(len(words))
    if words.shape != (len(positions), 22) or len(words) < 75 or np.any(np.diff(positions) <= 0):
        return None
    bits = np.unpackbits(words, axis=1)
    result = [bits.mean(axis=0)]
    for lag in LAGS:
        right = np.searchsorted(positions, positions + lag)
        left = np.flatnonzero(right < len(positions))
        left = left[positions[right[left]] == positions[left] + lag]
        if len(left) < 50:
            return None
        result.append((bits[left] != bits[right[left]]).mean(axis=0))
    return np.concatenate(result)


def draws(rng, low, high, count):
    return low + (high - low) * (np.arange(count) + rng.random(count)) / count


def bank_pass(encoder, split, trial, level, background):
    rng = np.random.default_rng([20261202, {"train": 11, "calibrate": 12, "test": 13}[split], trial])
    # Uniform over the outside range, with its two disjoint pieces joined.
    broad = draws(rng, 250, 3200, 32)
    broad[broad >= 850] += 300
    tones = [(float(hz), "continuous") for hz in np.r_[draws(rng, 850, 1150, 60), broad]]
    tones.extend((float(hz), "anchor") for hz in ANCHORS)
    tones.extend((np.nan, name) for name in ("silence", "white-noise", "colored-noise"))
    rng.shuffle(tones)
    time = np.arange(3 * 32000) / 32000
    amplitude = 32767 * 10 ** (level / 20)
    with TemporaryDirectory() as folder:
        pcm, stream = Path(folder)/"tones.pcm", Path(folder)/"encoded.192"
        with pcm.open("wb") as out:
            for hz, kind in tones:
                if np.isfinite(hz):
                    signal = amplitude * np.sin(2 * np.pi * hz * time + rng.uniform(0, 2 * np.pi))
                    if background is not None:
                        signal += rng.normal(0, 32767 * 10 ** (background / 20), len(time))
                elif kind == "silence":
                    signal = np.zeros(len(time))
                else:
                    signal = rng.normal(size=len(time))
                    if kind == "colored-noise":
                        signal = lfilter([1], [1, -.92], signal)
                    signal *= amplitude / (3 * np.sqrt(np.mean(signal ** 2)))
                out.write(np.rint(np.clip(signal, -32768, 32767)).astype("<i2").tobytes())
        subprocess.run([encoder, "-q", "-max_band", "SWB", "13200", "32", pcm, stream],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        words = stock_words(stream)
    count = 150 * len(tones)
    if not count <= len(words) <= count + 1:
        raise ValueError("stock EVS did not preserve stimulus timing")
    windows = words[:count].reshape(len(tones), 150, 22)[:, 50:]
    return [(split, hz, kind, level, trial, descriptors(word)) for (hz, kind), word in zip(tones, windows, strict=True)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--encoder", type=Path, default=ROOT / "work/evs_gcc_independent/EVS_cod")
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    if fingerprint(HERE / "protocol.md") != PROTOCOL:
        raise ValueError("changed preregistration")
    passes = [("train", 2*i+j, db, bg) for i, db in enumerate(range(-7,-38,-5)) for j,bg in enumerate((None,-51))]
    passes += [("calibrate", i, db, -54 if i % 2 else None) for i, db in enumerate((-10, -19, -28, -35))]
    passes += [("test", i, -8.5 - 4*i, -53 if i % 2 else None) for i in range(8)]
    with ThreadPoolExecutor(max_workers=args.workers) as workers:
        jobs = [workers.submit(bank_pass, args.encoder, *parameters) for parameters in passes]
        records = [record for job in jobs for record in job.result()]
    split, hz, kind, level, trial, x = zip(*records, strict=True)
    with args.output.open("xb") as out:
        np.savez_compressed(out, split=split, hz=hz, kind=kind, level=level, trial=trial, x=x,
                            encoder_sha256=fingerprint(args.encoder), generator_sha256=fingerprint(Path(__file__)),
                            stock_reader_sha256=fingerprint(HERE.parent / "score.py"), protocol_sha256=PROTOCOL)


if __name__ == "__main__":
    main()
