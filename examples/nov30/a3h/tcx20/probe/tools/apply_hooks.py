"""One-off: insert read-only probe hook calls into COPIES of dec_prm.c and
ACcontextMapping_dec.c (src/).  Every edit is an insertion of a hook call (or an
#include); no reference statement is changed.  build.py checks reference + tcx_probe.diff
== src/*, so this script is only needed to regenerate the copies."""
from pathlib import Path
import shutil, sys
HERE = Path(__file__).resolve().parents[1]
REF = HERE.parents[3]/'work/ref/evs/src/c-code/lib_dec'
SRC = HERE/'src'

def ins(text, anchor, new, after=True, count=1):
    n = text.count(anchor)
    if n != count:
        sys.exit('anchor %r found %d times (want %d)' % (anchor, n, count))
    return text.replace(anchor, anchor + new if after else new + anchor)

# ---------------- dec_prm.c ----------------
t = (REF/'dec_prm.c').read_text()
t = ins(t, '#include "prot.h"\n', '#include "tcx_probe_hooks.h"\n')
t = ins(t, '    hm_cfg.indexBuffer = indexBuffer;\n', '    probe_prm_mark(st, 0);\n')
t = ins(t, '            st->tcx_cfg.coder_type = get_next_indice(st, 2);\n',
        '            probe_prm_mark(st, 1); probe_prm_val(0, st->tcx_cfg.coder_type);\n')
t = ins(t, '        st->last_core_bs = get_next_indice(st, 1);\n',
        '        probe_prm_mark(st, 2); probe_prm_val(1, st->last_core_bs);\n')
t = ins(t, '        /* SIDE INFO. DECODING */\n',
        '        probe_prm_mark(st, 3); probe_prm_val(2, st->tcx_cfg.tcx_curr_overlap_mode);\n', after=False)
t = ins(t, '    /*--------------------------------------------------------------------------------*\n     * LPC PARAMETERS\n',
        '    probe_prm_mark(st, 4);\n', after=False)
t = ins(t, '    bits_common = st->next_bit_pos - start_bit_pos;\n', '    probe_prm_mark(st, 5);\n', after=False)
# TCX20 branch (first occurrences only: TCX20 precedes TCX10 in the file)
a = '        /* TCX Gain = 7 bits */\n        prm[j++] = get_next_indice(st, 7);\n'
t = ins(t, a, '        probe_prm_mark(st, 6);\n', after=False)
t = ins(t, a, '        probe_prm_mark(st, 7); probe_prm_val(3, prm[j-1]);\n')
a = '        /* TCX Noise Filling = NBITS_NOISE_FILL_LEVEL bits */\n        prm[j++] = get_next_indice(st, NBITS_NOISE_FILL_LEVEL);\n'
t = ins(t, a, '        probe_prm_mark(st, 8); probe_prm_val(4, prm[j-1]);\n')
a = '        j += 3;\n\n        /* TCX spectral data */\n'
t = ins(t, a, '        probe_prm_mark(st, 9); probe_prm_val(5, prm[j]); probe_prm_val(6, prm[j] ? prm[j+1] : -1); probe_prm_val(7, prm[j] ? prm[j+2] : -1);\n', after=False)
t = ins(t, '            j += nTnsParams;\n        }\n\n        hm_size',
        '', after=True)  # existence check only
t = ins(t, '        hm_size = (int)(2.0f*st->TcxBandwidth*(float)lg);\n',
        '        probe_prm_mark(st, 10); probe_prm_val(8, nTnsBits);\n', after=False)
t = ins(t, '        nbits_tcx = ( st->bits_frame_core -  (st->next_bit_pos - start_bit_pos) );\n\n        /*Context HM flag*/\n',
        '        probe_prm_mark(st, 11);\n', after=False)
t = ins(t, '        j += NPRM_CTX_HM;\n        /* read IGF payload */\n',
        '        probe_prm_mark(st, 12); probe_prm_val(9, flag_ctx_hm); probe_prm_val(10, flag_ctx_hm ? prm[j+1] : -1);\n', after=False)
a = '            IGFDecReadLevel( &st->hIGFDec, st, (st->last_core_bs == ACELP_CORE)?IGF_GRID_LB_TRAN:IGF_GRID_LB_NORM, 1 );\n'
t = ins(t, a, '            probe_prm_mark(st, 13); probe_prm_val(11, st->hIGFDec.infoIGFAllZero);\n')
t = ins(t, '            nbits_tcx  -= (st->next_bit_pos - n);\n', '            probe_prm_mark(st, 14);\n')
a = '            st->resQBits[0] = ACcontextMapping_decode2_no_mem_s17_LC( st, prm+j,lgFB,\n'
t = ins(t, a, '            probe_prm_mark(st, 15); probe_prm_val(12, lg); probe_prm_val(13, lgFB); probe_prm_val(14, nbits_tcx);\n', after=False)
t = ins(t, '            j += lg;\n        }\n    }\n', '    probe_prm_tcx20_done(st);\n')
t = ins(t, '        bitsRead[0] = st->next_bit_pos - start_bit_pos;\n    }\n    return;\n}\n',
        '    probe_prm_exit(st);\n', after=False)
(SRC/'dec_prm.c').write_text(t)

# ---------------- ACcontextMapping_dec.c ----------------
t = (REF/'ACcontextMapping_dec.c').read_text()
t = ins(t, '#include "prot.h"\n', '#include "tcx_probe_hooks.h"\n')
t = ins(t, '    n = get_next_indice(st, n) + 1;\n',
        '    probe_ac_begin(st, x, nt, nbbits, resQMaxBits, start_bit_pos, n, hm_cfg != NULL);\n')
t = ins(t, '    if (lastnz > nt || st->BER_detect)\n    {\n        st->BER_detect = 1;\n',
        '        probe_ac_ber(st, 1, 0);\n')
t = ins(t, '        /* Get context */\n        ctx = &c[p1 | p2];\n',
        '        probe_ac_tuple(k, a1_i, b1_i, p1, p2, idx1, idx2, lsbs_bit_pos);\n')
t = ins(t, '        if (t < 0 || lsbs_bit_pos <= 0)\n        {\n            st->BER_detect = 1;\n',
        '            probe_ac_ber(st, 2, k);\n')
t = ins(t, '            ari_decode_14bits_s17_ext(st,&r,&as,ari_pk_s17_LC_ext[pki]);\n',
        '            probe_ac_sym(st);\n', after=False)
t = ins(t, '            x[b1_i] = 0;\n            st->BER_detect = 1;\n            return 0;\n',
        '            probe_ac_ber(st, 3, k);\n', after=False)
t = ins(t, '            /* Roll back bit-stream position to overflow_bit_pos */\n',
        '            probe_ac_overflow(st, k, a, b, a1, b1, lev);\n', after=False)
t = ins(t, '        x[a1_i] = a;\n        x[b1_i] = b;\n',
        '        probe_ac_store(st, &as, k, a, b, a1, b1, lev, esc_nb);\n')
t = ins(t, '    /* Decode signs */\n', '    probe_ac_signs_start(st, k, lastnz);\n', after=False)
t = ins(t, '    /*Decode Residual Q*/\n', '    probe_ac_signs_end(st, x, n);\n', after=False)
t = ins(t, '    /* Set bit-stream pointer to end of buffer */\n',
        '    probe_ac_end(st, x, nt, resQBits, lsbs_bit_pos);\n', after=False)
(SRC/'ACcontextMapping_dec.c').write_text(t)
print('ok')
