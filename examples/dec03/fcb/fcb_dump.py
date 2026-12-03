#!/usr/bin/env python3
"""Per-subframe ACELP dump from the stock TS 26.443 decoder, and a port of the 4-track FCB index decoder.

    python examples/dec03/fcb/fcb_dump.py --build       # work/dec03-fcb/EVS_dec_fcbdump

The patched decoder (decod_gen_voic(), GENERIC and VOICED ACELP frames) writes, for every subframe,
to EVS_FCB_DUMP_OUT (little endian):
  int32 frame, i_subfr, fcb_bit_pos, fcb_nbits, T0, T0_frac,
  float32 gain_pit, gain_code, norm_gain_code, then exc_adaptive[64] (after LP filtering), code[64]
  (after inov_decode's shaping). fcb_bit_pos is the frame bit at which the FCB index starts.

Library use:
  dump(frames (N, 33), good (N,)) -> structured array of records
  pulses(index_words, nbits) -> (64,) signed pulse vector (D_ACELP_indexing, TRACKPOS_FIXED_FIRST)
"""
import argparse
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT/'work/ref/evs/src/c-code'
BIN = ROOT/'work/dec03-fcb/EVS_dec_fcbdump'
sys.path.insert(0, str(ROOT/'scripts'))
from group_key_audit import write_g192  # noqa: E402

HOOK = r'''
/* ---- dec03 FCB dump hook ---- */
#include <stdio.h>
#include <stdlib.h>
extern long frame;
static FILE *fd_out = NULL; static int fd_init = 0; static int fd_pos0 = 0, fd_pos1 = 0;
static void fd_setup(void) { const char *o = getenv("EVS_FCB_DUMP_OUT"); fd_init = 1; if (o) fd_out = fopen(o, "wb"); }
/* ---- end hook ---- */
'''
INOV = '        inov_decode( st, st->core_brate, 0, L_frame, coder_type, sharpFlag, i_subfr, -1, p_Aq, st->tilt_code,*pt_pitch, code );\n'
TILT = '        st->tilt_code = est_tilt( exc+i_subfr, gain_pit, code, gain_code, &voice_fac,L_SUBFR,0 );\n'
DUMP = r'''        if (!fd_init) fd_setup();
        if (fd_out) { int h[6]; float g[3]; h[0] = (int)frame; h[1] = i_subfr; h[2] = fd_pos0; h[3] = fd_pos1 - fd_pos0; h[4] = T0; h[5] = T0_frac;
            g[0] = gain_pit; g[1] = gain_code; g[2] = norm_gain_code;
            fwrite(h, sizeof(int), 6, fd_out); fwrite(g, sizeof(float), 3, fd_out); fwrite(&exc[i_subfr], sizeof(float), 64, fd_out); fwrite(code, sizeof(float), 64, fd_out); }
'''
REC = np.dtype([('frame', '<i4'), ('i_subfr', '<i4'), ('pos', '<i4'), ('nbits', '<i4'), ('T0', '<i4'), ('T0_frac', '<i4'),
                ('gp', '<f4'), ('gc', '<f4'), ('ngc', '<f4'), ('v', '<f4', 64), ('code', '<f4', 64)])


def build(out=BIN):
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    src = (SRC/'lib_dec/dec_gen_voic.c').read_text()
    for anchor in (INOV, TILT):
        if src.count(anchor) != 1:
            raise RuntimeError('unexpected dec_gen_voic.c near: ' + anchor[:60])
    first = src.index('void decod_gen_voic(')
    src = src[:first] + HOOK + src[first:]
    src = src.replace(INOV, '        fd_pos0 = st->next_bit_pos;\n' + INOV + '        fd_pos1 = st->next_bit_pos;\n')
    src = src.replace(TILT, TILT + DUMP)
    patched = out.parent/'dec_gen_voic_dump.c'
    patched.write_text(src)
    files = sorted(str(p) for p in (SRC/'lib_com').glob('*.c'))
    files += sorted(str(p) for p in (SRC/'lib_dec').glob('*.c') if p.name != 'dec_gen_voic.c')
    args = ['-O2', '-std=gnu99', '-fno-strict-aliasing'] + ['-I' + str(SRC/s) for s in ('lib_com', 'lib_dec', 'lib_enc')]
    subprocess.run(['gcc'] + args + [str(patched)] + files + ['-lm', '-o', str(out)], check=True, capture_output=True)
    return out


def dump(frames, good, binary=BIN):
    with tempfile.TemporaryDirectory() as tmp:
        stream, raw, rec = (os.path.join(tmp, n) for n in ('s.192', 's.raw', 'd.bin'))
        write_g192(stream, frames, good)
        env = dict(os.environ, EVS_FCB_DUMP_OUT=rec)
        subprocess.run([str(binary), '-q', '-no_delay_cmp', '16', stream, raw], check=True, capture_output=True, env=env)
        return np.fromfile(rec, REC)


def _table(name, shape=None):
    src = (SRC/'lib_com/rom_com.c').read_text()
    m = re.search(r'const (?:long unsigned|int|short) ' + re.escape(name) + r'(?:\[[^\]]*\])+\s*=\s*\{(.*?)\};', src, re.S)
    body = re.sub(r'/\*.*?\*/', '', m.group(1), flags=re.S)
    a = np.array([int(x) for x in re.findall(r'-?\d+', body)], np.int64)
    return a.reshape(shape) if shape else a


P2S = _table('pulsestostates', (17, 9))


def _arith(s, p):
    """D_ACELP_decode_arithtrack on one track: (16,) signed amplitudes."""
    v = np.zeros(16)
    for k in range(15, -1, -1):
        while p and s >= P2S[k][p-1]:
            s -= P2S[k][p-1]
            if v[k]:
                v[k] += 1 if v[k] > 0 else -1
            else:
                v[k] = -1.0 if s & 1 else 1.0
                s >>= 1
            p -= 1
    return v


def track_states(words, nbits):
    """Per-track states (4,) and pulses per track, for the 28- and 36-bit TRACKPOS_FIXED_FIRST codebooks."""
    if nbits == 28:
        idx = (int(words[1]) << 16) + int(words[0])
        n = [2, 2, 1, 1]
        st = [0]*4
        st[3] = idx & 31
        idx >>= 5
        st[2] = idx & 31
        idx >>= 5
        st[1] = idx & 511
        idx >>= 9
        st[0] = idx
        return st, n
    if nbits == 36:
        n = [2, 2, 2, 2]
        w0, w1, w2 = int(words[0]), int(words[1]), int(words[2])
        st = [w0 >> 8, w0 & 0xff, w1 >> 8, w1 & 0xff]
        index = w2
        for t in (3, 2, 1):
            d, r = divmod(index, 2)
            st[t] = (st[t] & 255) + (r << 8)
            index = d
        st[0] = (st[0] & 255) + (index << 8)
        return st, n
    raise ValueError(nbits)


def pulses(words, nbits):
    st, n = track_states(words, nbits)
    code = np.zeros(64)
    for t in range(4):
        if t == 0 and st[0] >= P2S[16][n[0]-1]:
            return None                     # BER_detect: invalid index
        code[t::4] = _arith(st[t], n[t])
    return code


def words_of(bits, pos, nbits):
    """Index words read by dec_acelp_4t64 from frame bits (MSB first)."""
    out, k = [], pos
    for w in [16]*(nbits >> 4) + ([nbits & 15] if nbits & 15 else []):
        out.append(int(bits[k:k+w].dot(1 << np.arange(w-1, -1, -1))))
        k += w
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--build', action='store_true')
    a = ap.parse_args()
    if a.build:
        print(build())


if __name__ == '__main__':
    main()
