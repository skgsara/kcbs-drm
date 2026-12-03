#!/usr/bin/env python3
"""Synthetic KCBS-condition speech with full hidden-byte truth (development data).

    python examples/dec03/syn/make_syn.py SRC.mp3 SECONDS SEED OUT.npz

Encoding follows the A1 synthetic splits (examples/dec01/direct-acoustics/score.py create_stream):
ffmpeg to mono 32 kHz, -20 dBFS RMS with peak at or below -1 dBFS, one continuous
EVS_cod -q -max_band SWB 13200 32 encode. The stream is cut into 60-word groups and each group gets a
random 44-byte key; masked byte (role r, j) of every word in role r is XORed with ks[11r + j]. Role 3's
j10 is sent in the clear on air, so its key byte is zero here.

OUT.npz: plain (G, 60, 33) clear words, cipher (G, 60, 33) masked words, ks (G, 44), pcm (input, 32 kHz).
"""
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
ENCODER = ROOT/'work/evs_gcc_independent/EVS_cod'
KEYED = np.arange(0, 32, 3)


def encode(src, seconds, scratch):
    cmd = ['ffmpeg', '-v', 'error', '-nostdin', '-i', str(src), '-ss', '0', '-t', str(seconds),
           '-ac', '1', '-ar', '32000', '-f', 's16le', '-']
    pcm = np.frombuffer(subprocess.run(cmd, check=True, stdout=subprocess.PIPE).stdout, '<i2').astype(np.float64)
    rms = np.sqrt(np.mean(pcm**2)) or 1.0
    peak = np.max(np.abs(pcm)) or 1.0
    gain = min(32768*10**(-20/20)/rms, 32767*10**(-1/20)/peak)
    x = np.clip(np.round(pcm*gain), -32768, 32767).astype('<i2')
    raw, stream = scratch/'in.pcm', scratch/'s.192'
    x.tofile(raw)
    subprocess.run([str(ENCODER), '-q', '-max_band', 'SWB', '13200', '32', str(raw), str(stream)],
                   check=True, capture_output=True)
    d = np.fromfile(stream, '<u2')
    words, k = [], 0
    while k < len(d):
        n = int(d[k+1])
        if n != 264:
            raise ValueError('non-264-bit frame')
        words.append(np.packbits(d[k+2:k+2+n] == 0x81))
        k += 2 + n
    return np.array(words), x


def main():
    src, seconds, seed, out = sys.argv[1], float(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    with tempfile.TemporaryDirectory() as tmp:
        words, pcm = encode(src, seconds, Path(tmp))
    G = len(words)//60
    plain = words[:G*60].reshape(G, 60, 33)
    rng = np.random.default_rng(seed)
    ks = rng.integers(0, 256, size=(G, 44)).astype(np.uint8)
    ks[:, 43] = 0
    cipher = plain.copy()
    for r in range(4):
        cipher[:, r::4, 1 + KEYED] ^= ks[:, None, 11*r:11*r+11]
    np.savez_compressed(out, plain=plain, cipher=cipher, ks=ks, pcm=pcm, seed=seed)
    m = plain[:, :, 0]
    print('groups', G, 'ACELP frac', float(((m >= 0x50) & (m < 0xa0)).mean()),
          'mode bytes', np.unique(m, return_counts=True))


if __name__ == '__main__':
    main()
