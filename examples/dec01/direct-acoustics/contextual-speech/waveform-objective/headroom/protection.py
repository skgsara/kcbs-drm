"""Analytic peak-protection and syllabic log-power gradients on signed 32 kHz audio."""
from functools import lru_cache
from pathlib import Path
import sys

import numpy as np
from scipy.signal.windows import hann

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import equalize as eq

PROTO = '5e704ad8930a060ba48ba7cd45bc01c1d3f4d0a1417e38f1b1c65b45e5338f67'
WINDOW = 160
CEILING = .96 * 32767
FRACTION = np.arange(WINDOW) / WINDOW
FREQUENCIES = np.fft.rfftfreq(eq.HOP, 1/eq.RATE)
BANDS = ((150, 500), (500, 1500), (1500, 3000), (3000, 5000))
MASKS = np.column_stack([(FREQUENCIES >= lo) & (FREQUENCIES < hi) for lo, hi in BANDS])
HANN = hann(eq.HOP, sym=False)
POWER = MASKS / (MASKS.sum(axis=0) * HANN.sum()**2)
FFT_WEIGHTS = np.full(eq.HOP//2+1, .5)
FFT_WEIGHTS[[0, -1]] = 1


def protect(samples):
    """Boundary gains look ahead at most two 5 ms intervals; each bounds its own interval."""
    x = np.asarray(samples, dtype=np.float64).reshape(-1, WINDOW)
    n = len(x)
    peaks = np.abs(x).argmax(axis=1) + WINDOW*np.arange(n)
    peak_values = np.abs(x.ravel()[peaks])
    left = np.arange(-1, n).clip(0, n-1)
    right = np.arange(n+1).clip(0, n-1)
    which = np.where(peak_values[left] >= peak_values[right], left, right)
    selected = peaks[which]
    levels = peak_values[which]
    anchors = CEILING / np.maximum(CEILING, levels)
    gain = anchors[:-1, None]*(1-FRACTION) + anchors[1:, None]*FRACTION
    y = x*gain
    return y.ravel(), (x, gain, selected, levels)


def protection_adjoint(cache, derivative):
    x, gain, selected, levels = cache
    derivative = derivative.reshape(x.shape)
    direct = (derivative * gain).ravel()
    knot = np.zeros(len(x)+1)
    contribution = derivative*x
    knot[:-1] += contribution @ (1-FRACTION)
    knot[1:] += contribution @ FRACTION
    active = levels > CEILING
    knot[active] *= -CEILING*np.sign(x.ravel()[selected[active]])/levels[active]**2
    np.add.at(direct, selected[active], knot[active])
    return direct


@lru_cache(maxsize=12)
def modulation_mask(length):
    frequencies = np.fft.rfftfreq(length, 1/50)
    return (frequencies >= 1.5) & (frequencies <= 8.)


def slow_envelope(power):
    centered = power - power.mean(axis=0)
    coefficients = np.fft.rfft(centered, axis=0)
    coefficients *= modulation_mask(len(power))[:, None]
    return np.fft.irfft(coefficients, n=len(power), axis=0)


def envelopes(pcm):
    windows = np.asarray(pcm).reshape(-1, eq.HOP)
    spectrum = np.fft.rfft(windows*HANN, axis=1)
    powers = np.abs(spectrum)**2 @ POWER
    return slow_envelope(np.log1p(powers)), (spectrum, powers)


class Modulation:
    def __init__(self, reference):
        target, _ = envelopes(reference)
        self.target = target / np.sqrt(np.sum(target**2, axis=0) + 1e-8)

    def score_gradient(self, estimated):
        envelope, (spectrum, powers) = envelopes(estimated)
        norm = np.sqrt(np.sum(envelope**2, axis=0) + 1e-8)
        unit = envelope / norm
        scores = np.sum(unit*self.target, axis=0)
        derivative = (self.target - unit*scores) / (norm*len(scores))
        energy_derivative = slow_envelope(derivative) / (1+powers)
        spectrum_derivative = 2 * (energy_derivative @ POWER.T) * spectrum * FFT_WEIGHTS
        time_derivative = eq.HOP*np.fft.irfft(spectrum_derivative, axis=1)*HANN
        return float(scores.mean()), time_derivative.ravel()


def check():
    rng = np.random.default_rng(221704)
    n = 160
    t = np.arange(n*eq.HOP)/eq.RATE
    stock = 11000*np.sin(2*np.pi*(160*t+16*t*t))*(1+.5*np.sin(2*np.pi*3*t))
    stock += 1800*rng.normal(size=len(t))*(1+.5*np.cos(2*np.pi*4.5*t))
    raw = stock + 4100*rng.normal(size=len(t))
    raw[::1577] *= 3.45
    ext = np.pad(raw, (eq.HOP, eq.HOP), mode='reflect')
    protected, cache = protect(ext)
    span = slice(eq.HOP, -eq.HOP)
    metric = eq.estoi.Estoi(stock, 21171)
    slow = Modulation(stock)

    def objective(wave):
        y, _ = protect(wave)
        e, _ = metric.score_gradient(y[span])
        m, _ = slow.score_gradient(y[span])
        return e+.15*m

    estoi, ge = metric.score_gradient(protected[span])
    modulation, gm = slow.score_gradient(protected[span])
    gradient = protection_adjoint(cache, np.pad(ge+.15*gm, (eq.HOP, eq.HOP)))
    errors = []
    for _ in range(7):
        direction = rng.normal(size=len(ext))
        h = .005
        finite = (objective(ext+h*direction)-objective(ext-h*direction))/(2*h)
        exact = gradient@direction
        errors.append(float(abs(finite-exact) / max(1e-8, abs(finite), abs(exact))))
    assert max(errors) < 3e-4 and np.abs(protected).max() <= CEILING+1e-7
    assert np.array_equal(protect(np.zeros(320))[0], np.zeros(320))
    return dict(protocol_sha256=PROTO, implementation_sha256=eq.digest(Path(__file__)),
                samples=len(ext), preexisting_over_ceiling=int(np.count_nonzero(np.abs(ext)>CEILING)),
                resulting_peak=float(np.abs(protected).max()), registered_limit=CEILING, estoi=estoi,
                modulation_correlation=modulation, directional_relative_errors=errors)


if __name__ == '__main__':
    eq.checked(HERE/'protocol.md', PROTO)
    eq.save(Path(sys.argv[1]), check())
