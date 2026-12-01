/*
 * hq_probe_hooks.h - read-only capture hooks called from the patched copies of
 * lib_dec/hq_lr_dec.c and lib_dec/tcq_core_dec.c (see ../hq_probe.diff).
 *
 * Every hook only COPIES decoder values into the probe record of the frame being
 * decoded (or does nothing when no record is armed).  None of them writes to the
 * decoder state, so decoding is bit-exact with the unmodified reference.  The only
 * control-flow effect is probe_hq_exit(): in the harness's LIGHT mode it may
 * longjmp() out of evs_dec() after hq_lr_dec() has returned (see hq_pulse_probe.c).
 */
#ifndef HQ_PROBE_HOOKS_H
#define HQ_PROBE_HOOKS_H

#include "options.h"
#include "typedef.h"
#include "stat_dec.h"
#include "stat_com.h"

/* the reference hq_lr_dec() body, renamed in the patched copy; hq_lr_dec() is a wrapper */
void hq_lr_dec_ref( Decoder_State *st, float yout[], const short inner_frame, short num_bits, short *is_transient );

void probe_hq_enter( Decoder_State *st, short inner_frame, short num_bits );
void probe_hq_header( Decoder_State *st, short hqswb_clas, short is_transient );
void probe_hq_env( Decoder_State *st, const float *band_energy, short bands, float ebits );
void probe_hq_alloc( Decoder_State *st, short bit_budget, short bands, const short *band_start, const short *band_end,
                     const short *band_width, const short *p2a_flags, short flag_spt,
                     const short *org_band_start, const short *org_band_width, const Word32 *Rk_fx );
void probe_hq_pulses( const int *inp_vector, short inner_frame, const int *npulses, const short *k_sort, short bands );
void probe_hq_exit( Decoder_State *st, short is_transient );

void probe_tcq_start( Decoder_State *st, short bit_budget );
void probe_tcq_band( short band, const BITSTREAM *pbs );
void probe_tcq_raw( const int *inp_vector, const BITSTREAM *pbs );
void probe_tcq_end( const BITSTREAM *pbs );
/* HQ_PROBE_TERM: final arithmetic-decoder register before ar_decoder_done():
   pad0 = value (16 bits), flags |= 64 (captured) | 128 (low >= AR_FIRST) */
void probe_tcq_term( const ARCODEC *a );

/* HQ_ENUM (work/a3h2/hq-stage2): TCQ-entry capture and arithmetic-decoder bit-load hook */
void probe_tcq_args( Decoder_State *st, const int *inp_vector, short bit_budget, short bands, const short *band_start,
                     const short *band_end, const short *band_width, const Word32 *Rk_fx, const short *p2a_flags,
                     short p2a_bands, const short *last_bitalloc, short inner_frame, short adjustFlag,
                     const short *is_transient );
void probe_ar_load( const BITSTREAM *pBS );

#endif
