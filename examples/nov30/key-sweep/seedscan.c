/*
 * seedscan.c - exhaustive 32-bit seed search over common library PRNGs.
 *
 * Question: is a verified 16-byte text-tail key ks[0..15] the output of a standard PRNG seeded with some
 * 32-bit value? For every seed 0..2^32-1 and every generator below, 84 outputs are produced and turned into
 * byte streams by the extraction rules (low byte, byte 1, byte 2, top byte, 4 bytes LE, 4 bytes BE, low 16 bits
 * LE, and Python's randrange(256) rejection rule). The target key is searched at every byte offset 0..64 of
 * each stream (covers a text key drawn after the 44 audio mask bytes, or after a skipped prefix).
 * A 4-byte prefix match is a candidate; a candidate is reported with its full match length. A 16-byte match
 * for a wrong seed has probability about 2^-128 per comparison: any full match is a real reproduction.
 *
 *   gcc -O3 -march=native -pthread seedscan.c -o seedscan
 *   seedscan --selftest
 *   seedscan GEN THREADS SEED_LO SEED_HI TARGETHEX [TARGETHEX ...]   (SEED_HI exclusive, up to 4294967296)
 *
 * Output: one line per candidate: gen extraction offset seed target matched_bytes.
 */
#include <inttypes.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define NOUT 84
#define MAXT 12
#define MAXOFF 64

enum { G_GLIBC_RANDOM, G_GLIBC_RAND_R, G_MSVC, G_ANSI, G_BORLAND, G_DELPHI, G_MINSTD16807, G_MINSTD48271,
       G_DRAND48, G_MT_GENRAND, G_MT_PYTHON, G_JAVA, G_DOTNET, G_XORSHIFT32, G_XORSHIFT128, G_SPLITMIX64,
       G_XOSHIRO256SS, G_MT_SEEDSEQ, G_COUNT };
static const char *GEN_NAMES[G_COUNT] = {
    "glibc_random", "glibc_rand_r", "msvc_rand", "ansi_rand", "borland_rand", "delphi_random", "minstd16807",
    "minstd48271", "drand48_mrand", "mt19937_genrand", "mt19937_python", "java_random", "dotnet_random",
    "xorshift32", "xorshift128", "splitmix64", "xoshiro256ss", "mt19937_seedseq"};
/* output width in bits: decides which extraction rules make sense */
static const int GEN_BITS[G_COUNT] = {31, 31, 15, 15, 15, 32, 31, 31, 32, 32, 32, 32, 31, 32, 32, 64, 64, 32};

static uint32_t mt_py_base[624]; /* init_genrand(19650218), shared by every Python-style seeding */

static void mt_init_genrand(uint32_t *mt, uint32_t s, int upto) {
    mt[0] = s;
    for (int i = 1; i < upto; i++) mt[i] = 1812433253u * (mt[i - 1] ^ (mt[i - 1] >> 30)) + (uint32_t)i;
}

static inline uint32_t mt_temper(uint32_t y) {
    y ^= y >> 11; y ^= (y << 7) & 0x9d2c5680u; y ^= (y << 15) & 0xefc60000u; y ^= y >> 18; return y;
}

/* first n (< 227) outputs after the initial twist, needing mt[0..n] and mt[397..397+n-1] */
static void mt_outputs(const uint32_t *mt, uint32_t *out, int n) {
    for (int i = 0; i < n; i++) {
        uint32_t y = (mt[i] & 0x80000000u) | (mt[i + 1] & 0x7fffffffu);
        uint32_t v = mt[i + 397] ^ (y >> 1) ^ ((y & 1u) ? 0x9908b0dfu : 0u);
        out[i] = mt_temper(v);
    }
}

static void gen(int g, uint32_t seed, uint64_t *o) {
    switch (g) {
    case G_GLIBC_RANDOM: { /* srandom(seed); random() (TYPE_3) */
        int32_t r[NOUT + 344];
        r[0] = (int32_t)(seed ? seed : 1u);
        for (int i = 1; i < 31; i++) {
            int64_t v = (16807LL * r[i - 1]) % 2147483647LL;
            if (v < 0) v += 2147483647LL;
            r[i] = (int32_t)v;
        }
        for (int i = 31; i < 34; i++) r[i] = r[i - 31];
        for (int i = 34; i < 344 + NOUT; i++) r[i] = (int32_t)((uint32_t)r[i - 31] + (uint32_t)r[i - 3]);
        for (int k = 0; k < NOUT; k++) o[k] = ((uint32_t)r[k + 344]) >> 1;
        break; }
    case G_GLIBC_RAND_R: { uint32_t next = seed;
        for (int k = 0; k < NOUT; k++) {
            uint32_t result;
            next = next * 1103515245u + 12345u; result = (next / 65536u) % 2048u;
            next = next * 1103515245u + 12345u; result <<= 10; result ^= (next / 65536u) % 1024u;
            next = next * 1103515245u + 12345u; result <<= 10; result ^= (next / 65536u) % 1024u;
            o[k] = result;
        }
        break; }
    case G_MSVC: { uint32_t s = seed;
        for (int k = 0; k < NOUT; k++) { s = s * 214013u + 2531011u; o[k] = (s >> 16) & 0x7fffu; } break; }
    case G_ANSI: { uint32_t s = seed;
        for (int k = 0; k < NOUT; k++) { s = s * 1103515245u + 12345u; o[k] = (s / 65536u) % 32768u; } break; }
    case G_BORLAND: { uint32_t s = seed;
        for (int k = 0; k < NOUT; k++) { s = s * 22695477u + 1u; o[k] = (s >> 16) & 0x7fffu; } break; }
    case G_DELPHI: { uint32_t s = seed; /* Random(256) = (RandSeed_after * 256) >> 32: the state is the output */
        for (int k = 0; k < NOUT; k++) { s = s * 134775813u + 1u; o[k] = s; } break; }
    case G_MINSTD16807: case G_MINSTD48271: { uint64_t a = g == G_MINSTD16807 ? 16807u : 48271u;
        uint64_t x = seed % 2147483647u; if (!x) x = 1;
        for (int k = 0; k < NOUT; k++) { x = (x * a) % 2147483647u; o[k] = x; } break; }
    case G_DRAND48: { uint64_t x = (((uint64_t)seed) << 16) | 0x330eu;  /* srand48; mrand48 = top 32 bits */
        for (int k = 0; k < NOUT; k++) { x = (x * 0x5deece66dULL + 0xbULL) & 0xffffffffffffULL; o[k] = x >> 16; }
        break; }
    case G_MT_GENRAND: { uint32_t mt[397 + NOUT + 1], out[NOUT];
        mt_init_genrand(mt, seed, 397 + NOUT + 1); mt_outputs(mt, out, NOUT);
        for (int k = 0; k < NOUT; k++) { o[k] = out[k]; } break; }
    case G_MT_PYTHON: { uint32_t mt[624], out[NOUT]; /* init_by_array([seed]) as used by random.seed(int) */
        memcpy(mt, mt_py_base, sizeof mt);
        int i = 1;
        for (int k = 624; k; k--) {
            mt[i] = (mt[i] ^ ((mt[i - 1] ^ (mt[i - 1] >> 30)) * 1664525u)) + seed + 0u;
            i++; if (i >= 624) { mt[0] = mt[623]; i = 1; }
        }
        for (int k = 623; k; k--) {
            mt[i] = (mt[i] ^ ((mt[i - 1] ^ (mt[i - 1] >> 30)) * 1566083941u)) - (uint32_t)i;
            i++; if (i >= 624) { mt[0] = mt[623]; i = 1; }
        }
        mt[0] = 0x80000000u;
        mt_outputs(mt, out, NOUT);
        for (int k = 0; k < NOUT; k++) { o[k] = out[k]; } break; }
    case G_MT_SEEDSEQ: { /* std::mt19937 g(std::seed_seq{seed}) (C++11 [rand.util.seedseq]); also QRandomGenerator(seed) */
        enum { N = 624, P = 306, Q = 317 };
        uint32_t b[N], out[NOUT];
        for (int i = 0; i < N; i++) b[i] = 0x8b8b8b8bu;
        #define TT(x_) ((x_) ^ ((x_) >> 27))
        for (int k = 0; k < N; k++) {
            uint32_t x = b[k % N] ^ b[(k + P) % N] ^ b[(k + N - 1) % N];
            uint32_t r1 = 1664525u * TT(x);
            uint32_t r2 = r1 + (k == 0 ? 1u : (k == 1 ? (uint32_t)k + seed : (uint32_t)k));
            b[(k + P) % N] += r1; b[(k + Q) % N] += r2; b[k % N] = r2;
        }
        for (int k = N; k < 2 * N; k++) {
            uint32_t x = b[k % N] + b[(k + P) % N] + b[(k + N - 1) % N];
            uint32_t r3 = 1566083941u * TT(x);
            uint32_t r4 = r3 - (uint32_t)(k % N);
            b[(k + P) % N] ^= r3; b[(k + Q) % N] ^= r4; b[k % N] = r4;
        }
        if ((b[0] & 0x80000000u) == 0) { int zero = 1; for (int i = 1; i < N && zero; i++) zero = b[i] == 0; if (zero) b[0] = 0x80000000u; }
        mt_outputs(b, out, NOUT);
        for (int k = 0; k < NOUT; k++) { o[k] = out[k]; }
        break; }
    case G_JAVA: { uint64_t s = ((uint64_t)(int64_t)(int32_t)seed ^ 0x5deece66dULL) & 0xffffffffffffULL;
        for (int k = 0; k < NOUT; k++) { s = (s * 0x5deece66dULL + 0xbULL) & 0xffffffffffffULL; o[k] = (uint32_t)(s >> 16); }
        break; }
    case G_DOTNET: { int32_t sa[56]; const int32_t MBIG = 2147483647, MSEED = 161803398;
        int32_t sd = (int32_t)seed;
        int32_t sub = (sd == INT32_MIN) ? INT32_MAX : (sd < 0 ? -sd : sd);
        int32_t mj = MSEED - sub, mk = 1;
        sa[55] = mj;
        for (int i = 1; i < 55; i++) { int ii = (21 * i) % 55; sa[ii] = mk; mk = mj - mk; if (mk < 0) mk += MBIG; mj = sa[ii]; }
        for (int k = 1; k < 5; k++)
            for (int i = 1; i < 56; i++) { sa[i] -= sa[1 + (i + 30) % 55]; if (sa[i] < 0) sa[i] += MBIG; }
        int inext = 0, inextp = 21;
        for (int k = 0; k < NOUT; k++) {
            if (++inext >= 56) inext = 1;
            if (++inextp >= 56) inextp = 1;
            int32_t r = sa[inext] - sa[inextp];
            if (r == MBIG) r--;
            if (r < 0) r += MBIG;
            sa[inext] = r; o[k] = (uint32_t)r;
        }
        break; }
    case G_XORSHIFT32: { uint32_t x = seed ? seed : 2463534242u;
        for (int k = 0; k < NOUT; k++) { x ^= x << 13; x ^= x >> 17; x ^= x << 5; o[k] = x; } break; }
    case G_XORSHIFT128: { uint32_t x = seed, y = 362436069u, z = 521288629u, w = 88675123u;
        for (int k = 0; k < NOUT; k++) { uint32_t t = x ^ (x << 11); x = y; y = z; z = w; w = w ^ (w >> 19) ^ (t ^ (t >> 8)); o[k] = w; }
        break; }
    case G_SPLITMIX64: case G_XOSHIRO256SS: { uint64_t sm = seed, s[4];
        #define SPLITMIX(z_) do { uint64_t z = (sm += 0x9e3779b97f4a7c15ULL); z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL; \
            z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL; z_ = z ^ (z >> 31); } while (0)
        if (g == G_SPLITMIX64) { for (int k = 0; k < NOUT; k++) SPLITMIX(o[k]); break; }
        for (int i = 0; i < 4; i++) SPLITMIX(s[i]);
        for (int k = 0; k < NOUT; k++) {
            uint64_t r = s[1] * 5; r = ((r << 7) | (r >> 57)) * 9; o[k] = r;
            uint64_t t = s[1] << 17; s[2] ^= s[0]; s[3] ^= s[1]; s[1] ^= s[2]; s[0] ^= s[3]; s[2] ^= t;
            s[3] = (s[3] << 45) | (s[3] >> 19);
        }
        break; }
    }
}

/* Extraction rules -> byte streams of length >= 80. Returns number of streams written. */
#define NEXT 8
static const char *EXT_NAMES[NEXT] = {"low8", "byte1", "byte2", "top8", "le32", "be32", "le16", "py_randrange"};

static int extract(int g, const uint64_t *o, uint8_t st[NEXT][4 * NOUT], int *len) {
    int bits = GEN_BITS[g];
    for (int e = 0; e < NEXT; e++) len[e] = 0;
    for (int k = 0; k < NOUT; k++) {
        uint64_t v = o[k];
        st[0][k] = (uint8_t)v;
        st[1][k] = (uint8_t)(v >> 8);
        st[2][k] = (uint8_t)(v >> 16);
        st[3][k] = (uint8_t)(v >> (bits - 8));
    }
    len[0] = len[1] = len[3] = NOUT;
    len[2] = bits > 16 ? NOUT : 0;
    if (bits >= 31) {
        for (int k = 0; k < 20; k++) {
            uint32_t v = (uint32_t)o[k];
            for (int b = 0; b < 4; b++) { st[4][4 * k + b] = (uint8_t)(v >> (8 * b)); st[5][4 * k + b] = (uint8_t)(v >> (24 - 8 * b)); }
        }
        len[4] = len[5] = 80;
        if (bits == 64) { /* 64-bit generators: LE bytes of each 64-bit word replace le32/be32 */
            for (int k = 0; k < 10; k++) for (int b = 0; b < 8; b++) {
                st[4][8 * k + b] = (uint8_t)(o[k] >> (8 * b)); st[5][8 * k + b] = (uint8_t)(o[k] >> (56 - 8 * b)); }
        }
    }
    for (int k = 0; k < 40; k++) { st[6][2 * k] = (uint8_t)o[k]; st[6][2 * k + 1] = (uint8_t)(o[k] >> 8); }
    len[6] = 80;
    if (bits == 32) { int n = 0; /* Python randrange(256): getrandbits(9) = v >> 23, rejected when >= 256 */
        for (int k = 0; k < NOUT && n < 4 * NOUT; k++) { uint32_t r = (uint32_t)o[k] >> 23; if (r < 256) st[7][n++] = (uint8_t)r; }
        len[7] = n; }
    return NEXT;
}

typedef struct { int g, nt; uint64_t lo, hi; uint8_t t[MAXT][16]; uint32_t pre[MAXT]; uint8_t first[256]; int id; } job_t;
static pthread_mutex_t out_lock = PTHREAD_MUTEX_INITIALIZER;

static void *worker(void *arg) {
    job_t *j = arg;
    uint64_t o[NOUT];
    uint8_t st[NEXT][4 * NOUT];
    int len[NEXT];
    for (uint64_t s = j->lo; s < j->hi; s++) {
        gen(j->g, (uint32_t)s, o);
        extract(j->g, o, st, len);
        for (int e = 0; e < NEXT; e++) {
            int last = len[e] - 16; if (last > MAXOFF) last = MAXOFF;
            for (int p = 0; p <= last; p++) {
                if (!j->first[st[e][p]]) continue;
                uint32_t w; memcpy(&w, st[e] + p, 4);
                for (int t = 0; t < j->nt; t++) if (w == j->pre[t]) {
                    int m = 4; while (m < 16 && st[e][p + m] == j->t[t][m]) m++;
                    pthread_mutex_lock(&out_lock);
                    printf("%s %s %d %" PRIu64 " %d %d\n", GEN_NAMES[j->g], EXT_NAMES[e], p, s, t, m);
                    fflush(stdout);
                    pthread_mutex_unlock(&out_lock);
                }
            }
            /* stride 3: ks[m] = stream[p + 3m] (a masker touching every third byte of one stream) */
            int last3 = len[e] - 46;
            for (int p = 0; p <= last3; p++) {
                if (!j->first[st[e][p]]) continue;
                uint32_t w = (uint32_t)st[e][p] | (uint32_t)st[e][p + 3] << 8 | (uint32_t)st[e][p + 6] << 16 | (uint32_t)st[e][p + 9] << 24;
                for (int t = 0; t < j->nt; t++) if (w == j->pre[t]) {
                    int m = 4; while (m < 16 && st[e][p + 3 * m] == j->t[t][m]) m++;
                    pthread_mutex_lock(&out_lock);
                    printf("%s %s/s3 %d %" PRIu64 " %d %d\n", GEN_NAMES[j->g], EXT_NAMES[e], p, s, t, m);
                    fflush(stdout);
                    pthread_mutex_unlock(&out_lock);
                }
            }
        }
    }
    return NULL;
}

static int hex16(const char *h, uint8_t *b) {
    if (strlen(h) != 32) return -1;
    for (int i = 0; i < 16; i++) { unsigned v; if (sscanf(h + 2 * i, "%2x", &v) != 1) return -1; b[i] = (uint8_t)v; }
    return 0;
}

static void selftest(void) {
    uint64_t o[NOUT];
    /* print first outputs for comparison with independent references (checked by selftest.py) */
    uint32_t seeds[] = {1, 42, 5489, 0};
    for (int g = 0; g < G_COUNT; g++) {
        for (int si = 0; si < 4; si++) {
            gen(g, seeds[si], o);
            printf("%s %u %" PRIu64 " %" PRIu64 " %" PRIu64 "\n", GEN_NAMES[g], seeds[si], o[0], o[1], o[2]);
        }
    }
}

int main(int argc, char **argv) {
    mt_init_genrand(mt_py_base, 19650218u, 624);
    if (argc == 2 && !strcmp(argv[1], "--selftest")) { selftest(); return 0; }
    if ((argc == 6 || argc == 7) && !strcmp(argv[1], "--plant")) { /* --plant GEN SEED EXTRACTION OFFSET [STRIDE] */
        int g = -1, e = -1;
        for (int i = 0; i < G_COUNT; i++) if (!strcmp(argv[2], GEN_NAMES[i])) g = i;
        for (int i = 0; i < NEXT; i++) if (!strcmp(argv[4], EXT_NAMES[i])) e = i;
        int p = atoi(argv[5]);
        if (g < 0 || e < 0) return 2;
        uint64_t o[NOUT]; uint8_t st[NEXT][4 * NOUT]; int len[NEXT];
        gen(g, (uint32_t)strtoul(argv[3], 0, 10), o); extract(g, o, st, len);
        int stride = argc == 7 ? atoi(argv[6]) : 1;
        if (p < 0 || p + 15 * stride + 1 > len[e]) return 3;
        for (int i = 0; i < 16; i++) printf("%02x", st[e][p + stride * i]);
        printf("\n");
        return 0;
    }
    if (argc < 6) { fprintf(stderr, "usage: seedscan GEN THREADS SEED_LO SEED_HI TARGETHEX...\n"); return 2; }
    int g = -1;
    for (int i = 0; i < G_COUNT; i++) if (!strcmp(argv[1], GEN_NAMES[i])) g = i;
    if (g < 0) { fprintf(stderr, "unknown generator %s\n", argv[1]); return 2; }
    int nth = atoi(argv[2]);
    uint64_t lo = strtoull(argv[3], 0, 10), hi = strtoull(argv[4], 0, 10);
    int nt = argc - 5; if (nt > MAXT) nt = MAXT;
    job_t base = {.g = g, .nt = nt};
    for (int t = 0; t < nt; t++) {
        if (hex16(argv[5 + t], base.t[t])) { fprintf(stderr, "bad target %s\n", argv[5 + t]); return 2; }
        memcpy(&base.pre[t], base.t[t], 4);
        base.first[base.t[t][0]] = 1;
    }
    pthread_t th[64]; job_t jobs[64];
    if (nth < 1 || nth > 64) nth = 1;
    for (int i = 0; i < nth; i++) {
        jobs[i] = base; jobs[i].id = i;
        jobs[i].lo = lo + (hi - lo) * i / nth; jobs[i].hi = lo + (hi - lo) * (i + 1) / nth;
        pthread_create(&th[i], 0, worker, &jobs[i]);
    }
    for (int i = 0; i < nth; i++) pthread_join(th[i], 0);
    fprintf(stderr, "done %s %" PRIu64 "..%" PRIu64 "\n", GEN_NAMES[g], lo, hi);
    return 0;
}
