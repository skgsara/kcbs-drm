#!/usr/bin/env python3
"""Notch a co-channel beat and its first harmonics out of an am_envelope.py output (descriptive use only).

    python notch.py AM.wav OUT.wav BEAT_HZ [HARMONICS]

Zero-phase second-order notches (Q = 30) at k*BEAT_HZ, k = 1..HARMONICS (default 4); same 16-bit format
and peak normalisation (-1 dBFS) as am_envelope.py.
"""
import sys
import wave

import numpy as np
import soundfile as sf
from scipy.signal import filtfilt, iirnotch

a, sr = sf.read(sys.argv[1])
beat, k = float(sys.argv[3]), int(sys.argv[4]) if len(sys.argv) > 4 else 4
for h in range(1, k + 1):
    b, c = iirnotch(h*beat, 30, sr)
    a = filtfilt(b, c, a)
pcm = np.rint(a*(32767*10**(-1/20)/np.max(np.abs(a)))).astype('<i2')
with wave.open(sys.argv[2], 'wb') as w:
    w.setparams((1, 2, sr, 0, 'NONE', 'not compressed'))
    w.writeframes(pcm.tobytes())
