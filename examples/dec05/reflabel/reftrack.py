#!/usr/bin/env python3
"""Reference parameter track: the encoder dump of a stream reference at 20 sub-frame offsets
(every 32 samples = 1 ms at 32 kHz), so any DRM frame position can be matched to within 0.5 ms
(development tool).

    python reftrack.py REF.wav OUT.npz [--from S --to S] [--jobs 4]

OUT.npz: lsf (20, N, 16), pitch (20, N, 3), voicing (20, N, 3), ener (20, N), with offsets
off[o] = o * 32 + from_sample: dump frame n at offset o covers input samples
[off[o] + n*640, off[o] + (n+1)*640) plus the encoder's lookahead, on the REF.wav sample axis.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import sys

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import enc_dump  # noqa: E402

STEP, NOFF = 32, 20


def one(args):
    x, o = args
    return enc_dump.track(x, o)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('ref')
    ap.add_argument('out')
    ap.add_argument('--from', dest='t_from', type=float, default=0.0, help='seconds into REF.wav')
    ap.add_argument('--to', dest='t_to', type=float, default=None)
    ap.add_argument('--jobs', type=int, default=4)
    a = ap.parse_args()
    meta = json.loads(Path(a.ref + '.json').read_text())
    s0 = int(round(a.t_from * meta['rate']))
    s1 = None if a.t_to is None else int(round(a.t_to * meta['rate']))
    x, sr = sf.read(a.ref, dtype='float32', start=s0, stop=s1)
    assert sr == 32000
    with ProcessPoolExecutor(a.jobs) as ex:
        res = list(ex.map(one, [(x, o*STEP) for o in range(NOFF)]))
    n = min(len(r['lsf']) for r in res)
    out = {k: np.stack([r[k][:n] for r in res]) for k in ('lsf', 'pitch', 'voicing', 'ener')}
    np.savez_compressed(a.out, off=np.arange(NOFF)*STEP + s0, t0_ref=meta['t0'], rate=sr, **out)
    print(a.out, n, 'frames x', NOFF, 'offsets')


if __name__ == '__main__':
    main()
