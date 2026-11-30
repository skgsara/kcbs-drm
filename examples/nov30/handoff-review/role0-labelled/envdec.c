/* Exact re-implementation of the EVS TS 26.443 float-reference HQ LR-MDCT envelope
 * decoder for 13.2 kbps SWB 0xF8 frames, with per-band bit-dependency horizons.
 *
 * Mirrors (work/ref/evs/src/c-code):
 *   lib_dec/hq_lr_dec.c   hq_lr_dec() :98 (hqswb_clas, 2 bits at frame bits 7-8),
 *                         band_energy_dequant() :1073, small_symbol_dec() :902,
 *                         large_symbol_dec() :960, decode_huff_8s() :940
 *   lib_dec/hq_env_dec.c  decode_envelope_indices() :17 (LOW_RATE_HQ_CORE, non-transient)
 *   lib_dec/hdecnrm.c     decode_huff_context(), hdecnrm_context(), hdecnrm_resize()
 *   lib_dec/rom_dec.c     hntable, hetable, hestable
 *   lib_com/bitstream.c   get_next_indice(), get_next_indice_1(): a read past bit 264
 *                         sets BER_detect, returns 0 and does NOT advance.
 * Only the non-transient (HQ_NORMAL, 22-band) path is decoded; a frame whose class bit
 * (frame bit 8) is 1 (HQ_TRANSIENT) is reported as status 1 and not decoded.
 *
 * Output per frame: status (0 decoded, 1 transient/not decoded), ber (overrun),
 * env_start, env_end (bit position after the envelope), cmode, lcmode,
 * bq2[22] (differential indices qbidx), dep[22] (exclusive bit index after the last bit
 * that determined qbidx[i]), h[22] (prefix max of dep: band energy k = f(bits < h[k])).
 * Energies: bq1[k] = bq0 + sum_{i<=k} bq2[i]; band_energy = L_mls(L_qint, bq1)/2^14
 * (done in Python).
 */
#include <stdint.h>
#include <string.h>

#define NBITS 264
#define BANDS 22
#define BMAX 32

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

typedef struct { const uint8_t *f; int pos; int ber; } BR;

static inline int bit_at(const uint8_t *f, int b) { return (f[b >> 3] >> (7 - (b & 7))) & 1; }

static unsigned rd(BR *s, int n)            /* get_next_indice */
{
    unsigned v = 0;
    int i;
    if (s->pos + n > NBITS) { s->ber = 1; return 0; }
    for (i = 0; i < n; i++) v = (v << 1) + bit_at(s->f, s->pos + i);
    s->pos += n;
    return v;
}

static unsigned rd1(BR *s)                  /* get_next_indice_1 (MODE1) */
{
    if (s->pos + 1 > NBITS) { s->ber = 1; return 0; }
    return bit_at(s->f, s->pos++);
}

static short huff_tab(BR *s, const short *t) /* decode_huff_context / decode_huff_8s */
{
    while (*t > 0) {
        t += (*t >> 4) + rd(s, *t & 0xf);
    }
    return (short)(-*t);
}

/* one frame; out arrays sized BMAX */
static int decode_one(const uint8_t *f, int *meta, int *bq2, int *dep, int *h)
{
    BR s = { f, 7, 0 };
    int i, k, clas, cmode, lc = -1;
    int difidx[BMAX], ddep[BMAX];
    for (i = 0; i < BMAX; i++) { bq2[i] = 0; dep[i] = 0; h[i] = 0; difidx[i] = 0; ddep[i] = 0; }
    clas = (int)rd(&s, 2);
    meta[0] = 0; meta[1] = 0; meta[2] = s.pos; meta[3] = -1; meta[4] = -1; meta[5] = -1; meta[6] = clas;
    if (clas == 1) { meta[0] = 1; return 1; }          /* HQ_TRANSIENT: not decoded */
    if (clas >= 2) { meta[0] = 2; return 2; }          /* not possible for 0xF8 (bit 7 = 0) */
    cmode = (int)rd(&s, 1);
    meta[4] = cmode;
    if (cmode == 0) {
        /* large_symbol_dec */
        int ns2mode = (int)rd(&s, 1), pos_outlyer;
        if (ns2mode == 0) {
            int n0 = (int)rd(&s, 1), n1 = (int)rd(&s, 1);
            lc = 10 + 2 * n0 + n1;
            if (n0 == 0) {
                if (n1 == 1) {
                    pos_outlyer = (int)rd(&s, 5);
                    bq2[pos_outlyer] = (int)rd(&s, 7) - 64; dep[pos_outlyer] = s.pos;
                } else pos_outlyer = -1;
                for (i = 0; i < pos_outlyer; ++i) { bq2[i] = huff_tab(&s, hestable) - 4; dep[i] = s.pos; }
                for (i = pos_outlyer + 1; i < BANDS; ++i) { bq2[i] = huff_tab(&s, hestable) - 4; dep[i] = s.pos; }
            } else {
                if (n1 == 1) {
                    pos_outlyer = (int)rd(&s, 5);
                    bq2[0] = (int)rd(&s, 7) - 64; dep[0] = s.pos;
                    bq2[pos_outlyer] = (int)rd(&s, 7) - 64; dep[pos_outlyer] = s.pos;
                } else {
                    pos_outlyer = 0;
                    bq2[0] = (int)rd(&s, 7) - 64; dep[0] = s.pos;
                }
                for (i = 1; i < pos_outlyer; ++i) { bq2[i] = huff_tab(&s, hestable) - 4; dep[i] = s.pos; }
                for (i = pos_outlyer + 1; i < BANDS; ++i) { bq2[i] = huff_tab(&s, hestable) - 4; dep[i] = s.pos; }
            }
        } else {
            int shift = (int)rd(&s, 3);
            lc = 20 + shift;
            for (i = 0; i < BANDS; ++i) { bq2[i] = (huff_tab(&s, hestable) - 4) << shift; dep[i] = s.pos; }
            for (i = 0; i < BANDS; ++i) {
                bq2[i] += (int)rd(&s, shift);
                if (shift > 0) dep[i] = s.pos;
            }
        }
    } else {
        /* small_symbol_dec -> decode_envelope_indices(LOW_RATE_HQ_CORE, non-transient) */
        lc = (int)rd(&s, 1);
        difidx[0] = (int)rd(&s, 5); ddep[0] = s.pos;
        if (lc == 0) {
            /* hdecnrm_context */
            int prevj = difidx[0] + 3;   /* OFFSET_NORM */
            for (i = 1; i < BANDS; i++) {
                if (prevj > 17) { difidx[i] = 31 - huff_tab(&s, hntable); }
                else if (prevj < 13) { difidx[i] = huff_tab(&s, hntable); }
                else { difidx[i] = huff_tab(&s, hetable); }
                ddep[i] = s.pos;
                prevj = difidx[i];
            }
        } else {
            /* hdecnrm_resize */
            for (i = 1; i < BANDS; i++) {
                int j, kk = 0, temp;
                for (j = 0; j < 11; j++) { if (rd1(&s)) kk++; else break; }
                if (kk == 11) temp = 25;
                else if (kk == 10) temp = 5;
                else if (kk == 9) temp = 6;
                else { if (rd1(&s)) temp = 16 + kk; else temp = 15 - kk; }
                difidx[i] = temp; ddep[i] = s.pos;
            }
            for (i = 2; i < BANDS; i++) {
                if (difidx[i-1] > 17) { int d = difidx[i-1] - 17; difidx[i] -= (d < 3 ? d : 3); }
                if (difidx[i-1] < 13) { int d = difidx[i-1] - 13; difidx[i] -= (d > -3 ? d : -3); }
                if (ddep[i-1] > ddep[i]) ddep[i] = ddep[i-1];
            }
        }
        meta[5] = s.pos;   /* end of MSB section */
        for (i = 0; i < BANDS; ++i) {
            int lsb = (int)rd(&s, 1);
            difidx[i] = (difidx[i] << 1) | lsb;
            ddep[i] = s.pos;
        }
        for (i = 1; i < BANDS; ++i) bq2[i] = difidx[i] - 32;   /* DE_OFFSET1 */
        bq2[0] = difidx[0] - 46;                               /* DE_OFFSET0 */
        for (i = 0; i < BANDS; ++i) dep[i] = ddep[i];
    }
    meta[3] = s.pos;       /* env_end */
    meta[1] = s.ber;
    meta[7] = lc;
    k = 0;
    for (i = 0; i < BANDS; i++) { if (dep[i] > k) k = dep[i]; h[i] = k; }
    return 0;
}

/* frames (n, 33) uint8; meta (n, 8) int32; bq2/dep/h (n, 22) int32 */
void envdec_batch(const uint8_t *frames, int n, int *meta, int *bq2, int *dep, int *h)
{
    int t, i;
    int b[BMAX], d[BMAX], hh[BMAX];
    for (t = 0; t < n; t++) {
        decode_one(frames + 33 * t, meta + 8 * t, b, d, hh);
        for (i = 0; i < BANDS; i++) {
            bq2[BANDS * t + i] = b[i]; dep[BANDS * t + i] = d[i]; h[BANDS * t + i] = hh[i];
        }
    }
}
