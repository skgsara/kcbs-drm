"""Compare every independently timed on-air interval outside the primary passages."""
from pathlib import Path

import numpy as np
import soundfile as sf
from pystoi import stoi
from scipy.io import wavfile

from forecast import FIELD, HERE, PARENT, ROOT, WORK, checked, load_source, read, save, sha

PIN = "221ff0e193f4137d42724df0ffc37dac696d80b7353dda2d2f3d160bc08930af"


def score(ref, estimate):
    np.random.seed(20261202)
    return float(stoi(ref, estimate.astype(float) / 32768, 32000, extended=True))


def main():
    checked(HERE / "transfer-check.md", PIN)
    seal = read(WORK / "sealed.json")
    meta = seal["forecasts"]["nov28"]
    registry = read(checked(PARENT / "forecasts.json", seal["previous_registry"]))
    baseline = load_source(registry["sources"]["nov28"]["candidate"])
    audio = dict(baseline=baseline)
    for arm in ("candidate", "reversed"):
        fs, sig = wavfile.read(checked(WORK / f"nov28-{arm}.wav", meta[arm]))
        if fs != 32000 or len(sig) != meta["samples"]:
            raise ValueError("Different RF clock")
        audio[arm] = sig
    am_hash = read(ROOT / "examples/receiver-control/estimated-speech/waveform-scores.json")["am_sha256"]
    am, rate = sf.read(checked(FIELD / "simulcast-validation/comparison/6100.wav", am_hash))
    if rate != 12000:
        raise ValueError("Different AM sampling rate")
    panels = {}
    aggregate = {k: 0.0 for k in audio}
    passed = 0
    for start, end in ((6, 12), (38, 51), (54, 57), (76, 95)):
        n = (end - start) * 32000
        grid = start * rate - 63120 - 326 * 15 / 16 + np.arange(n) * (3 / 8)
        a, b = int(np.floor(grid[0])), int(np.ceil(grid[-1])) + 1
        ref = np.interp(grid, np.arange(a, b), am[a:b])
        shifted = np.roll(ref, min(5 * 32000, n // 2))
        rows = {}
        for arm, wav in audio.items():
            excerpt = wav[start*32000:end*32000]
            aligned = score(ref, excerpt)
            rows[arm] = dict(matched=aligned, shifted=score(shifted, excerpt),
                             reversed_pcm=score(ref, excerpt[::-1]))
            aggregate[arm] += (end - start) * aligned / 41
        passed += rows["candidate"]["matched"] > rows["baseline"]["matched"]
        panels[f"{start}-{end}"] = rows
    gate = passed >= 3 and aggregate["candidate"] > max(aggregate["baseline"], aggregate["reversed"])
    save(WORK / "transfer-check.json", dict(protocol=PIN, program=sha(Path(__file__)), forecast=sha(WORK / "sealed.json"),
         am=am_hash, panels=panels, duration_weighted_estoi=aggregate, count_improved=passed, passed=gate))


if __name__ == "__main__":
    main()
