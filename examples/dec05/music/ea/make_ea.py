#!/usr/bin/env python3
"""Build tcx_ea: the TCX20 probe (examples/nov30/a3h/tcx20/probe, pinned 05f429eb...) turned into an
erasure-aware decoder. Development tool; the pinned probe itself is not changed.

    python3 examples/dec05/music/ea/make_ea.py [--jobs 4]      -> work/a3h/tcx20/ea/tcx_ea

What changes (text edits on copies of the probe's hooked sources, listed in EDITS below):
  * Each frame record's spare byte (byte 1 of the record header, always 0 in the probe protocol)
    carries an EA control byte:  bit 7 on; bits 0-3 = k, the first unknown masked byte (bytes k..10
    are unknown; 11 = none); bit 4 = role 3 (its j10 is clear, so j10 is known); bits 5-6 = sign
    policy for lines whose magnitude is determined but whose sign bit is not known:
    0 zero the line, 1 random sign, 2 keep whatever sign the supplied bytes give.
  * In ACcontextMapping_decode2_no_mem_s17_LC (TCX20 spectrum), when EA is on for the frame:
      - a line whose magnitude dependency mask (the probe's `dep`, which includes the line's own
        escape LSBs) touches an unknown byte is set to 0, so the decoder's own noise filling and
        IGF treat it as a quantised zero;
      - a sign is known only if the end of the arithmetic code (and so the position of every sign
        bit) depends on no unknown byte, no earlier line (in index order) has an unknown magnitude
        (it might take a sign bit or not, shifting later ones), and the sign bit itself is not in an
        unknown byte;
      - residual-quantisation bits are dropped (resQBits = 0) if any line's magnitude is unknown or a
        line was zeroed for its sign, else truncated at the first bit that lies in an unknown byte;
      - if any field before the spectrum (header, LSF, gains, LTP, ctx-HM, IGF, tuple count) lies in
        an unknown byte, EA cannot repair the frame: it is left bad (BER) and concealed (flag 128);
      - the three BER exits (tuple count, context, escape overflow) do not return a bad frame: the
        lines decoded so far are kept by the same rules, the rest are 0, signs unknown;
      - st->BER_detect is cleared, so the frame is decoded, not concealed.
  * Frames with EA off are decoded exactly as by the probe (PCM equal to EVS_dec -q -no_delay_cmp).
Everything else (other cores, LIGHT mode, the probe records) is unchanged.
"""
import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
PROBE = ROOT/'work/a3h/tcx20/probe'   # rebuilt and hooked (python3 tools/apply_hooks.py; build.py checks it)
OUT = ROOT/'work/a3h/tcx20/ea'

HOOKS_H_ADD = '''
/* erasure-aware decoding (tcx_ea only) */
int ea_on(void);
int ea_epilogue(Decoder_State *st, int *x, long nt, int start_bit_pos, int nbbits, int lsbs_bit_pos,
                int resQBits, int early);
#endif
'''

EA_C = r'''
/*---------------------------------------------------------------------------*/
/* erasure-aware decoding (tcx_ea): see examples/dec05/music/ea/make_ea.py      */
static uint8_t ea_cur = 0;
static uint32_t ea_rng = 1;

static uint16_t ea_unknown(void)
{
    int k, j;
    uint16_t u = 0;
    if (!(ea_cur & 0x80)) return 0;
    k = ea_cur & 0x0F;
    for (j = k; j <= 10; j++) u |= (uint16_t)(1u << j);
    if (ea_cur & 0x10) u &= (uint16_t)~(1u << 10);
    return u;
}

int ea_on(void)
{
    return pr_cur != NULL && ea_unknown() != 0;
}

static int ea_randbit(void)
{
    ea_rng = ea_rng * 1103515245u + 12345u;
    return (int)((ea_rng >> 16) & 1u);
}

int ea_epilogue(Decoder_State *st, int *x, long nt, int start_bit_pos, int nbbits, int lsbs_bit_pos,
                int resQBits, int early)
{
    probe_rec *r = pr_cur;
    uint16_t U = ea_unknown();
    int policy = (ea_cur >> 5) & 3;
    int n = nt < NL ? (int)nt : NL, i, k, zeroed = 0, signs_known = 0, pos, any_unknown = 0, sign_zeroed = 0;
    (void)start_bit_pos; (void)nbbits;
    if (!r || !U) return resQBits;
    if (prefix_mask(r->ac_start + r->ac_ntup_bits) & U)
    {   /* a field before the spectrum (header, LSF, gains, LTP, ctx-HM, IGF, tuple count) is unknown:
           EA cannot repair it, so the frame is left bad and the decoder conceals it */
        r->flags |= 128;
        st->BER_detect = 1;
        return 0;
    }
    if (!early)
    {
        uint16_t end_dep = (uint16_t)(prefix_mask(r->ac_last_pos) | prefix_mask(r->signs_start) | r->ac_dep | r->flow_dep);  /* last symbol's register window */
        signs_known = !(end_dep & U);
    }
    pos = r->signs_start;
    for (i = 0; i < n; i++)
    {
        int sign_unknown;
        if (r->dep[i] & U)
        {   /* magnitude unknown: zero it; it may or may not take a sign bit, so every later sign
               bit position is unknown */
            signs_known = 0;
            any_unknown = 1;
            if (x[i]) { x[i] = 0; zeroed++; pos++; }
            continue;
        }
        if (x[i] == 0) continue;
        sign_unknown = !signs_known || (bit_mask(pos) & U);
        pos++;
        if (sign_unknown)
        {
            if (policy == 0) { x[i] = 0; zeroed++; sign_zeroed++; }
            else if (policy == 1) { int m = x[i] < 0 ? -x[i] : x[i]; x[i] = ea_randbit() ? -m : m; }
        }
    }
    for (i = n; i < nt; i++) if (x[i]) { x[i] = 0; zeroed++; }
    /* residual bits refine lines in an order that depends on which lines are nonzero: drop them
       whenever a line's magnitude is unknown (whatever value it happened to decode to) or a line
       was zeroed for its sign; otherwise keep the bits before the first unknown one */
    if (early || any_unknown || sign_zeroed) resQBits = 0;
    else
        for (k = 0; k < resQBits; k++)
            if (bit_mask(lsbs_bit_pos - k) & U) { resQBits = k; break; }
    for (i = 0; i < n; i++) r->x[i] = (int16_t)x[i];   /* record the lines as decoded after EA */
    r->resq_bits = (int16_t)resQBits;
    r->flags |= 64;                 /* EA applied */
    r->pad0 = (int16_t)zeroed;      /* lines zeroed by EA */
    st->BER_detect = 0;
    return resQBits;
}
'''

ACM_EDITS = [
    ('        probe_ac_ber(st, 1, 0);\n        return 0;\n',
     '        probe_ac_ber(st, 1, 0);\n'
     '        if (ea_on()) { resQBits = ea_epilogue(st, x, nt, start_bit_pos, nbbits, lsbs_bit_pos, 0, 1);'
     ' get_next_indice_tmp(st, (start_bit_pos+nbbits)-st->next_bit_pos); return resQBits; }\n'
     '        return 0;\n'),
    ('            probe_ac_ber(st, 2, k);\n            return 0;\n',
     '            probe_ac_ber(st, 2, k);\n'
     '            if (ea_on()) { resQBits = ea_epilogue(st, x, nt, start_bit_pos, nbbits, lsbs_bit_pos, 0, 1);'
     ' get_next_indice_tmp(st, (start_bit_pos+nbbits)-st->next_bit_pos); return resQBits; }\n'
     '            return 0;\n'),
    ('            st->BER_detect = 1;\n            return 0;\n        }\n\n        /* MSBs contributions */',
     '            st->BER_detect = 1;\n'
     '            if (ea_on()) { resQBits = ea_epilogue(st, x, nt, start_bit_pos, nbbits, lsbs_bit_pos, 0, 1);'
     ' get_next_indice_tmp(st, (start_bit_pos+nbbits)-st->next_bit_pos); return resQBits; }\n'
     '            return 0;\n        }\n\n        /* MSBs contributions */'),
    ('    probe_ac_end(st, x, nt, resQBits, lsbs_bit_pos);\n',
     '    probe_ac_end(st, x, nt, resQBits, lsbs_bit_pos);\n'
     '    if (ea_on()) resQBits = ea_epilogue(st, x, nt, start_bit_pos, nbbits, lsbs_bit_pos, resQBits, 0);\n'),
]

HARNESS_EDITS = [
    ('typedef struct { const uint8_t *bytes; uint16_t nbits; uint8_t bad; } pr_frame;',
     'typedef struct { const uint8_t *bytes; uint16_t nbits; uint8_t bad; uint8_t ea; } pr_frame;'),
    ('if (p[pos] > 1 || p[pos + 1] != 0) {', 'if (p[pos] > 1) {'),
    ('        out[i].bad = p[pos];\n', '        out[i].bad = p[pos];\n        out[i].ea = p[pos + 1];\n'),
    ('        r->bfi_in = st->bfi;\n        pr_cur = r;\n        if (st->codec_mode == MODE1)',
     '        r->bfi_in = st->bfi;\n        pr_cur = r;\n        ea_cur = f[i].ea; ea_rng = 2654435761u ^ (uint32_t)i;\n'
     '        if (st->codec_mode == MODE1)'),
    ('        pr_cur = NULL;\n        clipped = syn_output(', '        pr_cur = NULL; ea_cur = 0;\n        clipped = syn_output('),
]


def edit(text, old, new, what):
    n = text.count(old)
    if n != 1:
        sys.exit(f'{what}: anchor found {n} times: {old[:60]!r}')
    return text.replace(old, new)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--jobs', type=int, default=4)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    src = OUT/'src'
    if src.exists():
        shutil.rmtree(src)
    tmp = OUT/'probe-copy'
    if tmp.exists():
        shutil.rmtree(tmp)
    shutil.copytree(PROBE, tmp, ignore=shutil.ignore_patterns('obj', 'tcx_probe', '__pycache__'))
    shutil.copytree(tmp/'src', src)
    h = (src/'tcx_probe_hooks.h').read_text()
    h = edit(h, '\n#endif\n', HOOKS_H_ADD, 'hooks.h')
    (src/'tcx_probe_hooks.h').write_text(h)
    t = (src/'ACcontextMapping_dec.c').read_text()
    for old, new in ACM_EDITS:
        t = edit(t, old, new, 'ACcontextMapping_dec.c')
    (src/'ACcontextMapping_dec.c').write_text(t)
    c = (src/'tcx_probe.c').read_text()
    for old, new in HARNESS_EDITS:
        c = edit(c, old, new, 'tcx_probe.c')
    c = edit(c, 'static int parse_frames(', EA_C + '\nstatic int parse_frames(', 'tcx_probe.c ea')
    (src/'tcx_probe.c').write_text(c)
    b = (tmp/'build.py').read_text()
    b = b.replace("BINARY = HERE/'tcx_probe'", "BINARY = HERE/'tcx_ea'")
    b = re.sub(r"\n    check_patch\(\)\n", "\n", b)
    (OUT/'build.py').write_text(b)
    shutil.copy(tmp/'tcxprobe.py', OUT/'tcxprobe.py')
    shutil.copy(tmp/'tcx_probe.diff', OUT/'tcx_probe.diff')
    d = subprocess.run(['diff', '-u', str(tmp/'src'), str(src)], capture_output=True, text=True).stdout
    (OUT/'ea.diff').write_text(d)
    shutil.rmtree(tmp)
    subprocess.run([sys.executable, str(OUT/'build.py'), '--jobs', str(a.jobs)], check=True)


if __name__ == '__main__':
    main()
