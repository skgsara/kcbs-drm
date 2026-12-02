"""Seal open Korean recognition on the bundled pitch waveform and its controls."""
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
AC = HERE.parents[3]
PREVIOUS = AC / "korean-ctc/multilingual-radio/continuous/voiced-recheck"
sys.path.insert(0, str(PREVIOUS))
from recognize import WINDOWS, controls, models, raw, strong


def without_phase(signal, start):
    spectrum = np.fft.rfft(signal)
    rng = np.random.default_rng(20261202 + start)
    angles = rng.uniform(-np.pi, np.pi, len(spectrum) - 2)
    spectrum[1:-1] = np.abs(spectrum[1:-1]) * np.exp(1j * angles)
    return np.fft.irfft(spectrum, len(signal))


def main():
    manifest = HERE.parent / "forecasts.json"
    registration = raw.digest(HERE / "protocol.md")
    forecasts = strong.read(manifest)
    arms = forecasts["sources"]["nov28"]
    isolated = strong.read(HERE.parent / "isolated.json")
    if isolated["signed"] != forecasts["replay"]["signed"] or isolated["staged_differences"]:
        raise ValueError("Isolated normal command has a different waveform or runtime.")
    sources = dict(**arms["arms"], bare=arms["baseline"], noise=arms["arms"]["received"])
    recognize, signatures = models()
    results = {}
    for name, meta in sources.items():
        wave = strong.waveform(raw.ROOT / meta["path"], meta["sha256"])
        if len(wave) != isolated["timeline_samples"]:
            raise ValueError("Incorrect programme length")
        panels = {}
        for a,b in WINDOWS:
            pcm = wave[a*32000:b*32000]
            panels[a] = recognize(without_phase(pcm,a) if name == "noise" else pcm)
        results[name] = dict(waveform=meta["sha256"], panels=panels)
        print("decoded", name, flush=True)
    stock = controls(recognize)
    strong.save(HERE/"hypotheses.json", dict(protocol=registration, code=raw.digest(Path(__file__)),
                manifest=raw.digest(manifest), normal_command=raw.digest(HERE.parent/"isolated.json"),
                models=signatures, arms=results, positive_controls=stock))


if __name__ == "__main__":
    main()
