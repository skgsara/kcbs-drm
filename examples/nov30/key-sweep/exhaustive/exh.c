/* exh.c -- exhaustive 32-bit integer keys for AES-128 (AES-NI) and SM4 (table-based, GB/T 32907-2016).
 *
 * For every index i in [LO, HI) the key K(i) is built by the chosen key set (i written big-endian; reading the same
 * key bytes little-endian is the same key set with k = bswap32(i), so one pass covers both byte orders). For every
 * target block y_t the program computes
 *     X = D_K(y_t)      (hypothesis ks = E_K(pt)  <=>  pt = D_K(ks))      reported as dir E
 *     Z = E_K(y_t)      (hypothesis ks = D_K(pt)  <=>  pt = E_K(ks))      reported as dir D
 * Both ciphers are permutations for a fixed key, so this is exactly equivalent to computing E_K(pt) and D_K(pt) for
 * every plaintext form and comparing with ks, at 2 block operations per key and target instead of 2 x (forms).
 * Tests on X and Z (exact, SIMD over the whole block):
 *   STRUCT  >= ZT bytes equal to 0x00, or >= ZT bytes equal to 0xFF. Every counter plaintext form has >= 12 zero
 *           bytes, so this is a necessary condition for all of them; the slow path then compares the block exactly
 *           with the 8 counter forms of the target's own counter (HIT) and of its deranged counter (NEG).
 *   CONSIST for a pair of targets (keys of two consecutive groups): >= ZT equal bytes between their X (or Z) blocks,
 *           i.e. pt = N xor f(c) for an unknown fixed 128-bit N, with f changing <= 16-ZT bytes between the groups.
 *   PPT     exact equality with a planted plaintext (full-range positive control at no cost).
 *
 *   exh run aes|sm4 KEYSET LO HI NTHREADS SPEC...
 *        SPEC: T:label:kshex:c:cder     target block with its counter and deranged counter (decimal)
 *              C:i:j                    consistency pair (target indices)
 *              P:label:t:E|D:pthex      planted plaintext on target t
 *   exh kat aes|sm4 KEYHEX BLOCKHEX      -> "E=<hex> D=<hex>" via the batch code path, all lanes checked
 *   exh katfile aes|sm4 FILE             -> one "E D" line per "KEYHEX BLOCKHEX" input line
 *   exh rk aes|sm4 KEYHEX                -> round keys (AES: 11 x 16 bytes; SM4: 32 words)
 *   exh iter aes|sm4 KEYHEX BLOCKHEX N   -> N-fold encryption (GB/T 32907-2016 example 2)
 *   exh key KEYSET I                     -> key bytes for index I
 *
 * gcc -O3 -march=native -pthread exh.c -I<dir of sm4_sbox.h> -o exh
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <pthread.h>
#include <time.h>
#include <immintrin.h>
#include "sm4_sbox.h"

#define MAXT 10
#define MAXC 4
#define MAXP 8
#define ZT 9
#define CHUNK (1u << 20)
#define ANB 8          /* AES lanes per batch */
#define SNB 4          /* SM4 lanes per batch */

/* ------------------------------------------------------------------ key sets */
enum { KS_O0, KS_O4, KS_O8, KS_O12, KS_R4, KS_HEXL, KS_HEXU, KS_HEXL2, KS_HEXU2, KS_RAW, KS_N };
static const char *KSNAME[KS_N] = {"o0", "o4", "o8", "o12", "r4", "hexl", "hexu", "hexl2", "hexu2", "raw"};
static uint8_t (*RAWKEYS)[16];
static const char HEXL[] = "0123456789abcdef", HEXU[] = "0123456789ABCDEF";

static inline void make_key(int ks, uint64_t idx, uint8_t k[16]) {
    uint32_t i = (uint32_t)idx;
    uint8_t b[4] = {(uint8_t)(i >> 24), (uint8_t)(i >> 16), (uint8_t)(i >> 8), (uint8_t)i};
    memset(k, 0, 16);
    switch (ks) {
    case KS_O0: case KS_O4: case KS_O8: case KS_O12: memcpy(k + 4 * ks, b, 4); break;
    case KS_R4: for (int j = 0; j < 4; j++) memcpy(k + 4 * j, b, 4); break;
    case KS_HEXL: case KS_HEXL2: case KS_HEXU: case KS_HEXU2: {
        const char *H = (ks == KS_HEXL || ks == KS_HEXL2) ? HEXL : HEXU;
        for (int n = 0; n < 8; n++) k[n] = (uint8_t)H[(i >> (28 - 4 * n)) & 15];
        if (ks == KS_HEXL2 || ks == KS_HEXU2) memcpy(k + 8, k, 8);
        break;
    }
    case KS_RAW: memcpy(k, RAWKEYS[idx], 16); break;
    }
}

/* ------------------------------------------------------------------ targets and reporting */
typedef struct { char label[40]; uint8_t y[16]; uint32_t c, cder; __m128i yv; uint32_t w[4]; } target_t;
typedef struct { int i, j; } cons_t;
typedef struct { char label[40]; int t; int dir; __m128i pt; } ppt_t;   /* dir 0 = E (uses X), 1 = D (uses Z) */
static target_t TG[MAXT]; static int NT;
static cons_t CP[MAXC]; static int NC;
static ppt_t PP[MAXP]; static int NP;
static int g_cipher, g_keyset, g_quiet;
static __m128i *g_dump;          /* KAT hook: [idx][t][2] */
static pthread_mutex_t g_mu = PTHREAD_MUTEX_INITIALIZER;
static const char *CNAME[2] = {"aes", "sm4"};
static const char *FORMNAME[8] = {"be0", "be4", "be8", "be12", "le0", "le4", "le8", "le12"};

static void hexs(const uint8_t *p, int n, char *out) { for (int i = 0; i < n; i++) sprintf(out + 2 * i, "%02x", p[i]); }
static void form_block(uint32_t v, int f, uint8_t out[16]) {
    memset(out, 0, 16);
    int off = 4 * (f & 3);
    if (f < 4) { out[off] = v >> 24; out[off + 1] = v >> 16; out[off + 2] = v >> 8; out[off + 3] = v; }
    else { out[off] = v; out[off + 1] = v >> 8; out[off + 2] = v >> 16; out[off + 3] = v >> 24; }
}
static void slow_struct(uint64_t idx, int t, int dir, __m128i v) {
    if (g_quiet) return;
    uint8_t b[16], key[16], f[16]; char hb[33], hk[33];
    _mm_storeu_si128((__m128i *)b, v); make_key(g_keyset, idx, key); hexs(b, 16, hb); hexs(key, 16, hk);
    int z = 0, o = 0; for (int i = 0; i < 16; i++) { z += b[i] == 0; o += b[i] == 255; }
    pthread_mutex_lock(&g_mu);
    printf("STRUCT %s %s %llu %s %s %c %s zeros=%d ffs=%d\n", CNAME[g_cipher], KSNAME[g_keyset], (unsigned long long)idx,
           hk, TG[t].label, "ED"[dir], hb, z, o);
    for (int fm = 0; fm < 8; fm++) {
        form_block(TG[t].c, fm, f);
        if (!memcmp(f, b, 16)) printf("HIT %s %s %llu %s %s %c %s\n", CNAME[g_cipher], KSNAME[g_keyset],
                                      (unsigned long long)idx, hk, TG[t].label, "ED"[dir], FORMNAME[fm]);
        form_block(TG[t].cder, fm, f);
        if (!memcmp(f, b, 16)) printf("NEG %s %s %llu %s %s %c %s\n", CNAME[g_cipher], KSNAME[g_keyset],
                                      (unsigned long long)idx, hk, TG[t].label, "ED"[dir], FORMNAME[fm]);
    }
    fflush(stdout);
    pthread_mutex_unlock(&g_mu);
}
static void slow_consist(uint64_t idx, int c, int dir, __m128i a, __m128i b2, int eq) {
    if (g_quiet) return;
    uint8_t x[16], y[16], key[16]; char hx[33], hy[33], hk[33];
    _mm_storeu_si128((__m128i *)x, a); _mm_storeu_si128((__m128i *)y, b2); make_key(g_keyset, idx, key);
    hexs(x, 16, hx); hexs(y, 16, hy); hexs(key, 16, hk);
    pthread_mutex_lock(&g_mu);
    printf("CONSIST %s %s %llu %s %s %s %c %s %s eq=%d\n", CNAME[g_cipher], KSNAME[g_keyset], (unsigned long long)idx, hk,
           TG[CP[c].i].label, TG[CP[c].j].label, "ED"[dir], hx, hy, eq);
    fflush(stdout);
    pthread_mutex_unlock(&g_mu);
}
static void slow_ppt(uint64_t idx, int p) {
    if (g_quiet) return;
    uint8_t key[16]; char hk[33]; make_key(g_keyset, idx, key); hexs(key, 16, hk);
    pthread_mutex_lock(&g_mu);
    printf("PPT %s %s %llu %s %s %c\n", CNAME[g_cipher], KSNAME[g_keyset], (unsigned long long)idx, hk, PP[p].label,
           "ED"[PP[p].dir]);
    fflush(stdout);
    pthread_mutex_unlock(&g_mu);
}

static inline int popc(uint32_t m) { return __builtin_popcount(m); }
static inline uint32_t eqmask(__m128i a, __m128i b) { return (uint32_t)_mm_movemask_epi8(_mm_cmpeq_epi8(a, b)); }

/* near-miss tracking: per thread, the largest zero/0xFF byte count per (target, dir) and the largest equal-byte
 * count per (consistency pair, dir), with the first key index that reached it; merged after the run */
static __thread int t_maxs[MAXT][2], t_maxc[MAXC][2];
static __thread uint64_t t_args[MAXT][2], t_argc[MAXC][2];
static int g_maxs[MAXT][2], g_maxc[MAXC][2];
static uint64_t g_args[MAXT][2], g_argc[MAXC][2];

/* X[t] = D_K(y_t), Z[t] = E_K(y_t) for one key */
static inline void check_lane(uint64_t idx, const __m128i *X, const __m128i *Z) {
    const __m128i zero = _mm_setzero_si128(), ones = _mm_set1_epi8(-1);
    for (int t = 0; t < NT; t++) {
        int a = popc(eqmask(X[t], zero)), a1 = popc(eqmask(X[t], ones));
        int b = popc(eqmask(Z[t], zero)), b1 = popc(eqmask(Z[t], ones));
        a = a > a1 ? a : a1; b = b > b1 ? b : b1;
        if (__builtin_expect(a > t_maxs[t][0], 0)) { t_maxs[t][0] = a; t_args[t][0] = idx; }
        if (__builtin_expect(b > t_maxs[t][1], 0)) { t_maxs[t][1] = b; t_args[t][1] = idx; }
        if (__builtin_expect(a >= ZT, 0)) slow_struct(idx, t, 0, X[t]);
        if (__builtin_expect(b >= ZT, 0)) slow_struct(idx, t, 1, Z[t]);
    }
    for (int c = 0; c < NC; c++) {
        int e = popc(eqmask(X[CP[c].i], X[CP[c].j])), f = popc(eqmask(Z[CP[c].i], Z[CP[c].j]));
        if (__builtin_expect(e > t_maxc[c][0], 0)) { t_maxc[c][0] = e; t_argc[c][0] = idx; }
        if (__builtin_expect(f > t_maxc[c][1], 0)) { t_maxc[c][1] = f; t_argc[c][1] = idx; }
        if (__builtin_expect(e >= ZT, 0)) slow_consist(idx, c, 0, X[CP[c].i], X[CP[c].j], e);
        if (__builtin_expect(f >= ZT, 0)) slow_consist(idx, c, 1, Z[CP[c].i], Z[CP[c].j], f);
    }
    for (int p = 0; p < NP; p++) {
        __m128i v = PP[p].dir ? Z[PP[p].t] : X[PP[p].t];
        if (__builtin_expect(eqmask(v, PP[p].pt) == 0xFFFF, 0)) slow_ppt(idx, p);
    }
}

/* ------------------------------------------------------------------ AES-128 with AES-NI */
static inline __m128i aes_next(__m128i k, __m128i rcon) {
    const __m128i rot = _mm_set_epi8(12, 15, 14, 13, 12, 15, 14, 13, 12, 15, 14, 13, 12, 15, 14, 13);
    __m128i t = _mm_aesenclast_si128(_mm_shuffle_epi8(k, rot), rcon);   /* SubWord(RotWord(w3)) ^ Rcon in every column */
    k = _mm_xor_si128(k, _mm_slli_si128(k, 4));
    k = _mm_xor_si128(k, _mm_slli_si128(k, 8));
    return _mm_xor_si128(k, t);
}
static const uint8_t RCON[11] = {0, 0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1b, 0x36};
static inline void aes_schedule(const uint8_t key[16], __m128i rk[11]) {
    rk[0] = _mm_loadu_si128((const __m128i *)key);
    for (int r = 1; r <= 10; r++) rk[r] = aes_next(rk[r - 1], _mm_set1_epi32(RCON[r]));
}
static void aes_batch(uint64_t i0) {
    __m128i rk[11][ANB], dk[11][ANB], X[ANB][MAXT], Z[ANB][MAXT];
    uint8_t kb[ANB][16];
    for (int b = 0; b < ANB; b++) { make_key(g_keyset, i0 + b, kb[b]); rk[0][b] = _mm_loadu_si128((const __m128i *)kb[b]); }
    for (int r = 1; r <= 10; r++) {
        const __m128i rc = _mm_set1_epi32(RCON[r]);
        for (int b = 0; b < ANB; b++) rk[r][b] = aes_next(rk[r - 1][b], rc);
    }
    for (int b = 0; b < ANB; b++) {
        dk[0][b] = rk[10][b]; dk[10][b] = rk[0][b];
        for (int r = 1; r <= 9; r++) dk[r][b] = _mm_aesimc_si128(rk[10 - r][b]);
    }
    for (int t = 0; t < NT; t++) {
        __m128i x[ANB], z[ANB];
        for (int b = 0; b < ANB; b++) { x[b] = _mm_xor_si128(TG[t].yv, dk[0][b]); z[b] = _mm_xor_si128(TG[t].yv, rk[0][b]); }
        for (int r = 1; r <= 9; r++)
            for (int b = 0; b < ANB; b++) { x[b] = _mm_aesdec_si128(x[b], dk[r][b]); z[b] = _mm_aesenc_si128(z[b], rk[r][b]); }
        for (int b = 0; b < ANB; b++) { X[b][t] = _mm_aesdeclast_si128(x[b], dk[10][b]); Z[b][t] = _mm_aesenclast_si128(z[b], rk[10][b]); }
    }
    for (int b = 0; b < ANB; b++) {
        check_lane(i0 + b, X[b], Z[b]);
        if (__builtin_expect(g_dump != NULL, 0))
            for (int t = 0; t < NT; t++) { g_dump[((i0 + b) * MAXT + t) * 2] = Z[b][t]; g_dump[((i0 + b) * MAXT + t) * 2 + 1] = X[b][t]; }
    }
}

/* ------------------------------------------------------------------ SM4, table-based */
static const uint32_t FK[4] = {0xa3b1bac6, 0x56aa3350, 0x677d9197, 0xb27022dc};
static uint32_t CK[32], TE[4][256], TK[4][256];
static inline uint32_t rol32(uint32_t x, int n) { return (x << n) | (x >> (32 - n)); }
static void sm4_init(void) {
    for (int i = 0; i < 32; i++) {
        uint32_t v = 0;
        for (int j = 0; j < 4; j++) v = (v << 8) | (uint32_t)(((4 * i + j) * 7) & 0xff);
        CK[i] = v;
    }
    for (int j = 0; j < 4; j++)
        for (int b = 0; b < 256; b++) {
            uint32_t B = (uint32_t)SM4_SBOX[b] << (24 - 8 * j);
            TE[j][b] = B ^ rol32(B, 2) ^ rol32(B, 10) ^ rol32(B, 18) ^ rol32(B, 24);
            TK[j][b] = B ^ rol32(B, 13) ^ rol32(B, 23);
        }
}
#define TT(T, x) (T[0][(x) >> 24] ^ T[1][((x) >> 16) & 255] ^ T[2][((x) >> 8) & 255] ^ T[3][(x) & 255])
static inline uint32_t ld32be(const uint8_t *p) { return (uint32_t)p[0] << 24 | (uint32_t)p[1] << 16 | (uint32_t)p[2] << 8 | p[3]; }
static inline void sm4_schedule(const uint8_t key[16], uint32_t rk[32]) {
    uint32_t k0 = ld32be(key) ^ FK[0], k1 = ld32be(key + 4) ^ FK[1], k2 = ld32be(key + 8) ^ FK[2], k3 = ld32be(key + 12) ^ FK[3];
    for (int r = 0; r < 32; r += 4) {
        uint32_t x;
        x = k1 ^ k2 ^ k3 ^ CK[r];     k0 ^= TT(TK, x); rk[r] = k0;
        x = k2 ^ k3 ^ k0 ^ CK[r + 1]; k1 ^= TT(TK, x); rk[r + 1] = k1;
        x = k3 ^ k0 ^ k1 ^ CK[r + 2]; k2 ^= TT(TK, x); rk[r + 2] = k2;
        x = k0 ^ k1 ^ k2 ^ CK[r + 3]; k3 ^= TT(TK, x); rk[r + 3] = k3;
    }
}
static inline __m128i sm4_out(uint32_t x0, uint32_t x1, uint32_t x2, uint32_t x3) {
    /* output words (X35, X34, X33, X32) = (x3, x2, x1, x0), each big-endian */
    return _mm_set_epi32((int)__builtin_bswap32(x0), (int)__builtin_bswap32(x1), (int)__builtin_bswap32(x2), (int)__builtin_bswap32(x3));
}
static void sm4_batch(uint64_t i0) {
    uint32_t rk[SNB][32];
    __m128i X[SNB][MAXT], Z[SNB][MAXT];
    {
        uint32_t k0[SNB], k1[SNB], k2[SNB], k3[SNB];
        for (int b = 0; b < SNB; b++) {
            uint8_t kb[16]; make_key(g_keyset, i0 + b, kb);
            k0[b] = ld32be(kb) ^ FK[0]; k1[b] = ld32be(kb + 4) ^ FK[1]; k2[b] = ld32be(kb + 8) ^ FK[2]; k3[b] = ld32be(kb + 12) ^ FK[3];
        }
        for (int r = 0; r < 32; r += 4) {
            for (int b = 0; b < SNB; b++) { uint32_t x = k1[b] ^ k2[b] ^ k3[b] ^ CK[r];     k0[b] ^= TT(TK, x); rk[b][r] = k0[b]; }
            for (int b = 0; b < SNB; b++) { uint32_t x = k2[b] ^ k3[b] ^ k0[b] ^ CK[r + 1]; k1[b] ^= TT(TK, x); rk[b][r + 1] = k1[b]; }
            for (int b = 0; b < SNB; b++) { uint32_t x = k3[b] ^ k0[b] ^ k1[b] ^ CK[r + 2]; k2[b] ^= TT(TK, x); rk[b][r + 2] = k2[b]; }
            for (int b = 0; b < SNB; b++) { uint32_t x = k0[b] ^ k1[b] ^ k2[b] ^ CK[r + 3]; k3[b] ^= TT(TK, x); rk[b][r + 3] = k3[b]; }
        }
    }
    for (int t = 0; t < NT; t++) {
        uint32_t e0[SNB], e1[SNB], e2[SNB], e3[SNB], d0[SNB], d1[SNB], d2[SNB], d3[SNB];
        for (int b = 0; b < SNB; b++) {
            e0[b] = d0[b] = TG[t].w[0]; e1[b] = d1[b] = TG[t].w[1]; e2[b] = d2[b] = TG[t].w[2]; e3[b] = d3[b] = TG[t].w[3];
        }
        for (int r = 0; r < 32; r += 4) {
            for (int b = 0; b < SNB; b++) {
                uint32_t x = e1[b] ^ e2[b] ^ e3[b] ^ rk[b][r], y = d1[b] ^ d2[b] ^ d3[b] ^ rk[b][31 - r];
                e0[b] ^= TT(TE, x); d0[b] ^= TT(TE, y);
            }
            for (int b = 0; b < SNB; b++) {
                uint32_t x = e2[b] ^ e3[b] ^ e0[b] ^ rk[b][r + 1], y = d2[b] ^ d3[b] ^ d0[b] ^ rk[b][30 - r];
                e1[b] ^= TT(TE, x); d1[b] ^= TT(TE, y);
            }
            for (int b = 0; b < SNB; b++) {
                uint32_t x = e3[b] ^ e0[b] ^ e1[b] ^ rk[b][r + 2], y = d3[b] ^ d0[b] ^ d1[b] ^ rk[b][29 - r];
                e2[b] ^= TT(TE, x); d2[b] ^= TT(TE, y);
            }
            for (int b = 0; b < SNB; b++) {
                uint32_t x = e0[b] ^ e1[b] ^ e2[b] ^ rk[b][r + 3], y = d0[b] ^ d1[b] ^ d2[b] ^ rk[b][28 - r];
                e3[b] ^= TT(TE, x); d3[b] ^= TT(TE, y);
            }
        }
        for (int b = 0; b < SNB; b++) { Z[b][t] = sm4_out(e0[b], e1[b], e2[b], e3[b]); X[b][t] = sm4_out(d0[b], d1[b], d2[b], d3[b]); }
    }
    for (int b = 0; b < SNB; b++) {
        check_lane(i0 + b, X[b], Z[b]);
        if (__builtin_expect(g_dump != NULL, 0))
            for (int t = 0; t < NT; t++) { g_dump[((i0 + b) * MAXT + t) * 2] = Z[b][t]; g_dump[((i0 + b) * MAXT + t) * 2 + 1] = X[b][t]; }
    }
}

/* ------------------------------------------------------------------ driver */
static uint64_t g_next, g_hi, g_lo;
typedef struct { uint64_t done; } wres_t;
static void *worker(void *arg) {
    wres_t *res = (wres_t *)arg;
    uint64_t done = 0;
    for (;;) {
        uint64_t s = __atomic_fetch_add(&g_next, CHUNK, __ATOMIC_RELAXED);
        if (s >= g_hi) break;
        uint64_t e = s + CHUNK < g_hi ? s + CHUNK : g_hi;
        if (g_cipher == 0) for (uint64_t i = s; i < e; i += ANB) aes_batch(i);
        else for (uint64_t i = s; i < e; i += SNB) sm4_batch(i);
        done += e - s;
        __atomic_fetch_add(&res->done, e - s, __ATOMIC_RELAXED);
    }
    (void)done;
    pthread_mutex_lock(&g_mu);
    for (int t = 0; t < NT; t++) for (int d = 0; d < 2; d++)
        if (t_maxs[t][d] > g_maxs[t][d]) { g_maxs[t][d] = t_maxs[t][d]; g_args[t][d] = t_args[t][d]; }
    for (int c = 0; c < NC; c++) for (int d = 0; d < 2; d++)
        if (t_maxc[c][d] > g_maxc[c][d]) { g_maxc[c][d] = t_maxc[c][d]; g_argc[c][d] = t_argc[c][d]; }
    pthread_mutex_unlock(&g_mu);
    return NULL;
}
static int hex2bin(const char *h, uint8_t *out, int n) {
    if ((int)strlen(h) != 2 * n) return -1;
    for (int i = 0; i < n; i++) { unsigned v; if (sscanf(h + 2 * i, "%2x", &v) != 1) return -1; out[i] = (uint8_t)v; }
    return 0;
}
static void set_target(int t, const uint8_t y[16]) {
    memcpy(TG[t].y, y, 16);
    TG[t].yv = _mm_loadu_si128((const __m128i *)y);
    for (int j = 0; j < 4; j++) TG[t].w[j] = ld32be(y + 4 * j);
}
static int parse_cipher(const char *s) { if (!strcmp(s, "aes")) return 0; if (!strcmp(s, "sm4")) return 1; fprintf(stderr, "cipher?\n"); exit(2); }
static int parse_keyset(const char *s) { for (int i = 0; i < KS_N; i++) if (!strcmp(s, KSNAME[i])) return i; fprintf(stderr, "keyset?\n"); exit(2); }
static double now(void) { struct timespec ts; clock_gettime(CLOCK_MONOTONIC, &ts); return ts.tv_sec + 1e-9 * ts.tv_nsec; }

/* run a single (key, block) through the batch path with every lane holding the same key; returns E and D */
static int kat_one(const uint8_t key[16], const uint8_t blk[16], uint8_t E[16], uint8_t D[16]) {
    static uint8_t keys[8][16]; static __m128i dump[8 * MAXT * 2];
    for (int b = 0; b < 8; b++) memcpy(keys[b], key, 16);
    RAWKEYS = keys; g_keyset = KS_RAW; g_quiet = 1; NT = 1; NC = 0; NP = 0; set_target(0, blk); g_dump = dump;
    if (g_cipher == 0) aes_batch(0); else { sm4_batch(0); sm4_batch(4); }
    g_dump = NULL;
    int nl = 8, ok = 1;
    _mm_storeu_si128((__m128i *)E, dump[0]); _mm_storeu_si128((__m128i *)D, dump[1]);
    for (int b = 1; b < nl; b++) {
        uint8_t e2[16], d2[16];
        _mm_storeu_si128((__m128i *)e2, dump[(b * MAXT) * 2]); _mm_storeu_si128((__m128i *)d2, dump[(b * MAXT) * 2 + 1]);
        if (memcmp(e2, E, 16) || memcmp(d2, D, 16)) ok = 0;
    }
    return ok;
}

int main(int argc, char **argv) {
    sm4_init();
    if (argc < 2) { fprintf(stderr, "usage: see header\n"); return 2; }
    const char *cmd = argv[1];
    if (!strcmp(cmd, "key") && argc == 4) {
        uint8_t k[16]; char h[33]; make_key(parse_keyset(argv[2]), strtoull(argv[3], 0, 0), k); hexs(k, 16, h); printf("%s\n", h); return 0;
    }
    if (!strcmp(cmd, "kat") && argc == 5) {
        g_cipher = parse_cipher(argv[2]);
        uint8_t key[16], blk[16], E[16], D[16]; char he[33], hd[33];
        if (hex2bin(argv[3], key, 16) || hex2bin(argv[4], blk, 16)) { fprintf(stderr, "hex?\n"); return 2; }
        int ok = kat_one(key, blk, E, D); hexs(E, 16, he); hexs(D, 16, hd);
        printf("E=%s D=%s lanes_agree=%d\n", he, hd, ok); return 0;
    }
    if (!strcmp(cmd, "katfile") && argc == 4) {
        g_cipher = parse_cipher(argv[2]);
        FILE *f = fopen(argv[3], "r"); if (!f) { perror("katfile"); return 2; }
        char a[64], b[64];
        while (fscanf(f, "%63s %63s", a, b) == 2) {
            uint8_t key[16], blk[16], E[16], D[16]; char he[33], hd[33];
            if (hex2bin(a, key, 16) || hex2bin(b, blk, 16)) { fprintf(stderr, "hex?\n"); return 2; }
            int ok = kat_one(key, blk, E, D); hexs(E, 16, he); hexs(D, 16, hd);
            printf("%s %s %d\n", he, hd, ok);
        }
        fclose(f); return 0;
    }
    if (!strcmp(cmd, "rk") && argc == 4) {
        g_cipher = parse_cipher(argv[2]);
        uint8_t key[16]; if (hex2bin(argv[3], key, 16)) return 2;
        if (g_cipher == 0) {
            __m128i rk[11]; aes_schedule(key, rk);
            for (int r = 0; r <= 10; r++) { uint8_t b[16]; char h[33]; _mm_storeu_si128((__m128i *)b, rk[r]); hexs(b, 16, h); printf("%s\n", h); }
        } else {
            uint32_t rk[32]; sm4_schedule(key, rk);
            for (int r = 0; r < 32; r++) printf("%08x\n", rk[r]);
        }
        return 0;
    }
    if (!strcmp(cmd, "iter") && argc == 6) {
        g_cipher = parse_cipher(argv[2]);
        uint8_t key[16], blk[16], E[16], D[16]; char h[33];
        if (hex2bin(argv[3], key, 16) || hex2bin(argv[4], blk, 16)) return 2;
        long n = atol(argv[5]); int ok = 1;
        for (long i = 0; i < n; i++) { ok &= kat_one(key, blk, E, D); memcpy(blk, E, 16); }
        hexs(blk, 16, h); printf("E^%ld=%s lanes_agree=%d\n", n, h, ok); return 0;
    }
    if (!strcmp(cmd, "run") && argc >= 7) {
        g_cipher = parse_cipher(argv[2]); g_keyset = parse_keyset(argv[3]);
        g_lo = strtoull(argv[4], 0, 0); g_hi = strtoull(argv[5], 0, 0);
        int nth = atoi(argv[6]);
        if (g_keyset == KS_RAW || g_lo % 8 || g_hi % 8 || g_hi > (1ull << 32) || g_lo >= g_hi || nth < 1 || nth > 8) { fprintf(stderr, "bad range\n"); return 2; }
        for (int a = 7; a < argc; a++) {
            char *s = strdup(argv[a]), *tok[8] = {0}; int nt = 0;
            for (char *p = strtok(s, ":"); p && nt < 8; p = strtok(NULL, ":")) tok[nt++] = p;
            if (nt < 1) { fprintf(stderr, "empty spec\n"); return 2; }
            if (tok[0][0] == 'T' && nt == 5 && NT < MAXT) {
                uint8_t y[16]; if (hex2bin(tok[2], y, 16)) return 2;
                snprintf(TG[NT].label, 40, "%s", tok[1]); set_target(NT, y);
                TG[NT].c = (uint32_t)strtoul(tok[3], 0, 10); TG[NT].cder = (uint32_t)strtoul(tok[4], 0, 10); NT++;
            } else if (tok[0][0] == 'C' && nt == 3 && NC < MAXC) {
                CP[NC].i = atoi(tok[1]); CP[NC].j = atoi(tok[2]);
                if (CP[NC].i >= NT || CP[NC].j >= NT) { fprintf(stderr, "C before T\n"); return 2; }
                NC++;
            } else if (tok[0][0] == 'P' && nt == 5 && NP < MAXP) {
                uint8_t y[16]; if (hex2bin(tok[4], y, 16)) return 2;
                snprintf(PP[NP].label, 40, "%s", tok[1]); PP[NP].t = atoi(tok[2]); PP[NP].dir = tok[3][0] == 'D';
                if (PP[NP].t >= NT) { fprintf(stderr, "P before T\n"); return 2; }
                PP[NP].pt = _mm_loadu_si128((const __m128i *)y); NP++;
            } else { fprintf(stderr, "bad spec %s\n", argv[a]); return 2; }
            free(s);
        }
        printf("START %s %s %llu %llu threads=%d targets=%d cons=%d ppt=%d zt=%d\n", CNAME[g_cipher], KSNAME[g_keyset],
               (unsigned long long)g_lo, (unsigned long long)g_hi, nth, NT, NC, NP, ZT);
        fflush(stdout);
        g_next = g_lo;
        pthread_t th[8]; wres_t res[8]; memset(res, 0, sizeof res);
        double t0 = now();
        for (int i = 0; i < nth; i++) pthread_create(&th[i], NULL, worker, &res[i]);
        uint64_t total = 0;
        double last = t0;
        for (;;) {   /* progress */
            struct timespec ts = {0, 200000000}; nanosleep(&ts, NULL);
            total = 0; for (int i = 0; i < nth; i++) total += __atomic_load_n(&res[i].done, __ATOMIC_RELAXED);
            double el = now() - t0;
            if (now() - last >= 60 || total >= g_hi - g_lo) {
                fprintf(stderr, "PROGRESS %s %s %.4f done %.1f s %.2f Mkeys/s\n", CNAME[g_cipher], KSNAME[g_keyset],
                        (double)total / (g_hi - g_lo), el, total / el / 1e6);
                last = now();
            }
            if (total >= g_hi - g_lo) break;
        }
        for (int i = 0; i < nth; i++) pthread_join(th[i], NULL);
        total = 0; for (int i = 0; i < nth; i++) total += res[i].done;
        for (int t = 0; t < NT; t++) for (int d = 0; d < 2; d++)
            printf("MAXSTRUCT %s %c %d %llu\n", TG[t].label, "ED"[d], g_maxs[t][d], (unsigned long long)g_args[t][d]);
        for (int c = 0; c < NC; c++) for (int d = 0; d < 2; d++)
            printf("MAXCONSIST %s %s %c %d %llu\n", TG[CP[c].i].label, TG[CP[c].j].label, "ED"[d], g_maxc[c][d], (unsigned long long)g_argc[c][d]);
        printf("DONE %s %s %llu %llu keys=%llu seconds=%.1f\n", CNAME[g_cipher], KSNAME[g_keyset], (unsigned long long)g_lo,
               (unsigned long long)g_hi, (unsigned long long)total, now() - t0);
        return total == g_hi - g_lo ? 0 : 1;
    }
    fprintf(stderr, "bad command\n");
    return 2;
}
