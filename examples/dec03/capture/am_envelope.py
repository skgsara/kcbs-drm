#!/usr/bin/env python3
"""Envelope AM reference from a 48 kHz stereo I/Q WAV (record_ubersdr_iq.py output), at 12 kHz.

    python examples/dec03/capture/am_envelope.py IQ.wav OUT.wav

The method is the November 28 reference's (examples/nov28/four-frequency/member-100239/receive_am.py),
after decimating 48 -> 12 kHz:
  - the carrier offset is the strongest 1 Hz bin within +-100 Hz of the tuned centre, per second;
    the median over seconds is removed;
  - low-pass 4,400 Hz (6th-order Butterworth, zero phase), magnitude, band-pass 70-3,500 Hz (4th order);
  - written as 16-bit PCM peaking at -1 dBFS, sample 0 = I/Q sample 0 (no delay).
Prints a JSON receipt with hashes, the carrier offset statistics and the carrier-to-sideband ratio.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import wave

import numpy as np
import soundfile as sf
from scipy.signal import butter, resample_poly, sosfiltfilt

RATE = 12000


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('iq_wav', type=Path)
    ap.add_argument('out_wav', type=Path)
    a = ap.parse_args()
    x, sr = sf.read(a.iq_wav, dtype='float64', always_2d=True)
    if sr != 48000 or x.shape[1] != 2:
        raise SystemExit(f'expected 48 kHz stereo I/Q, got {sr} Hz x {x.shape[1]}')
    iq48 = x[:, 0] + 1j*x[:, 1]
    iq = resample_poly(iq48, 1, 4)
    n = len(iq)//RATE
    if n < 10:
        raise SystemExit('need at least 10 s')
    seconds = iq[:n*RATE].reshape(n, RATE)
    power = np.abs(np.fft.fft(seconds*np.hanning(RATE), axis=1))**2
    bins = np.arange(-100, 101)
    offsets = bins[np.argmax(power[:, bins], axis=1)]
    offset = float(np.median(offsets))
    carrier = power[np.arange(n), offsets % RATE]
    side = np.median(power[:, np.r_[300:2000, RATE-2000:RATE-300]], axis=1)
    centred = iq*np.exp((-2j*np.pi*offset/RATE)*np.arange(len(iq)))
    baseband = sosfiltfilt(butter(6, 4400, fs=RATE, output='sos'), centred)
    audio = sosfiltfilt(butter(4, (70, 3500), fs=RATE, btype='bandpass', output='sos'), np.abs(baseband))
    pcm = np.rint(audio*(32767*10**(-1/20)/np.max(np.abs(audio)))).astype('<i2')
    with wave.open(str(a.out_wav), 'wb') as w:
        w.setparams((1, 2, RATE, 0, 'NONE', 'not compressed'))
        w.writeframes(pcm.tobytes())
    print(json.dumps(dict(source=str(a.iq_wav), source_sha256=sha256(a.iq_wav.read_bytes()).hexdigest(),
                          out=str(a.out_wav), out_sha256=sha256(a.out_wav.read_bytes()).hexdigest(),
                          rate_hz=RATE, samples=len(pcm), seconds=round(len(pcm)/RATE, 3),
                          carrier_offset_hz_median=offset,
                          carrier_offset_hz_quantiles=np.quantile(offsets, [0, .1, .5, .9, 1]).tolist(),
                          carrier_over_sideband_median_db=float(np.median(10*np.log10(carrier/np.maximum(side, 1e-30))))),
                     indent=1))


if __name__ == '__main__':
    main()
