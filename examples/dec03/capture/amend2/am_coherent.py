#!/usr/bin/env python3
"""Coherent AM reference on KCBS's own 6100 kHz carrier, from a 48 kHz stereo I/Q WAV tuned to 6100 kHz.

    python examples/dec03/capture/amend2/am_coherent.py IQ.wav OUT.wav

Amendment 2 (addenda.md). At Japanese receivers, 6100 kHz holds up to three carriers:
  - one about 55 Hz low (6,099.945 kHz). It is KCBS's own 6100 kHz transmitter, the carrier of the
    November 28 reference (at -54 Hz in that file). It carried the DRM programme there and in session 1
    at 13:06-13:08 UTC;
  - two other stations at 0 Hz and about -88 Hz, often stronger, that do not carry the DRM programme.
Envelope detection (am_envelope.py) follows whichever carrier dominates. This script demodulates
against the KCBS carrier:
  - decimate 48 -> 12 kHz (resample_poly 1/4 over the whole recording, see decimate4);
  - the KCBS line is the strongest 1 Hz bin within [-70, -40] Hz of the tuned centre in the
    recording's mean power spectrum (1 s Hann frames);
  - mix it to 0 Hz; low-pass 4,400 Hz (6th-order Butterworth, zero phase), as am_envelope.py does;
  - carrier phasor: that signal low-passed at 2 Hz (2nd order, zero phase);
  - audio = Re(signal * conj(phasor) / |phasor|), band-passed 70-3,500 Hz (4th order, zero phase), the
    band am_envelope.py uses;
  - 16-bit PCM peaking at -1 dBFS, sample 0 = I/Q sample 0.
Coherent detection removes the carrier capture and beat effects of envelope detection, but it does
not remove the other stations' programmes: a station whose carrier lies df Hz from KCBS's passes as its
programme times cos(2 pi df t + phi), at about its carrier level re KCBS's carrier - 3 dB. Hence the
screen statistics below, which run_capture_eval2.sh applies.

Prints a JSON receipt with hashes, the KCBS line's offset and level (dB over the median bin within
+-200 Hz, and dB relative to the strongest line within +-200 Hz), and that strongest line's offset.
Screen statistics, per block of 60 one-second frames (a final block shorter than 30 s joins the one
before it), each from the block's mean power spectrum:
  - over_median: the KCBS line (the strongest of its bin and the two adjacent bins) in dB over the
    median bin within +-200 Hz;
  - re_other: the KCBS line in dB over the strongest bin within +-200 Hz that is more than 3 Hz from
    the KCBS line, i.e. any other carrier;
and their minima over the blocks, kcbs_min_block_over_median_db and kcbs_min_block_re_other_db.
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
BLOCK = 60


def decimate4(data):
    """resample_poly(I + jQ, 1, 4) of the whole recording, computed in 60 s pieces with 0.1 s of overlap
    on each side (the filter spans 40 input samples each way), so the result equals one call on the
    whole signal and has no seams."""
    n, piece, margin = len(data), 48000*60, 4800
    out = []
    for s in range(0, n, piece):
        a, b = max(0, s - margin), min(n, s + piece + margin)
        y = resample_poly(data[a:b, 0].astype(np.float64) + 1j*data[a:b, 1], 1, 4)
        k = (s - a)//4
        out.append(y[k:k + (min(n, s + piece) - s + 3)//4])
    return np.concatenate(out)


def main():
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    data, rate = sf.read(str(src), dtype='float32', always_2d=True)
    if rate != 48000 or data.shape[1] != 2:
        raise SystemExit(f'expected 48 kHz stereo I/Q, got {rate} Hz x {data.shape[1]}')
    iq = decimate4(data)
    del data
    n = len(iq)//RATE
    if n < 10:
        raise SystemExit('need at least 10 s')
    wide = np.arange(-200, 201)
    frames = np.empty((n, len(wide)))
    window = np.hanning(RATE)
    for i in range(n):
        frames[i] = (np.abs(np.fft.fft(iq[i*RATE:(i + 1)*RATE]*window))**2)[wide]
    pw = frames.sum(axis=0)
    band = (wide >= LO) & (wide <= HI)
    line = int(wide[band][np.argmax(pw[band])])
    level = float(pw[wide == line][0])
    edges = list(range(0, n, BLOCK)) + [n]
    if len(edges) > 2 and edges[-1] - edges[-2] < BLOCK//2:
        del edges[-2]
    near = np.abs(wide - line) <= 1
    other = np.abs(wide - line) > 3
    blocks = []
    for a, b in zip(edges[:-1], edges[1:]):
        bp = frames[a:b].mean(axis=0)
        top = bp[near].max()
        blocks.append(dict(first_s=a, seconds=b - a, over_median=round(10*np.log10(top/np.median(bp)), 2),
                           re_other=round(10*np.log10(top/bp[other].max()), 2)))
    del frames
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
                          strongest_line_hz=int(wide[np.argmax(pw)]),
                          kcbs_min_block_over_median_db=min(b['over_median'] for b in blocks),
                          kcbs_min_block_re_other_db=min(b['re_other'] for b in blocks),
                          blocks=blocks), indent=1))


if __name__ == '__main__':
    main()
