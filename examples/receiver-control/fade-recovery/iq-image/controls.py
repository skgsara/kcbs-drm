"""Deterministic, streaming synthetic controls for a static complex IQ image."""
import numpy as np


RATE = 12000
BLOCKS = 64
PILOT_HZ = np.array([750.0, 2250.0, 3000.0])
OFFSET_HZ = -9.85
IMAGE = 0.04 + 0.03j


def _blocks(case):
    # Two seconds per observation, with independent fading and phase on each carrier.
    signal_rng = np.random.default_rng(2026120207)
    interference_rng = np.random.default_rng(2026120208)
    time = np.arange(2 * RATE) / RATE
    frequencies = PILOT_HZ + OFFSET_HZ
    carriers = np.exp(2j * np.pi * frequencies[:, None] * time)
    wrong_carriers = np.exp(2j * np.pi * (-PILOT_HZ + OFFSET_HZ)[:, None] * time)
    for index in range(BLOCKS):
        gains = signal_rng.uniform(0.04, 0.09, len(frequencies))
        phases = signal_rng.uniform(-np.pi, np.pi, len(frequencies))
        complex_gains = gains * np.exp(1j * phases)
        pilots = complex_gains[:, None] * carriers
        noise = signal_rng.normal(size=(2, len(time)))
        signal = pilots.sum(axis=0) + 0.018 * (noise[0] + 1j * noise[1])
        if case == "static-image":
            signal += IMAGE * signal.conj()
        elif case == "independent-mirror-tones":
            # All three negative-frequency powers mimic an image at every epoch.
            phases = interference_rng.uniform(-np.pi, np.pi, len(gains))
            negative = abs(IMAGE) * gains * np.exp(1j * phases)
            signal += (negative[:, None] * carriers.conj()).sum(axis=0)
        elif case == "pilot-dependent-phase":
            # Each pilot has a coherent mirror in both halves, with incompatible phases.
            coefficients = IMAGE * np.exp(2j * np.pi * np.arange(3) / 3)
            signal += (coefficients[:, None] * pilots.conj()).sum(axis=0)
        elif case == "half-phase-reversal":
            coefficient = IMAGE if index < BLOCKS // 2 else -IMAGE
            signal += coefficient * signal.conj()
        elif case == "wrong-mirror-frequency":
            # These tones mirror a pilot about the offset carrier instead of original IQ zero.
            signal += IMAGE * (complex_gains.conj()[:, None] * wrong_carriers).sum(axis=0)
        yield index, signal


def control_cases():
    """Yield (name, expected_detection, planted_coefficient, rate, indexed_blocks)."""
    for name in ("clean", "static-image", "independent-mirror-tones", "pilot-dependent-phase",
                 "half-phase-reversal", "wrong-mirror-frequency"):
        positive = name == "static-image"
        yield name, positive, IMAGE if positive else None, RATE, _blocks(name)
