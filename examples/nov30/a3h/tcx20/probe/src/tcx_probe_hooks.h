/* Read-only capture hooks called from the patched COPIES of lib_dec/dec_prm.c and
 * lib_dec/ACcontextMapping_dec.c (see ../tcx_probe.diff).  Implemented in tcx_probe.c.
 * The hooks only copy decoder values into the record of the current frame; in LIGHT
 * mode probe_prm_exit() may longjmp() out of evs_dec(). */
#ifndef TCX_PROBE_HOOKS_H
#define TCX_PROBE_HOOKS_H
#include "stat_dec.h"
#include "stat_com.h"

void probe_prm_mark(Decoder_State *st, int id);
void probe_prm_val(int id, int value);
void probe_prm_tcx20_done(Decoder_State *st);
void probe_prm_exit(Decoder_State *st);

void probe_ac_begin(Decoder_State *st, const int *x, long nt, int nbbits, int resQMaxBits, int start_bit_pos,
                    int ntuples, int hm);
void probe_ac_ber(Decoder_State *st, int code, int k);
void probe_ac_tuple(int k, int a1_i, int b1_i, int p1, int p2, int idx1, int idx2, int lsbs_bit_pos);
void probe_ac_sym(Decoder_State *st);
void probe_ac_overflow(Decoder_State *st, int k, int a, int b, int a1, int b1, int lev);
void probe_ac_store(Decoder_State *st, const Tastat *as, int k, int a, int b, int a1, int b1, int lev, int esc_nb);
void probe_ac_signs_start(Decoder_State *st, int k, int lastnz);
void probe_ac_signs_end(Decoder_State *st, const int *x, int n);
void probe_ac_end(Decoder_State *st, const int *x, long nt, int resQBits, int lsbs_bit_pos);

#endif
