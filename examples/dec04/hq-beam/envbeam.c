/* envbeam.c: incremental HQ envelope parser, envelope plausibility score and the j0..j3 beam
 * (hq-beam study, examples/dec04/hq-beam/PLAN.md sections 4.2-4.5).
 *
 * Built by build_lib.py into work/hq-beam/libenvbeam.so (gcc -O2 -std=gnu99 -fPIC -shared).
 *
 * Parser. A re-implementation of the 13.2 kb/s SWB low-rate HQ header and envelope decode for
 * 0xF8/0xF9 words, taken from the validated envdec.c (examples/nov30/handoff-review/role0-labelled)
 * and extended to the HQ_TRANSIENT path and to HARMONIC words. Source (EVS 16.3.0 float reference,
 * work/h3/src): hq_lr_dec.c hq_lr_dec() class read, band_energy_dequant(), small_symbol_dec(),
 * small_symbol_dec_tran(), large_symbol_dec(), decode_huff_8s(); hq_env_dec.c
 * decode_envelope_indices(); hdecnrm.c hdecnrm_context(), hdecnrm_resize(), hdecnrm_tran();
 * hq2_core_com.c hq2_core_configure() (22 bands, L_qint 322122547, eref 24576 for NORMAL/HARMONIC;
 * 32 bands, L_qint 1610612736, eref 24576 for TRANSIENT) and reverse_transient_frame_energies();
 * bitstream.c get_next_indice()/get_next_indice_1() (a read past bit 264 returns 0, sets BER and does
 * not advance).
 *
 * Unknown bits. Every read checks a 264-bit known mask. A fixed-width read or a whole Huffman /
 * unary code that touches an unknown bit stops the parse at the start of that read (the state is
 * resumable: assigning more key bytes and calling prun() again continues from there). Raw low parts
 * (the 22 LSBs of deng_cmode 1, the shift-mode raw fields of deng_cmode 0) are read where known and
 * stay pending where unknown; a band whose cumulative sum holds a pending low part is a nuisance band.
 *
 * Bit numbering: word bit b is bit (7 - b%8) of octet b/8; octet 0 is the mode octet. Key byte j masks
 * octet 1 + 3j (word bits 8+24j .. 15+24j).
 */
#include <stdint.h>
#include <string.h>
#include <stdlib.h>
#include <math.h>

#define NBITS 264
#define BMAX 32
#define NB22 22
#define NKEY 11

static const short hntable[55] = {
    0X13,  -0X10,  -0X0F,  -0X11,   0X51,   0X61,  -0X0E,  -0X12,   0X51,   0X61,
    -0X13,  -0X0D,   0X51,   0X62,  -0X14,   0X81,  -0X0C,   0X81,  -0X15,  -0X17,
    0X71,   0X81,  -0X18,  -0X16,   0X71,  -0X0B,   0X71,  -0X1A,   0X71,  -0X09,
    -0X1B,  -0X0A,  -0X19,   0X41,  -0X1C,  -0X08,   0X31,   0X41,  -0X1D,  -0X06,
    0X31,   0X41,  -0X07,   0X41,  -0X05,  -0X1E,  -0X04,  -0X1F,   0X11,  -0X03,
    0X11,  -0X02,   0X11,  -0X01,   0X00
};
static const short hetable[57] = {
    0X12,   0X41,  -0X0F,   0X41,  -0X10,  -0X0E,   0X31,  -0X11,   0X31,   0X41,
    -0X0D,   0X41,  -0X12,   0X42,  -0x0C,   0X61,  -0X13,   0X61,   0X71,  -0X0A,
    0X71,  -0X0B,  -0X14,  -0X15,   0X51,   0X61,  -0X16,  -0X09,   0X51,   0X61,
    -0X17,   0X62,  -0X08,   0X81,  -0X07,   0X81,  -0X18,  -0X05,  -0X04,  -0X03,
    0X51,  -0X06,   0X51,  -0X19,   0X51,  -0X01,  -0X1C,  -0X02,  -0X1B,  -0X1A,
    0X11,   0X00,   0X11,  -0X1D,   0X11,  -0X1E,  -0X1F
};
static const short hestable[15] = {
    0X11,  0X21, -0X04, 0X21, -0X03, 0X21, -0X02, -0X05, 0X11, 0X21, -0X01, -0X06,
    0X11, -0X07, -0X00
};

#define LQ_N 322122547
#define LQ_T 1610612736
#define BQ0_N 40      /* band_energy_dequant(): round_fx(L_shl(L_mult(eref, div_s(0x4000, round_fx(L_shl(L_qint, norm_l)))), ...)) */
#define BQ0_T 8
#define STEP_N (322122547.0/536870912.0)    /* log2 units per index step, NORMAL/HARMONIC (0.6) */

enum { ST_RUN = 0, ST_STOP = 1, ST_DONE = 2, ST_HVQ = 3 };
enum { PH_CLASS = 0, PH_CMODE, PH_LC, PH_FIRST, PH_CODES, PH_NS2, PH_N0, PH_N1, PH_POS, PH_ABS1, PH_ABS2,
       PH_HA, PH_HB, PH_SHIFT, PH_SHH, PH_END };

typedef struct {
    int16_t pos;          /* next bit to read */
    int16_t msb_end;      /* end of the Huffman/fixed part (start of the raw low parts), -1 before */
    int16_t env_end;      /* pointer after the envelope (as the decoder leaves it), -1 before */
    int16_t low_start;    /* first raw low part (cmode 1 LSBs, shift-mode fields) */
    int8_t phase, status, clas, cmode, lc, ns2, n0, n1, shift, bands, tr, ber;
    int8_t i, ha_end, hb_start, pos_out;
    int16_t prevj;
    uint32_t pend;        /* bands whose raw low part is still unknown */
    int16_t m[BMAX];      /* cmode 1: MSB index (post-processed); cmode 0: qbidx high part */
    int8_t low[BMAX];     /* raw low part once read */
    int8_t bst[BMAX];     /* 0 not decoded, 1 high part only (low part pending), 2 complete */
} PState;

typedef struct { const uint8_t *w, *km; uint8_t *rm; } Src;

static inline int kbit(const uint8_t *a, int b) { return (a[b >> 3] >> (7 - (b & 7))) & 1; }

static inline void mark(const Src *s, int a, int b)
{
    int i;
    if (s->rm == NULL) return;
    for (i = a; i < b; i++) s->rm[i >> 3] |= (uint8_t)(0x80 >> (i & 7));
}

/* fixed-width read: 0 ok (BER: v = 0, no advance, *ber = 1), 1 = touches an unknown bit (nothing changes) */
static inline int rdn(const Src *s, int *pos, int n, int *v, int8_t *ber)
{
    int i, x = 0, p = *pos;
    if (p + n > NBITS) { *ber = 1; *v = 0; return 0; }
    for (i = 0; i < n; i++) if (!kbit(s->km, p + i)) return 1;
    for (i = 0; i < n; i++) x = (x << 1) | kbit(s->w, p + i);
    *pos = p + n;
    *v = x;
    return 0;
}

static int huff(const Src *s, int *pos, const short *t, int *sym, int8_t *ber)
{
    int p = *pos, v;
    int8_t b = *ber;
    while (*t > 0) {
        if (rdn(s, &p, *t & 0xf, &v, &b)) return 1;
        t += (*t >> 4) + v;
    }
    mark(s, *pos, p);
    *pos = p; *ber = b; *sym = -*t;
    return 0;
}

static int rcode(const Src *s, int *pos, int *val, int8_t *ber)   /* one hdecnrm_resize() symbol */
{
    int p = *pos, v, j, kk = 0, t;
    int8_t b = *ber;
    for (j = 0; j < 11; j++) {
        if (rdn(s, &p, 1, &v, &b)) return 1;
        if (v) kk++; else break;
    }
    if (kk == 11) t = 25;
    else if (kk == 10) t = 5;
    else if (kk == 9) t = 6;
    else {
        if (rdn(s, &p, 1, &v, &b)) return 1;
        t = v ? 16 + kk : 15 - kk;
    }
    mark(s, *pos, p);
    *pos = p; *ber = b; *val = t;
    return 0;
}

static int tcode(const Src *s, int *pos, int *val, int8_t *ber)   /* one hdecnrm_tran() symbol */
{
    int p = *pos, v, j, k, n, l, t;
    int8_t b = *ber;
    if (rdn(s, &p, 1, &v, &b)) return 1;
    j = v;
    if (rdn(s, &p, 1, &v, &b)) return 1;
    k = v;
    n = k * 2 + j;
    l = k * 4;
    if ((j == 0 && k == 0) || (j == 1 && k == 0) || (j == 1 && k == 1)) {
        t = 15 + l - n;
    } else {
        if (rdn(s, &p, 1, &v, &b)) return 1;
        if (v) {
            t = 15 + n - l;
        } else {
            t = 15 + l - n;
            if (rdn(s, &p, 1, &v, &b)) return 1;
            if (v) {
                for (k = 0; k < 3;) {
                    if (rdn(s, &p, 1, &v, &b)) return 1;
                    if (v) k++; else break;
                }
                if (k == 0 || k == 3) {
                    t -= 5;
                    if (k == 3) t--;
                } else if (k == 1) {
                    t++;
                } else {
                    t += 2;
                    if (rdn(s, &p, 1, &v, &b)) return 1;
                    if (v) {
                        t++;
                        if (rdn(s, &p, 1, &v, &b)) return 1;
                        if (v) t++;
                    }
                }
            }
        }
    }
    mark(s, *pos, p);
    *pos = p; *ber = b; *val = t;
    return 0;
}

static void pinit(PState *st)
{
    memset(st, 0, sizeof(*st));
    st->pos = 7;
    st->msb_end = st->env_end = st->low_start = -1;
    st->phase = PH_CLASS;
    st->status = ST_RUN;
    st->clas = st->cmode = st->lc = st->ns2 = st->n0 = st->n1 = st->shift = -1;
    st->pos_out = -1;
}

/* raw low parts: cmode 1 one LSB per band, shift mode `shift` bits per band; read the known ones */
static void pending(PState *st, const Src *s)
{
    int i, w = (st->cmode == 1) ? 1 : st->shift;
    uint32_t p = st->pend;
    while (p) {
        int k, v, a, ok = 1;
        i = __builtin_ctz(p);
        p &= p - 1;
        a = st->low_start + i * w;
        if (a + w > NBITS) {               /* get_next_indice past the word: 0, BER, no advance */
            st->low[i] = 0; st->ber = 1;
        } else {
            for (k = 0; k < w; k++) if (!kbit(s->km, a + k)) { ok = 0; break; }
            if (!ok) continue;
            v = 0;
            for (k = 0; k < w; k++) v = (v << 1) | kbit(s->w, a + k);
            mark(s, a, a + w);
            st->low[i] = (int8_t)v;
        }
        st->bst[i] = 2;
        st->pend &= ~(1u << i);
    }
}

static void finish_low(PState *st, int w)
{
    /* after the last Huffman symbol: raw low parts of all bands follow */
    int nfit;
    st->msb_end = st->pos;
    st->low_start = st->pos;
    if (w == 0) {
        st->env_end = st->pos;
        st->pend = 0;
    } else {
        nfit = (NBITS - st->low_start) / w;
        if (nfit < 0) nfit = 0;
        if (nfit > st->bands) nfit = st->bands;
        st->env_end = (int16_t)(st->low_start + nfit * w);
        st->pend = (st->bands == 32) ? 0xffffffffu : ((1u << st->bands) - 1u);
    }
    st->pos = st->env_end;
    st->phase = PH_END;
    st->status = ST_DONE;
}

/* continue the parse as far as the known bits allow */
static void prun(PState *st, const Src *s)
{
    int v, pos;
    if (st->status == ST_HVQ) return;
    if (st->status == ST_DONE) { pending(st, s); return; }
    st->status = ST_RUN;
    pos = st->pos;
    for (;;) {
        switch (st->phase) {
        case PH_CLASS:
            if (rdn(s, &pos, 2, &v, &st->ber)) goto stop;
            mark(s, pos - 2, pos);
            st->clas = (int8_t)v;
            if (v == 3) { st->pos = (int16_t)pos; st->status = ST_HVQ; return; }
            st->tr = (v == 1);
            st->bands = st->tr ? 32 : NB22;
            st->phase = PH_CMODE;
            break;
        case PH_CMODE:
            if (rdn(s, &pos, 1, &v, &st->ber)) goto stop;
            mark(s, pos - 1, pos);
            st->cmode = (int8_t)v;
            st->phase = v ? PH_LC : PH_NS2;
            break;
        case PH_LC:
            if (rdn(s, &pos, 1, &v, &st->ber)) goto stop;
            mark(s, pos - 1, pos);
            st->lc = (int8_t)v;
            st->phase = PH_FIRST;
            break;
        case PH_FIRST:
            if (rdn(s, &pos, 5, &v, &st->ber)) goto stop;
            mark(s, pos - 5, pos);
            st->m[0] = (int16_t)v;
            st->bst[0] = st->tr ? 2 : 1;
            st->prevj = (int16_t)(v + 3);              /* OFFSET_NORM */
            st->i = 1;
            st->phase = PH_CODES;
            break;
        case PH_CODES:
            while (st->i < st->bands) {
                int i = st->i, val;
                if (st->lc == 0) {                        /* hdecnrm_context (both classes) */
                    if (st->prevj > 17) { if (huff(s, &pos, hntable, &val, &st->ber)) goto stop; val = 31 - val; }
                    else if (st->prevj < 13) { if (huff(s, &pos, hntable, &val, &st->ber)) goto stop; }
                    else { if (huff(s, &pos, hetable, &val, &st->ber)) goto stop; }
                    st->prevj = (int16_t)val;
                } else if (!st->tr) {                     /* hdecnrm_resize + its post-processing */
                    if (rcode(s, &pos, &val, &st->ber)) goto stop;
                    if (i >= 2) {
                        int pr = st->m[i - 1], d;
                        if (pr > 17) { d = pr - 17; val -= (d < 3 ? d : 3); }
                        if (pr < 13) { d = pr - 13; val -= (d > -3 ? d : -3); }
                    }
                } else {                                  /* hdecnrm_tran */
                    if (tcode(s, &pos, &val, &st->ber)) goto stop;
                }
                st->m[i] = (int16_t)val;
                st->bst[i] = st->tr ? 2 : 1;
                st->i++;
            }
            st->pos = (int16_t)pos;
            if (st->tr) {
                st->msb_end = st->env_end = st->low_start = (int16_t)pos;
                st->pend = 0;
                st->phase = PH_END;
                st->status = ST_DONE;
            } else {
                finish_low(st, 1);
                pending(st, s);
            }
            return;
        case PH_NS2:
            if (rdn(s, &pos, 1, &v, &st->ber)) goto stop;
            mark(s, pos - 1, pos);
            st->ns2 = (int8_t)v;
            st->phase = v ? PH_SHIFT : PH_N0;
            break;
        case PH_N0:
            if (rdn(s, &pos, 1, &v, &st->ber)) goto stop;
            mark(s, pos - 1, pos);
            st->n0 = (int8_t)v;
            st->phase = PH_N1;
            break;
        case PH_N1:
            if (rdn(s, &pos, 1, &v, &st->ber)) goto stop;
            mark(s, pos - 1, pos);
            st->n1 = (int8_t)v;
            if (st->n1) st->phase = PH_POS;
            else {
                st->pos_out = st->n0 ? 0 : -1;
                st->phase = st->n0 ? PH_ABS1 : PH_HA;
                if (!st->n0) { st->i = 0; st->ha_end = -1; st->hb_start = 0; st->phase = PH_HB; }
            }
            break;
        case PH_POS:
            if (rdn(s, &pos, 5, &v, &st->ber)) goto stop;
            mark(s, pos - 5, pos);
            st->pos_out = (int8_t)v;
            st->phase = PH_ABS1;
            break;
        case PH_ABS1:
            if (rdn(s, &pos, 7, &v, &st->ber)) goto stop;
            mark(s, pos - 7, pos);
            {
                int tgt = st->n0 ? 0 : st->pos_out;
                st->m[tgt] = (int16_t)(v - 64);
                st->bst[tgt] = 2;
            }
            if (st->n0 && st->n1) st->phase = PH_ABS2;
            else {
                st->i = st->n0 ? 1 : 0;
                st->ha_end = st->pos_out;
                st->hb_start = (int8_t)(st->pos_out + 1);
                st->phase = PH_HA;
            }
            break;
        case PH_ABS2:
            if (rdn(s, &pos, 7, &v, &st->ber)) goto stop;
            mark(s, pos - 7, pos);
            st->m[st->pos_out] = (int16_t)(v - 64);
            st->bst[st->pos_out] = 2;
            st->i = 1;
            st->ha_end = st->pos_out;
            st->hb_start = (int8_t)(st->pos_out + 1);
            st->phase = PH_HA;
            break;
        case PH_HA:
            while (st->i < st->ha_end) {
                int sym;
                if (huff(s, &pos, hestable, &sym, &st->ber)) goto stop;
                st->m[st->i] = (int16_t)(sym - 4);
                st->bst[st->i] = 2;
                st->i++;
            }
            st->i = st->hb_start;
            st->phase = PH_HB;
            break;
        case PH_HB:
            while (st->i < st->bands) {
                int sym;
                if (huff(s, &pos, hestable, &sym, &st->ber)) goto stop;
                st->m[st->i] = (int16_t)(sym - 4);
                st->bst[st->i] = 2;
                st->i++;
            }
            st->pos = (int16_t)pos;
            st->msb_end = st->env_end = st->low_start = (int16_t)pos;
            st->pend = 0;
            st->phase = PH_END;
            st->status = ST_DONE;
            return;
        case PH_SHIFT:
            if (rdn(s, &pos, 3, &v, &st->ber)) goto stop;
            mark(s, pos - 3, pos);
            st->shift = (int8_t)v;
            st->i = 0;
            st->phase = PH_SHH;
            break;
        case PH_SHH:
            while (st->i < st->bands) {
                int sym;
                if (huff(s, &pos, hestable, &sym, &st->ber)) goto stop;
                st->m[st->i] = (int16_t)((sym - 4) * (1 << st->shift));
                st->bst[st->i] = st->shift ? 1 : 2;
                st->i++;
            }
            st->pos = (int16_t)pos;
            finish_low(st, st->shift);
            pending(st, s);
            return;
        default:
            return;
        }
    }
stop:
    st->pos = (int16_t)pos;
    st->status = ST_STOP;
}

/* ------------------------------------------------------------------ band values */

/* qbidx of band i: known integer part, and mean/var of the unknown low part (index units) */
static inline int qb_known(const PState *st, int i)
{
    if (st->cmode == 1) {
        if (st->tr) return st->m[i] - 15;                         /* LRMDCT_BE_OFFSET */
        return 2 * st->m[i] + (st->bst[i] == 2 ? st->low[i] : 0) - (i == 0 ? 46 : 32);
    }
    if (st->ns2 == 1) return st->m[i] + (st->bst[i] == 2 && st->shift ? st->low[i] : 0);
    return st->m[i];
}

static inline int32_t l_mls(int32_t Lv, int16_t v)
{
    int32_t t = (Lv & 0xffff) * (int32_t)v;
    int64_t r;
    t = t >> 15;
    r = (int64_t)t + 2 * (int64_t)v * (int64_t)(int16_t)(Lv >> 16);
    if (r > 2147483647LL) r = 2147483647LL;
    if (r < -2147483648LL) r = -2147483648LL;
    return (int32_t)r;
}

static inline float benergy(int tr, int bq1)
{
    return (float)((double)l_mls(tr ? LQ_T : LQ_N, (int16_t)bq1) / 16384.0);
}

/* ------------------------------------------------------------------ one-shot / staged parse API */

/* Per word outputs (int32 meta[16]):
 *   0 status (0 run, 1 stopped at an unknown bit, 2 envelope complete, 3 class 3 / HVQ)
 *   1 clas, 2 cmode, 3 lc (cmode 1) or ns2 (cmode 0), 4 bands, 5 pos (next bit; stop position if stopped),
 *   6 msb_end, 7 env_end, 8 ber, 9 n_decoded (bands with st > 0 as a prefix), 10 n_final (final prefix),
 *   11 range_fail (a final band outside [-6.7, 45]), 12 shift, 13 low_start, 14 pend count, 15 header index
 * bq1[32]: bq0 + cumulative known integer parts (prefix of decoded bands; 0 beyond)
 * nu_mu[32], nu_var[32]: cumulative mean / variance of the pending low parts (index units)
 * E[32]: final bands: exact decoder float energy; nuisance bands: energy at the nuisance mean; others 0.
 *        TRANSIENT energies are reordered by reverse_transient_frame_energies() when all 32 are final.
 * readmap[33]: bits consumed by completed reads (optional, may be NULL)
 */
static void describe(const PState *st, int32_t *meta, int32_t *bq1, double *mu, double *var, float *E)
{
    int k, cum, nd = 0, nf = 0, rf = 0, npend = 0, b0;
    double cm = 0.0, cv = 0.0;
    int lowv = 0;
    double lmu = 0.0, lvar = 0.0;
    for (k = 0; k < 16; k++) meta[k] = 0;
    for (k = 0; k < BMAX; k++) { bq1[k] = 0; mu[k] = 0.0; var[k] = 0.0; E[k] = 0.0f; }
    meta[0] = st->status; meta[1] = st->clas; meta[2] = st->cmode;
    meta[3] = (st->cmode == 1) ? st->lc : st->ns2;
    meta[4] = st->bands; meta[5] = st->pos; meta[6] = st->msb_end; meta[7] = st->env_end; meta[8] = st->ber;
    meta[12] = st->shift; meta[13] = st->low_start;
    meta[15] = (st->clas >= 0 && st->cmode >= 0) ? (((st->clas & 1) << 2) | (st->cmode << 1) |
                                                   ((st->cmode == 1 ? st->lc : st->ns2) > 0 ? 1 : 0)) : -1;
    if (st->status == ST_HVQ || st->clas < 0 || st->cmode < 0) return;
    if (st->cmode == 1 && !st->tr) { lowv = 1; lmu = 0.5; lvar = 0.25; }
    else if (st->cmode == 0 && st->ns2 == 1 && st->shift > 0) {
        lowv = 1; lmu = ((1 << st->shift) - 1) / 2.0; lvar = ((double)(1 << (2 * st->shift)) - 1.0) / 12.0;
    }
    b0 = st->tr ? BQ0_T : BQ0_N;
    cum = b0;
    for (k = 0; k < st->bands; k++) {
        if (st->bst[k] == 0) break;
        cum += qb_known(st, k);
        if (st->bst[k] == 1 && lowv) { cm += lmu; cv += lvar; npend++; }
        nd++;
        bq1[k] = cum; mu[k] = cm; var[k] = cv;
        if (cv == 0.0) {
            nf = k + 1;
            E[k] = benergy(st->tr, cum);
            if (E[k] > 45.0f || E[k] < -6.7f) rf = 1;
        } else {
            E[k] = (float)((double)l_mls(st->tr ? LQ_T : LQ_N, (int16_t)cum) / 16384.0 +
                           cm * (st->tr ? (1610612736.0 / 536870912.0) : STEP_N));
        }
    }
    if (st->tr && nf == st->bands) {      /* reverse_transient_frame_energies() */
        int k1, k2;
        float be;
        k1 = st->bands / 4; k2 = st->bands / 2 - 1;
        for (k = 0; k < st->bands / 8; k++) { be = E[k1]; E[k1] = E[k2]; E[k2] = be; k1++; k2--; }
        k1 = 3 * st->bands / 4; k2 = st->bands - 1;
        for (k = 0; k < st->bands / 8; k++) { be = E[k1]; E[k1] = E[k2]; E[k2] = be; k1++; k2--; }
    }
    meta[9] = nd; meta[10] = nf; meta[11] = rf; meta[14] = npend;
}

/* words (n,33) plaintext with unknown bytes arbitrary; km (n,33) known mask (1 = known) */
void eb_parse_batch(const uint8_t *words, const uint8_t *km, int n, int32_t *meta, int32_t *bq1, double *mu,
                    double *var, float *E, uint8_t *readmap)
{
    int t;
    for (t = 0; t < n; t++) {
        PState st;
        Src s;
        s.w = words + 33 * t; s.km = km + 33 * t; s.rm = readmap ? readmap + 33 * t : NULL;
        if (s.rm) memset(s.rm, 0, 33);
        pinit(&st);
        prun(&st, &s);
        describe(&st, meta + 16 * t, bq1 + BMAX * t, mu + BMAX * t, var + BMAX * t, E + BMAX * t);
    }
}

/* incremental: the same parse state resumed through nstage masks kms (nstage,33), shared by all words;
 * outputs as eb_parse_batch, shaped (n, nstage, ...) */
void eb_parse_stages(const uint8_t *words, int n, const uint8_t *kms, int nstage, int32_t *meta, int32_t *bq1,
                     double *mu, double *var, float *E)
{
    int t, g;
    for (t = 0; t < n; t++) {
        PState st;
        pinit(&st);
        for (g = 0; g < nstage; g++) {
            Src s;
            size_t o = (size_t)t * nstage + g;
            s.w = words + 33 * t; s.km = kms + 33 * g; s.rm = NULL;
            prun(&st, &s);
            describe(&st, meta + 16 * o, bq1 + BMAX * o, mu + BMAX * o, var + BMAX * o, E + BMAX * o);
        }
    }
}

/* signature of the final parse: class, final-prefix length and the final bq1 values (FNV-1a 64) */
static uint64_t psig(const PState *st)
{
    uint64_t h = 1469598103934665603ULL;
    int k, cum, lowv = 0;
#define MIX(x) do { h ^= (uint64_t)(uint32_t)(x); h *= 1099511628211ULL; } while (0)
    MIX(st->status == ST_HVQ ? 3 : 0);
    MIX(st->clas + 16);
    if (st->status == ST_HVQ || st->clas < 0 || st->cmode < 0) return h;
    if ((st->cmode == 1 && !st->tr) || (st->cmode == 0 && st->ns2 == 1 && st->shift > 0)) lowv = 1;
    cum = st->tr ? BQ0_T : BQ0_N;
    for (k = 0; k < st->bands; k++) {
        if (st->bst[k] == 0 || (lowv && st->bst[k] == 1)) break;
        cum += qb_known(st, k);
        MIX(cum + 100000);
    }
    MIX(k + 777);
#undef MIX
    return h;
}

void eb_sig_batch(const uint8_t *words, const uint8_t *km, int n, uint64_t *sig)
{
    int t;
    for (t = 0; t < n; t++) {
        PState st;
        Src s;
        s.w = words + 33 * t; s.km = km + 33 * t; s.rm = NULL;
        pinit(&st);
        prun(&st, &s);
        sig[t] = psig(&st);
    }
}

/* ------------------------------------------------------------------ score */

typedef struct {
    int nanch;
    float A[2][NB22];
    double invd[2][NB22][NB22 + 1];   /* 1/s_bg' - 1/s_L' for u pending 1-bit LSBs */
    double logr[2][NB22][NB22 + 1];   /* log(s_bg'/s_L') */
    double sL[2][NB22], sB[NB22];
    double hdr[8];
    double hdr_unknown;               /* used only if the header bits were not read (cannot happen with j0 known) */
} FCtx;

/* anchors (nF,2,22) float64; avalid (nF,2) int32; alag (nF,2) int32 in {1,2,3}; sigL (3,22); sigB (22);
 * hdr (nF,8): header LLR by index (bit8<<2 | bit9<<1 | bit10); -inf allowed */
static FCtx *ctx_build(int nF, const double *anchors, const int32_t *avalid, const int32_t *alag, const double *sigL,
                       const double *sigB, const double *hdr)
{
    FCtx *c = (FCtx *)calloc((size_t)nF, sizeof(FCtx));
    int f, a, b, u;
    for (f = 0; f < nF; f++) {
        int na = 0;
        for (a = 0; a < 2; a++) {
            if (!avalid[2 * f + a]) continue;
            for (b = 0; b < NB22; b++) {
                double sl = sigL[(alag[2 * f + a] - 1) * NB22 + b], sb = sigB[b];
                c[f].A[na][b] = (float)anchors[(2 * f + a) * NB22 + b];
                c[f].sL[na][b] = sl;
                if (na == 0) c[f].sB[b] = sb;
                for (u = 0; u <= NB22; u++) {
                    double sd = 0.5 * STEP_N * sqrt((double)u);
                    c[f].invd[na][b][u] = 1.0 / (sb + sd) - 1.0 / (sl + sd);
                    c[f].logr[na][b][u] = log((sb + sd) / (sl + sd));
                }
            }
            na++;
        }
        for (b = 0; b < NB22; b++) c[f].sB[b] = sigB[b];
        c[f].nanch = na;
        for (b = 0; b < 8; b++) c[f].hdr[b] = hdr[8 * f + b];
        c[f].hdr_unknown = 0.0;
    }
    return c;
}

/* frame score of a parse state; -INFINITY for HVQ or a final band outside [-6.7, 45] */
static double fscore(const PState *st, const FCtx *c)
{
    double S;
    int k, cum, nu1 = 0, gen = 0;
    double cm = 0.0, cv = 0.0, lmu = 0.0, lvar = 0.0;
    if (st->status == ST_HVQ) return -INFINITY;
    if (st->clas < 0 || st->cmode < 0) return c->hdr_unknown;
    S = c->hdr[((st->clas & 1) << 2) | (st->cmode << 1) | ((st->cmode == 1 ? st->lc : st->ns2) > 0 ? 1 : 0)];
    if (S == -INFINITY) return S;
    if (st->cmode == 0 && st->ns2 == 1 && st->shift > 0) {
        gen = 1; lmu = ((1 << st->shift) - 1) / 2.0; lvar = ((double)(1 << (2 * st->shift)) - 1.0) / 12.0;
    }
    cum = st->tr ? BQ0_T : BQ0_N;
    for (k = 0; k < st->bands; k++) {
        int a, fin;
        if (st->bst[k] == 0) break;
        cum += qb_known(st, k);
        if (st->bst[k] == 1) { if (gen) { cm += lmu; cv += lvar; } else if (!st->tr) nu1++; }
        fin = (nu1 == 0 && cv == 0.0);
        if (fin) {
            float E = benergy(st->tr, cum);
            if (E > 45.0f || E < -6.7f) return -INFINITY;
            if (st->tr) continue;
            for (a = 0; a < c->nanch; a++) {
                double d = (double)E - (double)c->A[a][k];
                S += fabs(d) * c->invd[a][k][0] + c->logr[a][k][0];
            }
        } else {
            double Ec;
            if (st->tr) continue;
            Ec = (double)l_mls(LQ_N, (int16_t)cum) / 16384.0 + (0.5 * nu1 + cm) * STEP_N;
            for (a = 0; a < c->nanch; a++) {
                double d = Ec - (double)c->A[a][k];
                if (!gen) {
                    S += fabs(d) * c->invd[a][k][nu1] + c->logr[a][k][nu1];
                } else {
                    double sd = sqrt(cv) * STEP_N, sl = c->sL[a][k] + sd, sb = c->sB[k] + sd;
                    S += fabs(d) * (1.0 / sb - 1.0 / sl) + log(sb / sl);
                }
            }
        }
    }
    return S;
}

/* frame scores of given words under given known masks, one context per word */
void eb_score_batch(const uint8_t *words, const uint8_t *km, int n, const double *anchors, const int32_t *avalid,
                    const int32_t *alag, const double *sigL, const double *sigB, const double *hdr, double *out)
{
    FCtx *c = ctx_build(n, anchors, avalid, alag, sigL, sigB, hdr);
    int t;
    for (t = 0; t < n; t++) {
        PState st;
        Src s;
        s.w = words + 33 * t; s.km = km + 33 * t; s.rm = NULL;
        pinit(&st);
        prun(&st, &s);
        out[t] = fscore(&st, &c[t]);
    }
    free(c);
}

/* ------------------------------------------------------------------ beam */

static inline uint64_t splitmix(uint64_t x)
{
    x += 0x9E3779B97F4A7C15ULL;
    x = (x ^ (x >> 30)) * 0xBF58476D1CE4E5B9ULL;
    x = (x ^ (x >> 27)) * 0x94D049BB133111EBULL;
    return x ^ (x >> 31);
}

typedef struct { double s; uint64_t tk; uint32_t key; } Cand;

/* a better than b: higher score, then smaller seeded tie key */
static inline int better(const Cand *a, const Cand *b)
{
    if (a->s != b->s) return a->s > b->s;
    return a->tk < b->tk;
}

/* bounded min-heap of the best B candidates (root = worst kept) */
typedef struct { Cand *h; int n, cap; } Heap;

static void hpush(Heap *H, const Cand *c)
{
    int i, p;
    if (H->n < H->cap) {
        i = H->n++;
        while (i > 0) {
            p = (i - 1) / 2;
            if (!better(&H->h[p], c)) break;     /* parent worse-or-equal than c: stop */
            H->h[i] = H->h[p];
            i = p;
        }
        H->h[i] = *c;
        return;
    }
    if (!better(c, &H->h[0])) return;
    i = 0;
    for (;;) {
        int l = 2 * i + 1, r = l + 1, w = i;
        const Cand *wc = c;
        if (l < H->n && better(wc, &H->h[l])) { w = l; wc = &H->h[l]; }
        if (r < H->n && better(wc, &H->h[r])) { w = r; wc = &H->h[r]; }
        if (w == i) break;
        H->h[i] = H->h[w];
        i = w;
    }
    H->h[i] = *c;
}

static int cmp_cand(const void *x, const void *y)
{
    const Cand *a = (const Cand *)x, *b = (const Cand *)y;
    if (better(a, b)) return -1;
    if (better(b, a)) return 1;
    return 0;
}

#define KM_SET(km, j) ((km)[1 + 3 * (j)] = 0xff)

static void km_base(uint8_t *km)
{
    int j;
    memset(km, 0xff, 33);
    for (j = 0; j < NKEY; j++) km[1 + 3 * j] = 0x00;
}

/* Beam over j0..j3 for one role.
 * cw (nF,33): words as received (mode octet clear; key bytes masked).
 * B1, B2, Bf: kept after stage 1 (j0,j1), stage 2 (j2), stage 3 (j3).
 * truth (4 ints, key bytes j0..j3) or NULL. It is only logged (scores, ranks) and never used for ranking,
 * except n2 = 1: at stage 3 every candidate whose final parse equals the truth's on every frame is deleted
 * before the top Bf are kept (PLAN 4.5).
 * Outputs: keys (Bf) as j0<<24|j1<<16|j2<<8|j3, S (Bf), fs (Bf,nF) frame scores, sig (Bf,nF) final-parse
 * signatures, *nout. info[16]:
 *   0..2  truth rank at stages 1..3 among all candidates scored at that stage (1 = best); -1 if the truth's
 *         prefix was cut at an earlier stage; -4 at stage 3 under n2 (deleted by design); 0 without truth
 *   3..5  truth kept after stages 1..3 (0/1)
 *   6     candidates deleted at stage 3 (n2)
 *   7     kept after stage 1, 11 kept after stage 2
 *   8..10 candidates with a finite score at stages 1..3
 * tS[3]: the truth's score at each stage (computed directly; NaN without truth).
 */
static double role_score_key(int nF, const uint8_t *cw, uint8_t *w, const FCtx *c, const int32_t *key, int nk,
                             const uint8_t *km, uint64_t *sigout)
{
    int f, j;
    double sc = 0.0;
    for (f = 0; f < nF; f++) {
        PState st;
        Src s;
        for (j = 0; j < nk; j++) w[33 * f + 1 + 3 * j] = (uint8_t)(cw[33 * f + 1 + 3 * j] ^ key[j]);
        s.w = w + 33 * f; s.km = km; s.rm = NULL;
        pinit(&st);
        prun(&st, &s);
        sc += fscore(&st, &c[f]);
        if (sigout) sigout[f] = psig(&st);
    }
    return sc;
}

int eb_beam(int nF, const uint8_t *cw, const double *anchors, const int32_t *avalid, const int32_t *alag,
            const double *sigL, const double *sigB, const double *hdr, int B1, int B2, int Bf, uint64_t seed,
            const int32_t *truth, int n2, uint32_t *keys, double *S, double *fs, uint64_t *sig, int32_t *nout,
            int64_t *info, double *tS)
{
    FCtx *c = ctx_build(nF, anchors, avalid, alag, sigL, sigB, hdr);
    PState *A = (PState *)malloc(sizeof(PState) * 256 * (size_t)nF);
    PState *P1 = (PState *)malloc(sizeof(PState) * (size_t)B1 * nF);
    PState *P2 = (PState *)malloc(sizeof(PState) * (size_t)B2 * nF);
    uint8_t *w = (uint8_t *)malloc(33 * (size_t)nF);
    uint64_t *tsig = (uint64_t *)malloc(sizeof(uint64_t) * (size_t)nF);
    double *Sall = (double *)malloc(sizeof(double) * 65536);
    int cap = B1 > B2 ? B1 : B2;
    uint8_t km0[33], km1[33], km2[33], km3[33];
    Heap H;
    Cand *kept1, *kept2, *fin, tc = {0.0, 0, 0};
    int f, j0, j1, j2, j3, b, i, n1, n2k, nf;
    int haveT = truth != NULL, tk1 = 0, tk2 = 0, tk3 = 0;
    uint32_t tkey = 0;
    int64_t bc;

    if (Bf > cap) cap = Bf;
    for (i = 0; i < 16; i++) info[i] = 0;
    tS[0] = tS[1] = tS[2] = NAN;
    memcpy(w, cw, 33 * (size_t)nF);
    km_base(km0); KM_SET(km0, 0);
    memcpy(km1, km0, 33); KM_SET(km1, 1);
    memcpy(km2, km1, 33); KM_SET(km2, 2);
    memcpy(km3, km2, 33); KM_SET(km3, 3);
    if (haveT) {
        tkey = ((uint32_t)truth[0] << 24) | ((uint32_t)truth[1] << 16) | ((uint32_t)truth[2] << 8) | (uint32_t)truth[3];
        tS[0] = role_score_key(nF, cw, w, c, truth, 2, km1, NULL);
        tS[1] = role_score_key(nF, cw, w, c, truth, 3, km2, NULL);
        tS[2] = role_score_key(nF, cw, w, c, truth, 4, km3, tsig);
    }
    H.h = (Cand *)malloc(sizeof(Cand) * (size_t)cap);

    /* stage 0 (internal): j0 alone, bits < 32 known */
    for (f = 0; f < nF; f++) {
        for (j0 = 0; j0 < 256; j0++) {
            Src s;
            PState *st = &A[f * 256 + j0];
            w[33 * f + 1] = (uint8_t)(cw[33 * f + 1] ^ j0);
            s.w = w + 33 * f; s.km = km0; s.rm = NULL;
            pinit(st);
            prun(st, &s);
        }
    }

    /* stage 1: (j0, j1) exhaustive, bits < 56 known */
    for (j0 = 0; j0 < 256; j0++) {
        for (f = 0; f < nF; f++) w[33 * f + 1] = (uint8_t)(cw[33 * f + 1] ^ j0);
        for (j1 = 0; j1 < 256; j1++) {
            double sc = 0.0;
            for (f = 0; f < nF; f++) {
                PState st = A[f * 256 + j0];
                Src s;
                w[33 * f + 4] = (uint8_t)(cw[33 * f + 4] ^ j1);
                s.w = w + 33 * f; s.km = km1; s.rm = NULL;
                prun(&st, &s);
                sc += fscore(&st, &c[f]);
            }
            Sall[(j0 << 8) | j1] = sc;
        }
    }
    H.n = 0; H.cap = B1;
    if (haveT) { tc.key = tkey & 0xffff0000u; tc.s = tS[0]; tc.tk = splitmix(seed ^ (uint64_t)tc.key ^ 0x1000000000ULL); }
    bc = 0;
    for (i = 0; i < 65536; i++) {
        Cand cc;
        cc.key = (uint32_t)i << 16; cc.s = Sall[i]; cc.tk = splitmix(seed ^ (uint64_t)cc.key ^ 0x1000000000ULL);
        if (isfinite(cc.s)) info[8]++;
        if (haveT && better(&cc, &tc)) bc++;
        hpush(&H, &cc);
    }
    n1 = H.n;
    kept1 = (Cand *)malloc(sizeof(Cand) * (size_t)n1);
    memcpy(kept1, H.h, sizeof(Cand) * (size_t)n1);
    qsort(kept1, (size_t)n1, sizeof(Cand), cmp_cand);
    if (haveT) {
        info[0] = bc + 1;
        for (b = 0; b < n1; b++) if (kept1[b].key == (tkey & 0xffff0000u)) tk1 = 1;
        info[3] = tk1;
    }
    for (b = 0; b < n1; b++) {
        j0 = kept1[b].key >> 24; j1 = (kept1[b].key >> 16) & 0xff;
        for (f = 0; f < nF; f++) {
            Src s;
            PState *st = &P1[(size_t)b * nF + f];
            *st = A[f * 256 + j0];
            w[33 * f + 1] = (uint8_t)(cw[33 * f + 1] ^ j0);
            w[33 * f + 4] = (uint8_t)(cw[33 * f + 4] ^ j1);
            s.w = w + 33 * f; s.km = km1; s.rm = NULL;
            prun(st, &s);
        }
    }

    /* stage 2: j2, bits < 80 known */
    H.n = 0; H.cap = B2;
    if (haveT) { tc.key = tkey & 0xffffff00u; tc.s = tS[1]; tc.tk = splitmix(seed ^ (uint64_t)tc.key ^ 0x2000000000ULL); }
    bc = 0;
    for (b = 0; b < n1; b++) {
        j0 = kept1[b].key >> 24; j1 = (kept1[b].key >> 16) & 0xff;
        for (f = 0; f < nF; f++) {
            w[33 * f + 1] = (uint8_t)(cw[33 * f + 1] ^ j0);
            w[33 * f + 4] = (uint8_t)(cw[33 * f + 4] ^ j1);
        }
        for (j2 = 0; j2 < 256; j2++) {
            Cand cc;
            double sc = 0.0;
            for (f = 0; f < nF; f++) {
                PState st = P1[(size_t)b * nF + f];
                Src s;
                w[33 * f + 7] = (uint8_t)(cw[33 * f + 7] ^ j2);
                s.w = w + 33 * f; s.km = km2; s.rm = NULL;
                prun(&st, &s);
                sc += fscore(&st, &c[f]);
            }
            cc.key = kept1[b].key | ((uint32_t)j2 << 8); cc.s = sc;
            cc.tk = splitmix(seed ^ (uint64_t)cc.key ^ 0x2000000000ULL);
            if (isfinite(sc)) info[9]++;
            if (haveT && tk1 && better(&cc, &tc)) bc++;
            hpush(&H, &cc);
        }
    }
    n2k = H.n;
    kept2 = (Cand *)malloc(sizeof(Cand) * (size_t)n2k);
    memcpy(kept2, H.h, sizeof(Cand) * (size_t)n2k);
    qsort(kept2, (size_t)n2k, sizeof(Cand), cmp_cand);
    if (haveT) {
        info[1] = tk1 ? bc + 1 : -1;
        for (b = 0; b < n2k; b++) if (kept2[b].key == (tkey & 0xffffff00u)) tk2 = 1;
        info[4] = tk2;
    }
    for (b = 0; b < n2k; b++) {
        j0 = kept2[b].key >> 24; j1 = (kept2[b].key >> 16) & 0xff; j2 = (kept2[b].key >> 8) & 0xff;
        for (f = 0; f < nF; f++) {
            Src s;
            PState *st = &P2[(size_t)b * nF + f];
            *st = A[f * 256 + j0];
            w[33 * f + 1] = (uint8_t)(cw[33 * f + 1] ^ j0);
            w[33 * f + 4] = (uint8_t)(cw[33 * f + 4] ^ j1);
            w[33 * f + 7] = (uint8_t)(cw[33 * f + 7] ^ j2);
            s.w = w + 33 * f; s.km = km1; s.rm = NULL;
            prun(st, &s);
            s.km = km2;
            prun(st, &s);
        }
    }

    /* stage 3: j3, bits < 104 known; n2 deletes the truth's envelope class here */
    H.n = 0; H.cap = Bf;
    if (haveT) { tc.key = tkey; tc.s = tS[2]; tc.tk = splitmix(seed ^ (uint64_t)tc.key ^ 0x3000000000ULL); }
    bc = 0;
    for (b = 0; b < n2k; b++) {
        j0 = kept2[b].key >> 24; j1 = (kept2[b].key >> 16) & 0xff; j2 = (kept2[b].key >> 8) & 0xff;
        for (f = 0; f < nF; f++) {
            w[33 * f + 1] = (uint8_t)(cw[33 * f + 1] ^ j0);
            w[33 * f + 4] = (uint8_t)(cw[33 * f + 4] ^ j1);
            w[33 * f + 7] = (uint8_t)(cw[33 * f + 7] ^ j2);
        }
        for (j3 = 0; j3 < 256; j3++) {
            Cand cc;
            double sc = 0.0;
            int del = (haveT && n2);
            for (f = 0; f < nF; f++) {
                PState st = P2[(size_t)b * nF + f];
                Src s;
                w[33 * f + 10] = (uint8_t)(cw[33 * f + 10] ^ j3);
                s.w = w + 33 * f; s.km = km3; s.rm = NULL;
                prun(&st, &s);
                sc += fscore(&st, &c[f]);
                if (del && psig(&st) != tsig[f]) del = 0;
            }
            cc.key = kept2[b].key | (uint32_t)j3; cc.s = sc;
            cc.tk = splitmix(seed ^ (uint64_t)cc.key ^ 0x3000000000ULL);
            if (del) { info[6]++; continue; }
            if (isfinite(sc)) info[10]++;
            if (haveT && tk2 && better(&cc, &tc)) bc++;
            hpush(&H, &cc);
        }
    }
    nf = H.n;
    fin = (Cand *)malloc(sizeof(Cand) * (size_t)(nf > 0 ? nf : 1));
    memcpy(fin, H.h, sizeof(Cand) * (size_t)nf);
    qsort(fin, (size_t)nf, sizeof(Cand), cmp_cand);
    if (haveT) {
        if (n2) info[2] = -4;
        else info[2] = tk2 ? bc + 1 : -1;
        for (b = 0; b < nf; b++) if (fin[b].key == tkey) tk3 = 1;
        info[5] = tk3;
    }
    for (b = 0; b < nf; b++) {
        int32_t kk[4];
        keys[b] = fin[b].key;
        S[b] = fin[b].s;
        kk[0] = fin[b].key >> 24; kk[1] = (fin[b].key >> 16) & 0xff; kk[2] = (fin[b].key >> 8) & 0xff; kk[3] = fin[b].key & 0xff;
        for (f = 0; f < nF; f++) {
            PState st;
            Src s;
            int j;
            for (j = 0; j < 4; j++) w[33 * f + 1 + 3 * j] = (uint8_t)(cw[33 * f + 1 + 3 * j] ^ kk[j]);
            s.w = w + 33 * f; s.km = km3; s.rm = NULL;
            pinit(&st);
            prun(&st, &s);
            fs[(size_t)b * nF + f] = fscore(&st, &c[f]);
            sig[(size_t)b * nF + f] = psig(&st);
        }
    }
    *nout = nf;
    info[7] = n1; info[11] = n2k;
    free(c); free(A); free(P1); free(P2); free(w); free(tsig); free(Sall); free(H.h);
    free(kept1); free(kept2); free(fin);
    return 0;
}

/* Q2 helper: E(k0,k1) = max over all 65,536 (j2,j3) of the role score with j0 = k0, j1 = k1 fixed.
 * Returns the max in *best and its (j2<<8|j3) in *arg (ties: smaller seeded tie key). */
int eb_emax(int nF, const uint8_t *cw, const double *anchors, const int32_t *avalid, const int32_t *alag,
            const double *sigL, const double *sigB, const double *hdr, int k0, int k1, uint64_t seed,
            double *best, int32_t *arg)
{
    FCtx *c = ctx_build(nF, anchors, avalid, alag, sigL, sigB, hdr);
    PState *P = (PState *)malloc(sizeof(PState) * (size_t)nF);
    PState *Q = (PState *)malloc(sizeof(PState) * (size_t)nF);
    uint8_t *w = (uint8_t *)malloc(33 * (size_t)nF);
    uint8_t km1[33], km2[33], km3[33];
    Cand bc;
    int f, j2, j3, have = 0;
    km_base(km1); KM_SET(km1, 0); KM_SET(km1, 1);
    memcpy(km2, km1, 33); KM_SET(km2, 2);
    memcpy(km3, km2, 33); KM_SET(km3, 3);
    memcpy(w, cw, 33 * (size_t)nF);
    for (f = 0; f < nF; f++) {
        Src s;
        w[33 * f + 1] = (uint8_t)(cw[33 * f + 1] ^ k0);
        w[33 * f + 4] = (uint8_t)(cw[33 * f + 4] ^ k1);
        s.w = w + 33 * f; s.km = km1; s.rm = NULL;
        pinit(&P[f]);
        prun(&P[f], &s);
    }
    bc.s = -INFINITY; bc.tk = ~0ULL; bc.key = 0;
    for (j2 = 0; j2 < 256; j2++) {
        for (f = 0; f < nF; f++) {
            Src s;
            Q[f] = P[f];
            w[33 * f + 7] = (uint8_t)(cw[33 * f + 7] ^ j2);
            s.w = w + 33 * f; s.km = km2; s.rm = NULL;
            prun(&Q[f], &s);
        }
        for (j3 = 0; j3 < 256; j3++) {
            Cand cc;
            double sc = 0.0;
            for (f = 0; f < nF; f++) {
                PState st = Q[f];
                Src s;
                w[33 * f + 10] = (uint8_t)(cw[33 * f + 10] ^ j3);
                s.w = w + 33 * f; s.km = km3; s.rm = NULL;
                prun(&st, &s);
                sc += fscore(&st, &c[f]);
            }
            cc.s = sc; cc.key = ((uint32_t)k0 << 24) | ((uint32_t)k1 << 16) | ((uint32_t)j2 << 8) | (uint32_t)j3;
            cc.tk = splitmix(seed ^ (uint64_t)cc.key ^ 0x3000000000ULL);
            if (!have || better(&cc, &bc)) { bc = cc; have = 1; }
        }
    }
    *best = bc.s;
    *arg = (int32_t)(bc.key & 0xffff);
    free(c); free(P); free(Q); free(w);
    return 0;
}

int eb_sizeof_state(void) { return (int)sizeof(PState); }
