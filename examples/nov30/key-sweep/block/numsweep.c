/* Exhaustive numeric-ASCII keys for AES-128 (AES-NI) and SM4: key = ASCII digit string of length MINLEN..MAXLEN,
 * zero-padded to 16 bytes. For every key and every target (mode, plaintext, expected 16 bytes) compute E_K(pt) or
 * D_K(pt) and report full 16-byte equality. The targets are built by sweep_numeric.py from one March counter; every
 * MATCH line is re-checked in Python on all March rows with the KAT-verified library cipher.
 *
 *   numsweep kat aes|sm4 KEYHEX PTHEX               -> prints E and D (KAT hook for kat.py)
 *   numsweep run aes|sm4 MINLEN MAXLEN NTHREADS T1 [T2 ...]   with Ti = e|d:PT32HEX:OUT32HEX
 *
 * gcc -O3 -maes -msse4.1 -pthread numsweep.c -o numsweep
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <pthread.h>
#include <wmmintrin.h>
#include <smmintrin.h>

/* ------------------------------------------------------------------ AES-128 with AES-NI */
#define EXPAND(rc) do { __m128i t = _mm_aeskeygenassist_si128(k, rc); t = _mm_shuffle_epi32(t, 0xff); \
    k = _mm_xor_si128(k, _mm_slli_si128(k, 4)); k = _mm_xor_si128(k, _mm_slli_si128(k, 4)); \
    k = _mm_xor_si128(k, _mm_slli_si128(k, 4)); k = _mm_xor_si128(k, t); rk[i++] = k; } while (0)
static inline void aes_expand(const uint8_t *key, __m128i rk[11]) {
    __m128i k = _mm_loadu_si128((const __m128i *)key); int i = 0; rk[i++] = k;
    EXPAND(0x01); EXPAND(0x02); EXPAND(0x04); EXPAND(0x08); EXPAND(0x10);
    EXPAND(0x20); EXPAND(0x40); EXPAND(0x80); EXPAND(0x1b); EXPAND(0x36);
}
static inline __m128i aes_enc(const __m128i rk[11], __m128i x) {
    x = _mm_xor_si128(x, rk[0]);
    for (int r = 1; r < 10; r++) x = _mm_aesenc_si128(x, rk[r]);
    return _mm_aesenclast_si128(x, rk[10]);
}
static inline __m128i aes_dec(const __m128i rk[11], __m128i x) {
    x = _mm_xor_si128(x, rk[10]);
    for (int r = 9; r >= 1; r--) x = _mm_aesdec_si128(x, _mm_aesimc_si128(rk[r]));
    return _mm_aesdeclast_si128(x, rk[0]);
}

/* ------------------------------------------------------------------ SM4 (GB/T 32907-2016) */
static const uint8_t SBOX[256] = {
0xd6,0x90,0xe9,0xfe,0xcc,0xe1,0x3d,0xb7,0x16,0xb6,0x14,0xc2,0x28,0xfb,0x2c,0x05,0x2b,0x67,0x9a,0x76,0x2a,0xbe,0x04,0xc3,0xaa,0x44,0x13,0x26,0x49,0x86,0x06,0x99,
0x9c,0x42,0x50,0xf4,0x91,0xef,0x98,0x7a,0x33,0x54,0x0b,0x43,0xed,0xcf,0xac,0x62,0xe4,0xb3,0x1c,0xa9,0xc9,0x08,0xe8,0x95,0x80,0xdf,0x94,0xfa,0x75,0x8f,0x3f,0xa6,
0x47,0x07,0xa7,0xfc,0xf3,0x73,0x17,0xba,0x83,0x59,0x3c,0x19,0xe6,0x85,0x4f,0xa8,0x68,0x6b,0x81,0xb2,0x71,0x64,0xda,0x8b,0xf8,0xeb,0x0f,0x4b,0x70,0x56,0x9d,0x35,
0x1e,0x24,0x0e,0x5e,0x63,0x58,0xd1,0xa2,0x25,0x22,0x7c,0x3b,0x01,0x21,0x78,0x87,0xd4,0x00,0x46,0x57,0x9f,0xd3,0x27,0x52,0x4c,0x36,0x02,0xe7,0xa0,0xc4,0xc8,0x9e,
0xea,0xbf,0x8a,0xd2,0x40,0xc7,0x38,0xb5,0xa3,0xf7,0xf2,0xce,0xf9,0x61,0x15,0xa1,0xe0,0xae,0x5d,0xa4,0x9b,0x34,0x1a,0x55,0xad,0x93,0x32,0x30,0xf5,0x8c,0xb1,0xe3,
0x1d,0xf6,0xe2,0x2e,0x82,0x66,0xca,0x60,0xc0,0x29,0x23,0xab,0x0d,0x53,0x4e,0x6f,0xd5,0xdb,0x37,0x45,0xde,0xfd,0x8e,0x2f,0x03,0xff,0x6a,0x72,0x6d,0x6c,0x5b,0x51,
0x8d,0x1b,0xaf,0x92,0xbb,0xdd,0xbc,0x7f,0x11,0xd9,0x5c,0x41,0x1f,0x10,0x5a,0xd8,0x0a,0xc1,0x31,0x88,0xa5,0xcd,0x7b,0xbd,0x2d,0x74,0xd0,0x12,0xb8,0xe5,0xb4,0xb0,
0x89,0x69,0x97,0x4a,0x0c,0x96,0x77,0x7e,0x65,0xb9,0xf1,0x09,0xc5,0x6e,0xc6,0x84,0x18,0xf0,0x7d,0xec,0x3a,0xdc,0x4d,0x20,0x79,0xee,0x5f,0x3e,0xd7,0xcb,0x39,0x48};
static const uint32_t FK[4] = {0xa3b1bac6, 0x56aa3350, 0x677d9197, 0xb27022dc};
static uint32_t CK[32], TE[4][256], TK[4][256];
static inline uint32_t rol(uint32_t x, int n) { return (x << n) | (x >> (32 - n)); }
static void sm4_init(void) {
    for (int i = 0; i < 32; i++) {
        uint32_t v = 0;
        for (int j = 0; j < 4; j++) v = (v << 8) | (uint8_t)(((4 * i + j) * 7) & 0xff);
        CK[i] = v;
    }
    for (int j = 0; j < 4; j++)
        for (int b = 0; b < 256; b++) {
            uint32_t B = (uint32_t)SBOX[b] << (24 - 8 * j);
            TE[j][b] = B ^ rol(B, 2) ^ rol(B, 10) ^ rol(B, 18) ^ rol(B, 24);
            TK[j][b] = B ^ rol(B, 13) ^ rol(B, 23);
        }
}
#define TT(T, x) (T[0][(x) >> 24] ^ T[1][((x) >> 16) & 255] ^ T[2][((x) >> 8) & 255] ^ T[3][(x) & 255])
static inline uint32_t be32(const uint8_t *p) { return (uint32_t)p[0] << 24 | (uint32_t)p[1] << 16 | (uint32_t)p[2] << 8 | p[3]; }
static inline void sm4_schedule(const uint8_t *key, uint32_t rk[32]) {
    uint32_t k0 = be32(key) ^ FK[0], k1 = be32(key + 4) ^ FK[1], k2 = be32(key + 8) ^ FK[2], k3 = be32(key + 12) ^ FK[3];
    for (int i = 0; i < 32; i++) {
        uint32_t x = k1 ^ k2 ^ k3 ^ CK[i];
        uint32_t n = k0 ^ TT(TK, x);
        rk[i] = n; k0 = k1; k1 = k2; k2 = k3; k3 = n;
    }
}
static inline void sm4_crypt(const uint32_t rk[32], const uint32_t in[4], uint32_t out[4], int dec) {
    uint32_t x0 = in[0], x1 = in[1], x2 = in[2], x3 = in[3];
    for (int i = 0; i < 32; i++) {
        uint32_t k = rk[dec ? 31 - i : i];
        uint32_t x = x1 ^ x2 ^ x3 ^ k;
        uint32_t n = x0 ^ TT(TE, x);
        x0 = x1; x1 = x2; x2 = x3; x3 = n;
    }
    out[0] = x3; out[1] = x2; out[2] = x1; out[3] = x0;
}

/* ------------------------------------------------------------------ driver */
typedef struct { int dec; uint8_t pt[16], want[16]; uint32_t ptw[4], wantw[4]; __m128i ptv, wantv; } target_t;
static target_t T[64];
static int NT, AES, MINLEN, MAXLEN, NTH;
static volatile long long MATCHES = 0;
static pthread_mutex_t MU = PTHREAD_MUTEX_INITIALIZER;

static void hex2(const char *h, uint8_t *o, int n) { for (int i = 0; i < n; i++) sscanf(h + 2 * i, "%2hhx", &o[i]); }

typedef struct { int len; unsigned long long lo, hi; unsigned long long done; } job_t;

static void *worker(void *arg) {
    job_t *J = (job_t *)arg;
    uint8_t key[16] = {0};
    int len = J->len;
    unsigned long long n = J->lo;
    for (int p = len - 1; p >= 0; p--) { key[p] = '0' + (n % 10); n /= 10; }
    int anyd = 0; for (int t = 0; t < NT; t++) anyd |= T[t].dec;
    for (unsigned long long i = J->lo; i < J->hi; i++) {
        if (AES) {
            __m128i rk[11]; aes_expand(key, rk);
            for (int t = 0; t < NT; t++) {
                __m128i o = T[t].dec ? aes_dec(rk, T[t].ptv) : aes_enc(rk, T[t].ptv);
                __m128i d = _mm_xor_si128(o, T[t].wantv);
                if (_mm_testz_si128(d, d)) {
                    pthread_mutex_lock(&MU); printf("MATCH key=%.*s target=%d\n", len, (char *)key, t); fflush(stdout); MATCHES++; pthread_mutex_unlock(&MU);
                }
            }
        } else {
            uint32_t rk[32], o[4]; sm4_schedule(key, rk);
            for (int t = 0; t < NT; t++) {
                sm4_crypt(rk, T[t].ptw, o, T[t].dec);
                if (o[0] == T[t].wantw[0] && o[1] == T[t].wantw[1] && o[2] == T[t].wantw[2] && o[3] == T[t].wantw[3]) {
                    pthread_mutex_lock(&MU); printf("MATCH key=%.*s target=%d\n", len, (char *)key, t); fflush(stdout); MATCHES++; pthread_mutex_unlock(&MU);
                }
            }
        }
        /* odometer increment */
        for (int p = len - 1; p >= 0; p--) { if (key[p] == '9') key[p] = '0'; else { key[p]++; break; } }
        J->done++;
    }
    (void)anyd;
    return NULL;
}

int main(int argc, char **argv) {
    sm4_init();
    if (argc >= 5 && !strcmp(argv[1], "kat")) {
        uint8_t key[16], pt[16], e[16], d[16];
        hex2(argv[3], key, 16); hex2(argv[4], pt, 16);
        if (!strcmp(argv[2], "aes")) {
            __m128i rk[11]; aes_expand(key, rk);
            __m128i x = _mm_loadu_si128((const __m128i *)pt);
            _mm_storeu_si128((__m128i *)e, aes_enc(rk, x)); _mm_storeu_si128((__m128i *)d, aes_dec(rk, x));
        } else {
            uint32_t rk[32], in[4], o[4];
            sm4_schedule(key, rk);
            for (int j = 0; j < 4; j++) in[j] = be32(pt + 4 * j);
            sm4_crypt(rk, in, o, 0); for (int j = 0; j < 4; j++) { e[4*j] = o[j] >> 24; e[4*j+1] = o[j] >> 16; e[4*j+2] = o[j] >> 8; e[4*j+3] = o[j]; }
            sm4_crypt(rk, in, o, 1); for (int j = 0; j < 4; j++) { d[4*j] = o[j] >> 24; d[4*j+1] = o[j] >> 16; d[4*j+2] = o[j] >> 8; d[4*j+3] = o[j]; }
        }
        for (int i = 0; i < 16; i++) printf("%02x", e[i]); printf(" ");
        for (int i = 0; i < 16; i++) printf("%02x", d[i]); printf("\n");
        return 0;
    }
    if (argc < 7 || strcmp(argv[1], "run")) { fprintf(stderr, "usage\n"); return 2; }
    AES = !strcmp(argv[2], "aes"); MINLEN = atoi(argv[3]); MAXLEN = atoi(argv[4]); NTH = atoi(argv[5]);
    NT = argc - 6;
    for (int t = 0; t < NT; t++) {
        const char *s = argv[6 + t];
        T[t].dec = s[0] == 'd';
        hex2(s + 2, T[t].pt, 16); hex2(s + 35, T[t].want, 16);
        T[t].ptv = _mm_loadu_si128((const __m128i *)T[t].pt); T[t].wantv = _mm_loadu_si128((const __m128i *)T[t].want);
        for (int j = 0; j < 4; j++) { T[t].ptw[j] = be32(T[t].pt + 4 * j); T[t].wantw[j] = be32(T[t].want + 4 * j); }
    }
    unsigned long long total = 0;
    for (int len = MINLEN; len <= MAXLEN; len++) {
        unsigned long long N = 1; for (int i = 0; i < len; i++) N *= 10;
        pthread_t th[16]; job_t jobs[16];
        for (int t = 0; t < NTH; t++) {
            jobs[t].len = len; jobs[t].lo = N * t / NTH; jobs[t].hi = N * (t + 1) / NTH; jobs[t].done = 0;
            pthread_create(&th[t], NULL, worker, &jobs[t]);
        }
        unsigned long long done = 0;
        for (int t = 0; t < NTH; t++) { pthread_join(th[t], NULL); done += jobs[t].done; }
        total += done;
        fprintf(stderr, "len %d keys %llu\n", len, done);
        printf("DONE len=%d keys=%llu\n", len, done); fflush(stdout);
    }
    printf("TOTAL keys=%llu targets=%d matches=%lld\n", total, NT, MATCHES);
    return 0;
}
