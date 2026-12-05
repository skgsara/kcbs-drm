#!/usr/bin/env python3
"""Codec ceiling for score_ref.py: the stream reference itself through the stock TS 26.443 encoder
(13.2 kb/s SWB, DTX off) and decoder, on the reference clock (development; descriptive).

    python codec_ceiling.py REF.wav START_S END_S OUT.wav

OUT.wav has REF.wav's length and clock: zeros outside [START_S, END_S), the decoded reference inside.
The codec's own delay is removed by cross-correlation against the input (reported). score_ref.py
scores it with a ref:name=OUT.wav spec, on the same windows as the DRM renders: the eSTOI an
error-free 13.2 kb/s EVS chain would reach on that programme audio.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[3]
ENC = ROOT/'work/reflabel/EVS_cod_dump'      # stock encoder; the dump hook is inert without EVS_ENC_DUMP_OUT
DEC = ROOT/'work/evs_gcc_independent/EVS_dec'


def main():
    ref_p, s0, s1, out = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), sys.argv[4]
    info = sf.info(ref_p)
    rr = info.samplerate
    assert rr == 32000
    a, b = int(s0*rr), int(s1*rr)
    x, _ = sf.read(ref_p, dtype='float32', start=a, stop=b)
    pcm = np.clip(np.round(x*32767), -32768, 32767).astype('<i2')
    env = {k: v for k, v in os.environ.items() if k != 'EVS_ENC_DUMP_OUT'}
    with tempfile.TemporaryDirectory() as tmp:
        inp, bs, dec = (os.path.join(tmp, n) for n in ('in.raw', 'out.192', 'dec.raw'))
        pcm.tofile(inp)
        subprocess.run([str(ENC), '-q', '-max_band', 'SWB', '13200', '32', inp, bs], check=True, capture_output=True, env=env)
        subprocess.run([str(DEC), '-q', '32', bs, dec], check=True, capture_output=True)
        y = np.fromfile(dec, '<i2').astype(np.float32)/32768
    # residual delay by cross-correlation on a 60 s excerpt
    m = min(len(x), len(y), 60*rr)
    c0 = 10*rr
    seg = x[c0:c0 + m - 20*rr]
    best, bd = -1, 0
    for d in range(-400, 401):
        ys = y[c0 + d:c0 + d + len(seg)]
        r = float(np.dot(seg, ys)/(np.linalg.norm(seg)*np.linalg.norm(ys) + 1e-9))
        if r > best:
            best, bd = r, d
    full = np.zeros(info.frames, np.float32)
    yy = y[bd:] if bd >= 0 else np.concatenate([np.zeros(-bd, np.float32), y])
    n = min(len(yy), b - a)
    full[a:a + n] = yy[:n]
    sf.write(out, full, rr, subtype='FLOAT')
    rep = dict(ref=ref_p, start_s=s0, end_s=s1, delay_samples=bd, xcorr=round(best, 4))
    Path(out + '.json').write_text(json.dumps(rep, indent=1) + '\n')
    print(json.dumps(rep))


if __name__ == '__main__':
    main()
