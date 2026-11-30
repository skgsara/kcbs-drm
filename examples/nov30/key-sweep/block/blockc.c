/* Batch ECB for the ciphers not available in the Python libraries: TEA, XTEA, GOST 28147-89 / Magma, Kuznyechik.
 * Built as a shared library and driven from prims.py through ctypes. Every function here is KAT-checked by kat.py.
 *
 *   *_ecb     one key, n blocks
 *   *_ecb_mk  nk keys, m blocks per key (key i processes blocks i*m .. i*m+m-1): for key = f(counter) sweeps
 *
 * be = 1: words are read big-endian from bytes (Crypto++/Botan TEA, RFC 8891 Magma); be = 0: little-endian
 * (x86 cast of a byte array; classic GOST 28147-89 as in libgcrypt / gost-engine).
 */
#include <stdint.h>
#include <stddef.h>
#include <string.h>

static inline uint32_t ld(const uint8_t *p, int be) {
    return be ? ((uint32_t)p[0] << 24 | (uint32_t)p[1] << 16 | (uint32_t)p[2] << 8 | p[3])
              : ((uint32_t)p[3] << 24 | (uint32_t)p[2] << 16 | (uint32_t)p[1] << 8 | p[0]);
}
static inline void st(uint8_t *p, uint32_t v, int be) {
    if (be) { p[0] = v >> 24; p[1] = v >> 16; p[2] = v >> 8; p[3] = v; }
    else    { p[3] = v >> 24; p[2] = v >> 16; p[1] = v >> 8; p[0] = v; }
}

/* ------------------------------------------------------------------ TEA (Wheeler & Needham 1994) */
static void tea_block(const uint32_t k[4], const uint8_t *in, uint8_t *out, int dec, int be, int rounds) {
    uint32_t v0 = ld(in, be), v1 = ld(in + 4, be), delta = 0x9E3779B9u, sum;
    if (!dec) {
        sum = 0;
        for (int i = 0; i < rounds; i++) {
            sum += delta;
            v0 += ((v1 << 4) + k[0]) ^ (v1 + sum) ^ ((v1 >> 5) + k[1]);
            v1 += ((v0 << 4) + k[2]) ^ (v0 + sum) ^ ((v0 >> 5) + k[3]);
        }
    } else {
        sum = delta * (uint32_t)rounds;
        for (int i = 0; i < rounds; i++) {
            v1 -= ((v0 << 4) + k[2]) ^ (v0 + sum) ^ ((v0 >> 5) + k[3]);
            v0 -= ((v1 << 4) + k[0]) ^ (v1 + sum) ^ ((v1 >> 5) + k[1]);
            sum -= delta;
        }
    }
    st(out, v0, be); st(out + 4, v1, be);
}
void tea_ecb(const uint8_t *key, const uint8_t *in, uint8_t *out, size_t n, int dec, int be, int rounds) {
    uint32_t k[4]; for (int i = 0; i < 4; i++) k[i] = ld(key + 4 * i, be);
    for (size_t b = 0; b < n; b++) tea_block(k, in + 8 * b, out + 8 * b, dec, be, rounds);
}
void tea_ecb_mk(const uint8_t *keys, const uint8_t *in, uint8_t *out, size_t nk, size_t m, int dec, int be, int rounds) {
    for (size_t i = 0; i < nk; i++) tea_ecb(keys + 16 * i, in + 8 * m * i, out + 8 * m * i, m, dec, be, rounds);
}

/* ------------------------------------------------------------------ XTEA (Needham & Wheeler 1997) */
static void xtea_block(const uint32_t k[4], const uint8_t *in, uint8_t *out, int dec, int be, int rounds) {
    uint32_t v0 = ld(in, be), v1 = ld(in + 4, be), delta = 0x9E3779B9u, sum;
    if (!dec) {
        sum = 0;
        for (int i = 0; i < rounds; i++) {
            v0 += (((v1 << 4) ^ (v1 >> 5)) + v1) ^ (sum + k[sum & 3]);
            sum += delta;
            v1 += (((v0 << 4) ^ (v0 >> 5)) + v0) ^ (sum + k[(sum >> 11) & 3]);
        }
    } else {
        sum = delta * (uint32_t)rounds;
        for (int i = 0; i < rounds; i++) {
            v1 -= (((v0 << 4) ^ (v0 >> 5)) + v0) ^ (sum + k[(sum >> 11) & 3]);
            sum -= delta;
            v0 -= (((v1 << 4) ^ (v1 >> 5)) + v1) ^ (sum + k[sum & 3]);
        }
    }
    st(out, v0, be); st(out + 4, v1, be);
}
void xtea_ecb(const uint8_t *key, const uint8_t *in, uint8_t *out, size_t n, int dec, int be, int rounds) {
    uint32_t k[4]; for (int i = 0; i < 4; i++) k[i] = ld(key + 4 * i, be);
    for (size_t b = 0; b < n; b++) xtea_block(k, in + 8 * b, out + 8 * b, dec, be, rounds);
}
void xtea_ecb_mk(const uint8_t *keys, const uint8_t *in, uint8_t *out, size_t nk, size_t m, int dec, int be, int rounds) {
    for (size_t i = 0; i < nk; i++) xtea_ecb(keys + 16 * i, in + 8 * m * i, out + 8 * m * i, m, dec, be, rounds);
}

/* ------------------------------------------------------------------ GOST 28147-89 / Magma
 * sbox: 8 rows of 16 nibbles, row j substitutes bits 4j..4j+3 (K1 = row 0 = lowest nibble).
 * be = 0: classic layout (key words and block halves little-endian, n1 = bytes 0..3, output n2||n1).
 * be = 1: RFC 8891 Magma layout (big-endian words; a1 = bytes 0..3, a0 = bytes 4..7, a0 enters the first round). */
static inline uint32_t gost_f(const uint8_t sb[8][16], uint32_t x) {
    uint32_t y = 0;
    for (int j = 0; j < 8; j++) y |= (uint32_t)sb[j][(x >> (4 * j)) & 15] << (4 * j);
    return (y << 11) | (y >> 21);
}
static void gost_block(const uint32_t K[8], const uint8_t sb[8][16], const uint8_t *in, uint8_t *out, int dec, int be) {
    uint32_t n1, n2;
    if (be) { n1 = ld(in + 4, 1); n2 = ld(in, 1); } else { n1 = ld(in, 0); n2 = ld(in + 4, 0); }
    for (int r = 0; r < 32; r++) {
        int idx = dec ? (r < 8 ? r : 7 - (r & 7)) : (r < 24 ? (r & 7) : 7 - (r & 7));
        if ((r & 1) == 0) n2 ^= gost_f(sb, n1 + K[idx]);
        else              n1 ^= gost_f(sb, n2 + K[idx]);
    }
    if (be) { st(out, n1, 1); st(out + 4, n2, 1); } else { st(out, n2, 0); st(out + 4, n1, 0); }
}
void gost_ecb(const uint8_t *key, const uint8_t *sbox, const uint8_t *in, uint8_t *out, size_t n, int dec, int be) {
    uint32_t K[8]; for (int i = 0; i < 8; i++) K[i] = ld(key + 4 * i, be);
    const uint8_t (*sb)[16] = (const uint8_t (*)[16])sbox;
    for (size_t b = 0; b < n; b++) gost_block(K, sb, in + 8 * b, out + 8 * b, dec, be);
}
void gost_ecb_mk(const uint8_t *keys, const uint8_t *sbox, const uint8_t *in, uint8_t *out, size_t nk, size_t m, int dec, int be) {
    for (size_t i = 0; i < nk; i++) gost_ecb(keys + 32 * i, sbox, in + 8 * m * i, out + 8 * m * i, m, dec, be);
}

/* ------------------------------------------------------------------ Kuznyechik (GOST R 34.12-2015, RFC 7801)
 * Byte arrays are in the RFC's written order: byte 0 = a_15 (most significant). */
static uint8_t PI[256], PI_INV[256];
static uint8_t LS_T[16][256][16], IL_T[16][256][16];
static uint8_t KUZ_C[32][16];
static const uint8_t LVEC[16] = {148, 32, 133, 16, 194, 192, 1, 251, 1, 192, 194, 16, 133, 32, 148, 1};

static uint8_t gmul(uint8_t a, uint8_t b) {
    uint8_t p = 0;
    while (b) { if (b & 1) p ^= a; a = (a & 0x80) ? (uint8_t)((a << 1) ^ 0xC3) : (uint8_t)(a << 1); b >>= 1; }
    return p;  /* modulus x^8 + x^7 + x^6 + x + 1 (0x1C3) */
}
static void kuz_R(uint8_t *s) {
    uint8_t l = 0;
    for (int i = 0; i < 16; i++) l ^= gmul(s[i], LVEC[i]);
    memmove(s + 1, s, 15); s[0] = l;
}
static void kuz_Rinv(uint8_t *s) {
    uint8_t a0 = s[0];
    memmove(s, s + 1, 15);
    uint8_t l = a0;  /* s now holds a_14..a_0 shifted: recover a_0 */
    s[15] = 0;
    uint8_t acc = 0;
    for (int i = 0; i < 15; i++) acc ^= gmul(s[i], LVEC[i]);
    /* l = sum_{i<15} LVEC[i]*s'[i] + 1*a_0  ->  a_0 = l ^ acc (LVEC[15] = 1) */
    s[15] = l ^ acc;
}
static void kuz_L(uint8_t *s) { for (int i = 0; i < 16; i++) kuz_R(s); }
static void kuz_Linv(uint8_t *s) { for (int i = 0; i < 16; i++) kuz_Rinv(s); }

void kuz_init(const uint8_t *pi) {
    memcpy(PI, pi, 256);
    for (int i = 0; i < 256; i++) PI_INV[PI[i]] = (uint8_t)i;
    for (int pos = 0; pos < 16; pos++)
        for (int b = 0; b < 256; b++) {
            uint8_t s[16] = {0};
            s[pos] = PI[b]; kuz_L(s); memcpy(LS_T[pos][b], s, 16);
            uint8_t t[16] = {0};
            t[pos] = (uint8_t)b; kuz_Linv(t); memcpy(IL_T[pos][b], t, 16);
        }
    for (int i = 0; i < 32; i++) {
        uint8_t s[16] = {0}; s[15] = (uint8_t)(i + 1); kuz_L(s); memcpy(KUZ_C[i], s, 16);
    }
}
static inline void kuz_LSX(const uint8_t *k, const uint8_t *a, uint8_t *o) {
    uint64_t r0 = 0, r1 = 0;
    for (int pos = 0; pos < 16; pos++) {
        const uint8_t *t = LS_T[pos][a[pos] ^ k[pos]];
        uint64_t t0, t1; memcpy(&t0, t, 8); memcpy(&t1, t + 8, 8);
        r0 ^= t0; r1 ^= t1;
    }
    memcpy(o, &r0, 8); memcpy(o + 8, &r1, 8);
}
static void kuz_schedule(const uint8_t *key, uint8_t rk[10][16]) {
    uint8_t a1[16], a0[16], t[16];
    memcpy(a1, key, 16); memcpy(a0, key + 16, 16);
    memcpy(rk[0], a1, 16); memcpy(rk[1], a0, 16);
    for (int i = 0; i < 4; i++) {
        for (int j = 0; j < 8; j++) {
            kuz_LSX(KUZ_C[8 * i + j], a1, t);
            for (int q = 0; q < 16; q++) t[q] ^= a0[q];
            memcpy(a0, a1, 16); memcpy(a1, t, 16);
        }
        memcpy(rk[2 + 2 * i], a1, 16); memcpy(rk[3 + 2 * i], a0, 16);
    }
}
static void kuz_block(uint8_t rk[10][16], const uint8_t *in, uint8_t *out, int dec) {
    uint8_t x[16], t[16];
    memcpy(x, in, 16);
    if (!dec) {
        for (int i = 0; i < 9; i++) { kuz_LSX(rk[i], x, t); memcpy(x, t, 16); }
        for (int q = 0; q < 16; q++) out[q] = x[q] ^ rk[9][q];
    } else {
        for (int q = 0; q < 16; q++) x[q] ^= rk[9][q];
        for (int i = 8; i >= 0; i--) {
            uint64_t r0 = 0, r1 = 0;
            for (int pos = 0; pos < 16; pos++) {
                const uint8_t *tt = IL_T[pos][x[pos]];
                uint64_t t0, t1; memcpy(&t0, tt, 8); memcpy(&t1, tt + 8, 8);
                r0 ^= t0; r1 ^= t1;
            }
            memcpy(t, &r0, 8); memcpy(t + 8, &r1, 8);
            for (int q = 0; q < 16; q++) x[q] = PI_INV[t[q]] ^ rk[i][q];
        }
        memcpy(out, x, 16);
    }
}
void kuz_ecb(const uint8_t *key, const uint8_t *in, uint8_t *out, size_t n, int dec) {
    uint8_t rk[10][16]; kuz_schedule(key, rk);
    for (size_t b = 0; b < n; b++) kuz_block(rk, in + 16 * b, out + 16 * b, dec);
}
void kuz_ecb_mk(const uint8_t *keys, const uint8_t *in, uint8_t *out, size_t nk, size_t m, int dec) {
    for (size_t i = 0; i < nk; i++) kuz_ecb(keys + 32 * i, in + 16 * m * i, out + 16 * m * i, m, dec);
}

/* ------------------------------------------------------------------ RC4 (KAT: RFC 6229)
 * n keys of equal length klen; out[i][j][0..15] = keystream[offs[j] .. offs[j]+15] of key i. */
void rc4_extract(const uint8_t *keys, int klen, size_t n, const int *offs, int noffs, uint8_t *out) {
    int maxo = 0; for (int j = 0; j < noffs; j++) if (offs[j] > maxo) maxo = offs[j];
    int len = maxo + 16;
    uint8_t *ks = (uint8_t *)__builtin_alloca(len);
    for (size_t i = 0; i < n; i++) {
        const uint8_t *k = keys + (size_t)klen * i;
        uint8_t S[256]; for (int a = 0; a < 256; a++) S[a] = (uint8_t)a;
        uint8_t j = 0;
        for (int a = 0; a < 256; a++) { j = (uint8_t)(j + S[a] + k[a % klen]); uint8_t t = S[a]; S[a] = S[j]; S[j] = t; }
        uint8_t x = 0, y = 0;
        for (int p = 0; p < len; p++) {
            x++; y = (uint8_t)(y + S[x]); uint8_t t = S[x]; S[x] = S[y]; S[y] = t;
            ks[p] = S[(uint8_t)(S[x] + S[y])];
        }
        for (int q = 0; q < noffs; q++) memcpy(out + ((size_t)i * noffs + q) * 16, ks + offs[q], 16);
    }
}

/* ------------------------------------------------------------------ batch scoring (replica of match.score counts)
 * P: H x N x 16 predictions, T: N x 16 truth. Per hypothesis: exact16 rows, sum of per-position equality,
 * max over the full 16x16 equality matrix (diagonal = byte_equal, off-diagonal = perm_equal) and the max bin of
 * pred^true and (true-pred) mod 256 over all positions. Checked against match.score in common.check_equivalence. */
void score_batch(const uint8_t *P, const uint8_t *T, size_t H, size_t N,
                 int32_t *exact, int32_t *maxeq, int32_t *maxconst, int32_t *betotal) {
    static int32_t xh[16][256], ah[16][256];
    for (size_t h = 0; h < H; h++) {
        int32_t perm[16][16]; memset(perm, 0, sizeof perm); memset(xh, 0, sizeof xh); memset(ah, 0, sizeof ah);
        int32_t ex = 0;
        const uint8_t *ph = P + h * N * 16;
        for (size_t n = 0; n < N; n++) {
            const uint8_t *p = ph + n * 16, *t = T + n * 16;
            int all = 1;
            for (int i = 0; i < 16; i++) {
                uint8_t v = p[i];
                xh[i][v ^ t[i]]++; ah[i][(uint8_t)(t[i] - v)]++;
                all &= (v == t[i]);
                for (int j = 0; j < 16; j++) perm[i][j] += (v == t[j]);
            }
            ex += all;
        }
        int32_t me = 0, mc = 0, bt = 0;
        for (int i = 0; i < 16; i++) {
            bt += perm[i][i];
            for (int j = 0; j < 16; j++) if (perm[i][j] > me) me = perm[i][j];
            for (int b = 0; b < 256; b++) { if (xh[i][b] > mc) mc = xh[i][b]; if (ah[i][b] > mc) mc = ah[i][b]; }
        }
        exact[h] = ex; maxeq[h] = me; maxconst[h] = mc; betotal[h] = bt;
    }
}
