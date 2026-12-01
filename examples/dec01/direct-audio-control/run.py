"""Run the direct-byte fixed-fill control on A1's nine synthetic development sources."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
A1 = ROOT / "examples/nov30/byte-sensitivity"
sys.path[:0] = [str(A1), str(ROOT / "scripts")]
from check_evs_origin import PROJECTED_OCTETS
import build_mask_benchmark as bench
import steady


def score(words, clean, speech, calibration, tmp):
    pcm = steady.decode(words, np.ones(len(words), bool), tmp)
    if len(pcm) != len(clean):
        raise ValueError("candidate and clean decode lengths differ")
    metrics = steady.metrics(pcm, clean, speech)
    lsd = metrics["lsd_lo"]
    curve = [np.mean([r["lsd_lo"] for r in calibration if r["strategy"] == f"erasure_{p}"])
             for p in steady.ERASURE]
    if not np.all(np.diff(curve) > 0):
        raise ValueError("invalid low-band calibration curve")
    eq = ">75" if lsd > curve[-1] else float(np.interp(lsd, curve, steady.ERASURE))
    result = dict(lsd_lo=lsd, equivalent_erasure_percent=eq,
                  clipped_fraction=float(np.mean((pcm == -32768) | (pcm == 32767))))
    if speech:
        result["estoi"] = metrics["estoi"]
    return result


def run(source, cache, baseline):
    with TemporaryDirectory() as directory:
        tmp = Path(directory)
        pcm, origin = bench.source_audio(source, cache, tmp)
        frames, stream = bench.encode(bench.normalise(pcm)[0], tmp, source["name"])
        clean = steady.decode(frames, np.ones(len(frames), bool), tmp)
        masked = np.zeros_like(frames)
        masked[:, PROJECTED_OCTETS] = frames[:, PROJECTED_OCTETS]
        shuffled = masked.copy()
        rng = np.random.default_rng(20261201)
        moved = 0
        for mode in np.unique(masked[:, 0]):
            index = np.flatnonzero(masked[:, 0] == mode)
            perm = rng.permutation(index)
            shuffled[index] = masked[perm]
            moved += np.count_nonzero(index != perm)
        speech = source["name"].startswith(steady.SPEECH)
        calibration = [r for r in baseline if r["source"] == source["name"] and r["strategy"].startswith("erasure_")]
        if len(calibration) != 21:
            raise ValueError("expected 21 A1 calibration rows per source")
        return dict(name=source["name"], speech=speech, frames=len(frames), source_sha256=origin["sha256"],
                    encoded_sha256=sha256(stream.read_bytes()).hexdigest(), shuffled_index_fraction=moved/len(frames),
                    observed_order=score(masked, clean, speech, calibration, tmp),
                    shuffled_order=score(shuffled, clean, speech, calibration, tmp))


def median(values):
    number = np.median([float("inf") if value == ">75" else value for value in values])
    return ">75" if not np.isfinite(number) else float(number)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path, help="source cache directory used by the A1 baseline replay")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    baseline = json.loads((A1 / "steady.json").read_bytes())["rows"]
    sources = [s for s in bench.SOURCES if s["split"] == "syn-dev"]
    rows = [run(s, args.cache, baseline) for s in sources]
    result = dict(protocol_sha256=sha256((HERE / "protocol.md").read_bytes()).hexdigest(),
                  decoder_sha256=sha256(bench.EVS_DEC.read_bytes()).hexdigest(), sources=rows, medians={})
    for kind, speech in (("speech", True), ("music", False)):
        subset = [r for r in rows if r["speech"] == speech]
        if len(subset) != (4 if speech else 5):
            raise ValueError("wrong source census")
        totals = result["medians"][kind] = {}
        for arm in ("observed_order", "shuffled_order"):
            totals[arm] = {k:median([r[arm][k] for r in subset]) for k in subset[0][arm]}
        totals["paired_lsd_improvement"] = median([r["shuffled_order"]["lsd_lo"] - r["observed_order"]["lsd_lo"] for r in subset])
        if speech:
            totals["paired_estoi_improvement"] = median([r["observed_order"]["estoi"] - r["shuffled_order"]["estoi"] for r in subset])
    with args.output.open("x") as f:
        f.write(json.dumps(result, allow_nan=False, indent=2) + "\n")
    print(json.dumps(result["medians"], indent=2))


if __name__ == "__main__":
    main()
