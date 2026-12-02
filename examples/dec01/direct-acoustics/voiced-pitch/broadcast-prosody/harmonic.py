"""Pitch-synchronous low-band speech with a single full-file headroom adjustment."""
import numpy as np
from scipy.signal import fftconvolve, firwin
from scipy.signal.windows import hann

RATE = 32000
WIDTH = 1280
WINDOW = hann(WIDTH, sym=False)
FREQUENCIES = np.fft.rfftfreq(WIDTH, 1 / RATE)
SCALE = 2 / np.sqrt(WIDTH * np.sum(WINDOW * WINDOW))


def components(wave, pitch, first, upper):
    """Return original and harmonic low-band contributions on eligible speech only."""
    x = wave.astype(float)
    low = fftconvolve(x, firwin(257, [80, upper], pass_zero=False, fs=RATE), mode="same")
    padded = np.pad(x, WIDTH // 2)
    original = np.zeros_like(x)
    harmonic = np.zeros_like(x)
    eligible = np.isfinite(pitch) & wave.reshape(-1,640).any(axis=1)
    runs = np.flatnonzero(np.diff(np.r_[False, eligible, False])).reshape(-1,2)
    for a,b in runs:
        f = np.repeat(pitch[a:b],640)
        phase_zero = ((int(first+a)*2654435761) % 65536) / 65536
        phase = 2*np.pi * (phase_zero + np.cumsum(np.r_[0, f[:-1]]) / RATE)
        n = len(f)
        value, norm = np.zeros(n), np.zeros(n)
        for c in range(0,n+1,320):
            center = f[min(c,n-1)]
            num = int(upper//center)
            if not num:
                continue
            ix = np.rint(FREQUENCIES / center).astype(int)
            select = (FREQUENCIES >= 80) & (FREQUENCIES <= upper) & (ix >= 1) & (ix <= num)
            spectrum = np.fft.rfft(padded[a*640+c:a*640+c+WIDTH]*WINDOW)
            power = np.bincount(ix[select], np.abs(spectrum[select])**2, minlength=num+1)[1:]
            coeff = SCALE*np.sqrt(power)
            orders = np.arange(1,num+1)
            coeff[orders*center < 80] = 0
            lo,hi = max(0,c-640),min(n,c+640)
            w = WINDOW[lo-c+640:hi-c+640]
            value[lo:hi] += w*(np.sin(phase[lo:hi,None]*orders) @ coeff)
            norm[lo:hi] += w
        taper = np.ones(n)
        ramp = np.sin(np.linspace(0,np.pi/2,160))**2
        taper[:160] = ramp
        taper[-160:] = ramp[::-1]
        harmonic[a*640:b*640] = taper*value/np.maximum(norm,1e-8)
        original[a*640:b*640] = taper*low[a*640:b*640]
    return original, harmonic


def render(wave, terms, power):
    low, tone = terms
    raw = wave + (np.sqrt(1-power)-1)*low + np.sqrt(power)*tone
    peak = float(np.max(np.abs(raw), initial=0))
    gain = min(1.,31456 / max(1.,peak))
    audio = np.rint(raw * gain).astype("<i2")
    if np.max(np.abs(audio.astype(int)),initial=0) > 31456:
        raise ValueError("Peak normalization exceeded signed headroom")
    return audio, dict(raw_peak=peak, gain=gain, gain_db=float(20*np.log10(gain)), rail_samples=0)
