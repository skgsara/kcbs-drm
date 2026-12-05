#!/usr/bin/env python3
"""Stock TS 26.443 encoder with a read-only hook that dumps, per 20 ms frame, the unquantised
end-frame LSF vector (Hz at 12.8 kHz), the open-loop pitch lags and voicings, and the 12.8 kHz
input energy, from pre_proc() (development tool for reference parameter tracks).

    python enc_dump.py --build                       # work/reflabel/EVS_cod_dump
    library: track(pcm32k, offset_samples) -> dict(lsf (N,16), pitch (N,3), voicing (N,3), ener (N,))

Records in EVS_ENC_DUMP_OUT (little endian): int32 frame, then 23 float32
(16 LSF, 3 pitch, 3 voicing, log10 energy of inp_12k8 over the frame).
The encoder runs 13.2 kb/s SWB with DTX off; the dumped quantities come from pre_proc's analysis,
which runs on every frame whatever core the encoder then chooses.
"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT/'work/ref/evs/src/c-code'
BIN = ROOT/'work/reflabel/EVS_cod_dump'

HOOK = r'''
/* ---- dec05 reference dump hook ---- */
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
extern long frame;
static FILE *ed_out = NULL; static int ed_init = 0;
static void ed_write(const float *lsf, const short *pitch, const float *voicing, const float *x) {
    float rec[23]; int k; int fr = (int)frame; double e = 0;
    if (!ed_init) { const char *o = getenv("EVS_ENC_DUMP_OUT"); ed_init = 1; if (o) ed_out = fopen(o, "wb"); }
    if (!ed_out) return;
    for (k = 0; k < 16; k++) rec[k] = lsf[k];
    for (k = 0; k < 3; k++) { rec[16+k] = (float)pitch[k]; rec[19+k] = voicing[k]; }
    for (k = 0; k < 256; k++) e += (double)x[k]*x[k];
    rec[22] = (float)log10(e/256.0 + 1e-3);
    fwrite(&fr, sizeof(int), 1, ed_out); fwrite(rec, sizeof(float), 23, ed_out);
}
/* ---- end hook ---- */
'''

CALL = '    /* Updates for adaptive lag window memory */\n    st->old_pitch_la = pitch[2];'
DUMP = '    ed_write( lsf_new, pitch, voicing, inp_12k8 );\n'


def build(out=BIN):
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    src = (SRC/'lib_enc/pre_proc.c').read_text()
    if src.count(CALL) != 1:
        raise RuntimeError('unexpected pre_proc.c')
    first_fn = src.index('void pre_proc(')
    src = src[:first_fn] + HOOK + src[first_fn:]
    src = src.replace(CALL, DUMP + CALL)
    patched = out.parent/'pre_proc_dump.c'
    patched.write_text(src)
    files = sorted(str(p) for p in (SRC/'lib_com').glob('*.c'))
    files += sorted(str(p) for p in (SRC/'lib_enc').glob('*.c') if p.name != 'pre_proc.c')
    args = ['-O2', '-std=gnu99', '-fno-strict-aliasing'] + ['-I' + str(SRC/s) for s in ('lib_com', 'lib_dec', 'lib_enc')]
    subprocess.run(['gcc'] + args + [str(patched)] + files + ['-lm', '-o', str(out)], check=True, capture_output=True)
    return out


def track(pcm32k, offset=0, binary=BIN, brate=13200, band='SWB'):
    """Encode pcm32k[offset:] (float, full scale 1.0) and return the per-frame dump.
    Frame n of the dump analyses input samples up to (n+1)*640 + lookahead after `offset`."""
    x = np.asarray(pcm32k, np.float64)[offset:] if offset >= 0 else \
        np.concatenate([np.zeros(-offset), np.asarray(pcm32k, np.float64)])
    x = np.clip(np.round(x * 32767), -32768, 32767).astype('<i2')
    with tempfile.TemporaryDirectory() as tmp:
        inp, bs, rec = (os.path.join(tmp, n) for n in ('in.raw', 'out.192', 'dump.bin'))
        x.tofile(inp)
        env = dict(os.environ, EVS_ENC_DUMP_OUT=rec)
        subprocess.run([str(binary), '-q', '-max_band', band, str(brate), '32', inp, bs], check=True,
                       capture_output=True, env=env)
        d = np.fromfile(rec, np.uint8)
    n = len(d) // 96
    fr = np.frombuffer(d[:n*96].reshape(n, 96)[:, :4].tobytes(), '<i4')
    v = np.frombuffer(d[:n*96].reshape(n, 96)[:, 4:].tobytes(), '<f4').reshape(n, 23)
    return dict(frame=fr, lsf=v[:, :16].copy(), pitch=v[:, 16:19].copy(), voicing=v[:, 19:22].copy(), ener=v[:, 22].copy())


if __name__ == '__main__':
    if '--build' in sys.argv:
        print(build())
