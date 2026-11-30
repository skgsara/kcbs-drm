/*
 * tcx_probe.c - exact, instrumented EVS decoder exposing the 13.2 kbps TCX20 bitstream
 * layout and the integer spectrum of the context-based arithmetic coder
 * (ACcontextMapping_decode2_no_mem_s17_LC), with per-line bit dependencies.
 *
 * Links against the 3GPP EVS float reference (TS 26.443, lib_com + lib_dec from
 * work/ref/evs/src/c-code) with lib_dec/decoder.c (reference main()) left out and
 * lib_dec/dec_prm.c + lib_dec/ACcontextMapping_dec.c replaced by patched COPIES whose
 * only change is a set of read-only hook calls (../tcx_probe.diff).  Built by ../build.py.
 * Harness structure and protocol follow work/handoff-check/probe/src/hq_pulse_probe.c.
 *
 * MODES
 *   STREAM (cmd 2): one persistent decoder state, frames decoded and committed in order
 *     exactly like lib_dec/decoder.c main() (G.192 branch), returning PCM
 *     (= 'EVS_dec -q -no_delay_cmp') and one record per frame.
 *   LIGHT  (cmd 3): every frame is decoded from the pristine post-INIT state (memcpy of
 *     the Decoder_State taken right after init_decoder()).  read_indices() + evs_dec() run;
 *     probe_prm_exit() longjmp()s out at the end of dec_prm(), so no synthesis is done.
 *     Frames that read_indices() does not switch to MODE2 (i.e. not TCX at 13.2 kbps) are
 *     skipped (kind 3, flag 4).
 *
 * PROTOCOL (binary, little-endian, stdin/stdout)
 *   request  : u32 cmd, u32 len, payload; response: u32 status, u32 len, body
 *   frame record: u8 flag (0 good, 1 bad), u8 0, u16 nbits, ceil(nbits/8) bytes MSB first
 *   1 INIT    payload u32 output_fs, u32 first_good_bits (0 -> 264)
 *             reply   u32 version, output_fs, output_frame, rec_size, compact_header_size, NL
 *   2 STREAM  payload u32 n, u32 flags (bit0 omit PCM), n frame records
 *             reply   u32 n, u32 L, s16 pcm[n][L], rec[n]
 *   3 LIGHT   payload u32 n, u32 flags (bit3: compact), u32 ncompact, n frame records
 *             reply   u32 n, rec[n]  (compact: header + x[nc] + dep[nc] + depm[nc] + xa2[nc])
 *   4 RESET   STREAM state only;  5 QUIT
 *
 * DEPENDENCY MASKS (dep / depm, bit m = KCBS masked payload byte j=m, frame bits
 * 8+24m .. 15+24m, m = 0..10): bit m set means the value may depend on that byte.
 *   - an arithmetic-decoded symbol depends on every frame bit < its decode position
 *     (the 16-bit register window), plus context taint and overflow-decision taint;
 *   - escape LSBs are read backwards from the block end: a line depends on the bytes
 *     holding its own LSBs (dep) - depm leaves those out;
 *   - context taint (ctx-HM frames only): a mixed-context update whose value can change
 *     with masked LSB bits taints that context for its next two uses, and every symbol
 *     decoded after a tainted context was used depends on those bytes (AC state);
 *   - overflow taint: if the overflow test of a tuple could flip when masked LSB bits that
 *     enter min(a,1) change, every later line depends on those bytes.
 *   The masks are conservative upper bounds (validated empirically, see README).
 */
#define _GNU_SOURCE
#include <errno.h>
#include <setjmp.h>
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
#include "tcx_probe_hooks.h"

long frame = 0;   /* defined by lib_dec/decoder.c (left out) */

#define PR_VERSION 1u
#define NL 800
#define NMARK 16
#define NVAL 16

typedef struct
{
    int16_t kind;          /* 0 not decoded, 1 TCX20 spectrum decoded (probe_ac_end reached),
                              2 dec_prm TCX20 entered but AC returned on BER / not reached, 3 other core */
    int16_t stage;         /* 0 none, 1 dec_prm entered, 2 AC begun, 3 AC tuples done, 4 signs, 5 AC end,
                              6 TCX20 branch done, 7 dec_prm exit */
    int16_t bfi_in, bfi_out, ber_detect, ber_prm, codec_mode, core, bwidth, nbits, next_bit_pos,
            clip_count, last_core_out, flags;   /* flags: 1 LIGHT, 4 skipped (not MODE2), 16 LIGHT did not
                                                   reach dec_prm exit, 32 line index >= NL dropped */
    int16_t marks[NMARK];  /* st->next_bit_pos at dec_prm hook points (-1 = not reached) */
    int16_t vals[NVAL];    /* decoded values at the hook points (see tcxprobe.py MARKS / VALS) */
    int16_t ac_start, ac_nbits, ac_nt, ac_resq_max, ac_ntup_bits, ac_lastnz, ac_hm;
    int16_t ac_k_end, ac_overflow, ac_ber_code, ac_ber_k;
    uint16_t ac_ber_dep;
    int16_t ac_last_pos;   /* next_bit_pos after the last stored tuple (or after the 16-bit start) */
    int16_t ac_end;        /* ac_last_pos - 14: end of the arithmetic-coded block */
    int16_t signs_start, signs_end, n_signs, lsb_next, n_lsbs, resq_bits;
    int16_t n_stored, last_a, last_b, nz;
    uint16_t flow_dep, ac_dep;
    int16_t pad0, pad1;
    int32_t term_low, term_high, term_val;   /* AC state after the last stored tuple (-1: none) */
    int16_t x[NL];         /* decoded integer lines (signed; signs come after the AC block) */
    uint16_t dep[NL];      /* masked-byte dependency of |x| */
    uint16_t depm[NL];     /* same, without the line's own LSB bits */
    int16_t xa2[NL];       /* 2*|x| with the line's LSB bits that sit in masked bytes replaced by 1/2 */
    int16_t msbh[NL];      /* next_bit_pos at the decode of the line's last MSB symbol (-1 not decoded) */
    int16_t lsb0[NL];      /* frame bit of the line's first escape LSB (-1 none) */
    int8_t lev[NL];        /* escape levels */
} probe_rec;

#define HDR_SIZE offsetof(probe_rec, x)

/*---------------------------------------------------------------------------*/
static int pr_in = -1, pr_out = -1;
static probe_rec *pr_cur = NULL;
static int pr_abort = 0;
static jmp_buf pr_jmp;
static Decoder_State *st_stream = NULL, *st_light = NULL, *snap_light = NULL;
static int pr_output_fs = 0, pr_output_frame = 0, pr_first_bits = 264;

/* AC tracking (current frame) */
static struct
{
    int active, start, nbbits_m2, hm;
    int a_i, b_i, p1, p2, idx1, idx2, lsb_s, sym_pos;
    uint16_t hist[2][2];
    uint16_t ac_dep, flow_dep, unc_mask;
    long restsum;
    int unc_n, unc_lo;
    uint8_t stored[NL];
} T;

static uint16_t bit_mask(int q)
{
    int r;
    if (q < 8) return 0;
    r = q - 8;
    if (r % 24 >= 8 || r / 24 > 10) return 0;
    return (uint16_t)(1u << (r / 24));
}

static uint16_t prefix_mask(int pos)   /* masked bytes holding any bit < pos */
{
    int m;
    if (pos <= 8) return 0;
    m = (pos - 9) / 24;
    if (m > 10) m = 10;
    return (uint16_t)((1u << (m + 1)) - 1);
}

static int mixed_t(int a)   /* update_mixed_context()'s t (monotone in a) */
{
    int t = 1 - 13 + (a & ~1) * ((a >> 2) + 1);
    if (t > 0) t = min((a >> 3), 2);
    return t;
}

typedef struct { uint16_t lmask; int vmin, vmax; } coefinfo;

/* LSB bits of one coefficient: bit i at frame position s - 2*i (a: s = lsb_s, b: s = lsb_s - 1) */
static coefinfo coef_info(Decoder_State *st, int msb, int lev, int s)
{
    coefinfo c;
    int i, clear = 0, mw = 0;
    c.lmask = 0;
    for (i = 0; i < lev; i++)
    {
        int q = s - 2 * i;
        uint16_t m = bit_mask(q);
        if (m) { c.lmask |= m; mw += 1 << i; }
        else clear += (int)get_indice_1(st, (short)q) << i;
    }
    c.vmin = (msb << lev) + clear;
    c.vmax = c.vmin + mw;
    return c;
}

static int16_t s16(long v, probe_rec *r)
{
    if (v > 32767) { r->flags |= 8; return 32767; }
    if (v < -32768) { r->flags |= 8; return -32768; }
    return (int16_t)v;
}

/*---------------------------------------------------------------------------*
 * hooks
 *---------------------------------------------------------------------------*/
void probe_prm_mark(Decoder_State *st, int id)
{
    probe_rec *r = pr_cur;
    if (!r || id < 0 || id >= NMARK) return;
    if (id == 0) r->stage = 1;
    r->marks[id] = st->next_bit_pos;
}

void probe_prm_val(int id, int value)
{
    probe_rec *r = pr_cur;
    if (!r || id < 0 || id >= NVAL) return;
    r->vals[id] = (int16_t)value;
}

void probe_ac_begin(Decoder_State *st, const int *x, long nt, int nbbits, int resQMaxBits, int start_bit_pos,
                    int ntuples, int hm)
{
    probe_rec *r = pr_cur;
    int i;
    uint16_t h;
    (void)x;
    if (!r) return;
    r->stage = 2;
    r->ac_start = (int16_t)start_bit_pos;
    r->ac_nbits = (int16_t)nbbits;
    r->ac_nt = (int16_t)nt;
    r->ac_resq_max = (int16_t)resQMaxBits;
    r->ac_ntup_bits = (int16_t)(st->next_bit_pos - start_bit_pos);
    r->ac_lastnz = (int16_t)(ntuples << 1);
    r->ac_hm = (int16_t)hm;
    r->ac_last_pos = (int16_t)(st->next_bit_pos + cbitsnew);
    memset(&T, 0, sizeof(T));
    T.active = 1;
    T.start = start_bit_pos;
    T.nbbits_m2 = nbbits + cbitsnew - 2;
    T.hm = hm;
    h = prefix_mask(st->next_bit_pos);
    for (i = 0; i < NL; i++)
    {
        r->dep[i] = h; r->depm[i] = h; r->msbh[i] = -1; r->lsb0[i] = -1;
    }
    if (nt > NL) r->flags |= 32;
}

void probe_ac_ber(Decoder_State *st, int code, int k)
{
    probe_rec *r = pr_cur;
    if (!r) return;
    r->ac_ber_code = (int16_t)code;
    r->ac_ber_k = (int16_t)k;
    if (code == 1) r->ac_ber_dep = prefix_mask(st->next_bit_pos);
    else if (code == 2) r->ac_ber_dep = prefix_mask(T.sym_pos > 0 ? T.sym_pos : st->next_bit_pos) | T.ac_dep | T.flow_dep;
    else r->ac_ber_dep = prefix_mask(T.sym_pos) | T.ac_dep | T.flow_dep;
    {   /* lines not decoded because of this exit: decoded or not depending on the exit decision */
        int i;
        for (i = 0; i < NL; i++)
            if (!T.stored[i]) { r->dep[i] |= r->ac_ber_dep; r->depm[i] |= r->ac_ber_dep; }
    }
    T.active = 0;
}

void probe_ac_tuple(int k, int a1_i, int b1_i, int p1, int p2, int idx1, int idx2, int lsbs_bit_pos)
{
    (void)k;
    if (!pr_cur || !T.active) return;
    T.a_i = a1_i; T.b_i = b1_i; T.p1 = p1; T.p2 = p2; T.idx1 = idx1; T.idx2 = idx2;
    T.lsb_s = lsbs_bit_pos;
    T.sym_pos = -1;
    T.ac_dep |= T.hist[p1 | p2][0] | T.hist[p1 | p2][1];   /* the symbol decodes use ctx c[p1|p2] */
}

void probe_ac_sym(Decoder_State *st)
{
    if (!pr_cur || !T.active) return;
    T.sym_pos = st->next_bit_pos;
}

/* overflow-test uncertainty bookkeeping for one coefficient (decoder adds min(v,1) to rest_bits) */
static void rest_account(const coefinfo *c, int v, int lev)
{
    T.restsum += (v > 0);
    (void)lev;
    if (c->vmin == 0 && c->vmax > 0)
    {
        T.unc_n++;
        T.unc_lo += (v > 0);
        T.unc_mask |= c->lmask;
    }
}

static int decision_uncertain(int pos)
{
    long base = (long)pos - T.start - T.nbbits_m2;
    long lo = T.restsum - T.unc_lo, hi = lo + T.unc_n;
    return ((base + lo) > 0) != ((base + hi) > 0);
}

void probe_ac_overflow(Decoder_State *st, int k, int a, int b, int a1, int b1, int lev)
{
    probe_rec *r = pr_cur;
    coefinfo ca, cb;
    if (!r || !T.active) return;
    ca = coef_info(st, a1, lev, T.lsb_s);
    cb = coef_info(st, b1, lev, T.lsb_s - 1);
    T.restsum += 2 * lev;
    rest_account(&ca, a, lev);
    rest_account(&cb, b, lev);
    T.flow_dep |= prefix_mask(T.sym_pos) | T.ac_dep;
    if (decision_uncertain(st->next_bit_pos)) T.flow_dep |= T.unc_mask;
    r->ac_overflow = 1;
    r->ac_k_end = (int16_t)k;
}

void probe_ac_store(Decoder_State *st, const Tastat *as, int k, int a, int b, int a1, int b1, int lev, int esc_nb)
{
    probe_rec *r = pr_cur;
    coefinfo ca, cb;
    uint16_t symdep, depm;
    int pos = st->next_bit_pos;
    (void)esc_nb;
    if (!r || !T.active) return;
    ca = coef_info(st, a1, lev, T.lsb_s);
    cb = coef_info(st, b1, lev, T.lsb_s - 1);
    T.restsum += 2 * lev;
    rest_account(&ca, a, lev);
    rest_account(&cb, b, lev);
    symdep = prefix_mask(T.sym_pos) | T.ac_dep;
    if (decision_uncertain(pos)) T.flow_dep |= T.unc_mask | symdep;
    depm = symdep | T.flow_dep;
    if (T.a_i >= 0 && T.a_i < NL)
    {
        r->x[T.a_i] = s16(a, r);
        r->depm[T.a_i] = depm; r->dep[T.a_i] = depm | ca.lmask;
        r->xa2[T.a_i] = s16((long)ca.vmin + ca.vmax, r);   /* 2*midpoint of the masked-LSB interval */
        r->msbh[T.a_i] = (int16_t)T.sym_pos; r->lev[T.a_i] = (int8_t)lev;
        r->lsb0[T.a_i] = (int16_t)(lev > 0 ? T.lsb_s : -1);
        T.stored[T.a_i] = 1;
    }
    else r->flags |= 32;
    if (T.b_i >= 0 && T.b_i < NL)
    {
        r->x[T.b_i] = s16(b, r);
        r->depm[T.b_i] = depm; r->dep[T.b_i] = depm | cb.lmask;
        r->xa2[T.b_i] = s16((long)cb.vmin + cb.vmax, r);
        r->msbh[T.b_i] = (int16_t)T.sym_pos; r->lev[T.b_i] = (int8_t)lev;
        r->lsb0[T.b_i] = (int16_t)(lev > 0 ? T.lsb_s - 1 : -1);
        T.stored[T.b_i] = 1;
    }
    else r->flags |= 32;
    /* context taint, mirroring the decoder's context update */
    if (T.p1 == T.p2)
    {
        T.hist[T.p1][1] = T.hist[T.p1][0];
        T.hist[T.p1][0] = 0;            /* t from MSB symbols and lev only */
    }
    else
    {
        if (T.idx1 & 1)
        {
            T.hist[T.p1][1] = T.hist[T.p1][0];
            T.hist[T.p1][0] = (mixed_t(ca.vmin) != mixed_t(ca.vmax)) ? ca.lmask : 0;
        }
        if (T.idx2 & 1)
        {
            T.hist[T.p2][1] = T.hist[T.p2][0];
            T.hist[T.p2][0] = (mixed_t(cb.vmin) != mixed_t(cb.vmax)) ? cb.lmask : 0;
        }
    }
    r->n_stored = (int16_t)(r->n_stored + 1);
    r->last_a = (int16_t)a; r->last_b = (int16_t)b;
    r->ac_k_end = (int16_t)(k + 2);
    r->ac_last_pos = (int16_t)pos;
    r->term_low = as->low; r->term_high = as->high; r->term_val = as->vobf;
}

void probe_ac_signs_start(Decoder_State *st, int k, int lastnz)
{
    probe_rec *r = pr_cur;
    int i;
    (void)k; (void)lastnz;
    if (!r) return;
    r->stage = 3;
    r->ac_end = (int16_t)(r->ac_last_pos - (cbitsnew - 2));
    r->signs_start = st->next_bit_pos;
    if (r->ac_overflow)
        for (i = 0; i < NL; i++)
            if (!T.stored[i]) { r->dep[i] |= T.flow_dep; r->depm[i] |= T.flow_dep; }
    r->flow_dep = T.flow_dep;
    r->ac_dep = T.ac_dep;
}

void probe_ac_signs_end(Decoder_State *st, const int *x, int n)
{
    probe_rec *r = pr_cur;
    (void)x; (void)n;
    if (!r) return;
    r->stage = 4;
    r->signs_end = st->next_bit_pos;
    r->n_signs = (int16_t)(r->signs_end - r->signs_start);
}

void probe_ac_end(Decoder_State *st, const int *x, long nt, int resQBits, int lsbs_bit_pos)
{
    probe_rec *r = pr_cur;
    int i, n, nz = 0;
    (void)st;
    if (!r) return;
    r->stage = 5;
    r->kind = 1;
    r->resq_bits = (int16_t)resQBits;
    r->lsb_next = (int16_t)lsbs_bit_pos;
    r->n_lsbs = (int16_t)(T.start + r->ac_nbits - 1 - lsbs_bit_pos);
    n = nt < NL ? (int)nt : NL;
    for (i = 0; i < n; i++)
    {
        r->x[i] = s16(x[i], r);   /* signed values */
        nz += x[i] != 0;
    }
    r->nz = (int16_t)nz;
    T.active = 0;
}

void probe_prm_tcx20_done(Decoder_State *st)
{
    probe_rec *r = pr_cur;
    (void)st;
    if (!r || r->stage == 0) return;
    if (r->stage >= 1) r->stage = 6;
}

void probe_prm_exit(Decoder_State *st)
{
    probe_rec *r = pr_cur;
    if (!r) return;
    if (r->kind == 0) r->kind = 2;
    r->stage = 7;
    r->ber_prm = st->BER_detect;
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
 * I/O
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

static void reply_error(const char *msg) { reply(1, msg, strlen(msg), NULL, 0, NULL, 0); }

typedef struct { const uint8_t *bytes; uint16_t nbits; uint8_t bad; } pr_frame;

static int parse_frames(const uint8_t *p, size_t len, size_t count, pr_frame *out, char *err, size_t errlen)
{
    size_t pos = 0, i;
    for (i = 0; i < count; i++)
    {
        unsigned nbits, nbytes;
        if (len - pos < 4) { snprintf(err, errlen, "frame %zu: truncated record header", i); return -1; }
        if (p[pos] > 1 || p[pos + 1] != 0) { snprintf(err, errlen, "frame %zu: bad flag", i); return -1; }
        nbits = (unsigned)p[pos + 2] | ((unsigned)p[pos + 3] << 8);
        if (nbits != 264 && nbits != 0) { snprintf(err, errlen, "frame %zu: only 264-bit frames", i); return -1; }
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
    int i;
    memset(r, 0, sizeof(*r));
    r->ber_prm = -1;
    r->clip_count = -1;
    r->ac_ber_code = 0;
    r->ac_ber_k = -1;
    r->ac_start = r->ac_end = r->signs_start = r->signs_end = r->lsb_next = -1;
    r->ac_last_pos = -1;
    r->term_low = r->term_high = r->term_val = -1;
    for (i = 0; i < NMARK; i++) r->marks[i] = -1;
    for (i = 0; i < NVAL; i++) r->vals[i] = -1;
    r->nbits = (int16_t)f->nbits;
}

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
    if (*pst) { destroy_decoder(*pst); free(*pst); *pst = NULL; }
}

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
        r->bwidth = st->bwidth;
        r->next_bit_pos = st->next_bit_pos;
        r->clip_count = (int16_t)(clipped > 32767 ? 32767 : clipped);
        r->last_core_out = st->last_core;
        frame++;
    }
    fclose(fp);
    free(g);
    return 0;
}

static int light_run_evs(Decoder_State *st)
{
    float output[L_FRAME48k];
    pr_abort = 1;
    if (setjmp(pr_jmp) == 0)
    {
        if (st->codec_mode == MODE1) evs_dec(st, output, FRAMEMODE_NORMAL);
        else evs_dec(st, output, FRAMEMODE_NORMAL);
        pr_abort = 0;
        return 0;
    }
    pr_abort = 0;
    return 1;
}

static int light_decode(const pr_frame *f, size_t n, probe_rec *recs)
{
    Decoder_State *st = st_light;
    size_t bytes = 0, i;
    uint16_t *g;
    FILE *fp;

    if (n == 0) return 0;
    if ((g = to_g192(f, n, &bytes)) == NULL) return -1;
    if ((fp = fmemopen(g, bytes, "rb")) == NULL) { free(g); return -1; }
    for (i = 0; i < n; i++)
    {
        probe_rec *r = &recs[i];
        int reached;
        rec_clear(r, &f[i]);
        r->flags |= 1;
        memcpy(st, snap_light, sizeof(Decoder_State));
        if (!read_indices(st, fp, 0)) { fclose(fp); free(g); return -1; }
        r->bfi_in = st->bfi;
        r->codec_mode = st->codec_mode;
        if (f[i].bad) { r->kind = 0; r->bfi_out = st->bfi; continue; }
        if (st->bfi || st->codec_mode != MODE2)
        {
            r->kind = 3; r->flags |= 4; r->core = st->core; r->bfi_out = st->bfi; r->ber_detect = st->BER_detect;
            continue;
        }
        pr_cur = r;
        reached = light_run_evs(st);
        pr_cur = NULL;
        if (!reached)
        {
            r->kind = 3; r->flags |= 16;
            r->core = st->core; r->bwidth = st->bwidth; r->bfi_out = st->bfi; r->ber_detect = st->BER_detect;
            r->next_bit_pos = st->next_bit_pos; r->last_core_out = st->core;
        }
    }
    fclose(fp);
    free(g);
    return 0;
}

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
    frame = 0;
    return 0;
}

static void pack_compact(const probe_rec *r, uint8_t *out, int nc)
{
    size_t o = HDR_SIZE;
    memcpy(out, r, HDR_SIZE);
    memcpy(out + o, r->x, 2 * (size_t)nc); o += 2 * (size_t)nc;
    memcpy(out + o, r->dep, 2 * (size_t)nc); o += 2 * (size_t)nc;
    memcpy(out + o, r->depm, 2 * (size_t)nc); o += 2 * (size_t)nc;
    memcpy(out + o, r->xa2, 2 * (size_t)nc);
}

static void handle(uint32_t cmd, uint32_t len)
{
    uint8_t *p = take(len);
    char err[256];
    if (!p) { reply_error("out of memory"); return; }
    if (cmd == 1)
    {
        uint32_t a[2] = {0, 0}, out[6];
        if (len != 8) { reply_error("INIT: payload must be 8 bytes"); free(p); return; }
        memcpy(a, p, 8);
        if (do_init(a[0], a[1]) < 0) { reply_error("INIT failed"); free(p); return; }
        out[0] = PR_VERSION;
        out[1] = (uint32_t)pr_output_fs;
        out[2] = (uint32_t)pr_output_frame;
        out[3] = (uint32_t)sizeof(probe_rec);
        out[4] = (uint32_t)HDR_SIZE;
        out[5] = NL;
        reply(0, out, sizeof(out), NULL, 0, NULL, 0);
    }
    else if (cmd == 2 || cmd == 3)
    {
        uint32_t hdr[3] = {0, 0, 0};
        size_t n, off;
        pr_frame *frames;
        probe_rec *recs;
        int16_t *pcm = NULL;
        int rc, nc = 0;
        if (!st_stream) { reply_error("not initialised"); free(p); return; }
        off = (cmd == 3) ? 12 : 8;
        if (len < off) { reply_error("truncated header"); free(p); return; }
        memcpy(hdr, p, off);
        n = hdr[0];
        if (cmd == 3 && (hdr[1] & 8)) { nc = (int)hdr[2]; if (nc < 1 || nc > NL) { reply_error("bad ncompact"); free(p); return; } }
        frames = (pr_frame *)malloc((n ? n : 1) * sizeof(pr_frame));
        recs = (probe_rec *)calloc(n ? n : 1, sizeof(probe_rec));
        if (!frames || !recs) { reply_error("out of memory"); free(p); free(frames); free(recs); return; }
        if (parse_frames(p + off, len - off, n, frames, err, sizeof(err)) < 0)
        { reply_error(err); free(p); free(frames); free(recs); return; }
        if (cmd == 2)
        {
            uint32_t h[2];
            int want_pcm = !(hdr[1] & 1);
            if (want_pcm && (pcm = (int16_t *)malloc((n ? n : 1) * (size_t)pr_output_frame * 2)) == NULL)
            { reply_error("out of memory"); free(p); free(frames); free(recs); return; }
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
            rc = light_decode(frames, n, recs);
            if (rc < 0) reply_error("decoding failed (read_indices)");
            else if (!nc) reply(0, &h, 4, recs, n * sizeof(probe_rec), NULL, 0);
            else
            {
                size_t cs = HDR_SIZE + 8 * (size_t)nc, i;
                uint8_t *buf = (uint8_t *)malloc((n ? n : 1) * cs);
                if (!buf) reply_error("out of memory");
                else
                {
                    for (i = 0; i < n; i++) pack_compact(&recs[i], buf + i * cs, nc);
                    reply(0, &h, 4, buf, n * cs, NULL, 0);
                    free(buf);
                }
            }
        }
        free(pcm); free(frames); free(recs);
    }
    else if (cmd == 4)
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
