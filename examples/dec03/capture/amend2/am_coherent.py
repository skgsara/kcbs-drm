#!/usr/bin/env python3
"""Coherent AM reference on KCBS's own 6100 kHz carrier, from a 48 kHz stereo I/Q WAV tuned to 6100 kHz.

    python examples/dec03/capture/amend2/am_coherent.py IQ.wav OUT.wav

Amendment 2 (addenda.md). At Japanese receivers, 6100 kHz holds up to three carriers:
  - one about 55 Hz low (6,099.945 kHz). It is KCBS's own 6100 kHz transmitter, the carrier of the
    November 28 reference (at -54 Hz in that file). It carried the DRM programme there and in session 1
    at 13:06-13:08 UTC;
  - two other stations at 0 Hz and about -88 Hz, often stronger, that do not carry the DRM programme.
Envelope detection (am_envelope.py) follows whichever carrier dominates. This script detects only the
KCBS carrier:
  - decimate 48 -> 12 kHz (resample_poly 1/4);
  - the KCBS line is the strongest 1 Hz bin within [-70, -40] Hz of the tuned centre in the
    recording's mean power spectrum (1 s Hann frames);
  - mix it to 0 Hz; low-pass 4,400 Hz (6th-order Butterworth, zero phase), as am_envelope.py does;
  - carrier phasor: that signal low-passed at 2 Hz (2nd order, zero phase);
  - audio = Re(signal * conj(phasor) / |phasor|), band-passed 70-3,500 Hz (4th order, zero phase), the
    band am_envelope.py uses;
  - 16-bit PCM peaking at -1 dBFS, sample 0 = I/Q sample 0.
Prints a JSON receipt with hashes, the KCBS line's offset and level (dB over the median bin within
+-200 Hz, and dB relative to the strongest line within +-200 Hz), and that strongest line's offset.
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
LO, HI = -70, -40


def main():
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    with sf.SoundFile(str(src)) as f:
        if f.samplerate != 48000 or f.channels != 2:
            raise SystemExit(f'expected 48 kHz stereo I/Q, got {f.samplerate} Hz x {f.channels}')
        parts = [resample_poly(b[:, 0].astype(np.float64) + 1j*b[:, 1], 1, 4)
                 for b in f.blocks(blocksize=48000*60, dtype='float64', always_2d=True)]
    iq = np.concatenate(parts)
    del parts
    n = len(iq)//RATE
    if n < 10:
        raise SystemExit('need at least 10 s')
    power = np.zeros(RATE)
    for i in range(n):
        power += np.abs(np.fft.fft(iq[i*RATE:(i + 1)*RATE]*np.hanning(RATE)))**2
    wide = np.arange(-200, 201)
    pw = power[wide]
    band = (wide >= LO) & (wide <= HI)
    line = int(wide[band][np.argmax(pw[band])])
    level = float(pw[wide == line][0])
    y = iq*np.exp((-2j*np.pi*line/RATE)*np.arange(len(iq)))
    del iq
    y = sosfiltfilt(butter(6, 4400, fs=RATE, output='sos'), y)
    phasor = sosfiltfilt(butter(2, 2, fs=RATE, output='sos'), y)
    audio = np.real(y*np.conj(phasor)/np.maximum(np.abs(phasor), 1e-12))
    del y, phasor
    audio = sosfiltfilt(butter(4, (70, 3500), fs=RATE, btype='bandpass', output='sos'), audio)
    pcm = np.rint(audio*(32767*10**(-1/20)/np.max(np.abs(audio)))).astype('<i2')
    with wave.open(str(dst), 'wb') as w:
        w.setparams((1, 2, RATE, 0, 'NONE', 'not compressed'))
        w.writeframes(pcm.tobytes())
    print(json.dumps(dict(source=str(src), source_sha256=sha256(src.read_bytes()).hexdigest(), out=str(dst),
                          out_sha256=sha256(dst.read_bytes()).hexdigest(), rate_hz=RATE, samples=len(pcm),
                          seconds=round(len(pcm)/RATE, 3), kcbs_line_hz=line,
                          kcbs_line_over_median_db=round(10*np.log10(level/np.median(pw)), 2),
                          kcbs_line_re_strongest_db=round(10*np.log10(level/pw.max()), 2),
                          strongest_line_hz=int(wide[np.argmax(pw)])), indent=1))


if __name__ == '__main__':
    main()
