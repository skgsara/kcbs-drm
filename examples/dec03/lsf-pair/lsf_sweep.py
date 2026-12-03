#!/usr/bin/env python3
"""Exhaustive (j0, j1) LSF dequantisation sweep inside the stock TS 26.443 decoder.

    python examples/dec03/lsf-pair/lsf_sweep.py --build          # work/dec03-lsf/EVS_dec_lsfsweep

The patched decoder decodes a G.192 stream normally. In lsf_dec(), at frames listed in
EVS_LSF_SWEEP_FRAMES, it first runs lsf_end_dec() 65,536 times, once per plaintext pair (p0, p1)
written into frame bits 8-15 (masked byte j0) and 32-39 (j1), from the frame's real decoder state,
restoring every field lsf_end_dec() touches after each call. It then decodes the frame as received.
For each call it records the dequantised LSF vector (Hz), BER_detect, and two pre-sort statistics
taken just before v_sort()/reorder_lsf(): the number of adjacent inversions and the minimum adjacent
gap. Every frame that reaches lsf_dec() also writes its real LSF vector, for anchors.

Records in EVS_LSF_SWEEP_OUT (little endian):
  int32 frame, int32 n (1 or 65536), then n x 19 float32 (16 LSF, BER, inversions, min gap)

Library use: sweep(frames (N, 33), good (N,), sweep_frames) -> (real {frame: lsf (16,)},
              tables {frame: (65536, 19) float32}), index v = 256*p0 + p1.
"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT/'work/ref/evs/src/c-code'
BIN = ROOT/'work/dec03-lsf/EVS_dec_lsfsweep'
sys.path.insert(0, str(ROOT/'scripts'))
from group_key_audit import write_g192  # noqa: E402

HOOK = r'''
/* ---- dec03 LSF sweep hook ---- */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
extern long frame;
int g_sw_inv = 0; float g_sw_mingap = 0.0f;
static FILE *sw_out = NULL; static int sw_init = 0; static long sw_frames[4096]; static int sw_n = 0;
static void sw_setup(void) {
    const char *o = getenv("EVS_LSF_SWEEP_OUT"), *f = getenv("EVS_LSF_SWEEP_FRAMES");
    sw_init = 1;
    if (!o) return;
    sw_out = fopen(o, "wb");
    if (f) { const char *p = f; while (*p && sw_n < 4096) { sw_frames[sw_n++] = strtol(p, (char **)&p, 10); if (*p == ',') p++; else break; } }
}
static int sw_want(long fr) { int i; for (i = 0; i < sw_n; i++) if (sw_frames[i] == fr) return 1; return 0; }
static void sw_write(int fr, int n, const float *rec) { int h[2]; h[0] = fr; h[1] = n; fwrite(h, sizeof(int), 2, sw_out); fwrite(rec, sizeof(float), 19*(size_t)n, sw_out); }
/* ---- end hook ---- */
'''

SWEEP = r'''
    if (!sw_init) sw_setup();
    if (sw_out && st->core_brate != SID_2k40 && sw_want(frame)) {
        short pos0 = st->next_bit_pos, ber0 = st->BER_detect, safety0 = st->safety_net, mode_lvq0 = st->mode_lvq;
        int reset0 = st->reset_mem_AR; float ar0[M], ma0[M]; unsigned short b0[8], b1[8]; short pred_tmp;
        float tmp[M], *rec = (float *)malloc(sizeof(float)*19*65536); int v, b, k;
        memcpy(ar0, st->mem_AR, sizeof(ar0)); memcpy(ma0, st->mem_MA, sizeof(ma0));
        for (b = 0; b < 8; b++) { b0[b] = st->bit_stream[8+b]; b1[b] = st->bit_stream[32+b]; }
        for (v = 0; v < 65536; v++) {
            for (b = 0; b < 8; b++) { st->bit_stream[8+b] = ((v >> 8) >> (7-b)) & 1; st->bit_stream[32+b] = ((v & 255) >> (7-b)) & 1; }
            st->next_bit_pos = pos0; st->BER_detect = 0; st->safety_net = safety0; st->mode_lvq = mode_lvq0; st->reset_mem_AR = reset0;
            memcpy(st->mem_AR, ar0, sizeof(ar0)); memcpy(st->mem_MA, ma0, sizeof(ma0));
            g_sw_inv = 0; g_sw_mingap = 0.0f;
            lsf_end_dec( st, coder_type, st->bwidth, nBits, tmp, st->mem_AR, st->mem_MA, int_fs, st->core_brate,
                         &st->offset_scale1[0][0], &st->offset_scale2[0][0], &st->offset_scale1_p[0][0], &st->offset_scale2_p[0][0],
                         &st->no_scales[0][0], &st->no_scales_p[0][0], &st->safety_net, NULL, &pred_tmp, NULL );
            for (k = 0; k < M; k++) rec[19*v+k] = tmp[k];
            rec[19*v+16] = (float)st->BER_detect; rec[19*v+17] = (float)g_sw_inv; rec[19*v+18] = g_sw_mingap;
        }
        for (b = 0; b < 8; b++) { st->bit_stream[8+b] = b0[b]; st->bit_stream[32+b] = b1[b]; }
        st->next_bit_pos = pos0; st->BER_detect = ber0; st->safety_net = safety0; st->mode_lvq = mode_lvq0; st->reset_mem_AR = reset0;
        memcpy(st->mem_AR, ar0, sizeof(ar0)); memcpy(st->mem_MA, ma0, sizeof(ma0));
        sw_write((int)frame, 65536, rec); free(rec);
    }
'''

REAL = r'''
    if (sw_out) { float rec[19]; int k; for (k = 0; k < M; k++) rec[k] = lsf_new[k]; rec[16] = (float)st->BER_detect; rec[17] = 0; rec[18] = 0; sw_write((int)frame, 1, rec); }
'''

PRESORT = r'''
    { int q; g_sw_inv = 0; g_sw_mingap = 1e9f; for (q = 0; q < M-1; q++) { float d = qlsf[q+1] - qlsf[q]; if (d < 0) g_sw_inv++; if (d < g_sw_mingap) g_sw_mingap = d; } }
'''


def build(out=BIN):
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    src = (SRC/'lib_dec/lsf_dec.c').read_text()
    call = '    /* LSF de-quantization */\n    lsf_end_dec( st, coder_type, st->bwidth, nBits, lsf_new,'
    sort = '    /* Sort the quantized vector */\n    v_sort( qlsf, 0, M-1 );'
    after = '    /* convert quantized LSFs to LSPs */\n    lsf2lsp( lsf_new, lsp_new, M, int_fs );'
    for anchor in (call, sort, after):
        if src.count(anchor) != 1:
            raise RuntimeError('unexpected lsf_dec.c near: ' + anchor[:60])
    first_fn = src.index('void lsf_dec(')
    src = src[:first_fn] + HOOK + src[first_fn:]
    src = src.replace(call, SWEEP + call).replace(sort, PRESORT + sort).replace(after, REAL + after)
    patched = out.parent/'lsf_dec_sweep.c'
    patched.write_text(src)
    files = sorted(str(p) for p in (SRC/'lib_com').glob('*.c'))
    files += sorted(str(p) for p in (SRC/'lib_dec').glob('*.c') if p.name != 'lsf_dec.c')
    args = ['-O2', '-std=gnu99', '-fno-strict-aliasing'] + ['-I' + str(SRC/s) for s in ('lib_com', 'lib_dec', 'lib_enc')]
    subprocess.run(['gcc'] + args + [str(patched)] + files + ['-lm', '-o', str(out)], check=True, capture_output=True)
    return out


def sweep(frames, good, sweep_frames, binary=BIN):
    with tempfile.TemporaryDirectory() as tmp:
        stream, raw, rec = os.path.join(tmp, 's.192'), os.path.join(tmp, 's.raw'), os.path.join(tmp, 'sweep.bin')
        write_g192(stream, frames, good)
        env = dict(os.environ, EVS_LSF_SWEEP_OUT=rec, EVS_LSF_SWEEP_FRAMES=','.join(str(int(f)) for f in sweep_frames))
        subprocess.run([str(binary), '-q', '-no_delay_cmp', '16', stream, raw], check=True, capture_output=True, env=env)
        data = np.fromfile(rec, np.uint8)
    real, tables, k = {}, {}, 0
    while k < len(data):
        fr, n = np.frombuffer(data[k:k+8], '<i4')
        k += 8
        arr = np.frombuffer(data[k:k + 76*n], '<f4').reshape(n, 19)
        k += 76*n
        if n == 1:
            real[int(fr)] = arr[0, :16].copy()
        else:
            tables[int(fr)] = arr.copy()
    return real, tables


if __name__ == '__main__':
    if '--build' in sys.argv:
        print(build())
