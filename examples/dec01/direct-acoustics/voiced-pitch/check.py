"""Test received pitch bounds against the stock decoder and an acoustic period measurement."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy.signal import resample_poly

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
from evs_voiced_pitch_bounds import voiced_pitch_bounds
from test_evs_direct_subframe_pitch import PROBE


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def stock_probe(tmp):
    src = ROOT / "work/ref/evs/src/c-code"
    hook = tmp / "observe.c"
    hook.write_text(PROBE)
    sources = [c for lib in ("lib_com", "lib_dec") for c in sorted((src / lib).glob("*.c"))]
    binary = tmp / "observe"
    subprocess.run(["gcc", "-O0", "-std=gnu99", "-fno-strict-aliasing",
                    *["-I" + str(src / lib) for lib in ("lib_com", "lib_dec", "lib_enc")],
                    *sources, hook, "-Wl,--wrap=read_indices,--wrap=pit_decode", "-lm", "-o", binary], check=True)
    return binary


def measure_period(windows):
    """First YIN minimum with a 256-pair baseline centered at each lag."""
    lags = np.arange(1, 233)
    output = np.full(len(windows), np.nan)
    for offset in range(0, len(windows), 128):
        batch = windows[offset:offset + 128]
        squared = np.empty((len(batch), len(lags)))
        for j, lag in enumerate(lags):
            start = (512 - 256 - lag) // 2
            delta = batch[:, start:start + 256] - batch[:, start + lag:start + lag + 256]
            squared[:, j] = np.sum(delta * delta, axis=1)
        denom = np.cumsum(squared, axis=1)
        cmnd = np.divide(squared * lags, denom, out=np.ones_like(denom), where=denom > 0)
        for row, value in enumerate(cmnd):
            lo, mid, hi = value[15:230], value[16:231], value[17:232]
            at = np.flatnonzero((mid < .15) & (mid <= lo) & (mid < hi))
            if len(at):
                i = at[0]
                adjust = (lo[i] - hi[i]) / (2 * (lo[i] - 2 * mid[i] + hi[i]))
                output[offset + row] = 17 + i + np.clip(adjust, -.5, .5)
    return output


def compare_pcm(pcm, words, low, high, ordinal):
    frames = np.flatnonzero(np.isfinite(low).all(axis=1))
    lo, hi = low[frames], high[frames]
    modes = words[frames, 0]
    audio = resample_poly(pcm.astype(np.float64), 2, 5)
    centers = frames[:, None] * 256 + np.arange(4) * 64 + 32
    interior = (centers >= 256) & (centers + 256 <= len(audio))
    ref = np.full(lo.shape, np.nan)
    windows = np.lib.stride_tricks.sliding_window_view(audio, 512)
    ref[interior] = measure_period(windows[centers[interior] - 256])
    valid = np.isfinite(ref)
    def hit(a, b):
        return float(np.mean(((a - .5 <= ref) & (ref <= b + .5))[valid]))
    rng = np.random.default_rng([20261218, ordinal])
    shuffles = []
    for _ in range(31):
        perm = np.arange(len(frames))
        for mode in np.unique(modes):
            at = np.flatnonzero(modes == mode)
            perm[at] = rng.permutation(at)
        shuffles.append(hit(lo[perm], hi[perm]))
    error = np.abs(12 * np.log2((np.sqrt(lo * hi) / ref)[valid]))
    return dict(eligible_subframes=int(interior.sum()), periodic_subframes=int(valid.sum()),
                interval_hit=hit(lo, hi), within_mode_shuffle_hits=shuffles,
                mean_shuffled_hit=float(np.mean(shuffles)), midpoint_median_abs_semitones=float(np.median(error)),
                midpoint_within_one_semitone=float(np.mean(error <= 1)))


def compare_stock(source, pinned, binary, tmp, ordinal):
    stream, pcm_file = source / "speech.192", source / "clean.pcm"
    if digest(stream) != pinned["stream_sha256"] or digest(pcm_file) != pinned["clean_sha256"]:
        raise ValueError(f"unexpected stock input {source}")
    rows = np.fromfile(stream, "<u2").reshape(-1, 266)
    if not np.all(rows[:, :2] == [0x6b21, 264]):
        raise ValueError("expected a continuous 264-bit stock stream")
    visible = np.arange(33) % 3 != 1
    words = np.zeros((len(rows), 33), np.uint8)
    words[:, visible] = np.packbits(rows[:, 2:][:, np.repeat(visible, 8)] == 0x81, axis=1)
    low, high, delta = voiced_pitch_bounds(words, np.broadcast_to(visible, words.shape))
    pcm = tmp / "trace.pcm"
    trace = subprocess.run([binary, "-q", "32", stream, pcm], check=True, capture_output=True, text=True)
    if digest(pcm) != pinned["clean_sha256"]:
        raise ValueError("instrumented stock decode differs from the reference")
    lags = np.full(low.shape, np.nan)
    for line in trace.stderr.splitlines():
        fields = line.split()
        if fields[:1] == ["PIT"]:
            frame, sub = map(int, fields[1:3])
            if (words[frame, 0] & 0xfc) == 0x58:
                lags[frame, sub] = float(fields[6])
    reported = np.isfinite(low)
    if not np.all((low[reported] <= lags[reported]) & (lags[reported] <= high[reported])):
        raise ValueError("stock pitch outside received interval")
    steps = np.isfinite(delta[:, 1:])
    np.testing.assert_array_equal(delta[:, 1:][steps], np.diff(lags, axis=1)[steps])
    return dict(name=pinned["name"], stream_sha256=pinned["stream_sha256"], pcm_sha256=pinned["clean_sha256"],
                stock_verified_bounds=int(reported.sum()), stock_verified_changes=int(steps.sum()),
                acoustic=compare_pcm(np.fromfile(pcm_file, "<i2"), words, low, high, ordinal))


def coverage(path):
    with np.load(path, allow_pickle=False) as src:
        words, mask = src["direct_octets"], src["direct_octet_mask"]
    low, high, steps = voiced_pitch_bounds(words, mask)
    width = 12 * np.log2(high / low)
    ok = np.isfinite(width)
    return dict(projection_sha256=digest(path), voiced_frames=int(np.sum(mask[..., 0] & ((words[..., 0] & 0xfc) == 0x58))),
                bounded_subframes=int(ok.sum()), exact_changes=int(np.isfinite(steps).sum()),
                nonzero_exact_changes=int(np.sum(np.isfinite(steps) & (steps != 0))),
                width_median_semitones=float(np.median(width[ok])) if ok.any() else None,
                within_two_semitones=int(np.sum(width <= 2)), within_four_semitones=int(np.sum(width <= 4)))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    p.add_argument("--a1", type=Path, default=ROOT / "work/dec01-iq/issue4-acelp/run1")
    p.add_argument("--receivers", type=Path, default=ROOT / "work/dec02-pitch",
                   help="parent of 3205-diversity and 6140-diversity receiver outputs")
    args = p.parse_args()
    if digest(HERE / "protocol.md") != "718c72312fbc6f96e2925d74fe83b69e3ab27878a0ca341c18dbabcba71a36e0":
        p.error("protocol mismatch")
    sources = json.loads((HERE.parent / "issue4-acelp/result.json").read_bytes())["sources"]
    with TemporaryDirectory() as scratch:
        tmp = Path(scratch)
        binary = stock_probe(tmp)
        result = [compare_stock(args.a1 / s["name"], s, binary, tmp, i) for i, s in enumerate(sources)]
    radio = {}
    for freq in ("3205", "6140"):
        base = args.receivers / f"{freq}-diversity"
        radio[freq] = {key: coverage(path / "transport/direct-slots.npz")
                       for key, path in (("primary", base), ("diversity", base / "diversity"))}
    report = dict(sources=result, radio=radio, protocol_sha256=digest(HERE / "protocol.md"),
                  reader_sha256=digest(ROOT / "scripts/evs_voiced_pitch_bounds.py"), scorer_sha256=digest(Path(__file__)))
    with args.output.open("x") as output:
        output.write(json.dumps(report, indent=2, allow_nan=False) + "\n")
