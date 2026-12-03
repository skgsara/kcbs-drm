#!/usr/bin/env python3
"""Synchronous AM reference from a 48 kHz stereo I/Q WAV centred on the 6100 kHz carrier, at 12 kHz.

    python examples/dec03/capture/am_sync.py IQ.wav OUT.wav

Written after session M showed a second carrier about 87 Hz below KCBS's 6100 kHz carrier in the morning
(co-channel interference). Envelope detection (am_envelope.py) mixes the two carriers' modulation and
leaves a strong beat. Coherent detection on the KCBS carrier keeps the KCBS audio linear; the other station
becomes an 87 Hz tone plus its own sidebands shifted by 87 Hz.
  - decimate 48 -> 12 kHz (resample_poly 1/4);
  - the carrier is the strongest 1 Hz bin within +-10 Hz of the tuned centre, per second; the median over
    seconds is removed;
  - carrier phasor: the mixed-down signal low-passed at 2 Hz (2nd-order Butterworth, zero phase);
  - audio = Re(signal * conj(phasor) / |phasor|), band-passed 120-3,500 Hz (4th order, zero phase);
  - 16-bit PCM peaking at -1 dBFS, sample 0 = I/Q sample 0.
Prints a JSON receipt with hashes, the carrier offset statistics, and the strongest other spectral line
within +-200 Hz of the carrier (offset and level relative to the carrier).
"""
from hashlib import sha256
import json
from pathlib import Path
import sys
import wave

import numpy as np
import soundfile as sf
from scipy.signal import butter, resample_poly, sosfiltfilt

RATE = 12000


def main():
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    x, sr = sf.read(src, dtype='float32', always_2d=True)
    if sr != 48000 or x.shape[1] != 2:
        raise SystemExit(f'expected 48 kHz stereo I/Q, got {sr} Hz x {x.shape[1]}')
    iq = resample_poly(x[:, 0].astype(np.float64) + 1j*x[:, 1], 1, 4)
    del x
    n = len(iq)//RATE
    if n < 10:
        raise SystemExit('need at least 10 s')
    power = np.abs(np.fft.fft(iq[:n*RATE].reshape(n, RATE)*np.hanning(RATE), axis=1))**2
    near = np.arange(-10, 11)
    offsets = near[np.argmax(power[:, near], axis=1)]
    offset = float(np.median(offsets))
    wide = np.arange(-200, 201)
    mean = power[:, wide].mean(0)
    k0 = int(np.argmin(np.abs(wide - offset)))
    others = np.abs(wide - offset) > 5
    k1 = int(np.flatnonzero(others)[np.argmax(mean[others])])
    y = iq*np.exp((-2j*np.pi*offset/RATE)*np.arange(len(iq)))
    del iq
    phasor = sosfiltfilt(butter(2, 2, fs=RATE, output='sos'), y)
    audio = np.real(y*np.conj(phasor)/np.maximum(np.abs(phasor), 1e-12))
    del y, phasor
    audio = sosfiltfilt(butter(4, (120, 3500), fs=RATE, btype='bandpass', output='sos'), audio)
    pcm = np.rint(audio*(32767*10**(-1/20)/np.max(np.abs(audio)))).astype('<i2')
    with wave.open(str(dst), 'wb') as w:
        w.setparams((1, 2, RATE, 0, 'NONE', 'not compressed'))
        w.writeframes(pcm.tobytes())
    print(json.dumps(dict(source=str(src), source_sha256=sha256(src.read_bytes()).hexdigest(), out=str(dst),
                          out_sha256=sha256(dst.read_bytes()).hexdigest(), rate_hz=RATE, samples=len(pcm),
                          seconds=round(len(pcm)/RATE, 3), carrier_offset_hz_median=offset,
                          carrier_offset_hz_quantiles=np.quantile(offsets, [0, .1, .5, .9, 1]).tolist(),
                          strongest_other_line_hz=float(wide[k1] - offset),
                          strongest_other_line_db=float(10*np.log10(mean[k1]/mean[k0]))), indent=1))


if __name__ == '__main__':
    main()
