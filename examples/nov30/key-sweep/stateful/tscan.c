/*
 * tscan.c - stateful family, part 3: per-group time seeds wider than 32 bits.
 *
 * Hypothesis: the transmitter reseeds a library PRNG for every 1.2 s group with a wall-clock value (Unix / NTP / GPS /
 * counter epoch, in s, ms, 1/256 s or us) and draws the 16 text-tail key bytes from it. For each seed in [lo, hi) the
 * generator below is seeded exactly as its library does, NOUT outputs are produced and turned into byte streams, and
 * every target key (all March 16 idle keys, plain / complemented / bit-reversed) is searched at offsets 0..64 with
 * byte strides 1, 2 and 3. A match of the first 4 bytes is extended; lengths >= REPORT_MIN are printed and every
 * length >= 4 is counted per (stream, stride) so the chance rate can be checked against its expectation.
 *
 * Generators (seed = 64-bit unsigned integer):
 *   java_random     new java.util.Random(long seed)                  outputs next(32)
 *   mt19937_64      std::mt19937_64(seed)                            64-bit outputs
 *   python_mt       random.seed(int) (init_by_array, LE 32-bit words of the integer)   32-bit genrand outputs
 *   numpy_pcg64     numpy.random.PCG64(seed) / default_rng(seed) via SeedSequence    64-bit outputs
 *   numpy_mt19937   numpy.random.MT19937(seed) via SeedSequence (first output is key[623], numpy's pos=623) 32-bit
 *
 *   gcc -O3 -march=native -pthread tscan.c -o tscan
 *   tscan run GEN THREADS ENC LO HI TARGETS_BIN [REPORT_MIN]   (TARGETS_BIN: n x 16 raw bytes)
 *   tscan plant GEN SEED STREAM OFFSET STRIDE                    prints the 16-byte key hex
 *   tscan kat ...                                                see main()
 */
#include <inttypes.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define NOUT 112
#define MAXOFF 64
#define NSTREAM 8
#define NSTRIDE 3

enum { G_JAVA, G_MT64, G_PYMT, G_NPPCG, G_NPMT, G_COUNT };
static const char *GEN[G_COUNT] = {"java_random", "mt19937_64", "python_mt", "numpy_pcg64", "numpy_mt19937"};
static const int WIDE[G_COUNT] = {0, 1, 0, 1, 0};
/* stream names per width class */
static const char *S32[NSTREAM] = {"low8", "top8", "le32", "be32", "py_randrange", "jlong_le", "jlong_be", NULL};
static const char *S64[NSTREAM] = {"low8_64", "top8_64", "le64", "be64", "h_low8", "h_top8", "low32_le", NULL};

/* ---------------------------------------------------------------- MT19937 (32-bit) */
static uint32_t mt_py_base[624];
static inline uint32_t mt_temper(uint32_t y) {
    y ^= y >> 11; y ^= (y << 7) & 0x9d2c5680u; y ^= (y << 15) & 0xefc60000u; y ^= y >> 18; return y;
}
static inline uint32_t mt_tw(uint32_t a, uint32_t b, uint32_t m) {
    uint32_t y = (a & 0x80000000u) | (b & 0x7fffffffu);
    return m ^ (y >> 1) ^ ((y & 1u) ? 0x9908b0dfu : 0u);
}
static void mt_init_genrand(uint32_t *mt, uint32_t s) {
    mt[0] = s;
    for (int i = 1; i < 624; i++) mt[i] = 1812433253u * (mt[i - 1] ^ (mt[i - 1] >> 30)) + (uint32_t)i;
}
static void mt_init_by_array(uint32_t *mt, const uint32_t *key, int klen) {
    memcpy(mt, mt_py_base, 624 * 4);
    int i = 1, j = 0;
    for (int k = (624 > klen ? 624 : klen); k; k--) {
        mt[i] = (mt[i] ^ ((mt[i - 1] ^ (mt[i - 1] >> 30)) * 1664525u)) + key[j] + (uint32_t)j;
        i++; j++;
        if (i >= 624) { mt[0] = mt[623]; i = 1; }
        if (j >= klen) j = 0;
    }
    for (int k = 623; k; k--) {
        mt[i] = (mt[i] ^ ((mt[i - 1] ^ (mt[i - 1] >> 30)) * 1566083941u)) - (uint32_t)i;
        i++;
        if (i >= 624) { mt[0] = mt[623]; i = 1; }
    }
    mt[0] = 0x80000000u;
}
/* first n (<= 227) outputs after the first twist of a freshly seeded state */
static void mt_first(const uint32_t *mt, uint64_t *o, int n) {
    for (int i = 0; i < n; i++) o[i] = mt_temper(mt_tw(mt[i], mt[i + 1], mt[i + 397]));
}
/* full block generator (used by the KATs to run past the first block) */
static void mt_block(uint32_t *mt) { /* standard in-place twist of the whole state */
    for (int kk = 0; kk < 624; kk++) {
        uint32_t y = (mt[kk] & 0x80000000u) | (mt[(kk + 1) % 624] & 0x7fffffffu);
        mt[kk] = mt[(kk + 397) % 624] ^ (y >> 1) ^ ((y & 1u) ? 0x9908b0dfu : 0u);
    }
}

/* ---------------------------------------------------------------- MT19937-64 */
static inline uint64_t mt64_temper(uint64_t x) {
    x ^= (x >> 29) & 0x5555555555555555ULL; x ^= (x << 17) & 0x71D67FFFEDA60000ULL;
    x ^= (x << 37) & 0xFFF7EEE000000000ULL; x ^= x >> 43; return x;
}
static inline uint64_t mt64_tw(uint64_t a, uint64_t b, uint64_t m) {
    uint64_t y = (a & 0xFFFFFFFF80000000ULL) | (b & 0x7FFFFFFFULL);
    return m ^ (y >> 1) ^ ((y & 1u) ? 0xB5026F5AA96619E9ULL : 0ULL);
}
static void mt64_init(uint64_t *mt, uint64_t s) {
    mt[0] = s;
    for (int i = 1; i < 312; i++) mt[i] = 6364136223846793005ULL * (mt[i - 1] ^ (mt[i - 1] >> 62)) + (uint64_t)i;
}
static void mt64_init_by_array(uint64_t *mt, const uint64_t *key, int klen) {
    mt64_init(mt, 19650218ULL);
    int i = 1, j = 0;
    for (int k = (312 > klen ? 312 : klen); k; k--) {
        mt[i] = (mt[i] ^ ((mt[i - 1] ^ (mt[i - 1] >> 62)) * 3935559000370003845ULL)) + key[j] + (uint64_t)j;
        i++; j++;
        if (i >= 312) { mt[0] = mt[311]; i = 1; }
        if (j >= klen) j = 0;
    }
    for (int k = 311; k; k--) {
        mt[i] = (mt[i] ^ ((mt[i - 1] ^ (mt[i - 1] >> 62)) * 2862933555777941757ULL)) - (uint64_t)i;
        i++;
        if (i >= 312) { mt[0] = mt[311]; i = 1; }
    }
    mt[0] = 1ULL << 63;
}
static void mt64_first(const uint64_t *mt, uint64_t *o, int n) { /* n <= 156 */
    for (int i = 0; i < n; i++) o[i] = mt64_temper(mt64_tw(mt[i], mt[i + 1], mt[i + 156]));
}
static void mt64_block(uint64_t *mt) {
    for (int kk = 0; kk < 312; kk++) {
        uint64_t y = (mt[kk] & 0xFFFFFFFF80000000ULL) | (mt[(kk + 1) % 312] & 0x7FFFFFFFULL);
        mt[kk] = mt[(kk + 156) % 312] ^ (y >> 1) ^ ((y & 1u) ? 0xB5026F5AA96619E9ULL : 0ULL);
    }
}

/* ---------------------------------------------------------------- numpy SeedSequence (pool_size 4) */
#define SS_INIT_A 0x43b0d7e5u
#define SS_MULT_A 0x931e8875u
#define SS_INIT_B 0x8b51f9ddu
#define SS_MULT_B 0x58f38dedu
#define SS_MIX_L 0xca01f9ddu
#define SS_MIX_R 0x4973f715u
static inline uint32_t ss_hashmix(uint32_t v, uint32_t *hc) {
    v ^= *hc; *hc *= SS_MULT_A; v *= *hc; v ^= v >> 16; return v;
}
static inline uint32_t ss_mix(uint32_t x, uint32_t y) {
    uint32_t r = SS_MIX_L * x - SS_MIX_R * y; r ^= r >> 16; return r;
}
static void ss_pool(const uint32_t *ent, int n, uint32_t *pool) {
    uint32_t hc = SS_INIT_A;
    for (int i = 0; i < 4; i++) pool[i] = ss_hashmix(i < n ? ent[i] : 0u, &hc);
    for (int s = 0; s < 4; s++)
        for (int d = 0; d < 4; d++)
            if (s != d) pool[d] = ss_mix(pool[d], ss_hashmix(pool[s], &hc));
    for (int s = 4; s < n; s++)
        for (int d = 0; d < 4; d++) pool[d] = ss_mix(pool[d], ss_hashmix(ent[s], &hc));
}
static void ss_generate(const uint32_t *pool, uint32_t *out, int n) {
    uint32_t hc = SS_INIT_B;
    for (int i = 0; i < n; i++) {
        uint32_t v = pool[i % 4];
        v ^= hc; hc *= SS_MULT_B; v *= hc; v ^= v >> 16; out[i] = v;
    }
}
static int int_words(uint64_t s, uint32_t *w) { /* numpy / CPython: LE 32-bit words, 0 -> [0] */
    if (s == 0) { w[0] = 0; return 1; }
    int n = 0; while (s) { w[n++] = (uint32_t)s; s >>= 32; } return n;
}

/* ---------------------------------------------------------------- PCG64 (XSL-RR 128/64) */
typedef unsigned __int128 u128;
static const u128 PCG_MULT = (((u128)0x2360ED051FC65DA4ULL) << 64) | 0x4385DF649FCCF645ULL;
typedef struct { u128 s, inc; } pcg_t;
static void pcg_srandom(pcg_t *r, u128 initstate, u128 initseq) {
    r->s = 0; r->inc = (initseq << 1) | 1;
    r->s = r->s * PCG_MULT + r->inc; r->s += initstate; r->s = r->s * PCG_MULT + r->inc;
}
static inline uint64_t pcg_next(pcg_t *r) {
    r->s = r->s * PCG_MULT + r->inc;
    uint64_t x = (uint64_t)(r->s >> 64) ^ (uint64_t)r->s; unsigned rot = (unsigned)(r->s >> 122);
    return (x >> rot) | (x << ((64 - rot) & 63));
}

/* ---------------------------------------------------------------- generators */
static void gen(int g, uint64_t seed, uint64_t *o) {
    switch (g) {
    case G_JAVA: {
        uint64_t s = (seed ^ 0x5DEECE66DULL) & 0xFFFFFFFFFFFFULL;
        for (int k = 0; k < NOUT; k++) { s = (s * 0x5DEECE66DULL + 0xBULL) & 0xFFFFFFFFFFFFULL; o[k] = (uint32_t)(s >> 16); }
        break; }
    case G_MT64: { uint64_t mt[312]; mt64_init(mt, seed); mt64_first(mt, o, NOUT); break; }
    case G_PYMT: { uint32_t mt[624], w[2]; int n = int_words(seed, w); mt_init_by_array(mt, w, n); mt_first(mt, o, NOUT); break; }
    case G_NPPCG: {
        uint32_t w[2], pool[4], st[8]; int n = int_words(seed, w);
        ss_pool(w, n, pool); ss_generate(pool, st, 8);
        uint64_t v[4]; for (int i = 0; i < 4; i++) v[i] = (uint64_t)st[2 * i] | ((uint64_t)st[2 * i + 1] << 32);
        pcg_t r; pcg_srandom(&r, ((u128)v[0] << 64) | v[1], ((u128)v[2] << 64) | v[3]);
        for (int k = 0; k < NOUT; k++) o[k] = pcg_next(&r);
        break; }
    case G_NPMT: {
        uint32_t w[2], pool[4], key[624]; int n = int_words(seed, w);
        ss_pool(w, n, pool); ss_generate(pool, key, 624); key[0] = 0x80000000u;
        o[0] = mt_temper(key[623]);
        for (int k = 1; k < NOUT; k++) o[k] = mt_temper(mt_tw(key[k - 1], key[k], key[k - 1 + 397]));
        break; }
    }
}

/* byte streams; returns their lengths in len[] (0 = unused) */
static void streams(int g, const uint64_t *o, uint8_t st[NSTREAM][4 * NOUT], int *len) {
    for (int e = 0; e < NSTREAM; e++) len[e] = 0;
    if (!WIDE[g]) {
        for (int k = 0; k < NOUT; k++) { st[0][k] = (uint8_t)o[k]; st[1][k] = (uint8_t)(o[k] >> 24); }
        len[0] = len[1] = NOUT;
        for (int k = 0; k < NOUT / 4; k++) for (int b = 0; b < 4; b++) {
            st[2][4 * k + b] = (uint8_t)(o[k] >> (8 * b)); st[3][4 * k + b] = (uint8_t)(o[k] >> (24 - 8 * b)); }
        len[2] = len[3] = NOUT;
        if (g == G_PYMT) { int n = 0; for (int k = 0; k < NOUT; k++) { uint32_t r = (uint32_t)o[k] >> 23; if (r < 256) st[4][n++] = (uint8_t)r; } len[4] = n; }
        if (g == G_JAVA) {
            for (int j = 0; j < NOUT / 8; j++) {
                uint64_t L = (uint64_t)((int64_t)(int32_t)(uint32_t)o[2 * j] * 4294967296LL + (int64_t)(int32_t)(uint32_t)o[2 * j + 1]);
                for (int b = 0; b < 8; b++) { st[5][8 * j + b] = (uint8_t)(L >> (8 * b)); st[6][8 * j + b] = (uint8_t)(L >> (56 - 8 * b)); }
            }
            len[5] = len[6] = NOUT;
        }
    } else {
        for (int k = 0; k < NOUT; k++) { st[0][k] = (uint8_t)o[k]; st[1][k] = (uint8_t)(o[k] >> 56); }
        len[0] = len[1] = NOUT;
        for (int k = 0; k < NOUT / 8; k++) for (int b = 0; b < 8; b++) {
            st[2][8 * k + b] = (uint8_t)(o[k] >> (8 * b)); st[3][8 * k + b] = (uint8_t)(o[k] >> (56 - 8 * b)); }
        len[2] = len[3] = NOUT;
        for (int k = 0; k < NOUT / 2; k++) {
            uint32_t lo = (uint32_t)o[k], hi = (uint32_t)(o[k] >> 32);
            st[4][2 * k] = (uint8_t)lo; st[4][2 * k + 1] = (uint8_t)hi;
            st[5][2 * k] = (uint8_t)(lo >> 24); st[5][2 * k + 1] = (uint8_t)(hi >> 24);
        }
        len[4] = len[5] = NOUT;
        for (int k = 0; k < NOUT / 4; k++) for (int b = 0; b < 4; b++) st[6][4 * k + b] = (uint8_t)(o[k] >> (8 * b));
        len[6] = NOUT;
    }
}

/* ---------------------------------------------------------------- scan */
typedef struct {
    int g, nt, report_min; uint64_t lo, hi; const char *enc;
    const uint8_t *t; const uint32_t *pre_sorted; const int *pre_idx; const uint8_t *bm;
    uint64_t hist[NSTREAM][NSTRIDE][17]; uint64_t lookups[NSTREAM][NSTRIDE];
} job_t;
static pthread_mutex_t out_lock = PTHREAD_MUTEX_INITIALIZER;

static void *worker(void *arg) {
    job_t *j = arg;
    uint64_t o[NOUT];
    static __thread uint8_t st[NSTREAM][4 * NOUT];
    int len[NSTREAM];
    for (uint64_t s = j->lo; s < j->hi; s++) {
        gen(j->g, s, o);
        streams(j->g, o, st, len);
        for (int e = 0; e < NSTREAM; e++) {
            if (!len[e]) continue;
            const uint8_t *b = st[e];
            for (int sd = 1; sd <= NSTRIDE; sd++) {
                int last = len[e] - 1 - 15 * sd; if (last > MAXOFF) last = MAXOFF;
                if (last < 0) continue;
                j->lookups[e][sd - 1] += (uint64_t)(last + 1);
                for (int p = 0; p <= last; p++) {
                    uint32_t k3 = (uint32_t)b[p] | (uint32_t)b[p + sd] << 8 | (uint32_t)b[p + 2 * sd] << 16;
                    { uint32_t k20 = k3 & 0xFFFFFu; if (!(j->bm[k20 >> 3] & (1u << (k20 & 7)))) continue; }
                    uint32_t w = k3 | (uint32_t)b[p + 3 * sd] << 24;
                    /* binary search in the sorted prefixes */
                    int lo = 0, hi = j->nt;
                    while (lo < hi) { int mid = (lo + hi) >> 1; if (j->pre_sorted[mid] < w) lo = mid + 1; else hi = mid; }
                    for (int q = lo; q < j->nt && j->pre_sorted[q] == w; q++) {
                        int t = j->pre_idx[q];
                        const uint8_t *tt = j->t + 16 * t;
                        int m = 4; while (m < 16 && b[p + sd * m] == tt[m]) m++;
                        j->hist[e][sd - 1][m]++;
                        if (m >= j->report_min) {
                            pthread_mutex_lock(&out_lock);
                            printf("M %s %s %s s%d %d %" PRIu64 " %d %d\n", GEN[j->g], j->enc, (WIDE[j->g] ? S64 : S32)[e], sd, p, s, t, m);
                            fflush(stdout);
                            pthread_mutex_unlock(&out_lock);
                        }
                    }
                }
            }
        }
    }
    return NULL;
}

static int gen_index(const char *n) { for (int i = 0; i < G_COUNT; i++) if (!strcmp(n, GEN[i])) return i; return -1; }

static int cmp_pre(const void *a, const void *b) {
    const uint64_t x = *(const uint64_t *)a, y = *(const uint64_t *)b; return x < y ? -1 : x > y;
}

static void print_outs(const char *tag, const uint64_t *o, int n) {
    printf("%s", tag); for (int i = 0; i < n; i++) printf(" %" PRIu64, o[i]); printf("\n");
}

int main(int argc, char **argv) {
    mt_init_genrand(mt_py_base, 19650218u);
    if (argc >= 2 && !strcmp(argv[1], "kat")) {
        uint64_t o[NOUT];
        /* 1. MT19937 init_by_array({0x123,0x234,0x345,0x456}) first 112 outputs via the scan path (mt19937ar.out) */
        { uint32_t mt[624], key[4] = {0x123, 0x234, 0x345, 0x456}; mt_init_by_array(mt, key, 4); mt_first(mt, o, NOUT); print_outs("mt19937ar_init_by_array_first112", o, NOUT); }
        /* python_mt path with the same key passed as an integer is not possible (> 64 bits); check the block path instead */
        { uint32_t mt[624], key[4] = {0x123, 0x234, 0x345, 0x456}; mt_init_by_array(mt, key, 4); uint64_t b[1000];
          int n = 0; while (n < 1000) { mt_block(mt); for (int i = 0; i < 624 && n < 1000; i++) b[n++] = mt_temper(mt[i]); }
          print_outs("mt19937ar_init_by_array_block1000", b, 1000); }
        /* 2. C++ [rand.predef]: default mt19937 (seed 5489) 10000th output */
        { uint32_t mt[624]; mt_init_genrand(mt, 5489u); uint64_t v = 0; int n = 0;
          while (n < 10000) { mt_block(mt); for (int i = 0; i < 624 && n < 10000; i++) { v = mt_temper(mt[i]); n++; } }
          printf("mt19937_default_10000th %" PRIu64 "\n", v); }
        /* 3. CPython test_random reference: init_by_array({61731,24903,614,42143}), 2000 genrand_res53, last ten */
        { uint32_t mt[624], key[4] = {61731, 24903, 614, 42143}; mt_init_by_array(mt, key, 4); int pos = 624; double d[2000];
          for (int i = 0; i < 2000; i++) { uint32_t a, b; if (pos == 624) { mt_block(mt); pos = 0; } a = mt_temper(mt[pos++]) >> 5;
            if (pos == 624) { mt_block(mt); pos = 0; } b = mt_temper(mt[pos++]) >> 6; d[i] = (a * 67108864.0 + b) * (1.0 / 9007199254740992.0); }
          printf("cpython_reference_last10"); for (int i = 1990; i < 2000; i++) printf(" %.17g", d[i]); printf("\n");
          printf("cpython_reference_last10_hex"); for (int i = 1990; i < 2000; i++) printf(" %a", d[i]); printf("\n"); }
        /* 4. MT19937-64 init_by_array64({0x12345,0x23456,0x34567,0x45678}) first 112 via the scan path, and 1000 via blocks */
        { uint64_t mt[312], key[4] = {0x12345ULL, 0x23456ULL, 0x34567ULL, 0x45678ULL}; mt64_init_by_array(mt, key, 4); mt64_first(mt, o, NOUT);
          print_outs("mt19937_64_init_by_array_first112", o, NOUT);
          mt64_init_by_array(mt, key, 4); uint64_t b[1000]; int n = 0;
          while (n < 1000) { mt64_block(mt); for (int i = 0; i < 312 && n < 1000; i++) b[n++] = mt64_temper(mt[i]); }
          print_outs("mt19937_64_init_by_array_block1000", b, 1000); }
        /* 5. std::mt19937_64 default (5489): first output via the scan path and 10000th via blocks */
        { gen(G_MT64, 5489ULL, o); print_outs("mt19937_64_seed5489_first3", o, 3);
          uint64_t mt[312]; mt64_init(mt, 5489ULL); uint64_t v = 0; int n = 0;
          while (n < 10000) { mt64_block(mt); for (int i = 0; i < 312 && n < 10000; i++) { v = mt64_temper(mt[i]); n++; } }
          printf("mt19937_64_default_10000th %" PRIu64 "\n", v); }
        /* 6. SeedSequence reference (O'Neill gist via numpy tests): entropy of 4 words -> generate_state(4) */
        { uint32_t ins[2][4] = {{3735928559u, 195939070u, 229505742u, 305419896u}, {3668361503u, 4165561550u, 1661411377u, 3634257570u}};
          for (int r = 0; r < 2; r++) { uint32_t pool[4], st[4]; ss_pool(ins[r], 4, pool); ss_generate(pool, st, 4);
            printf("seedseq_ref_%d %u %u %u %u\n", r, st[0], st[1], st[2], st[3]); } }
        /* 7. PCG64 reference: pcg64 rng(42u, 54u) first 6 outputs (pcg-cpp check-pcg64.out) */
        { pcg_t r; pcg_srandom(&r, 42, 54); printf("pcg64_42_54"); for (int i = 0; i < 6; i++) printf(" %" PRIu64, pcg_next(&r)); printf("\n"); }
        /* 8. library-conformance outputs for every generator at a few seeds (compared with JDK / CPython / numpy / g++) */
        uint64_t seeds[] = {0, 1, 42, 5489, 1773690583123ULL, 3982679383ULL, 1773690583123456ULL, 4294967296ULL};
        for (int g = 0; g < G_COUNT; g++)
            for (unsigned si = 0; si < sizeof seeds / sizeof *seeds; si++) {
                gen(g, seeds[si], o); printf("gen %s %" PRIu64, GEN[g], seeds[si]);
                for (int i = 0; i < 8; i++) { printf(" %" PRIu64, o[i]); } printf("\n");
            }
        return 0;
    }
    if (argc >= 4 && !strcmp(argv[1], "ss")) { /* ss N W0 [W1 ...]: SeedSequence(entropy words).generate_state(N) */
        int n = atoi(argv[2]), k = argc - 3; uint32_t ent[64], pool[4], out[64];
        for (int i = 0; i < k && i < 64; i++) ent[i] = (uint32_t)strtoul(argv[3 + i], 0, 10);
        ss_pool(ent, k, pool); ss_generate(pool, out, n > 64 ? 64 : n);
        for (int i = 0; i < n && i < 64; i++) printf("%s%u", i ? " " : "", out[i]);
        printf("\n");
        return 0;
    }
    if (argc == 7 && !strcmp(argv[1], "plant")) { /* plant GEN SEED STREAM OFFSET STRIDE */
        int g = gen_index(argv[2]); if (g < 0) return 2;
        uint64_t seed = strtoull(argv[3], 0, 10); int e = -1;
        for (int i = 0; i < NSTREAM; i++) { const char *nm = (WIDE[g] ? S64 : S32)[i]; if (nm && !strcmp(nm, argv[4])) e = i; }
        int p = atoi(argv[5]), sd = atoi(argv[6]);
        uint64_t o[NOUT]; uint8_t st[NSTREAM][4 * NOUT]; int len[NSTREAM];
        gen(g, seed, o); streams(g, o, st, len);
        if (e < 0 || !len[e] || p + 15 * sd >= len[e]) return 3;
        for (int i = 0; i < 16; i++) printf("%02x", st[e][p + sd * i]);
        printf("\n");
        return 0;
    }
    if ((argc == 8 || argc == 9) && !strcmp(argv[1], "run")) {
        int g = gen_index(argv[2]); if (g < 0) { fprintf(stderr, "unknown gen\n"); return 2; }
        int nth = atoi(argv[3]); const char *enc = argv[4];
        uint64_t lo = strtoull(argv[5], 0, 10), hi = strtoull(argv[6], 0, 10);
        FILE *f = fopen(argv[7], "rb"); if (!f) return 2;
        fseek(f, 0, SEEK_END); long sz = ftell(f); fseek(f, 0, SEEK_SET);
        int nt = (int)(sz / 16); uint8_t *t = malloc(sz); if (fread(t, 1, sz, f) != (size_t)sz) return 2; fclose(f);
        int report_min = argc == 9 ? atoi(argv[8]) : 6;
        uint8_t *bm = calloc(1 << 17, 1); /* 2^20-bit prefilter on the first 20 bits (fits in L2) */
        uint64_t *pk = malloc(8 * nt);
        for (int i = 0; i < nt; i++) {
            uint32_t w = (uint32_t)t[16 * i] | (uint32_t)t[16 * i + 1] << 8 | (uint32_t)t[16 * i + 2] << 16 | (uint32_t)t[16 * i + 3] << 24;
            uint32_t k20 = w & 0xFFFFFu; bm[k20 >> 3] |= (uint8_t)(1u << (k20 & 7));
            pk[i] = ((uint64_t)w << 32) | (uint32_t)i;
        }
        qsort(pk, nt, 8, cmp_pre);
        uint32_t *pre = malloc(4 * nt); int *idx = malloc(sizeof(int) * nt);
        for (int i = 0; i < nt; i++) { pre[i] = (uint32_t)(pk[i] >> 32); idx[i] = (int)(uint32_t)pk[i]; }
        if (nth < 1 || nth > 16) nth = 1;
        pthread_t th[16]; job_t *jobs = calloc(nth, sizeof(job_t));
        for (int i = 0; i < nth; i++) {
            jobs[i] = (job_t){.g = g, .nt = nt, .report_min = report_min, .enc = enc, .t = t, .pre_sorted = pre, .pre_idx = idx, .bm = bm};
            jobs[i].lo = lo + (hi - lo) * i / nth; jobs[i].hi = lo + (hi - lo) * (i + 1) / nth;
            pthread_create(&th[i], 0, worker, &jobs[i]);
        }
        for (int i = 0; i < nth; i++) pthread_join(th[i], 0);
        /* summary: lookups and length histogram per stream/stride */
        for (int e = 0; e < NSTREAM; e++) for (int sd = 0; sd < NSTRIDE; sd++) {
            uint64_t L = 0, h[17] = {0};
            for (int i = 0; i < nth; i++) { L += jobs[i].lookups[e][sd]; for (int m = 4; m <= 16; m++) h[m] += jobs[i].hist[e][sd][m]; }
            if (!L) continue;
            printf("H %s %s %s s%d lookups %" PRIu64, GEN[g], enc, (WIDE[g] ? S64 : S32)[e], sd + 1, L);
            for (int m = 4; m <= 16; m++) printf(" %" PRIu64, h[m]);
            printf("\n");
        }
        printf("D %s %s %" PRIu64 " %" PRIu64 " targets %d\n", GEN[g], enc, lo, hi, nt);
        return 0;
    }
    fprintf(stderr, "usage: tscan kat | plant GEN SEED STREAM OFFSET STRIDE | run GEN THREADS ENC LO HI TARGETS_BIN [REPORT_MIN]\n");
    return 2;
}
