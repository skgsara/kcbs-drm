/*  H3 decoder hook (development build, not part of the EVS reference).
 *
 *  Copied into lib_dec/ of a copy of the TS 26.443 floating-point reference tree by
 *  examples/dec03/h3/build_h3.py. Implements the "H3 decoder-hook specification" of the HQ music
 *  consult memo (commit a7dbee1, docs/consult/, HQ music protocol): a role-1 HQ frame is
 *  decoded as a stock lost frame, and its aliased time-domain frame is replaced after hq_ecu().
 */
#ifndef H3_HOOK_H
#define H3_HOOK_H

#define H3_NBIN   568        /* coded bins of the 13.2 kb/s SWB low-rate HQ core (bins >= 568 are zero) */
#define H3_NFR    640        /* frame / long-block transform length at 32 kHz                           */
#define H3_NBITS  264        /* bits per 13.2 kb/s word                                                 */
#define H3_BMAX   32         /* BANDS_MAX                                                               */

enum
{
    H3R_OK = 0,
    H3R_OCTET,         /* side word mode octet is not 0xF8/0xF9                         */
    H3R_CONFIG,        /* decoder state is not 13.2 kb/s SWB MODE1 HQ at 32 kHz        */
    H3R_TRANSIENT,     /* class TRANSIENT                                               */
    H3R_HVQ,           /* class 3 (never written by a compliant encoder at 13.2 kb/s)   */
    H3R_RANGE,         /* band_energy outside [-6.7, 45]                                */
    H3R_BUDGET_PRE,    /* bit_budget < 2 before the allocation                          */
    H3R_BUDGET_POST,   /* bit_budget < 0 after the allocation                           */
    H3R_BER,           /* bit reader ran past the word                                  */
    H3R_PTR,           /* pointer after the flags above H3_ROLE1_PTR_LIMIT              */
    H3R_LENGTH,        /* coded length is not 568                                       */
    H3R_ASSERT264,     /* next_bit_pos != 264 after the extension (soft-assert mode)     */
    H3R_NREASON
};

typedef struct
{
    /* inputs */
    int mode;                     /* 1 h3, 2 plc_gain, 3 h3_noise, 4 oracle                         */
    int ptr_limit;                /* pointer-after-flags limit for modes 1-3 (0: none)              */
    int e_from_s;                 /* test T6: E[k] := S[k]                                          */
    unsigned int seed;            /* mode 3 sign generator state seed                               */
    const float *C;               /* concealment coefficients, nominal level, H3_NFR bins            */
    int capture;                  /* mode 4: keep the core spectra (test T4)                         */
    int use_ep;                   /* E[k] := Ep[k] (fixed point, the memo's literal step 3) instead of
                                     2^band_energy[k] (the target of mdct_spectrum_denorm)            */

    /* outputs */
    int reason;
    int clas;
    int bands, length;
    int ptr_after_env, ptr_after_flags;
    int bit_budget_pre, bit_budget_after_alloc, ngq_bits;
    int n_bands_floored;
    int ptr_end;
    short band_start[H3_BMAX], band_end[H3_BMAX];
    float E[H3_BMAX], S[H3_BMAX], g[H3_BMAX], band_energy[H3_BMAX], Ep[H3_BMAX];
    float y2[960];                /* h3 modes: spectrum after the extension; mode 4: the oracle's yout */

    /* mode 4 capture (T4) */
    int npulses[H3_BMAX];
    float core_pre[960];          /* after mdct_spectrum_denorm()                                    */
    float core_org[960];          /* after the fine gains and the band restore (y2_org)              */
    float core_ni[960];           /* after hq2_noise_inject() (y2_ni), zero above the last band      */
} H3Ctx;

/* hq_lr_dec.c: second entry sharing the body of hq_lr_dec() */
void hq_lr_dec_h3( Decoder_State *st, H3Ctx *h, float yout[], const short inner_frame, short num_bits, short *is_transient );

/* h3_hook.c */
void h3_rescale( H3Ctx *h, float y2[], const short band_start[], const short band_end[], const short bands );
void h3_apply( Decoder_State *st, float t_audio_q[], const short output_frame, const short inner_frame );
void h3_good_pre( Decoder_State *st, const short inner_frame, const short num_bits, const short core_switching_flag );
void h3_good_post( const float yout[], const short inner_frame );
void h3_t1_good( const float t_audio_q[], const float wtda_audio[], const short bfi, const short is_transient,
                 const short output_frame, const short inner_frame );

#endif
