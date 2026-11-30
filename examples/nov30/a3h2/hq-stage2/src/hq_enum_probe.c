/*
 * hq_pulse_probe.c - exact, instrumented EVS decoder exposing HQ low-rate MDCT
 * (LR-MDCT, hq_lr_dec) internals: band log2 energies, the integer TCQ/USQ pulse
 * spectrum inp_vector[0..639] right before mdct_spectrum_denorm(), and the bit
 * positions of every stage.
 *
 * Links against the 3GPP EVS float reference (TS 26.443, lib_com + lib_dec from
 * work/ref/evs/src/c-code) with lib_dec/decoder.c (reference main()) left out and
 * lib_dec/hq_lr_dec.c + lib_dec/tcq_core_dec.c replaced by patched COPIES whose
 * only change is a set of read-only capture hooks (../hq_probe.diff).  Built by
 * ../build.py.  Linux/POSIX (fmemopen).
 *
 * MODES
 *   STREAM (cmd 2): one persistent decoder state, frames decoded and committed in
 *     order exactly like lib_dec/decoder.c main() (G.192 branch), returning PCM
 *     (= 'EVS_dec -q -no_delay_cmp') and one probe record per frame.
 *   LIGHT  (cmd 3): every frame is decoded from the pristine post-INIT state (a
 *     memcpy of the Decoder_State struct taken right after init_decoder()), with an
 *     optional per-frame context overriding st->prev_hqswb_clas and
 *     st->prev_SWB_peak_pos[4] (the only decoder history the pulse vector depends
 *     on; see README).  The real read_indices() + evs_dec() run; probe_hq_exit()
 *     longjmp()s out of evs_dec() right after hq_lr_dec() returns, so no synthesis
 *     is done.  Frames that a replica of evs_dec()'s preamble + the reference
 *     decision_matrix_dec() classify as not LR-MDCT are skipped (flag bit 2), unless
 *     LIGHT flag bit1 ('noskip') asks to run evs_dec() on them too.  The light
 *     state has its own heap objects (a second init_decoder()), separate from STREAM.
 *
 * PROTOCOL (binary, little-endian, stdin/stdout)
 *   request  : u32 cmd, u32 len, payload
 *   response : u32 status (0 OK, 1 error), u32 len, body (error: UTF-8 message)
 *   frame record: u8 flag (0 good = G.192 0x6B21, 1 bad = 0x6B20), u8 0, u16 nbits,
 *                 ceil(nbits/8) bytes MSB first (same as evs_candidate_decoder)
 *   1 INIT    payload u32 output_fs, u32 first_good_bits (0 -> 264)
 *             reply   u32 version, output_fs, output_frame, dec_delay, rec_size,
 *                     sizeof(Decoder_State), off_ebits, off_pulses
 *             (re)creates both the STREAM and the LIGHT state.
 *   2 STREAM  payload u32 n, u32 flags (bit0: omit PCM), n frame records
 *             reply   u32 n, u32 L (0 if PCM omitted), s16 pcm[n][L], rec[n]
 *   3 LIGHT   payload u32 n, u32 flags (bit0: context present, bit1: noskip, bit2: chain,
 *                     bit3: stop right after the pulses are captured (record flag 32;
 *                     prev_*_out, bit_hq_end, ber_hq after TCQ are then not available)),
 *                     [ctx rows: s16 prev_hqswb_clas, s16 prev_SWB_peak_pos[4];
 *                      n rows, or 1 row (the initial context) with bit2],
 *                     n frame records
 *             chain: frame i gets the context left by frame i-1 (hq_lr_dec frames:
 *             their prev_hqswb_clas/prev_SWB_peak_pos at exit; good non-LR frames:
 *             peaks zeroed, class kept; bad frames: unchanged), which reproduces
 *             STREAM pulses for a contiguous stream (validated, see README).
 *             reply   u32 n, rec[n]
 *   4 RESET   re-initialises the STREAM state only (same rate / probe as INIT)
 *   5 QUIT
 */
#define _GNU_SOURCE
#include <errno.h>
#include <setjmp.h>
#include <ucontext.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#include "options.h"
#include "prot.h"
#include "cnst.h"
#include "rom_com.h"
#include "hq_probe_hooks.h"

/* Defined by lib_dec/decoder.c (left out because it holds main()). */
long frame = 0;

#define PR_VERSION 1u
#define PR_NB      32
#define PR_NBIN    640

/*---------------------------------------------------------------------------*
 * probe record (one per decoded frame); mirrored by pulse.py REC_DTYPE
 *---------------------------------------------------------------------------*/
typedef struct
{
    int16_t kind;             /* 0 not decoded (bad frame / LIGHT skip of a non-LR frame is kind 3),
                                 1 LR-MDCT pulses valid, 2 hq_lr_dec entered but returned before TCQ,
                                 3 frame decoded / classified as another core */
    int16_t stage;            /* furthest hq_lr_dec stage: 0 not entered, 1 enter, 2 header,
                                 3 envelope, 4 bit allocation, 5 TCQ bits read, 6 TCQ bands
                                 decoded, 7 TCQ done, 8 pulses captured, 9 exit */
    int16_t bfi_in;           /* st->bfi after read_indices() */
    int16_t bfi_out;          /* STREAM: st->bfi after evs_dec(); LIGHT: st->bfi at hq_lr_dec exit */
    int16_t ber_detect;       /* STREAM: st->BER_detect after evs_dec(); LIGHT: = ber_hq */
    int16_t ber_hq;           /* st->BER_detect at hq_lr_dec exit (-1 not entered) */
    int16_t codec_mode;
    int16_t core;
    int16_t coder_type;       /* STREAM: st->prev_coder_type after evs_dec(); LIGHT: -1 */
    int16_t bwidth;
    int16_t hq_core_type;     /* 1 when hq_lr_dec ran, else -1 */
    int16_t nbits;
    int16_t next_bit_pos;     /* STREAM: after evs_dec(); LIGHT: at hq_lr_dec exit */
    int16_t clip_count;       /* STREAM only (syn_output); LIGHT: -1 */
    int16_t last_core_out;    /* STREAM: st->last_core after the frame; LIGHT: st->core */
    int16_t flags;            /* bit0 LIGHT, bit1 context applied, bit2 LIGHT peek skipped the frame,
                                 bit3 a pulse value was clipped to int16, bit4 LIGHT peek said LR-MDCT
                                 but evs_dec() did not reach hq_lr_dec exit, bit5 LIGHT stopped right
                                 after the pulses (no fine gain / BWE: *_out, bit_hq_end, ber_hq invalid) */
    int16_t hqswb_clas;       /* 0 NORMAL, 1 TRANSIENT, 2 HARMONIC (SWB 13.2/16.4); -1 n/a */
    int16_t is_transient;
    int16_t bands;            /* 22 normal / 32 transient at 13.2 kbps SWB */
    int16_t num_bits;         /* hq_lr_dec() num_bits argument */
    int16_t inner_frame;
    int16_t flag_spt;         /* 1: HQ_NORMAL spectral-peak shortening of the last 4 bands active */
    int16_t spt_shortened;    /* bitmask (bit i = band bands-4+i) of bands actually shortened */
    int16_t bit_hq_start;     /* st->next_bit_pos at hq_lr_dec entry (frame bit index; mode byte = bits 0..7) */
    int16_t bit_env_start;    /* after hqswb_clas / transient flag */
    int16_t bit_env_end;      /* after band_energy_dequant() */
    int16_t bit_tcq_start;    /* first bit of the TCQ block (tcq_core_LR_dec reads tcq_bits bits from here) */
    int16_t tcq_bits;         /* bit_budget passed to tcq_core_LR_dec */
    int16_t bit_tcq_block_end;/* bit_tcq_start + tcq_bits (exclusive) */
    int16_t ar_loaded_raw;    /* bits pulled by the arithmetic decoder after the last band (before LoadTCQdata) */
    int16_t ar_loaded;        /* bits pulled after LoadTCQdata (before ar_decoder_done's 14-bit rollback) */
    int16_t bit_ar_end;       /* bit_tcq_start + ar_loaded - 14 (position after ar_decoder_done) */
    int16_t bit_hq_end;       /* st->next_bit_pos at hq_lr_dec exit */
    int16_t prev_clas_in;     /* st->prev_hqswb_clas at hq_lr_dec entry (LIGHT: after the context is applied) */
    int16_t prev_peak_in[4];  /* st->prev_SWB_peak_pos at hq_lr_dec entry */
    int16_t prev_clas_out;    /* st->prev_hqswb_clas after the frame (STREAM: after evs_dec) */
    int16_t prev_peak_out[4]; /* st->prev_SWB_peak_pos after the frame */
    int16_t nz;               /* nonzero entries of pulses */
    int16_t nz_raw;           /* nonzero entries of pulses_raw */
    int16_t pad0;
    float   ebits;            /* band_energy_dequant() return value */
    int32_t Rk_fx[PR_NB];     /* bit allocation passed to tcq_core_LR_dec (Q16 bits) */
    float   band_energy[PR_NB];   /* log2 band energies from band_energy_dequant() (transient: after reversal) */
    int16_t band_start[PR_NB];    /* band layout used by TCQ (after SPT shortening) */
    int16_t band_end[PR_NB];
    int16_t band_width[PR_NB];
    int16_t npulses[PR_NB];
    int16_t k_sort[PR_NB];        /* TCQ decode order: position k decodes band k_sort[k] */
    int16_t band_ar_loaded[PR_NB];/* arithmetic bits pulled (relative to bit_tcq_start, incl. 16-bit window)
                                     once band b was decoded; -1 if b was not arithmetic-decoded */
    int16_t p2a_flags[PR_NB];
    int16_t pulses[PR_NBIN];      /* inp_vector[] right before mdct_spectrum_denorm() */
    int16_t pulses_raw[PR_NBIN];  /* inp_vector[] after the band loop, before LoadTCQdata/RestoreTCQdec */
} probe_rec;

/*---------------------------------------------------------------------------*
 * globals
 *---------------------------------------------------------------------------*/
static int pr_in = -1, pr_out = -1;
static probe_rec *pr_cur = NULL;         /* record being filled (NULL: hooks idle) */
static int pr_abort = 0;                 /* LIGHT: longjmp at hq_lr_dec exit */
static jmp_buf pr_jmp;
static int pr_tcq_start = 0;
static const int *pr_tcq_vec = NULL;     /* inp_vector seen by probe_tcq_start (for sanity) */
static Decoder_State *pr_st = NULL;      /* state of the frame inside hq_lr_dec */

static Decoder_State *st_stream = NULL, *st_light = NULL;
static Decoder_State *snap_light = NULL; /* pristine post-INIT copy of *st_light */
static int pr_output_fs = 0, pr_output_frame = 0, pr_first_bits = 264;
static int32_t pr_dec_delay = 0;

static int16_t sat16(int v, probe_rec *r)
{
    if (v > 32767) { r->flags |= 8; return 32767; }
    if (v < -32768) { r->flags |= 8; return -32768; }
    return (int16_t)v;
}

static int ar_loaded_bits(const BITSTREAM *pbs)
{
    return (int)pbs->numByte * 8 + (7 - (int)pbs->curPos);
}


/*===========================================================================*
 * HQ_ENUM forward declarations (definitions further below)
 *===========================================================================*/
#define EN_MAXL 4
#define EN_STACK (1 << 20)
typedef struct
{
    int tcq_start;
    int band_done[BANDS_MAX];
    int term_v, term_b, term_loaded, term_seen;
    int *inp;
} en_run_t;
static en_run_t *en_cur = NULL;           /* non-NULL only while the enumeration coroutine runs */
static ucontext_t en_main, en_co;
static int en_trigger = -1;               /* TCQ-relative bit index at which probe_ar_load() yields */
static int en_event = 0;                  /* 1 trigger reached, 2 done */
static const BITSTREAM *en_bs = NULL;     /* the TCQ bitstream (on the coroutine stack) */
static int en_mode = 0;                   /* 0 gate, 1 score (prefix-determined bins), 2 pulses */
/* Context switches after the first entry use _setjmp/_longjmp (no signal-mask syscall).  The
   coroutine's stack pointer at a yield is approximated by the address of a local in en_yield(). */
static jmp_buf en_main_jb, en_co_jb;
static char *en_sp = NULL;
static void en_yield(void)
{
    volatile char marker = 0;
    en_sp = (char *)&marker;
    if (!_setjmp(en_co_jb)) _longjmp(en_main_jb, 1);
    (void)marker;
}

/*---------------------------------------------------------------------------*
 * hooks (read-only with respect to the decoder)
 *---------------------------------------------------------------------------*/
void probe_hq_enter(Decoder_State *st, short inner_frame, short num_bits)
{
    probe_rec *r = pr_cur;
    if (!r) return;
    pr_st = st;
    r->stage = 1;
    r->inner_frame = inner_frame;
    r->num_bits = num_bits;
    r->bit_hq_start = st->next_bit_pos;
    r->prev_clas_in = st->prev_hqswb_clas;
    memcpy(r->prev_peak_in, st->prev_SWB_peak_pos, sizeof(r->prev_peak_in));
    r->hq_core_type = LOW_RATE_HQ_CORE;
}

void probe_hq_header(Decoder_State *st, short hqswb_clas, short is_transient)
{
    probe_rec *r = pr_cur;
    if (!r) return;
    r->stage = 2;
    r->hqswb_clas = (st->bwidth == SWB && (st->core_brate == HQ_16k40 || st->core_brate == HQ_13k20)) ? hqswb_clas : -1;
    r->is_transient = is_transient;
    r->bit_env_start = st->next_bit_pos;
}

void probe_hq_env(Decoder_State *st, const float *band_energy, short bands, float ebits)
{
    probe_rec *r = pr_cur;
    int k;
    if (!r) return;
    r->stage = 3;
    r->bands = bands;
    r->ebits = ebits;
    r->bit_env_end = st->next_bit_pos;
    for (k = 0; k < bands && k < PR_NB; k++) r->band_energy[k] = band_energy[k];
}

void probe_hq_alloc(Decoder_State *st, short bit_budget, short bands, const short *band_start, const short *band_end,
                    const short *band_width, const short *p2a_flags, short flag_spt,
                    const short *org_band_start, const short *org_band_width, const Word32 *Rk_fx)
{
    probe_rec *r = pr_cur;
    int k;
    (void)st;
    if (!r) return;
    r->stage = 4;
    r->tcq_bits = bit_budget;
    r->flag_spt = flag_spt;
    for (k = 0; k < bands && k < PR_NB; k++)
    {
        r->band_start[k] = band_start[k];
        r->band_end[k] = band_end[k];
        r->band_width[k] = band_width[k];
        r->p2a_flags[k] = p2a_flags[k];
        r->Rk_fx[k] = Rk_fx[k];
        r->band_ar_loaded[k] = -1;
    }
    r->spt_shortened = 0;
    if (flag_spt == 1)
    {
        for (k = 0; k < SPT_SHORTEN_SBNUM; k++)
        {
            int b = bands - SPT_SHORTEN_SBNUM + k;
            if (band_start[b] != org_band_start[k] || band_width[b] != org_band_width[k])
                r->spt_shortened |= (int16_t)(1 << k);
        }
    }
}

void probe_tcq_start(Decoder_State *st, short bit_budget)
{
    probe_rec *r = pr_cur;
    if (!r) return;
    r->stage = 5;
    pr_tcq_start = st->next_bit_pos;
    r->bit_tcq_start = st->next_bit_pos;
    r->bit_tcq_block_end = (int16_t)(st->next_bit_pos + bit_budget);
    if (r->tcq_bits != bit_budget) r->tcq_bits = bit_budget;   /* (always equal) */
}

void probe_tcq_band(short band, const BITSTREAM *pbs)
{
    probe_rec *r = pr_cur;
    if (en_cur) { if (band >= 0 && band < BANDS_MAX) en_cur->band_done[band] = 1; return; }
    if (!r || band < 0 || band >= PR_NB) return;
    r->band_ar_loaded[band] = (int16_t)ar_loaded_bits(pbs);
}

void probe_tcq_raw(const int *inp_vector, const BITSTREAM *pbs)
{
    probe_rec *r = pr_cur;
    int i, n, nz = 0;
    if (en_cur) { if (en_mode == 1) { en_event = 2; en_yield(); } return; }
    if (!r) return;
    r->stage = 6;
    r->ar_loaded_raw = (int16_t)ar_loaded_bits(pbs);
    n = r->inner_frame < PR_NBIN ? r->inner_frame : PR_NBIN;
    for (i = 0; i < n; i++)
    {
        r->pulses_raw[i] = sat16(inp_vector[i], r);
        nz += inp_vector[i] != 0;
    }
    r->nz_raw = (int16_t)nz;
    pr_tcq_vec = inp_vector;
}

void probe_tcq_end(const BITSTREAM *pbs)
{
    probe_rec *r = pr_cur;
    int loaded;
    if (!r) return;
    r->stage = 7;
    /* ar_decoder_done() has already rolled back AR_BITS-2 bits */
    loaded = ar_loaded_bits(pbs) + (AR_BITS - 2);
    r->ar_loaded = (int16_t)loaded;
    r->bit_ar_end = (int16_t)(pr_tcq_start + loaded - (AR_BITS - 2));
}

/* HQ_PROBE_TERM (synthetic study): read-only copy of the arithmetic decoder register
   after LoadTCQdata()/TCQLSBdec(), before ar_decoder_done(). */
void probe_tcq_term(const ARCODEC *a)
{
    probe_rec *r = pr_cur;
    if (en_cur)
    {
        en_cur->term_v = (int)(a->value & 0xffffu);
        en_cur->term_b = a->low >= AR_FIRST;
        en_cur->term_loaded = ar_loaded_bits(a->bsInst);
        en_cur->term_seen = 1;
        if (en_mode == 0) { en_event = 2; en_yield(); }
        return;
    }
    if (!r) return;
    r->pad0 = (int16_t)(uint16_t)(a->value & 0xffffu);
    r->flags |= 64;
    if (a->low >= AR_FIRST) r->flags |= 128;
}

void probe_hq_pulses(const int *inp_vector, short inner_frame, const int *npulses, const short *k_sort, short bands)
{
    probe_rec *r = pr_cur;
    int i, n, nz = 0;
    if (!r) return;
    r->stage = 8;
    r->kind = 1;
    n = inner_frame < PR_NBIN ? inner_frame : PR_NBIN;
    for (i = 0; i < n; i++)
    {
        r->pulses[i] = sat16(inp_vector[i], r);
        nz += inp_vector[i] != 0;
    }
    r->nz = (int16_t)nz;
    for (i = 0; i < bands && i < PR_NB; i++)
    {
        r->npulses[i] = (int16_t)npulses[i];
        r->k_sort[i] = k_sort[i];
    }
    if (pr_abort == 2 && pr_st)   /* LIGHT 'stop at pulses': skip fine gains, noise filling, BWE */
    {
        Decoder_State *st = pr_st;
        r->flags |= 32;
        r->ber_hq = st->BER_detect;   /* BER so far (envelope, allocation, TCQ) */
        r->bfi_out = st->bfi;
        r->ber_detect = st->BER_detect;
        r->next_bit_pos = st->next_bit_pos;
        r->core = st->core;
        r->codec_mode = st->codec_mode;
        r->bwidth = st->bwidth;
        r->last_core_out = st->core;
        longjmp(pr_jmp, 1);
    }
}

void probe_hq_exit(Decoder_State *st, short is_transient)
{
    probe_rec *r = pr_cur;
    if (!r) return;
    if (r->stage < 8) r->kind = 2;
    r->stage = 9;
    r->is_transient = is_transient;
    r->ber_hq = st->BER_detect;
    r->bit_hq_end = st->next_bit_pos;
    r->prev_clas_out = st->prev_hqswb_clas;
    memcpy(r->prev_peak_out, st->prev_SWB_peak_pos, sizeof(r->prev_peak_out));
    if (pr_abort)
    {
        r->bfi_out = st->bfi;
        r->ber_detect = st->BER_detect;
        r->next_bit_pos = st->next_bit_pos;
        r->core = st->core;
        r->codec_mode = st->codec_mode;
        r->bwidth = st->bwidth;
        r->last_core_out = st->core;
        longjmp(pr_jmp, 1);
    }
}

/*---------------------------------------------------------------------------*
 * I/O helpers
 *---------------------------------------------------------------------------*/
static int rd_full(int fd, void *buf, size_t n)
{
    uint8_t *p = (uint8_t *)buf;
    while (n)
    {
        ssize_t k = read(fd, p, n);
        if (k < 0 && errno == EINTR) continue;
        if (k <= 0) return -1;
        p += k; n -= (size_t)k;
    }
    return 0;
}

static int wr_full(int fd, const void *buf, size_t n)
{
    const uint8_t *p = (const uint8_t *)buf;
    while (n)
    {
        ssize_t k = write(fd, p, n);
        if (k < 0 && errno == EINTR) continue;
        if (k <= 0) return -1;
        p += k; n -= (size_t)k;
    }
    return 0;
}

static void reply(uint32_t status, const void *a, size_t alen, const void *b, size_t blen, const void *c, size_t clen)
{
    uint32_t hdr[2];
    hdr[0] = status;
    hdr[1] = (uint32_t)(alen + blen + clen);
    if (wr_full(pr_out, hdr, sizeof(hdr)) < 0 || (alen && wr_full(pr_out, a, alen) < 0) ||
            (blen && wr_full(pr_out, b, blen) < 0) || (clen && wr_full(pr_out, c, clen) < 0))
        _exit(3);
}

static void reply_error(const char *msg)
{
    reply(1, msg, strlen(msg), NULL, 0, NULL, 0);
}

/*---------------------------------------------------------------------------*
 * frames
 *---------------------------------------------------------------------------*/
typedef struct { const uint8_t *bytes; uint16_t nbits; uint8_t bad; } pr_frame;

static int valid_bits(unsigned nbits)
{
    static const long rates[] =
    {
        FRAME_NO_DATA, SID_1k75, SID_2k40, PPP_NELP_2k80, ACELP_6k60, ACELP_7k20, ACELP_8k00,
        ACELP_8k85, ACELP_9k60, ACELP_12k65, ACELP_13k20, ACELP_14k25, ACELP_15k85, ACELP_16k40,
        ACELP_18k25, ACELP_19k85, ACELP_23k05, ACELP_23k85, ACELP_24k40, ACELP_32k, ACELP_48k,
        ACELP_64k, HQ_96k, HQ_128k
    };
    size_t i;
    if (nbits > MAX_BITS_PER_FRAME) return 0;
    for (i = 0; i < sizeof(rates) / sizeof(rates[0]); i++)
        if ((long)nbits * 50 == rates[i]) return 1;
    return 0;
}

static int parse_frames(const uint8_t *p, size_t len, size_t count, pr_frame *out, char *err, size_t errlen)
{
    size_t pos = 0, i;
    for (i = 0; i < count; i++)
    {
        unsigned nbits, nbytes;
        if (len - pos < 4) { snprintf(err, errlen, "frame %zu: truncated record header", i); return -1; }
        if (p[pos] > 1 || p[pos + 1] != 0) { snprintf(err, errlen, "frame %zu: bad flag", i); return -1; }
        nbits = (unsigned)p[pos + 2] | ((unsigned)p[pos + 3] << 8);
        if (!valid_bits(nbits)) { snprintf(err, errlen, "frame %zu: %u bits is not a G.192 rate", i, nbits); return -1; }
        nbytes = (nbits + 7) / 8;
        if (len - pos - 4 < nbytes) { snprintf(err, errlen, "frame %zu: truncated bits", i); return -1; }
        out[i].bad = p[pos];
        out[i].nbits = (uint16_t)nbits;
        out[i].bytes = p + pos + 4;
        pos += 4 + nbytes;
    }
    if (pos != len) { snprintf(err, errlen, "%zu trailing bytes", len - pos); return -1; }
    return 0;
}

static uint16_t *to_g192(const pr_frame *f, size_t n, size_t *bytes)
{
    size_t words = 0, i;
    uint16_t *buf, *w;
    for (i = 0; i < n; i++) words += 2 + f[i].nbits;
    buf = (uint16_t *)malloc((words ? words : 1) * sizeof(uint16_t));
    if (!buf) return NULL;
    w = buf;
    for (i = 0; i < n; i++)
    {
        unsigned b;
        *w++ = f[i].bad ? SYNC_BAD_FRAME : SYNC_GOOD_FRAME;
        *w++ = f[i].nbits;
        for (b = 0; b < f[i].nbits; b++)
            *w++ = ((f[i].bytes[b >> 3] >> (7 - (b & 7))) & 1) ? G192_BIN1 : G192_BIN0;
    }
    *bytes = words * sizeof(uint16_t);
    return buf;
}

static void rec_clear(probe_rec *r, const pr_frame *f)
{
    memset(r, 0, sizeof(*r));
    r->hq_core_type = -1;
    r->hqswb_clas = -1;
    r->is_transient = -1;
    r->ber_hq = -1;
    r->coder_type = -1;
    r->clip_count = -1;
    r->bit_hq_start = r->bit_env_start = r->bit_env_end = -1;
    r->bit_tcq_start = r->bit_tcq_block_end = r->bit_ar_end = r->bit_hq_end = -1;
    r->ar_loaded = r->ar_loaded_raw = -1;
    r->prev_clas_in = r->prev_clas_out = -1;
    r->nbits = (int16_t)f->nbits;
}

/*---------------------------------------------------------------------------*
 * state creation (replays main()'s io_ini_dec() + init_decoder())
 *---------------------------------------------------------------------------*/
static Decoder_State *new_state(int output_fs, unsigned first_good_bits)
{
    Decoder_State *st;
    pr_frame probe;
    uint8_t zeros[MAX_BITS_PER_FRAME / 8];
    size_t bytes = 0;
    uint16_t *g;
    FILE *fp;

    if ((st = (Decoder_State *)malloc(sizeof(Decoder_State))) == NULL) return NULL;
    st->cldfbAna = st->cldfbBPF = st->cldfbSyn = NULL;
    st->hFdCngDec = NULL;
    st->writeFECoffset = 0;
    st->codec_mode = 0;
    st->Opt_AMR_WB = 0;
    st->Opt_VOIP = 0;
    st->bitstreamformat = G192;
    st->amrwb_rfc4867_flag = -1;
    st->output_Fs = output_fs;
    st->ini_frame = 0;
    memset(zeros, 0, sizeof(zeros));
    probe.bad = 0;
    probe.nbits = (uint16_t)first_good_bits;
    probe.bytes = zeros;
    g = to_g192(&probe, 1, &bytes);
    if (!g || (fp = fmemopen(g, bytes, "rb")) == NULL) return NULL;
    read_indices(st, fp, 1);
    fclose(fp);
    free(g);
    init_decoder(st);
    reset_indices_dec(st);
    return st;
}

static void free_state(Decoder_State **pst)
{
    if (*pst)
    {
        destroy_decoder(*pst);
        free(*pst);
        *pst = NULL;
    }
}

/*---------------------------------------------------------------------------*
 * STREAM decoding (mirrors the frame loop of lib_dec/decoder.c main())
 *---------------------------------------------------------------------------*/
static int stream_decode(const pr_frame *f, size_t n, int16_t *pcm, probe_rec *recs)
{
    Decoder_State *st = st_stream;
    size_t bytes = 0, i;
    uint16_t *g;
    FILE *fp;

    if (n == 0) return 0;
    if ((g = to_g192(f, n, &bytes)) == NULL) return -1;
    if ((fp = fmemopen(g, bytes, "rb")) == NULL) { free(g); return -1; }
    pr_abort = 0;
    for (i = 0; i < n; i++)
    {
        float output[L_FRAME48k];
        short data[L_FRAME48k];
        probe_rec *r = &recs[i];
        unsigned int clipped;

        rec_clear(r, &f[i]);
        if (!read_indices(st, fp, 0)) { fclose(fp); free(g); pr_cur = NULL; return -1; }
        r->bfi_in = st->bfi;
        pr_cur = r;
        if (st->codec_mode == MODE1)
        {
            if (st->Opt_AMR_WB) amr_wb_dec(st, output);
            else evs_dec(st, output, FRAMEMODE_NORMAL);
        }
        else
        {
            if (!st->bfi) evs_dec(st, output, FRAMEMODE_NORMAL);
            else evs_dec(st, output, FRAMEMODE_MISSING);
        }
        pr_cur = NULL;
        clipped = syn_output(output, (short)pr_output_frame, data);
        if (st->ini_frame < MAX_FRAME_COUNTER) st->ini_frame++;
        if (pcm) memcpy(pcm + i * (size_t)pr_output_frame, data, sizeof(short) * (size_t)pr_output_frame);

        if (r->stage == 0) r->kind = (r->bfi_in && f[i].bad) ? 0 : 3;
        r->bfi_out = st->bfi;
        r->ber_detect = st->BER_detect;
        r->codec_mode = st->codec_mode;
        r->core = st->core;
        r->coder_type = st->prev_coder_type;
        r->bwidth = st->bwidth;
        r->next_bit_pos = st->next_bit_pos;
        r->clip_count = (int16_t)(clipped > 32767 ? 32767 : clipped);
        r->last_core_out = st->last_core;
        r->prev_clas_out = st->prev_hqswb_clas;
        memcpy(r->prev_peak_out, st->prev_SWB_peak_pos, sizeof(r->prev_peak_out));
        frame++;
    }
    fclose(fp);
    free(g);
    return 0;
}

/*---------------------------------------------------------------------------*
 * LIGHT decoding (each frame from the pristine post-INIT state)
 *---------------------------------------------------------------------------*/

/* Replica of evs_dec()'s preamble up to decision_matrix_dec() (lib_dec/evs_dec.c
   lines 50-165) for a freshly read frame: 1 if evs_dec() would call hq_core_dec()
   with LOW_RATE_HQ_CORE on a good frame.  Only an optimisation: frames it rejects
   are reported as kind 3 without running evs_dec(); 'noskip' bypasses it. */
static int light_peek(Decoder_State *st)
{
    short coder_type = INACTIVE, sharpFlag = 0, hq_core_type = -1, csw = 0;
    if (st->bfi || st->codec_mode != MODE1 || st->Opt_AMR_WB) return 0;
    st->extl = -1;
    st->use_partial_copy = 0;
    st->rf_flag = 0;
    getPartialCopyInfo(st, &coder_type, &sharpFlag);
    if (st->bfi || st->codec_mode != MODE1 || st->use_partial_copy) return 0;
    decision_matrix_dec(st, &coder_type, &sharpFlag, &hq_core_type, &csw);
    if (st->bfi) return 0;
    return st->core == HQ_CORE && hq_core_type == LOW_RATE_HQ_CORE;
}

static void light_apply_ctx(Decoder_State *st, const int16_t *ctx)
{
    int k;
    st->prev_hqswb_clas = ctx[0];
    for (k = 0; k < SPT_SHORTEN_SBNUM; k++) st->prev_SWB_peak_pos[k] = ctx[1 + k];
}

static int pr_light_abort_mode = 1;   /* 1: at hq_lr_dec exit, 2: right after the pulses */

static int light_run_evs(Decoder_State *st)
{
    float output[L_FRAME48k];
    pr_abort = pr_light_abort_mode;
    if (setjmp(pr_jmp) == 0)
    {
        if (st->codec_mode == MODE1)
        {
            if (st->Opt_AMR_WB) amr_wb_dec(st, output);
            else evs_dec(st, output, FRAMEMODE_NORMAL);
        }
        else
        {
            if (!st->bfi) evs_dec(st, output, FRAMEMODE_NORMAL);
            else evs_dec(st, output, FRAMEMODE_MISSING);
        }
        pr_abort = 0;
        return 0;   /* completed without reaching hq_lr_dec exit */
    }
    pr_abort = 0;
    return 1;       /* jumped out of probe_hq_exit() */
}

/* chain update of the running context after one LIGHT frame (see LIGHT flag bit2) */
static void light_chain_update(int16_t *run, const probe_rec *r, int bad)
{
    int k;
    if (r->kind == 1 || r->kind == 2)
    {
        run[0] = r->prev_clas_out;
        for (k = 0; k < 4; k++) run[1 + k] = r->prev_peak_out[k];
    }
    else if (!bad)
    {
        /* a good non-LR-MDCT frame: prev_hqswb_clas is kept, and the next HQ frame
           resets prev_SWB_peak_pos in core_switching_pre_dec() (last_core != HQ) */
        for (k = 0; k < 4; k++) run[1 + k] = 0;
    }
}

static int light_decode(const pr_frame *f, size_t n, const int16_t *ctx, int noskip, int chain, probe_rec *recs)
{
    Decoder_State *st = st_light;
    size_t bytes = 0, i;
    uint16_t *g;
    FILE *fp;
    int16_t run[5];
    const int16_t *use;
    int k;

    run[0] = snap_light->prev_hqswb_clas;
    for (k = 0; k < 4; k++) run[1 + k] = snap_light->prev_SWB_peak_pos[k];
    if (chain && ctx) memcpy(run, ctx, sizeof(run));

    if (n == 0) return 0;
    if ((g = to_g192(f, n, &bytes)) == NULL) return -1;
    if ((fp = fmemopen(g, bytes, "rb")) == NULL) { free(g); return -1; }
    for (i = 0; i < n; i++)
    {
        probe_rec *r = &recs[i];
        long pos = ftell(fp);
        int hq, reached;

        use = chain ? run : (ctx ? ctx + 5 * i : NULL);
        rec_clear(r, &f[i]);
        r->flags |= 1;
        memcpy(st, snap_light, sizeof(Decoder_State));
        if (use) { light_apply_ctx(st, use); r->flags |= 2; }
        if (!read_indices(st, fp, 0)) { fclose(fp); free(g); return -1; }
        r->bfi_in = st->bfi;
        r->codec_mode = st->codec_mode;
        if (f[i].bad)
        {
            r->kind = 0;
            r->bfi_out = st->bfi;
            if (chain) light_chain_update(run, r, 1);
            continue;
        }
        hq = noskip ? 1 : light_peek(st);
        if (!hq)
        {
            r->kind = 3;
            r->flags |= 4;
            r->core = st->core;
            r->bwidth = st->bwidth;
            r->bfi_out = st->bfi;
            r->ber_detect = st->BER_detect;
            r->last_core_out = st->core;
            if (chain) light_chain_update(run, r, 0);
            continue;
        }
        /* rewind: pristine state again, same frame */
        memcpy(st, snap_light, sizeof(Decoder_State));
        if (use) light_apply_ctx(st, use);
        fseek(fp, pos, SEEK_SET);
        if (!read_indices(st, fp, 0)) { fclose(fp); free(g); return -1; }
        pr_cur = r;
        reached = light_run_evs(st);
        pr_cur = NULL;
        if (!reached)
        {
            r->kind = 3;
            if (!noskip) r->flags |= 16;
            r->core = st->core;
            r->bwidth = st->bwidth;
            r->bfi_out = st->bfi;
            r->ber_detect = st->BER_detect;
            r->next_bit_pos = st->next_bit_pos;
            r->last_core_out = st->core;
        }
        if (chain) light_chain_update(run, r, 0);
    }
    fclose(fp);
    free(g);
    return 0;
}

/*===========================================================================*
 * HQ_ENUM: checkpointed enumeration of late mask bytes (work/a3h2/hq-stage2)
 *
 * The frame is decoded LIGHT up to the tcq_core_LR_dec() call (probe_tcq_args()
 * copies its inputs and longjmps out).  tcq_core_LR_dec() is then re-run, with
 * copies of those inputs, on a private coroutine stack.  probe_ar_load(), called
 * by bitstream_load_bit() before every arithmetic-decoder bit load, yields when the
 * decoder is about to load the first in-block bit of the next enumerated byte.
 * The harness snapshots the coroutine (its stack bytes, registers and the BASOP
 * Overflow/Carry flags), then for every distinct value of that byte restores the
 * snapshot, writes the byte into the TCQ bit buffer and resumes.  Leaves end at
 *   gate  : probe_tcq_term()  -> canonical-termination test (port of
 *           synthetic/common.canonical_termination)
 *   score : first load of bit H (or end of the band loop) -> masked smooth3 cosine
 *           on prefix-determined bins (port of a3h/beam/a3hlib.det_cont)
 *   pulses: tcq_core_LR_dec() return -> final pulses + canonical test
 * If an enumerated byte is read before the TCQ block (envelope / allocation), that
 * level is branched by full LIGHT decodes instead.
 *===========================================================================*/
extern Flag Overflow, Carry;

typedef struct
{
    int next_bit_pos;
    int inp[L_FRAME48k];
    short bit_budget, bands, p2a_bands, inner_frame, adjustFlag, is_transient;
    short band_start[BANDS_MAX], band_end[BANDS_MAX], band_width[BANDS_MAX], p2a_flags[BANDS_MAX];
    Word32 Rk_fx[NB_SFM];
    short last_bitalloc[2];
} en_args_t;
static en_args_t en_args;
static int en_reached = 0, en_maxpos = 0;
static char *en_stack = NULL;
static int en_started = 0;

typedef struct { jmp_buf jb; char *stk; size_t off, len; Flag ov, ca; } en_snap_t;
static en_snap_t en_snaps[EN_MAXL + 1];

static int en_Habs = -1;
static int en_L = 0, en_lvl0 = 0, en_js[EN_MAXL], en_bitpos[EN_MAXL], en_trig_rel[EN_MAXL], en_Hrel = -1;
static uint8_t en_inmask[EN_MAXL];
static const uint8_t *en_tup = NULL;
static uint8_t en_base[33];
static int16_t en_ctx[5];
static float en_R[PR_NBIN];
static uint8_t *en_res_gate = NULL;
static float *en_res_score = NULL;
static int16_t *en_res_pulses = NULL;
static uint32_t en_stats[8];   /* 0 prepares, 1 pre-TCQ branches, 2 snapshots, 3 leaves, 4 tcq_start, 5 blk_end, 6 fails(no TCQ), 7 max snapshot bytes */

void probe_tcq_args(Decoder_State *st, const int *inp_vector, short bit_budget, short bands, const short *band_start,
                    const short *band_end, const short *band_width, const Word32 *Rk_fx, const short *p2a_flags,
                    short p2a_bands, const short *last_bitalloc, short inner_frame, short adjustFlag,
                    const short *is_transient)
{
    int k;
    if (pr_abort != 3) return;
    en_args.next_bit_pos = st->next_bit_pos;
    memcpy(en_args.inp, inp_vector, sizeof(en_args.inp));
    en_args.bit_budget = bit_budget;
    en_args.bands = bands;
    en_args.p2a_bands = p2a_bands;
    en_args.inner_frame = inner_frame;
    en_args.adjustFlag = adjustFlag;
    en_args.is_transient = *is_transient;
    for (k = 0; k < BANDS_MAX; k++)
    {
        en_args.band_start[k] = band_start[k];
        en_args.band_end[k] = band_end[k];
        en_args.band_width[k] = band_width[k];
        en_args.p2a_flags[k] = p2a_flags[k];
    }
    for (k = 0; k < NB_SFM; k++) en_args.Rk_fx[k] = Rk_fx[k];
    en_args.last_bitalloc[0] = last_bitalloc[0];
    en_args.last_bitalloc[1] = last_bitalloc[1];
    en_reached = 1;
    longjmp(pr_jmp, 1);
}

void probe_ar_load(const BITSTREAM *pBS)
{
    if (en_trigger >= 0 && en_cur)
    {
        int pos = (int)pBS->numByte * 8 + (7 - (int)pBS->curPos);
        if (pos == en_trigger)
        {
            en_bs = pBS;
            en_trigger = -1;
            en_event = 1;
            en_yield();
        }
    }
}

static void en_body(void)
{
    en_run_t R;
    int inp[L_FRAME48k];
    Word32 Rk[NB_SFM];
    int npulses[NB_SFM + 4];
    short k_sort[NB_SFM + 4], bst[BANDS_MAX], bwd[BANDS_MAX], p2a[BANDS_MAX], lb[2], ist;
    memset(&R, 0, sizeof(R));
    memcpy(inp, en_args.inp, sizeof(inp));
    memcpy(Rk, en_args.Rk_fx, sizeof(Rk));
    memcpy(bst, en_args.band_start, sizeof(bst));
    memcpy(bwd, en_args.band_width, sizeof(bwd));
    memcpy(p2a, en_args.p2a_flags, sizeof(p2a));
    memset(npulses, 0, sizeof(npulses));
    memset(k_sort, 0, sizeof(k_sort));
    lb[0] = en_args.last_bitalloc[0];
    lb[1] = en_args.last_bitalloc[1];
    ist = en_args.is_transient;
    R.inp = inp;
    R.tcq_start = en_args.next_bit_pos;
    en_cur = &R;
    st_light->next_bit_pos = (short)en_args.next_bit_pos;
    tcq_core_LR_dec(st_light, inp, en_args.bit_budget, en_args.bands, bst, bwd, Rk, npulses, k_sort, p2a,
                    en_args.p2a_bands, lb, en_args.inner_frame, en_args.adjustFlag, &ist);
    en_event = 2;
    en_yield();
    abort();   /* never resumed after this point */
}

static void en_resume(void)
{
    en_event = 0;
    if (!_setjmp(en_main_jb))
    {
        if (!en_started)
        {
            static ucontext_t tmp;
            getcontext(&en_co);
            en_co.uc_stack.ss_sp = en_stack;
            en_co.uc_stack.ss_size = EN_STACK;
            en_co.uc_link = NULL;
            makecontext(&en_co, en_body, 0);
            en_started = 1;
            swapcontext(&tmp, &en_co);   /* left by _longjmp(en_main_jb) at the first yield */
        }
        else _longjmp(en_co_jb, 1);
    }
}

static void en_save(en_snap_t *s)
{
    size_t off = (size_t)(en_sp - en_stack);
    off = off > 2048 ? off - 2048 : 0;   /* margin below the yield's frame (_setjmp, red zone) */
    if (!s->stk) s->stk = (char *)malloc(EN_STACK);
    s->off = off;
    s->len = EN_STACK - off;
    memcpy(s->stk, en_stack + off, s->len);
    memcpy(&s->jb, &en_co_jb, sizeof(jmp_buf));
    s->ov = Overflow;
    s->ca = Carry;
    en_stats[2]++;
    if (s->len > en_stats[7]) en_stats[7] = (uint32_t)s->len;
}

static void en_restore(const en_snap_t *s)
{
    memcpy(en_stack + s->off, s->stk, s->len);
    memcpy(&en_co_jb, &s->jb, sizeof(jmp_buf));
    Overflow = s->ov;
    Carry = s->ca;
}

static void en_patch(int level, uint8_t v)
{
    unsigned char *buf = (unsigned char *)en_bs->buf;
    uint8_t pb = (uint8_t)(en_base[1 + 3 * en_js[level]] ^ v);
    int rel0 = en_bitpos[level] - en_args.next_bit_pos, i;
    for (i = 0; i < 8; i++)
    {
        int rel = rel0 + i;
        if (rel < 0 || rel >= en_args.bit_budget) continue;
        if ((pb >> (7 - i)) & 1) buf[rel >> 3] |= (unsigned char)(0x80u >> (rel & 7));
        else buf[rel >> 3] &= (unsigned char)~(0x80u >> (rel & 7));
    }
}

static int en_frame_bit(const uint8_t *fr, int pos) { return (fr[pos >> 3] >> (7 - (pos & 7))) & 1; }

static int en_canon(const en_run_t *R, const uint8_t *fr)
{
    int ar_end = R->tcq_start + R->term_loaded - (AR_BITS - 2);
    int blk_end = R->tcq_start + en_args.bit_budget;
    int b = R->term_b, e, pos;
    if (!R->term_seen) return 0;
    e = b ? AR_HALF : ((ar_end - 1 < blk_end) ? AR_FIRST : 0);
    if (b && ar_end - 2 >= blk_end) e = 0;
    if (R->term_v != e) return 0;
    for (pos = ar_end + 14; pos < blk_end && pos < 264; pos++)
        if (pos >= 0 && en_frame_bit(fr, pos)) return 0;
    return 1;
}

static float en_score(void)
{
    const en_run_t *R = en_cur;
    static float x[PR_NBIN], y[PR_NBIN];
    static uint8_t det[PR_NBIN];
    int b, i;
    double num = 0, ss = 0, rr = 0;
    float fnum, fss, frr, den;
    memset(det, 0, sizeof(det));
    for (b = 0; b < en_args.bands && b < BANDS_MAX; b++)
        if (en_args.Rk_fx[b] <= 0 || R->band_done[b])
            for (i = en_args.band_start[b]; i <= en_args.band_end[b] && i < PR_NBIN; i++) if (i >= 0) det[i] = 1;
    for (i = 0; i < PR_NBIN; i++)
    {
        int v = R->inp[i];
        if (v > 32767) v = 32767;
        if (v < -32768) v = -32768;
        x[i] = det[i] ? (float)abs(v) : 0.0f;
    }
    y[0] = 0.75f * x[0] + 0.25f * x[1];
    y[PR_NBIN - 1] = 0.75f * x[PR_NBIN - 1] + 0.25f * x[PR_NBIN - 2];
    for (i = 1; i < PR_NBIN - 1; i++) y[i] = (0.25f * x[i - 1] + 0.5f * x[i]) + 0.25f * x[i + 1];
    for (i = 0; i < PR_NBIN; i++)
    {
        if (!det[i]) continue;
        {
            float s = y[i], r = en_R[i];
            num += (double)(s * r);
            ss += (double)(s * s);
            rr += (double)(r * r);
        }
    }
    fnum = (float)num; fss = (float)ss; frr = (float)rr;
    den = sqrtf(fss * frr);
    return den > 0 ? fnum / (den > 1e-12f ? den : 1e-12f) : 0.0f;
}

static void en_done(size_t lo, size_t hi)
{
    size_t t;
    int l, i;
    en_stats[3]++;
    if (en_mode == 1)
    {
        float sc = en_score();
        for (t = lo; t < hi; t++) en_res_score[t] = sc;
        return;
    }
    for (t = lo; t < hi; t++)
    {
        uint8_t fr[33];
        memcpy(fr, en_base, 33);
        for (l = en_lvl0; l < en_L; l++) fr[1 + 3 * en_js[l]] ^= en_tup[t * (size_t)en_L + l];
        en_res_gate[t] = (uint8_t)en_canon(en_cur, fr);
        if (en_mode == 2)
            for (i = 0; i < PR_NBIN; i++)
            {
                int v = en_cur->inp[i];
                en_res_pulses[t * PR_NBIN + i] = (int16_t)(v > 32767 ? 32767 : (v < -32768 ? -32768 : v));
            }
    }
}

static void en_explore(int level, size_t lo, size_t hi)
{
    size_t g;
    while (level < en_L && en_inmask[level] == 0) level++;
    if (level == en_L)
    {
        en_trigger = (en_mode == 1 && en_Hrel >= 0 && en_Hrel < en_args.bit_budget) ? en_Hrel : -1;
        en_resume();
        en_done(lo, hi);
        return;
    }
    en_trigger = en_trig_rel[level];
    en_resume();
    if (en_event != 1) { en_done(lo, hi); return; }
    en_save(&en_snaps[level]);
    g = lo;
    while (g < hi)
    {
        uint8_t v = (uint8_t)(en_tup[g * (size_t)en_L + level] & en_inmask[level]);
        size_t ge = g + 1;
        while (ge < hi && (uint8_t)(en_tup[ge * (size_t)en_L + level] & en_inmask[level]) == v) ge++;
        if (g != lo) en_restore(&en_snaps[level]);
        en_patch(level, v);
        en_explore(level + 1, g, ge);
        g = ge;
    }
}

/* LIGHT decode of one frame up to the tcq_core_LR_dec() call: 1 = reached (en_args filled) */
static int en_prepare(const uint8_t *fr)
{
    Decoder_State *st = st_light;
    pr_frame f;
    size_t bytes = 0;
    uint16_t *g;
    FILE *fp;
    long pos;
    int hq;
    static probe_rec scratch;
    en_stats[0]++;
    f.bytes = fr; f.nbits = 264; f.bad = 0;
    if ((g = to_g192(&f, 1, &bytes)) == NULL) return -1;
    if ((fp = fmemopen(g, bytes, "rb")) == NULL) { free(g); return -1; }
    pos = ftell(fp);
    rec_clear(&scratch, &f);
    memcpy(st, snap_light, sizeof(Decoder_State));
    light_apply_ctx(st, en_ctx);
    if (!read_indices(st, fp, 0)) { fclose(fp); free(g); return -1; }
    hq = light_peek(st);
    en_reached = 0;
    en_maxpos = 8;
    if (hq)
    {
        memcpy(st, snap_light, sizeof(Decoder_State));
        light_apply_ctx(st, en_ctx);
        fseek(fp, pos, SEEK_SET);
        if (!read_indices(st, fp, 0)) { fclose(fp); free(g); return -1; }
        pr_cur = &scratch;
        pr_light_abort_mode = 3;
        light_run_evs(st);
        pr_light_abort_mode = 1;
        pr_cur = NULL;
        en_maxpos = st->next_bit_pos;
    }
    fclose(fp);
    free(g);
    return en_reached;
}

static void en_fail(size_t lo, size_t hi)
{
    size_t t;
    en_stats[6]++;
    for (t = lo; t < hi; t++)
    {
        if (en_mode == 1) en_res_score[t] = 0.0f;
        else en_res_gate[t] = 0;
        if (en_mode == 2) memset(en_res_pulses + t * PR_NBIN, 0, PR_NBIN * sizeof(int16_t));
    }
}

static void en_top(int level, size_t lo, size_t hi, const uint8_t *frame)
{
    int reached = en_prepare(frame), l;
    size_t g;
    if (reached < 0) { en_fail(lo, hi); return; }
    if (reached && (level == en_L || en_args.next_bit_pos <= en_bitpos[level]))
    {
        int blk_end = en_args.next_bit_pos + en_args.bit_budget;
        if (en_stats[4] == 0) { en_stats[4] = (uint32_t)en_args.next_bit_pos; en_stats[5] = (uint32_t)blk_end; }
        memcpy(en_base, frame, 33);
        en_lvl0 = level;
        for (l = 0; l < en_L; l++)
        {
            int i;
            en_inmask[l] = 0;
            if (l < level) continue;
            for (i = 0; i < 8; i++) if (en_bitpos[l] + i < blk_end) en_inmask[l] |= (uint8_t)(0x80u >> i);
            en_trig_rel[l] = en_bitpos[l] - en_args.next_bit_pos;
        }
        en_Hrel = en_Habs >= 0 ? (en_Habs - en_args.next_bit_pos > 0 ? en_Habs - en_args.next_bit_pos : 0) : -1;
        en_started = 0;
        en_explore(level, lo, hi);
        en_cur = NULL;
        return;
    }
    if (!reached && (level == en_L || en_maxpos <= en_bitpos[level])) { en_fail(lo, hi); return; }
    en_stats[1]++;
    g = lo;
    while (g < hi)
    {
        uint8_t v = en_tup[g * (size_t)en_L + level], fr2[33];
        size_t ge = g + 1;
        while (ge < hi && en_tup[ge * (size_t)en_L + level] == v) ge++;
        memcpy(fr2, frame, 33);
        fr2[1 + 3 * en_js[level]] ^= v;
        en_top(level + 1, g, ge, fr2);
        g = ge;
    }
}

/* cmd 6 payload: u32 mode, u32 L, u32 js[4], u32 N, i32 H, i16 ctx[5], u16 pad, u8 frame[33], u8 pad[3],
   f32 R[640], u8 tuples[N][L] (lexicographically sorted).  Reply: u32 N, u32 stats[8], results
   (mode 0: u8[N]; 1: f32[N]; 2: u8[N] + i16[N][640]). */
static void handle_enum(const uint8_t *p, uint32_t len)
{
    uint32_t mode, L, js[4], N, out[9];
    int32_t H;
    size_t off = 0, need, l;
    if (len < 4 * 8 + 12 + 36 + 4 * PR_NBIN) { reply_error("ENUM: truncated"); return; }
    memcpy(&mode, p, 4); memcpy(&L, p + 4, 4); memcpy(js, p + 8, 16); memcpy(&N, p + 24, 4); memcpy(&H, p + 28, 4);
    off = 32;
    memcpy(en_ctx, p + off, 10); off += 12;
    memcpy(en_base, p + off, 33); off += 36;
    memcpy(en_R, p + off, 4 * PR_NBIN); off += 4 * PR_NBIN;
    if (mode > 2 || L > EN_MAXL) { reply_error("ENUM: bad mode/L"); return; }
    need = off + (size_t)N * L;
    if (len != need) { reply_error("ENUM: bad length"); return; }
    if (!en_stack && (en_stack = (char *)malloc(EN_STACK)) == NULL) { reply_error("ENUM: oom"); return; }
    en_mode = (int)mode;
    en_L = (int)L;
    for (l = 0; l < L; l++) { en_js[l] = (int)js[l]; en_bitpos[l] = 8 + 24 * (int)js[l]; }
    en_Hrel = -1;
    en_tup = p + off;
    memset(en_stats, 0, sizeof(en_stats));
    en_res_gate = (uint8_t *)calloc(N ? N : 1, 1);
    en_res_score = (float *)calloc(N ? N : 1, 4);
    en_res_pulses = mode == 2 ? (int16_t *)calloc((size_t)(N ? N : 1) * PR_NBIN, 2) : NULL;
    if (!en_res_gate || !en_res_score || (mode == 2 && !en_res_pulses)) { reply_error("ENUM: oom"); return; }
    {
        uint8_t fr[33];
        memcpy(fr, en_base, 33);
        en_Habs = H;   /* absolute horizon; made TCQ-relative per coroutine start in en_top() */
        if (N) en_top(0, 0, N, fr);
    }
    out[0] = N;
    memcpy(out + 1, en_stats, sizeof(en_stats));
    if (mode == 0) reply(0, out, sizeof(out), en_res_gate, N, NULL, 0);
    else if (mode == 1) reply(0, out, sizeof(out), en_res_score, (size_t)N * 4, NULL, 0);
    else reply(0, out, sizeof(out), en_res_gate, N, en_res_pulses, (size_t)N * PR_NBIN * 2);
    free(en_res_gate); free(en_res_score); free(en_res_pulses);
    en_res_gate = NULL; en_res_score = NULL; en_res_pulses = NULL;
}

/*---------------------------------------------------------------------------*
 * command handlers
 *---------------------------------------------------------------------------*/
static uint8_t *take(uint32_t len)
{
    uint8_t *buf = (uint8_t *)malloc(len ? len : 1);
    if (!buf) return NULL;
    if (len && rd_full(pr_in, buf, len) < 0) _exit(3);
    return buf;
}

static int do_init(uint32_t output_fs, uint32_t first_bits)
{
    if (output_fs != 8000 && output_fs != 16000 && output_fs != 32000 && output_fs != 48000) return -1;
    free_state(&st_stream);
    free_state(&st_light);
    free(snap_light);
    snap_light = NULL;
    pr_output_fs = (int)output_fs;
    pr_first_bits = first_bits ? (int)first_bits : 264;
    if ((st_stream = new_state(pr_output_fs, (unsigned)pr_first_bits)) == NULL) return -1;
    if ((st_light = new_state(pr_output_fs, (unsigned)pr_first_bits)) == NULL) return -1;
    if ((snap_light = (Decoder_State *)malloc(sizeof(Decoder_State))) == NULL) return -1;
    memcpy(snap_light, st_light, sizeof(Decoder_State));
    pr_output_frame = (int)(st_stream->output_Fs / 50);
    pr_dec_delay = NS2SA(st_stream->output_Fs, get_delay(DEC, st_stream->output_Fs) + 0.5f);
    frame = 0;
    return 0;
}

static void handle(uint32_t cmd, uint32_t len)
{
    uint8_t *p = take(len);
    char err[256];
    if (!p) { reply_error("out of memory"); return; }

    if (cmd == 1)   /* INIT */
    {
        uint32_t a[2] = {0, 0}, out[8];
        if (len != 8) { reply_error("INIT: payload must be 8 bytes"); free(p); return; }
        memcpy(a, p, 8);
        if (do_init(a[0], a[1]) < 0) { reply_error("INIT failed (rate must be 8/16/32/48 kHz)"); free(p); return; }
        out[0] = PR_VERSION;
        out[1] = (uint32_t)pr_output_fs;
        out[2] = (uint32_t)pr_output_frame;
        out[3] = (uint32_t)pr_dec_delay;
        out[4] = (uint32_t)sizeof(probe_rec);
        out[5] = (uint32_t)sizeof(Decoder_State);
        out[6] = (uint32_t)offsetof(probe_rec, ebits);
        out[7] = (uint32_t)offsetof(probe_rec, pulses);
        reply(0, out, sizeof(out), NULL, 0, NULL, 0);
    }
    else if (cmd == 2 || cmd == 3)   /* STREAM / LIGHT */
    {
        uint32_t hdr[2];
        size_t n, off = 8;
        pr_frame *frames;
        probe_rec *recs;
        int16_t *pcm = NULL, *ctx = NULL;
        int rc;
        if (!st_stream) { reply_error("not initialised"); free(p); return; }
        if (len < 8) { reply_error("truncated header"); free(p); return; }
        memcpy(hdr, p, 8);
        n = hdr[0];
        if (cmd == 3 && (hdr[1] & 1))
        {
            size_t rows = (hdr[1] & 4) ? 1 : n;   /* chain: one initial context row */
            if (len - off < rows * 10) { reply_error("truncated context"); free(p); return; }
            ctx = (int16_t *)malloc(rows * 10 + 2);
            memcpy(ctx, p + off, rows * 10);
            off += rows * 10;
        }
        frames = (pr_frame *)malloc((n ? n : 1) * sizeof(pr_frame));
        recs = (probe_rec *)calloc(n ? n : 1, sizeof(probe_rec));
        if (!frames || !recs) { reply_error("out of memory"); free(p); free(frames); free(recs); free(ctx); return; }
        if (parse_frames(p + off, len - off, n, frames, err, sizeof(err)) < 0)
        {
            reply_error(err); free(p); free(frames); free(recs); free(ctx); return;
        }
        if (cmd == 2)
        {
            uint32_t h[2];
            int want_pcm = !(hdr[1] & 1);
            if (want_pcm && (pcm = (int16_t *)malloc((n ? n : 1) * (size_t)pr_output_frame * 2)) == NULL)
            {
                reply_error("out of memory"); free(p); free(frames); free(recs); return;
            }
            rc = stream_decode(frames, n, pcm, recs);
            if (rc < 0) reply_error("decoding failed (read_indices)");
            else
            {
                h[0] = (uint32_t)n;
                h[1] = want_pcm ? (uint32_t)pr_output_frame : 0u;
                reply(0, h, 8, pcm, want_pcm ? n * (size_t)pr_output_frame * 2 : 0, recs, n * sizeof(probe_rec));
            }
        }
        else
        {
            uint32_t h = (uint32_t)n;
            pr_light_abort_mode = (hdr[1] & 8) ? 2 : 1;
            rc = light_decode(frames, n, ctx, (hdr[1] & 2) != 0, (hdr[1] & 4) != 0, recs);
            pr_light_abort_mode = 1;
            if (rc < 0) reply_error("decoding failed (read_indices)");
            else reply(0, &h, 4, recs, n * sizeof(probe_rec), NULL, 0);
        }
        free(pcm); free(ctx); free(frames); free(recs);
    }
    else if (cmd == 6)   /* HQ_ENUM */
    {
        if (!st_light) { reply_error("not initialised"); free(p); return; }
        handle_enum(p, len);
    }
    else if (cmd == 4)   /* RESET stream */
    {
        if (!st_stream) { reply_error("not initialised"); free(p); return; }
        free_state(&st_stream);
        if ((st_stream = new_state(pr_output_fs, (unsigned)pr_first_bits)) == NULL) { reply_error("reset failed"); free(p); return; }
        frame = 0;
        reply(0, NULL, 0, NULL, 0, NULL, 0);
    }
    else
    {
        snprintf(err, sizeof(err), "unknown command %u", cmd);
        reply_error(err);
    }
    free(p);
}

int main(int argc, char *argv[])
{
    (void)argc; (void)argv;
    /* protocol on private copies of stdin/stdout; library printf() goes to stderr */
    pr_in = dup(0);
    pr_out = dup(1);
    if (pr_in < 0 || pr_out < 0 || dup2(2, 1) < 0) return 2;
    for (;;)
    {
        uint32_t hdr[2];
        if (rd_full(pr_in, hdr, 8) < 0) break;
        if (hdr[0] == 5) { reply(0, NULL, 0, NULL, 0, NULL, 0); break; }
        handle(hdr[0], hdr[1]);
    }
    free_state(&st_stream);
    free_state(&st_light);
    free(snap_light);
    return 0;
}
