#!/usr/bin/env python3
"""Coherent AM detection on one chosen carrier line of a 48 kHz stereo I/Q WAV, at 12 kHz (development).

    python am_line.py IQ.wav OFFSET_HZ OUT.wav

As examples/dec03/capture/am_sync.py, but on the line at OFFSET_HZ from the tuned centre: per second, the
strongest 1 Hz bin within +-4 Hz of OFFSET_HZ; the median is removed; carrier phasor = the mixed-down
signal low-passed at 2 Hz (2nd-order Butterworth, zero phase); audio = Re(signal * conj(phasor) / |phasor|),
band-passed 120-3,500 Hz (4th order, zero phase); 16-bit PCM peaking at -1 dBFS; sample 0 = I/Q sample 0.
"""
import json, sys
import numpy as np, soundfile as sf
from scipy.signal import butter, resample_poly, sosfiltfilt
RATE = 12000
iq, off, out = sys.argv[1], float(sys.argv[2]), sys.argv[3]
x, sr = sf.read(iq, dtype='float32'); z = (x[:, 0] + 1j * x[:, 1]).astype(np.complex64)
n = len(z) // sr; offs = []
for k in range(n):
    F = np.abs(np.fft.fftshift(np.fft.fft(z[k * sr:(k + 1) * sr]))); c = sr // 2 + int(round(off))
    offs.append(int(round(off)) + int(np.argmax(F[c - 4:c + 5])) - 4)
f0 = float(np.median(offs))
y = resample_poly(z, 1, 4)
t = np.arange(len(y)) / RATE
m = y * np.exp(-2j * np.pi * f0 * t)
ph = sosfiltfilt(butter(2, 2, fs=RATE, output='sos'), m.real) + 1j * sosfiltfilt(butter(2, 2, fs=RATE, output='sos'), m.imag)
a = np.real(m * np.conj(ph) / (np.abs(ph) + 1e-12))
a = sosfiltfilt(butter(4, (120, 3500), fs=RATE, btype='bandpass', output='sos'), a)
a = a / (np.max(np.abs(a)) + 1e-12) * 10 ** (-1 / 20)
sf.write(out, a, RATE, subtype='PCM_16')
print(json.dumps(dict(source=iq, offset_hz=f0, offset_quantiles=[float(q) for q in np.quantile(offs, [0, .25, .5, .75, 1])], seconds=len(a) / RATE)))
