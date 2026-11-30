/* 3GPP confidentiality algorithms and SRTP AES-CM as text-tail key generators, plus a scoring engine.
 *
 *   gcc -O3 -march=native -fopenmp -shared -fPIC -o libgpp.so gpp.c
 *
 * Primitives (all certified by kat.py against the official test data before any sweep result is used):
 *   SNOW 3G / UEA2 / 128-EEA1   ETSI/SAGE UEA2&UIA2 Doc 1 v2.1 + Doc 2 v1.1 (structure of the Annex 4 listings)
 *   ZUC / 128-EEA3              ETSI/SAGE 128-EEA3&128-EIA3 Doc 1 v1.8 + Doc 2 v1.6
 *   KASUMI / f8 (UEA1)          3GPP TS 35.201 / 35.202
 *   AES-128 (AES-NI), CTR mode  128-EEA2 per 3GPP TS 33.401 B.1.3; SRTP AES-CM + KDF per RFC 3711 4.1.1 / 4.3
 * S-boxes and constants are parsed from the official documents by gen_tables.py.
 *
 * Engine: for every (key, outer parameters, transform, extraction) it predicts ks[0..15] for each corpus row and
 * computes, against each supplied target set, the same raw counts as match.score: exact16, the maximum of the
 * byte_equal / perm_equal counts (both scored with binom.sf(c-1, n, 1/256)) and the maximum of the xor_const /
 * add_const max-bin counts (both scored with 256 * binom.sf). sweep.py turns them into p-values and re-scores the
 * strongest hypotheses with match.score itself.
 */
#include <stdint.h>
#include <string.h>
#include <stdlib.h>
#include <immintrin.h>
#include "tables.h"

typedef uint8_t u8;
typedef uint16_t u16;
typedef uint32_t u32;
typedef uint64_t u64;

static inline u32 rol32(u32 x, int n) { return (x << n) | (x >> (32 - n)); }
static inline u32 be32(const u8 *p) { return ((u32)p[0] << 24) | ((u32)p[1] << 16) | ((u32)p[2] << 8) | p[3]; }
static inline void put32(u8 *p, u32 v) { p[0] = v >> 24; p[1] = v >> 16; p[2] = v >> 8; p[3] = v; }

/* ============================================================== ZUC (Doc 2 v1.6) */
static inline u32 zuc_add(u32 a, u32 b) { u32 c = a + b; return (c & 0x7FFFFFFF) + (c >> 31); }
static inline u32 zuc_rot31(u32 a, int k) { return ((a << k) | (a >> (31 - k))) & 0x7FFFFFFF; }
static inline u32 zuc_L1(u32 x) { return x ^ rol32(x, 2) ^ rol32(x, 10) ^ rol32(x, 18) ^ rol32(x, 24); }
static inline u32 zuc_L2(u32 x) { return x ^ rol32(x, 8) ^ rol32(x, 14) ^ rol32(x, 22) ^ rol32(x, 30); }
static inline u32 zuc_S(u32 x) {
    return ((u32)ZUC_S0[x >> 24] << 24) | ((u32)ZUC_S1[(x >> 16) & 0xFF] << 16) |
           ((u32)ZUC_S0[(x >> 8) & 0xFF] << 8) | ZUC_S1[x & 0xFF];
}

/* nwords of keystream for key[16], iv[16] */
void zuc_keystream(const u8 *key, const u8 *iv, u32 *z, int nwords) {
    u32 sbuf[16 + 33 + 256], *s = nwords > 256 ? malloc(sizeof(u32) * (16 + 33 + nwords)) : sbuf;
    int nclk = 33 + nwords;
    for (int i = 0; i < 16; i++) s[i] = ((u32)key[i] << 23) | (ZUC_D[i] << 8) | iv[i];
    u32 R1 = 0, R2 = 0;
    for (int t = 0; t < nclk; t++) {
        u32 *S = s + t;
        u32 X0 = ((S[15] & 0x7FFF8000) << 1) | (S[14] & 0xFFFF);
        u32 X1 = ((S[11] & 0xFFFF) << 16) | (S[9] >> 15);
        u32 X2 = ((S[7] & 0xFFFF) << 16) | (S[5] >> 15);
        u32 X3 = ((S[2] & 0xFFFF) << 16) | (S[0] >> 15);
        u32 W = (X0 ^ R1) + R2;
        u32 W1 = R1 + X1, W2 = R2 ^ X2;
        R1 = zuc_S(zuc_L1((W1 << 16) | (W2 >> 16)));
        R2 = zuc_S(zuc_L2((W2 << 16) | (W1 >> 16)));
        u32 v = S[0];
        v = zuc_add(v, zuc_rot31(S[0], 8));
        v = zuc_add(v, zuc_rot31(S[4], 20));
        v = zuc_add(v, zuc_rot31(S[10], 21));
        v = zuc_add(v, zuc_rot31(S[13], 17));
        v = zuc_add(v, zuc_rot31(S[15], 15));
        if (t < 32) v = zuc_add(v, W >> 1);          /* initialisation mode */
        if (v == 0) v = 0x7FFFFFFF;
        S[16] = v;
        if (t >= 33) z[t - 33] = W ^ X3;             /* t == 32: first work-mode step, output discarded */
    }
    if (s != sbuf) free(s);
}

/* ============================================================== SNOW 3G (Doc 2 v1.1) */
static u32 SNOW_MULa[256], SNOW_DIVa[256], SNOW_T1[4][256], SNOW_T2[4][256];
static int snow_ready = 0;
static u8 mulx(u8 v, u8 c) { return (v & 0x80) ? (u8)((v << 1) ^ c) : (u8)(v << 1); }
static u8 mulxpow(u8 v, int i, u8 c) { while (i--) v = mulx(v, c); return v; }
static void snow_init_tables(void) {
    if (snow_ready) return;
    for (int c = 0; c < 256; c++) {
        SNOW_MULa[c] = ((u32)mulxpow(c, 23, 0xA9) << 24) | ((u32)mulxpow(c, 245, 0xA9) << 16) |
                       ((u32)mulxpow(c, 48, 0xA9) << 8) | mulxpow(c, 239, 0xA9);
        SNOW_DIVa[c] = ((u32)mulxpow(c, 16, 0xA9) << 24) | ((u32)mulxpow(c, 39, 0xA9) << 16) |
                       ((u32)mulxpow(c, 6, 0xA9) << 8) | mulxpow(c, 64, 0xA9);
        /* S1/S2 as four column tables: S(w) = T[0][w0] ^ T[1][w1] ^ T[2][w2] ^ T[3][w3] */
        for (int k = 0; k < 2; k++) {
            u8 s = k ? SNOW_SQ[c] : SNOW_SR[c];
            u8 p = k ? 0x69 : 0x1B;
            u8 m = mulx(s, p), m1 = m ^ s;
            u32 (*T)[256] = k ? SNOW_T2 : SNOW_T1;
            /* column for input byte w0: r0 = m, r1 = m^s, r2 = s, r3 = s */
            T[0][c] = ((u32)m << 24) | ((u32)m1 << 16) | ((u32)s << 8) | s;
            /* w1: r0 = s, r1 = m, r2 = m^s, r3 = s */
            T[1][c] = ((u32)s << 24) | ((u32)m << 16) | ((u32)m1 << 8) | s;
            /* w2: r0 = s, r1 = s, r2 = m, r3 = m^s */
            T[2][c] = ((u32)s << 24) | ((u32)s << 16) | ((u32)m << 8) | m1;
            /* w3: r0 = m^s, r1 = s, r2 = s, r3 = m */
            T[3][c] = ((u32)m1 << 24) | ((u32)s << 16) | ((u32)s << 8) | m;
        }
    }
    snow_ready = 1;
}
static inline u32 snow_S(u32 (*T)[256], u32 w) {
    return T[0][w >> 24] ^ T[1][(w >> 16) & 0xFF] ^ T[2][(w >> 8) & 0xFF] ^ T[3][w & 0xFF];
}

/* k[4], iv[4] as in the SAGE Initialize(k, IV); nwords keystream words */
void snow3g_keystream_words(const u32 *k, const u32 *IV, u32 *z, int nwords) {
    u32 sbuf[16 + 33 + 256], *s = nwords > 256 ? malloc(sizeof(u32) * (16 + 33 + nwords)) : sbuf;
    snow_init_tables();
    s[15] = k[3] ^ IV[0]; s[14] = k[2]; s[13] = k[1]; s[12] = k[0] ^ IV[1];
    s[11] = k[3] ^ 0xFFFFFFFF; s[10] = k[2] ^ 0xFFFFFFFF ^ IV[2]; s[9] = k[1] ^ 0xFFFFFFFF ^ IV[3];
    s[8] = k[0] ^ 0xFFFFFFFF; s[7] = k[3]; s[6] = k[2]; s[5] = k[1]; s[4] = k[0];
    s[3] = k[3] ^ 0xFFFFFFFF; s[2] = k[2] ^ 0xFFFFFFFF; s[1] = k[1] ^ 0xFFFFFFFF; s[0] = k[0] ^ 0xFFFFFFFF;
    u32 R1 = 0, R2 = 0, R3 = 0;
    int nclk = 33 + nwords;
    for (int t = 0; t < nclk; t++) {
        u32 *S = s + t;
        u32 F = (S[15] + R1) ^ R2;                    /* ClockFSM */
        u32 r = R2 + (R3 ^ S[5]);
        R3 = snow_S(SNOW_T2, R2);
        R2 = snow_S(SNOW_T1, R1);
        R1 = r;
        if (t >= 33) z[t - 33] = F ^ S[0];            /* keystream mode: z = F ^ s0 before the LFSR clock */
        u32 v = (S[0] << 8) ^ SNOW_MULa[S[0] >> 24] ^ S[2] ^ (S[11] >> 8) ^ SNOW_DIVa[S[11] & 0xFF];
        if (t < 32) v ^= F;                           /* initialisation mode */
        S[16] = v;
    }
    if (s != sbuf) free(s);
}

void snow3g_keystream(const u8 *key, const u8 *iv, u32 *z, int nwords) {
    u32 k[4], IV[4];
    for (int i = 0; i < 4; i++) { k[i] = be32(key + 4 * i); IV[i] = be32(iv + 4 * i); }
    snow3g_keystream_words(k, IV, z, nwords);
}

/* ============================================================== KASUMI (TS 35.202) */
typedef struct { u16 KL1[8], KL2[8], KO1[8], KO2[8], KO3[8], KI1[8], KI2[8], KI3[8]; } kasumi_ks;
static inline u16 rol16(u16 x, int n) { return (u16)((x << n) | (x >> (16 - n))); }
void kasumi_schedule(const u8 *k, kasumi_ks *ks) {
    static const u16 C[8] = {0x0123, 0x4567, 0x89AB, 0xCDEF, 0xFEDC, 0xBA98, 0x7654, 0x3210};
    u16 key[8], kp[8];
    for (int n = 0; n < 8; n++) { key[n] = (u16)((k[2 * n] << 8) | k[2 * n + 1]); kp[n] = key[n] ^ C[n]; }
    for (int n = 0; n < 8; n++) {
        ks->KL1[n] = rol16(key[n], 1);
        ks->KL2[n] = kp[(n + 2) & 7];
        ks->KO1[n] = rol16(key[(n + 1) & 7], 5);
        ks->KO2[n] = rol16(key[(n + 5) & 7], 8);
        ks->KO3[n] = rol16(key[(n + 6) & 7], 13);
        ks->KI1[n] = kp[(n + 4) & 7];
        ks->KI2[n] = kp[(n + 3) & 7];
        ks->KI3[n] = kp[(n + 7) & 7];
    }
}
static inline u16 kas_FI(u16 in, u16 sub) {
    u16 nine = in >> 7, seven = in & 0x7F;
    nine = KAS_S9[nine] ^ seven;
    seven = KAS_S7[seven] ^ (nine & 0x7F);
    seven ^= sub >> 9;
    nine ^= sub & 0x1FF;
    nine = KAS_S9[nine] ^ seven;
    seven = KAS_S7[seven] ^ (nine & 0x7F);
    return (u16)((seven << 9) + nine);
}
static inline u32 kas_FO(const kasumi_ks *k, u32 in, int i) {
    u16 l = in >> 16, r = (u16)in;
    l ^= k->KO1[i]; l = kas_FI(l, k->KI1[i]); l ^= r;
    r ^= k->KO2[i]; r = kas_FI(r, k->KI2[i]); r ^= l;
    l ^= k->KO3[i]; l = kas_FI(l, k->KI3[i]); l ^= r;
    return ((u32)r << 16) + l;
}
static inline u32 kas_FL(const kasumi_ks *k, u32 in, int i) {
    u16 l = in >> 16, r = (u16)in;
    u16 a = l & k->KL1[i]; r ^= rol16(a, 1);
    u16 b = r | k->KL2[i]; l ^= rol16(b, 1);
    return ((u32)l << 16) + r;
}
static inline u64 kasumi_enc(const kasumi_ks *k, u64 x) {
    u32 left = x >> 32, right = (u32)x, t;
    for (int n = 0; n < 8;) {
        t = kas_FL(k, left, n); t = kas_FO(k, t, n++); right ^= t;
        t = kas_FO(k, right, n); t = kas_FL(k, t, n++); left ^= t;
    }
    return ((u64)left << 32) | right;
}
void kasumi_block(const u8 *key, const u8 *in, u8 *out) {
    kasumi_ks k; kasumi_schedule(key, &k);
    u64 x = ((u64)be32(in) << 32) | be32(in + 4);
    x = kasumi_enc(&k, x);
    put32(out, x >> 32); put32(out + 4, (u32)x);
}
/* f8 keystream with precomputed schedules for CK and CK^0x55.. */
static void kasumi_f8_ks(const kasumi_ks *kck, const kasumi_ks *kmod, u32 count, int bearer, int dir, u8 *out, int nbytes) {
    u64 A = ((u64)count << 32) | ((u64)(((bearer << 3) | (dir << 2)) & 0xFF) << 24);
    A = kasumi_enc(kmod, A);
    u64 ksb = 0;
    for (int blk = 0, pos = 0; pos < nbytes; blk++) {
        ksb = kasumi_enc(kck, A ^ ksb ^ (u64)(u16)blk);
        for (int j = 0; j < 8 && pos < nbytes; j++, pos++) out[pos] = (u8)(ksb >> (56 - 8 * j));
    }
}
void kasumi_f8_keystream(const u8 *key, u32 count, int bearer, int dir, u8 *out, int nbytes) {
    kasumi_ks kck, kmod; u8 mk[16];
    for (int i = 0; i < 16; i++) mk[i] = key[i] ^ 0x55;
    kasumi_schedule(key, &kck); kasumi_schedule(mk, &kmod);
    kasumi_f8_ks(&kck, &kmod, count, bearer, dir, out, nbytes);
}
void kasumi_iterate(const u8 *key, u8 *block, int times) {
    kasumi_ks k; kasumi_schedule(key, &k);
    u64 x = ((u64)be32(block) << 32) | be32(block + 4);
    while (times--) x = kasumi_enc(&k, x);
    put32(block, x >> 32); put32(block + 4, (u32)x);
}

/* ============================================================== AES-128 (AES-NI) */
typedef struct { __m128i rk[11]; } aes_ks;
#define EXPAND(i, rc) do { __m128i t = _mm_aeskeygenassist_si128(k, rc); t = _mm_shuffle_epi32(t, 0xFF); \
    k = _mm_xor_si128(k, _mm_slli_si128(k, 4)); k = _mm_xor_si128(k, _mm_slli_si128(k, 4)); \
    k = _mm_xor_si128(k, _mm_slli_si128(k, 4)); k = _mm_xor_si128(k, t); ks->rk[i] = k; } while (0)
void aes_schedule(const u8 *key, aes_ks *ks) {
    __m128i k = _mm_loadu_si128((const __m128i *)key);
    ks->rk[0] = k;
    EXPAND(1, 0x01); EXPAND(2, 0x02); EXPAND(3, 0x04); EXPAND(4, 0x08); EXPAND(5, 0x10);
    EXPAND(6, 0x20); EXPAND(7, 0x40); EXPAND(8, 0x80); EXPAND(9, 0x1B); EXPAND(10, 0x36);
}
static inline __m128i aes_enc(const aes_ks *ks, __m128i b) {
    b = _mm_xor_si128(b, ks->rk[0]);
    for (int i = 1; i < 10; i++) b = _mm_aesenc_si128(b, ks->rk[i]);
    return _mm_aesenclast_si128(b, ks->rk[10]);
}
void aes128_block(const u8 *key, const u8 *in, u8 *out) {
    aes_ks ks; aes_schedule(key, &ks);
    _mm_storeu_si128((__m128i *)out, aes_enc(&ks, _mm_loadu_si128((const __m128i *)in)));
}
/* big-endian 128-bit counter block + j, then AES; nbytes of keystream */
static void aes_ctr(const aes_ks *ks, const u8 *iv, u8 *out, int nbytes) {
    u8 ctr[16], blk[16];
    memcpy(ctr, iv, 16);
    for (int pos = 0; pos < nbytes; pos += 16) {
        _mm_storeu_si128((__m128i *)blk, aes_enc(ks, _mm_loadu_si128((const __m128i *)ctr)));
        memcpy(out + pos, blk, nbytes - pos < 16 ? nbytes - pos : 16);
        for (int i = 15; i >= 0; i--) if (++ctr[i]) break;   /* full 128-bit increment */
    }
}
void aes_ctr_keystream(const u8 *key, const u8 *iv, u8 *out, int nbytes) {
    aes_ks ks; aes_schedule(key, &ks); aes_ctr(&ks, iv, out, nbytes);
}

/* ============================================================== 3GPP constructions */
static void eea_iv(u32 count, int bearer, int dir, u8 *iv) {   /* COUNT || BEARER || DIR || 0^26 || 0^64 */
    memset(iv, 0, 16);
    put32(iv, count);
    iv[4] = (u8)(((bearer << 3) | (dir << 2)) & 0xFC);
}
void eea1_keystream(const u8 *key, u32 count, int bearer, int dir, u8 *out, int nbytes) {
    u32 k[4], IV[4], zbuf[64];
    int nw = (nbytes + 3) / 4;
    u32 *z = nw > 64 ? malloc(sizeof(u32) * nw) : zbuf;
    for (int i = 0; i < 4; i++) k[3 - i] = be32(key + 4 * i);   /* f8: K[3] = CK[0..31] */
    IV[3] = count; IV[2] = ((u32)bearer << 27) | ((u32)(dir & 1) << 26); IV[1] = IV[3]; IV[0] = IV[2];
    snow3g_keystream_words(k, IV, z, nw);
    for (int i = 0; i < nbytes; i++) out[i] = (u8)(z[i / 4] >> (24 - 8 * (i % 4)));
    if (z != zbuf) free(z);
}
void eea2_keystream(const u8 *key, u32 count, int bearer, int dir, u8 *out, int nbytes) {
    u8 iv[16]; eea_iv(count, bearer, dir, iv); aes_ctr_keystream(key, iv, out, nbytes);
}
void eea3_keystream(const u8 *key, u32 count, int bearer, int dir, u8 *out, int nbytes) {
    u8 iv[16]; u32 zbuf[64];
    int nw = (nbytes + 3) / 4;
    u32 *z = nw > 64 ? malloc(sizeof(u32) * nw) : zbuf;
    eea_iv(count, bearer, dir, iv);
    memcpy(iv + 8, iv, 8);
    zuc_keystream(key, iv, z, nw);
    for (int i = 0; i < nbytes; i++) out[i] = (u8)(z[i / 4] >> (24 - 8 * (i % 4)));
    if (z != zbuf) free(z);
}

/* ============================================================== SRTP (RFC 3711) */
/* PRF: AES-CM keystream with IV = x * 2^16, x = key_id XOR master_salt (key_id = label || r, r = 0 when kdr = 0) */
void srtp_kdf(const u8 *master_key, const u8 *master_salt14, int label, u8 *out, int nbytes) {
    u8 iv[16] = {0};
    memcpy(iv, master_salt14, 14);
    iv[7] ^= (u8)label;                                /* label sits 7 octets from the right of the 14-octet value */
    aes_ctr_keystream(master_key, iv, out, nbytes);
}
/* IV = (k_s * 2^16) XOR (SSRC * 2^64) XOR (i * 2^16) */
void srtp_iv(const u8 *salt14, u32 ssrc, u64 index48, u8 *iv) {
    memset(iv, 0, 16);
    memcpy(iv, salt14, 14);
    for (int j = 0; j < 4; j++) iv[4 + j] ^= (u8)(ssrc >> (24 - 8 * j));
    for (int j = 0; j < 6; j++) iv[8 + j] ^= (u8)(index48 >> (40 - 8 * j));
}

/* ============================================================== engine */
#define NV 7
#define NT 3
#define NE 6
#define NSSRC 33
#define KSB 64

static inline u32 count_variant(int v, u32 c) {
    switch (v) {
    case 0: return c;
    case 1: return c - 1;
    case 2: return c + 1;
    case 3: return 3 * c;
    case 4: return 3 * c + 1;
    case 5: return 3 * c + 2;
    default: return __builtin_bswap32(c);
    }
}
static inline u32 ssrc_value(int s) { return s < 32 ? (u32)s : 0x4B434253u; /* 'KCBS' */ }

static inline u8 bitrev8(u8 x) {
    x = (u8)((x & 0xF0) >> 4 | (x & 0x0F) << 4);
    x = (u8)((x & 0xCC) >> 2 | (x & 0x33) << 2);
    return (u8)((x & 0xAA) >> 1 | (x & 0x55) << 1);
}
static void transform(const u8 *in, u8 *out, int t) {
    if (t == 0) memcpy(out, in, KSB);
    else if (t == 1) for (int i = 0; i < KSB; i++) out[i] = in[(i & ~3) | (3 - (i & 3))];
    else for (int i = 0; i < KSB; i++) out[i] = bitrev8(in[i]);
}
static void extract(const u8 *ks, u8 *out, int e) {
    if (e == 0) memcpy(out, ks, 16);
    else if (e == 1) memcpy(out, ks + 16, 16);
    else if (e == 2) memcpy(out, ks + 44, 16);
    else for (int i = 0; i < 16; i++) out[i] = ks[3 * i + (e - 3)];
}

/* outer dims per construction: cons 0..3 -> (v 7, bearer 32, dir 2); cons 4 (SRTP) -> (kdf mode 3, ssrc 33, v 7) */
static void outer_dims(int cons, int *A, int *B, int *C) {
    if (cons < 4) { *A = NV; *B = 32; *C = 2; } else { *A = 3; *B = NSSRC; *C = NV; }
}
long long hyp_per_key(int cons) { int A, B, C; outer_dims(cons, &A, &B, &C); return (long long)A * B * C * NT * NE; }

typedef struct {
    int cons;
    u8 key[16];
    aes_ks aes;
    kasumi_ks kck, kmod;
    u8 salt[3][14];          /* SRTP session salts per kdf mode */
    aes_ks sess[3];          /* SRTP session keys per kdf mode */
} keyctx;

static void keyctx_init(keyctx *kc, int cons, const u8 *key) {
    kc->cons = cons;
    memcpy(kc->key, key, 16);
    if (cons == 1) aes_schedule(key, &kc->aes);
    if (cons == 3) {
        u8 mk[16];
        for (int i = 0; i < 16; i++) mk[i] = key[i] ^ 0x55;
        kasumi_schedule(key, &kc->kck); kasumi_schedule(mk, &kc->kmod);
    }
    if (cons == 4) {
        static const u8 zero14[14] = {0};
        u8 ke[16];
        /* mode 0: SRTP labels 0x00 / 0x02; mode 1: SRTCP labels 0x03 / 0x05; mode 2: key used directly, salt 0 */
        srtp_kdf(key, zero14, 0x00, ke, 16); aes_schedule(ke, &kc->sess[0]); srtp_kdf(key, zero14, 0x02, kc->salt[0], 14);
        srtp_kdf(key, zero14, 0x03, ke, 16); aes_schedule(ke, &kc->sess[1]); srtp_kdf(key, zero14, 0x05, kc->salt[1], 14);
        aes_schedule(key, &kc->sess[2]); memset(kc->salt[2], 0, 14);
    }
}

/* 64 keystream bytes for one row under outer parameters (a, b, c) */
static void gen_ks(const keyctx *kc, int a, int b, int c, u32 counter, u8 *ks) {
    if (kc->cons < 4) {
        u32 cnt = count_variant(a, counter);
        switch (kc->cons) {
        case 0: eea1_keystream(kc->key, cnt, b, c, ks, KSB); break;
        case 1: { u8 iv[16]; eea_iv(cnt, b, c, iv); aes_ctr(&kc->aes, iv, ks, KSB); } break;
        case 2: eea3_keystream(kc->key, cnt, b, c, ks, KSB); break;
        default: kasumi_f8_ks(&kc->kck, &kc->kmod, cnt, b, c, ks, KSB); break;
        }
    } else {
        u8 iv[16];
        srtp_iv(kc->salt[a], ssrc_value(b), (u64)count_variant(c, counter), iv);
        aes_ctr(&kc->sess[a], iv, ks, KSB);
    }
}

/* raw statistics, same counts as match.score: out[0]=exact16, out[1]=max(byte_equal, perm_equal i!=j),
   out[2]=max(xor_const, add_const) */
void stats(const u8 *pred, const u8 *tru, int n, u16 *out) {
    u32 perm[16][16];
    memset(perm, 0, sizeof perm);
    __m128i acc[16];
    int exact = 0;
    for (int r = 0; r < 16; r++) acc[r] = _mm_setzero_si128();
    int pending = 0;
#define ROT(r) acc[r] = _mm_sub_epi8(acc[r], _mm_cmpeq_epi8(p, _mm_alignr_epi8(t, t, r)))
    for (int row = 0; row < n; row++) {
        __m128i p = _mm_loadu_si128((const __m128i *)(pred + 16 * row));
        __m128i t = _mm_loadu_si128((const __m128i *)(tru + 16 * row));
        __m128i e0 = _mm_cmpeq_epi8(p, t);
        exact += _mm_movemask_epi8(e0) == 0xFFFF;
        acc[0] = _mm_sub_epi8(acc[0], e0);
        ROT(1); ROT(2); ROT(3); ROT(4); ROT(5); ROT(6); ROT(7); ROT(8);
        ROT(9); ROT(10); ROT(11); ROT(12); ROT(13); ROT(14); ROT(15);
        if (++pending == 255 || row == n - 1) {
            for (int r = 0; r < 16; r++) {
                u8 tmp[16];
                _mm_storeu_si128((__m128i *)tmp, acc[r]);
                for (int i = 0; i < 16; i++) perm[r][i] += tmp[i];
                acc[r] = _mm_setzero_si128();
            }
            pending = 0;
        }
    }
#undef ROT
    u32 mbe = 0;
    for (int r = 0; r < 16; r++) for (int i = 0; i < 16; i++) if (perm[r][i] > mbe) mbe = perm[r][i];
    /* perm[r][i] = #rows with pred[i] == true[(i + r) % 16]: r = 0 is byte_equal, r != 0 covers every perm_equal pair */
    u16 hx[16][256], ha[16][256];
    memset(hx, 0, sizeof hx); memset(ha, 0, sizeof ha);
    for (int row = 0; row < n; row++) {
        const u8 *p = pred + 16 * row, *t = tru + 16 * row;
        for (int j = 0; j < 16; j++) { hx[j][p[j] ^ t[j]]++; ha[j][(u8)(t[j] - p[j])]++; }
    }
    __m512i mx = _mm512_setzero_si512();
    for (int j = 0; j < 16; j++)
        for (int q = 0; q < 256; q += 32) {
            mx = _mm512_max_epu16(mx, _mm512_loadu_si512((const void *)&hx[j][q]));
            mx = _mm512_max_epu16(mx, _mm512_loadu_si512((const void *)&ha[j][q]));
        }
    u16 tmp[32]; _mm512_storeu_si512((void *)tmp, mx);
    u16 mxa = 0;
    for (int i = 0; i < 32; i++) if (tmp[i] > mxa) mxa = tmp[i];
    out[0] = (u16)exact; out[1] = (u16)mbe; out[2] = mxa;
}

/* predictions for one hypothesis (for cross-checking against match.score in Python) */
void predict(int cons, const u8 *key, int a, int b, int c, int t, int e, int n, const u32 *counters, u8 *out) {
    keyctx *kc = aligned_alloc(64, (sizeof(keyctx) + 63) / 64 * 64);
    keyctx_init(kc, cons, key);
    u8 ks[KSB], kt[KSB];
    for (int r = 0; r < n; r++) {
        gen_ks(kc, a, b, c, counters[r], ks);
        transform(ks, kt, t);
        extract(kt, out + 16 * r, e);
    }
    free(kc);
}

/* raw keystream for one row (KAT / debugging) */
void keystream64(int cons, const u8 *key, int a, int b, int c, u32 counter, u8 *out) {
    keyctx *kc = aligned_alloc(64, (sizeof(keyctx) + 63) / 64 * 64);
    keyctx_init(kc, cons, key);
    gen_ks(kc, a, b, c, counter, out);
    free(kc);
}

/* Full sweep for one construction. out: [nkeys][A][B][C][NT][NE][ntarg][3] uint16 */
void engine(int cons, int nkeys, const u8 *keys, int n, const u32 *counters, int ntarg, const u8 *targets,
            u16 *out, int nthreads) {
    int A, B, C; outer_dims(cons, &A, &B, &C);
    long long jobs = (long long)nkeys * A;
    snow_init_tables();
#pragma omp parallel for schedule(dynamic, 1) num_threads(nthreads)
    for (long long job = 0; job < jobs; job++) {
        int k = (int)(job / A), a = (int)(job % A);
        keyctx *kc = aligned_alloc(64, (sizeof(keyctx) + 63) / 64 * 64);
        keyctx_init(kc, cons, keys + 16 * k);
        u8 *ks = malloc((size_t)n * KSB), *kt = malloc((size_t)n * KSB), *pred = malloc((size_t)n * 16);
        for (int b = 0; b < B; b++)
            for (int c = 0; c < C; c++) {
                for (int r = 0; r < n; r++) gen_ks(kc, a, b, c, counters[r], ks + (size_t)r * KSB);
                for (int t = 0; t < NT; t++) {
                    for (int r = 0; r < n; r++) transform(ks + (size_t)r * KSB, kt + (size_t)r * KSB, t);
                    for (int e = 0; e < NE; e++) {
                        for (int r = 0; r < n; r++) extract(kt + (size_t)r * KSB, pred + 16 * r, e);
                        long long h = ((((long long)k * A + a) * B + b) * C + c) * NT * NE + t * NE + e;
                        for (int g = 0; g < ntarg; g++)
                            stats(pred, targets + (size_t)g * n * 16, n, out + (h * ntarg + g) * 3);
                    }
                }
            }
        free(ks); free(kt); free(pred); free(kc);
    }
}
