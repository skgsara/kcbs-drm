"""Measure envelope resolution offline on the published broadcast listening intervals."""
import argparse
from pathlib import Path
import sys

import numpy as np
from scipy.io import wavfile
from scipy.signal import sosfiltfilt

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import diagnose as parent

PIN = "5f8f2822c1290bf88f7ae40969a60a63c3b9dd2a4d9945900a869f21b0478723"
GROUPS = (1, 3, 5, 8, 15)
HOPS = (1, 2, 4, 8)
APPLY = (parent.FREQ > 100) & (parent.FREQ < 3400)
NODES = np.log(np.r_[100, parent.CENTERS, 3400])
# For a fixed frequency bin, linear interpolation is a weighted sum of two
# neighboring dB corrections. The fixed endpoint corrections are both zero.
MAPPING = np.stack([np.interp(np.log(parent.FREQ[APPLY]), NODES, row)
                    for row in np.eye(len(NODES))[1:-1]])


def band_gains(original, wave, guide):
    def rms(samples):
        return np.sqrt(np.mean(sosfiltfilt(parent.BAND, samples) ** 2))

    ref = np.fft.rfft(parent.frames(guide * (rms(wave) / rms(guide))) * parent.WINDOW)
    gains = []
    for center in parent.CENTERS:
        band = (parent.FREQ >= center * 2 ** (-1 / 6)) & (parent.FREQ < center * 2 ** (1 / 6))
        numerator = (abs(ref[:, band]) ** 2).sum(axis=1)
        denominator = (abs(original[:, band]) ** 2).sum(axis=1)
        gains.append(np.clip(10 * np.log10((numerator + 1e-20) / (denominator + 1e-20)), -18, 18))
    return np.column_stack(gains)


def reduce_grid(gains, groups, hop):
    grouped = np.empty_like(gains)
    for indexes in np.array_split(np.arange(gains.shape[1]), groups):
        grouped[:, indexes] = gains[:, indexes].mean(axis=1, keepdims=True)
    if hop == 1:
        return grouped
    starts = np.arange(0, len(grouped), hop)
    ends = np.minimum(starts + hop, len(grouped))
    centers = (starts + ends - 1) / 2
    block = np.add.reduceat(grouped, starts, axis=0) / (ends - starts)[:, None]
    grid = np.arange(len(grouped))
    return np.column_stack([np.interp(grid, centers, band) for band in block.T])


def measure(original, wave, gains, taper, reference):
    adjusted = original.copy()
    adjusted[:, APPLY] *= 10 ** ((gains @ MAPPING) / 20)
    corrected = parent.synthesize(adjusted, len(wave))
    output = wave + taper * (corrected - wave)
    scale = min(1., 31456 / max(1., abs(output).max()))
    signed = np.rint(output * scale).astype("<i2")
    if abs(signed.astype(np.int32)).max() > 31456:
        raise ValueError("Exceeded signed listening headroom")
    return parent.estoi(reference, signed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    output = parser.parse_args().output
    parent.checked(HERE / "protocol.md", PIN)
    frozen = parent.read(parent.WORK / "mix-seal.json")["files"]["nov28"]["arms"]["received"]["sha256"]
    rate, source = wavfile.read(parent.checked(parent.WORK / "nov28-selected-received.wav", frozen))
    if rate != 32000 or source.ndim != 1 or source.dtype != np.int16:
        raise ValueError("Unexpected receiver audio")
    am = parent.load_module("resolution_sidebands", parent.AC / "simulcast-validation/sideband-reference/listening/compare.py")
    sides = am.sidebands()
    previous = parent.read(HERE.parent / "results.json")["panels"]
    panels = {}
    for start, end in parent.PANELS:
        panel = f"{start}-{end}"
        wave = source[start * rate:end * rate].astype(float)
        original = np.fft.rfft(parent.frames(wave) * parent.WINDOW)
        np.testing.assert_allclose(parent.synthesize(original, len(wave)), wave, atol=1e-7, rtol=0)
        taper = parent.taper(np.ones(len(wave) // 640, dtype=bool))
        directions = {}
        for guide_name, reference_name in (("upper", "lower"), ("lower", "upper")):
            reference = am.aligned(sides[reference_name], start, len(wave))
            baseline = parent.estoi(reference, wave)
            scores = {}
            for shift in ((0, 5) if (start, end) in parent.PANELS[:2] else (0,)):
                guide = am.aligned(sides[guide_name], start + shift, len(wave))
                gains = band_gains(original, wave, guide)
                scores[str(shift)] = {
                    str(n): {str(10 * h): measure(original, wave, reduce_grid(gains, n, h), taper, reference)
                             for h in HOPS} for n in GROUPS
                }
            if guide_name == "upper":
                np.testing.assert_allclose(scores["0"]["15"]["10"], previous[panel]["scores"]["full"]["estoi"], atol=1e-10, rtol=0)
            directions[guide_name] = dict(reference=reference_name, baseline=baseline, scores=scores)
        panels[panel] = directions
        print(f"Scored {panel}", flush=True)
    parent.save(output, dict(protocol=PIN, script=parent.sha(Path(__file__)), iq_wave=frozen,
                             am_iq=am.am.IQ, offline_reference_guided=True, panels=panels))


if __name__ == "__main__":
    main()
