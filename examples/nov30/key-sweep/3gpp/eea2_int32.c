/* 128-EEA2 under every 32-bit integer key: exhaustive screen of one March group, AVX-512 VAES.
 *
 *   gcc -O3 -march=native -fopenmp -o eea2_int32 eea2_int32.c
 *   eea2_int32 --kat KEYHEX COUNT BEARER DIR            -> keystream blocks 1 and 2 through the VAES path
 *   eea2_int32 --scan C0 LO HI THREADS TARGET...          (TARGET = label:32hex; LO/HI are 64-bit, HI <= 2^32)
 *
 * Keys: the 32-bit integer K placed in a zero 16-byte key four ways:
 *   p0 K big-endian in bytes 0..3   p1 K little-endian in bytes 0..3
 *   p2 K big-endian in bytes 12..15 (the 128-bit integer K)   p3 K little-endian in bytes 12..15
 * For each key: COUNT in {c, c-1, c+1, 3c, 3c+1, 3c+2, bswap32(c)} (c = C0), BEARER 0..1, DIRECTION 0..1,
 * counter blocks T1, T2 (keystream bytes 0..15 and 16..31). Every block is compared with every TARGET (the caller
 * passes the real key of group C0 under each inverse output transform, a derangement negative and a planted block).
 * Any equal 128-bit block is printed; the caller confirms it on every March group.
 * The key schedule uses the AESENCLAST form of SubWord(RotWord(w)) ^ Rcon on all four lanes at once.
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <immintrin.h>
#include <omp.h>

#define NBLK 56          /* 7 counts x 2 bearers x 2 directions x 2 blocks */
#define NZ 8             /* zmm registers per batch -> 32 keys */
#define MAXT 16

static __m512i blocks[NBLK];
static int blk_v[NBLK], blk_b[NBLK], blk_d[NBLK], blk_j[NBLK];
static __m512i targ[MAXT];
static char tlabel[MAXT][64];
static int ntarg;

static uint32_t count_variant(int v, uint32_t c) {
    switch (v) {
    case 0: return c; case 1: return c - 1; case 2: return c + 1; case 3: return 3 * c;
    case 4: return 3 * c + 1; case 5: return 3 * c + 2; default: return __builtin_bswap32(c);
    }
}

static void make_block(uint32_t count, int b, int d, int j, uint8_t *blk) {
    memset(blk, 0, 16);
    blk[0] = count >> 24; blk[1] = count >> 16; blk[2] = count >> 8; blk[3] = count;
    blk[4] = (uint8_t)(((b << 3) | (d << 2)) & 0xFC);
    blk[15] = (uint8_t)j;
}

static inline void expand4(__m512i k, __m512i *rk) {
    const __m512i rot = _mm512_broadcast_i32x4(_mm_setr_epi8(13, 14, 15, 12, 13, 14, 15, 12, 13, 14, 15, 12, 13, 14, 15, 12));
    static const int rc[10] = {1, 2, 4, 8, 16, 32, 64, 128, 0x1B, 0x36};
    rk[0] = k;
    for (int i = 0; i < 10; i++) {
        __m512i t = _mm512_aesenclast_epi128(_mm512_shuffle_epi8(k, rot), _mm512_set1_epi32(rc[i]));
        k = _mm512_xor_si512(k, _mm512_bslli_epi128(k, 4));
        k = _mm512_xor_si512(k, _mm512_bslli_epi128(k, 4));
        k = _mm512_xor_si512(k, _mm512_bslli_epi128(k, 4));
        k = _mm512_xor_si512(k, t);
        rk[i + 1] = k;
    }
}

static inline __m512i enc4(const __m512i *rk, __m512i s) {
    s = _mm512_xor_si512(s, rk[0]);
    for (int r = 1; r < 10; r++) s = _mm512_aesenc_epi128(s, rk[r]);
    return _mm512_aesenclast_epi128(s, rk[10]);
}

static inline __m512i keys4(uint32_t K0, int p) {
    /* four consecutive integer keys K0..K0+3, one per 128-bit lane */
    uint8_t buf[64];
    memset(buf, 0, 64);
    for (int l = 0; l < 4; l++) {
        uint32_t K = K0 + l;
        uint8_t *q = buf + 16 * l + (p >= 2 ? 12 : 0);
        if (p == 0 || p == 2) { q[0] = K >> 24; q[1] = K >> 16; q[2] = K >> 8; q[3] = K; }
        else { q[0] = K; q[1] = K >> 8; q[2] = K >> 16; q[3] = K >> 24; }
    }
    return _mm512_loadu_si512(buf);
}

static int hex16(const char *s, uint8_t *out) {
    for (int i = 0; i < 16; i++) { unsigned v; if (sscanf(s + 2 * i, "%2x", &v) != 1) return -1; out[i] = (uint8_t)v; }
    return 0;
}

static void report(uint32_t K, int p, int bi, int t) {
#pragma omp critical
    {
        printf("{\"K\": %u, \"placement\": %d, \"count_variant\": %d, \"bearer\": %d, \"direction\": %d, \"block\": %d, \"target\": \"%s\"}\n",
               K, p, blk_v[bi], blk_b[bi], blk_d[bi], blk_j[bi], tlabel[t]);
        fflush(stdout);
    }
}

int main(int argc, char **argv) {
    if (argc >= 6 && !strcmp(argv[1], "--kat")) {
        uint8_t key[16], blk[16], out[64];
        if (hex16(argv[2], key)) return 2;
        uint32_t count = (uint32_t)strtoul(argv[3], 0, 16);
        int b = atoi(argv[4]), d = atoi(argv[5]);
        __m512i rk[11];
        expand4(_mm512_broadcast_i32x4(_mm_loadu_si128((const __m128i *)key)), rk);
        for (int j = 0; j < 2; j++) {
            make_block(count, b, d, j, blk);
            _mm512_storeu_si512(out, enc4(rk, _mm512_broadcast_i32x4(_mm_loadu_si128((const __m128i *)blk))));
            for (int l = 1; l < 4; l++) if (memcmp(out, out + 16 * l, 16)) { printf("lane mismatch\n"); return 3; }
            for (int i = 0; i < 16; i++) printf("%02x", out[i]);
            printf("\n");
        }
        return 0;
    }
    if (argc < 7 || strcmp(argv[1], "--scan")) { fprintf(stderr, "usage: see source\n"); return 2; }
    uint32_t c0 = (uint32_t)strtoul(argv[2], 0, 10);
    uint64_t lo = strtoull(argv[3], 0, 10), hi = strtoull(argv[4], 0, 10);
    int threads = atoi(argv[5]);
    ntarg = 0;
    for (int i = 6; i < argc && ntarg < MAXT; i++) {
        char *colon = strchr(argv[i], ':');
        uint8_t t[16];
        if (!colon || hex16(colon + 1, t)) return 2;
        snprintf(tlabel[ntarg], 64, "%.*s", (int)(colon - argv[i]), argv[i]);
        targ[ntarg++] = _mm512_broadcast_i32x4(_mm_loadu_si128((const __m128i *)t));
    }
    int nb = 0;
    for (int v = 0; v < 7; v++) for (int b = 0; b < 2; b++) for (int d = 0; d < 2; d++) for (int j = 0; j < 2; j++) {
        uint8_t blk[16];
        make_block(count_variant(v, c0), b, d, j, blk);
        blocks[nb] = _mm512_broadcast_i32x4(_mm_loadu_si128((const __m128i *)blk));
        blk_v[nb] = v; blk_b[nb] = b; blk_d[nb] = d; blk_j[nb] = j; nb++;
    }
    lo &= ~31ULL;
    const uint64_t CH = 1ULL << 20;
    uint64_t nchunks = (hi - lo + CH - 1) / CH, done = 0;
    double t0 = omp_get_wtime();
#pragma omp parallel for schedule(dynamic, 1) num_threads(threads)
    for (uint64_t ch = 0; ch < nchunks; ch++) {
        uint64_t a = lo + ch * CH, e = a + CH < hi ? a + CH : hi;
        __m512i rk[NZ][11];
        for (int p = 0; p < 4; p++)
            for (uint64_t K = a; K < e; K += 4 * NZ) {
                for (int z = 0; z < NZ; z++) expand4(keys4((uint32_t)(K + 4 * z), p), rk[z]);
                for (int bi = 0; bi < NBLK; bi++) {
                    __m512i s[NZ];
                    for (int z = 0; z < NZ; z++) s[z] = _mm512_xor_si512(blocks[bi], rk[z][0]);
                    for (int r = 1; r < 10; r++)
                        for (int z = 0; z < NZ; z++) s[z] = _mm512_aesenc_epi128(s[z], rk[z][r]);
                    for (int z = 0; z < NZ; z++) s[z] = _mm512_aesenclast_epi128(s[z], rk[z][10]);
                    for (int z = 0; z < NZ; z++) {
                        __mmask8 any = 0;
                        for (int t = 0; t < ntarg; t++) any |= _mm512_cmpeq_epi64_mask(s[z], targ[t]);
                        if (__builtin_expect(any & 0x55, 0)) {
                            for (int t = 0; t < ntarg; t++) {
                                __mmask8 m = _mm512_cmpeq_epi64_mask(s[z], targ[t]);
                                __mmask8 full = m & (m >> 1) & 0x55;
                                for (int l = 0; l < 4; l++)
                                    if (full & (1 << (2 * l))) report((uint32_t)(K + 4 * z + l), p, bi, t);
                            }
                        }
                    }
                }
            }
#pragma omp atomic
        done++;
        if (omp_get_thread_num() == 0 && (done & 63) == 0) {
            double dt = omp_get_wtime() - t0;
            fprintf(stderr, "chunks %llu/%llu  %.0f s  eta %.0f s\n", (unsigned long long)done,
                    (unsigned long long)nchunks, dt, dt * (nchunks - done) / done);
        }
    }
    fprintf(stderr, "done %llu keys x 4 placements x %d blocks in %.1f s\n", (unsigned long long)(hi - lo), nb, omp_get_wtime() - t0);
    return 0;
}
