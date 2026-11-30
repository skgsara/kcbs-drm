/*
 * mtsolve.c - stateful family, part 1: symbolic GF(2) state solve for a continuously running MT19937 / MT19937-64.
 *
 * Every tempered output bit of a Mersenne Twister is a GF(2)-linear function of the 19968 bits of the state
 * x[0..N-1] at any fixed position (N = 624 x 32 bits or 312 x 64 bits). Given observed output bits (word index n
 * relative to the first group, bit b, value v) the program builds each bit's row symbolically by running the twist
 * recurrence on bit-vectors, inserts the rows into an incremental echelon form in the given order and, once the rank
 * stops growing, counts how many further (dependent) rows agree with the data. A real MT stream agrees on every
 * dependent row; unrelated data agrees on about half. It stops after DEP dependent rows, back-substitutes a state
 * (free variables 0) and writes it so the caller can predict the remaining keys.
 *
 *   gcc -O3 -march=native mtsolve.c -o mtsolve
 *   mtsolve mt32|mt64 OBS_BIN DEP STATE_OUT [SAT]   OBS_BIN: int32 triples (n, b, v), n non-decreasing
 *   stops once DEP dependent rows were seen and (SAT > 0) no new pivot appeared in the last SAT rows
 *   prints: rows_used rank dependent contradictions last_obs_index
 */
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define NV 19968
#define NW (NV / 64)

static int N, M, WB;
static uint64_t MATA;
static uint64_t *win;          /* circular buffer: N words x WB rows x NW */
static int64_t computed = -1;   /* highest word index computed */
static int tmat[64][64], tlen[64];

static inline uint64_t *rowp(int64_t n, int b) { return win + ((size_t)(n % N) * WB + b) * NW; }

static uint64_t temper(uint64_t y) {
    if (WB == 32) {
        uint32_t x = (uint32_t)y;
        x ^= x >> 11; x ^= (x << 7) & 0x9d2c5680u; x ^= (x << 15) & 0xefc60000u; x ^= x >> 18; return x;
    }
    y ^= (y >> 29) & 0x5555555555555555ULL; y ^= (y << 17) & 0x71D67FFFEDA60000ULL;
    y ^= (y << 37) & 0xFFF7EEE000000000ULL; y ^= y >> 43; return y;
}

static void advance_to(int64_t n) {
    static uint64_t tmp[64][NW];
    while (computed < n) {
        int64_t k = computed + 1;
        if (k < N) {
            for (int b = 0; b < WB; b++) { uint64_t *r = rowp(k, b); memset(r, 0, NW * 8); int v = (int)k * WB + b; r[v >> 6] |= 1ULL << (v & 63); }
        } else {
            int64_t a = k - N, a1 = k - N + 1, am = k - N + M;
            /* y bit j comes from x[a] for j >= 31 (upper mask: 1 bit of 32 / 33 bits of 64), else from x[a+1] */
            for (int i = 0; i < WB; i++) {
                uint64_t *t = tmp[i];
                memcpy(t, rowp(am, i), NW * 8);
                int j = i + 1;
                if (j < WB) {
                    const uint64_t *y = (j >= 31) ? rowp(a, j) : rowp(a1, j);
                    for (int w = 0; w < NW; w++) t[w] ^= y[w];
                }
                if ((MATA >> i) & 1) { const uint64_t *y0 = rowp(a1, 0); for (int w = 0; w < NW; w++) t[w] ^= y0[w]; }
            }
            /* x[a] is no longer needed after this word: overwrite slot k % N == a % N */
            for (int i = 0; i < WB; i++) memcpy(rowp(k, i), tmp[i], NW * 8);
        }
        computed = k;
    }
}

/* echelon storage */
static uint64_t **piv;
static uint8_t *paug;
static int16_t *plast;

int main(int argc, char **argv) {
    if (argc != 5 && argc != 6) { fprintf(stderr, "usage: mtsolve mt32|mt64 OBS_BIN DEP STATE_OUT [SAT]\n"); return 2; }
    long sat = argc == 6 ? atol(argv[5]) : 0, last_pivot = 0;
    if (!strcmp(argv[1], "mt32")) { N = 624; M = 397; WB = 32; MATA = 0x9908b0dfULL; }
    else { N = 312; M = 156; WB = 64; MATA = 0xB5026F5AA96619E9ULL; }
    for (int b = 0; b < WB; b++) tlen[b] = 0;
    for (int a = 0; a < WB; a++) { uint64_t t = temper(1ULL << a); for (int b = 0; b < WB; b++) if ((t >> b) & 1) tmat[b][tlen[b]++] = a; }
    FILE *f = fopen(argv[2], "rb"); if (!f) return 2;
    fseek(f, 0, SEEK_END); long sz = ftell(f); fseek(f, 0, SEEK_SET);
    long nobs = sz / 12; int32_t *obs = malloc(sz); if (fread(obs, 1, sz, f) != (size_t)sz) return 2; fclose(f);
    long dep_target = atol(argv[3]);
    win = aligned_alloc(64, (size_t)N * WB * NW * 8);
    piv = calloc(NV, sizeof(uint64_t *)); paug = calloc(NV, 1); plast = calloc(NV, sizeof(int16_t));
    uint64_t *r = aligned_alloc(64, NW * 8);
    long rank = 0, dep = 0, contra = 0, i;
    for (i = 0; i < nobs && !(dep >= dep_target && (sat == 0 || i - last_pivot > sat)); i++) {
        int64_t n = obs[3 * i]; int b = obs[3 * i + 1]; int v = obs[3 * i + 2] & 1;
        advance_to(n);
        memset(r, 0, NW * 8);
        for (int q = 0; q < tlen[b]; q++) { const uint64_t *x = rowp(n, tmat[b][q]); for (int w = 0; w < NW; w++) r[w] ^= x[w]; }
        int aug = v, placed = 0;
        for (int w = 0; w < NW && !placed; w++) {
            while (r[w]) {
                int col = w * 64 + __builtin_ctzll(r[w]);
                if (piv[col]) {
                    const uint64_t *p = piv[col]; int last = plast[col];
                    for (int x = w; x <= last; x++) r[x] ^= p[x];
                    aug ^= paug[col];
                } else {
                    int last = NW - 1; while (last > w && !r[last]) last--;
                    piv[col] = aligned_alloc(64, NW * 8); memcpy(piv[col], r, NW * 8);
                    paug[col] = (uint8_t)aug; plast[col] = (int16_t)last; rank++; placed = 1; last_pivot = i; break;
                }
            }
        }
        if (!placed) { dep++; contra += aug; }
        if (sat && (i & 16383) == 0) fprintf(stderr, "row %ld rank %ld dep %ld contra %ld\n", i, rank, dep, contra);
    }
    /* back substitution, free variables = 0 */
    uint8_t *sol = calloc(NV, 1);
    uint64_t solw[NW] = {0};
    for (int col = NV - 1; col >= 0; col--) {
        if (!piv[col]) continue;
        const uint64_t *p = piv[col]; uint64_t acc = 0;
        for (int w = col >> 6; w < NW; w++) acc ^= p[w] & solw[w];
        int par = paug[col] ^ __builtin_parityll(acc);
        sol[col] = (uint8_t)par;
        if (par) solw[col >> 6] |= 1ULL << (col & 63);
    }
    FILE *o = fopen(argv[4], "wb");
    for (int k = 0; k < N; k++) {
        uint64_t wv = 0; for (int b = 0; b < WB; b++) if (sol[k * WB + b]) wv |= 1ULL << b;
        fwrite(&wv, 8, 1, o);
    }
    fclose(o);
    printf("%ld %ld %ld %ld %ld\n", i, rank, dep, contra, i - 1);
    return 0;
}
