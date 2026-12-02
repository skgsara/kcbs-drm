"""Compare directly observed TCX gain indices with the level of stock-decoded music."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy.signal.windows import hann
from scipy.stats import rankdata

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "examples/nov30/byte-sensitivity")]
import build_mask_benchmark as bench
from check_evs_origin import PROJECTED_OCTETS
from evs_direct_tcx import tcx_envelope_fields
import steady

NAMES = (
    "librosa-brahms", "librosa-fishin", "librosa-vibeace", "wangjaesan-02-seashore", "nov27-programme",
)
LABELS = ("rms_dbfs", "80_3500_hz", "3500_8000_hz", "8000_16000_hz")
PROTOCOL_SHA = "cd8443243ca75e5120a56daf1e495e2647c8f5cb2a99383e27797db5806428dc"


def prepare(name, cache):
    source, = [s for s in bench.SOURCES if s["name"] == name and s["split"] == "syn-dev"]
    if source["kind"] != "g192" and not (cache / "sources" / name).is_dir():
        raise ValueError(f"required development cache is missing for {name}")
    receipt = json.loads((cache / (name + ".json")).read_bytes())
    with TemporaryDirectory() as tmp_dir:
        tmp = Path(tmp_dir)
        pcm, info = bench.source_audio(source, cache, tmp)
        words, stream = bench.encode(bench.normalise(pcm)[0], tmp, name)
        stream_hash = sha256(stream.read_bytes()).hexdigest()
        if (
            info["sha256"] != receipt["input_sha256"]
            or stream_hash != receipt["encoder_stream_sha256"]
            or words.shape != (receipt["frames"], 33)
        ):
            raise ValueError(f"unexpected {name} source or encoder stream")
        good_frames = np.ones(len(words), bool)
        clean = steady.decode(words, good_frames, tmp).astype("<i2")
    if clean.shape != (len(words) * 640,):
        raise ValueError("stock PCM has a different timeline length")

    mask = np.broadcast_to(np.isin(np.arange(33), PROJECTED_OCTETS), words.shape)
    hashes = dict(
        source_sha256=info["sha256"], g192_sha256=stream_hash, pcm_sha256=sha256(clean.tobytes()).hexdigest(),
    )
    return np.where(mask, words, 0), mask, clean, hashes


def observations(words, mask):
    slots, low, high = [], [], []
    for i in np.flatnonzero(mask[:, 0] & ((words[:, 0] & 0xfc) == 0xfc)):
        fields = tcx_envelope_fields(words[i], mask[i])
        if "gain_index_low" in fields:
            slots.append(i)
            low.append(fields["gain_index_low"])
            high.append(fields["gain_index_high"])
    return np.array(slots, int), np.array(low, int), np.array(high, int)


def coverage(coords, low, high):
    if not len(coords):
        return dict(observed=0)
    if not np.all(np.diff(coords) > 0):
        raise ValueError("native coordinates out of order")
    width = high - low
    runs = np.split(coords, np.flatnonzero(np.diff(coords) > 1) + 1)
    longest = max(runs, key=len)
    return dict(
        observed=len(coords),
        exact_intervals=int((width == 0).sum()),
        width_index_steps=dict(
            minimum=int(width.min()), median=float(np.median(width)),
            p90=float(np.quantile(width, .9)), maximum=int(width.max()),
        ),
        run_count=len(runs),
        longest_run_frames=len(longest),
        longest_run_inclusive=[int(longest[0]), int(longest[-1])],
    )


def pcm_bands(pcm, slots):
    frames = pcm.reshape(-1, 640)[slots].astype(float) / 32768
    levels = [np.mean(frames * frames, axis=1)]
    window = hann(640, sym=False)
    fft_power = (np.abs(np.fft.rfft(frames * window, axis=1)) / window.sum()) ** 2
    freq = np.fft.rfftfreq(640, 1 / 32000)
    for bottom, top in ((80, 3500), (3500, 8000), (8000, 16000)):
        levels.append(fft_power[:, (freq >= bottom) & (freq < top)].sum(axis=1))
    return 10 * np.log10(np.maximum(np.column_stack(levels), 1e-12))


def normalized_ranks(values):
    ranks = rankdata(values, axis=0)
    ranks -= ranks.mean(axis=0)
    norm = np.linalg.norm(ranks, axis=0)
    return np.divide(ranks, norm, out=np.full_like(ranks, np.nan), where=norm > 0)


def measure(name, words, mask, clean):
    slots, low, high = observations(words, mask)
    report = coverage(slots, low, high)
    mode = words[slots, 0]
    modes, counts = np.unique(mode, return_counts=True)
    paired = np.isin(mode, modes[counts > 1])
    slots, mode = slots[paired], mode[paired]
    mid = .5 * (low[paired] + high[paired])
    energy = pcm_bands(clean, slots)

    # Centered and unit-normalized ranks give Spearman rho by a dot product.
    gain_rank = normalized_ranks(mid)
    energy_rank = normalized_ranks(energy)
    aligned = gain_rank @ energy_rank
    mode_indices = [np.flatnonzero(mode == m) for m in np.unique(mode)]
    seed = sha256(("tcx-pcm-level-v1/" + name).encode()).digest()[:8]
    rng = np.random.default_rng(int.from_bytes(seed, "big"))
    control = np.zeros(len(LABELS))
    for _ in range(31):
        order = np.arange(len(mid))
        for idx in mode_indices:
            cycle = rng.permutation(idx)
            order[cycle] = np.roll(cycle, 1)
        control += gain_rank[order] @ energy_rank
    control /= 31

    within = np.asarray([
        normalized_ranks(mid[idx]) @ normalized_ranks(energy[idx]) for idx in mode_indices
    ])
    weights = np.asarray([len(idx) for idx in mode_indices])
    measures = {}
    for j, key in enumerate(LABELS):
        valid = np.isfinite(within[:, j])
        within_mean = np.average(within[valid, j], weights=weights[valid]) if valid.any() else None
        measures[key] = dict(
            aligned_rho=float(aligned[j]), shuffled_rho=float(control[j]),
            difference=float(aligned[j] - control[j]), weighted_within_mode_rho=within_mean,
        )
    report.update(timeline_frames=len(words), paired_frames=len(slots), measurements=measures)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--cache", type=Path, default=ROOT / "work/dec01-iq/a1-baseline")
    parser.add_argument("--rf", type=Path, nargs="*", default=[], help="native direct-slots.npz for timing only")
    args = parser.parse_args()
    if sha256((HERE / "protocol.md").read_bytes()).hexdigest() != PROTOCOL_SHA:
        raise ValueError("protocol mismatch")
    results = {}
    for name in NAMES:
        words, mask, clean, hashes = prepare(name, args.cache)
        results[name] = dict(**measure(name, words, mask, clean), **hashes)
    broadcast = []
    for path in args.rf:
        with np.load(path, allow_pickle=False) as z:
            ticks = z["ticks"].astype(np.int64)
            words = z["direct_octets"].reshape(-1, 33)
            mask = z["direct_octet_mask"].reshape(-1, 33)
            slots, low, high = observations(words, mask)
            coords = ticks[slots // 20] * 20 + slots % 20
        broadcast.append(dict(
            projection=str(path), sha256=sha256(path.read_bytes()).hexdigest(), **coverage(coords, low, high),
        ))
    reader = ROOT / "scripts/evs_direct_tcx.py"
    report = dict(
        protocol_sha256=PROTOCOL_SHA,
        reader_sha256=sha256(reader.read_bytes()).hexdigest(),
        recordings=results,
        broadcast=broadcast,
        median_benefit={
            key: float(np.median([r["measurements"][key]["difference"] for r in results.values()]))
            for key in LABELS
        },
    )
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
