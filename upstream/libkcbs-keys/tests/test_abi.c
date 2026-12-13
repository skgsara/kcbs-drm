/* SPDX-License-Identifier: GPL-2.0-or-later */
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "kcbs.h"
#include "kcbs_keys.h"
#include "kcbs_keys_internal.h"

static void write_le16(uint8_t *p, uint16_t v)
{
    p[0] = (uint8_t)(v & 0xFFu);
    p[1] = (uint8_t)(v >> 8);
}

static void write_le32(uint8_t *p, uint32_t v)
{
    p[0] = (uint8_t)(v & 0xFFu);
    p[1] = (uint8_t)((v >> 8) & 0xFFu);
    p[2] = (uint8_t)((v >> 16) & 0xFFu);
    p[3] = (uint8_t)((v >> 24) & 0xFFu);
}

static void write_f32_le(uint8_t *p, float f)
{
    uint32_t bits;
    memcpy(&bits, &f, sizeof(bits));
    write_le32(p, bits);
}

static void write_be16(uint8_t *p, uint16_t v)
{
    p[0] = (uint8_t)(v >> 8);
    p[1] = (uint8_t)(v & 0xFFu);
}

static void fix_kmtk_crc(uint8_t *buf, size_t len)
{
    uint32_t crc;
    write_le32(buf + 56u, 0u);
    crc = kcbs_keys_crc32(buf, len);
    write_le32(buf + 56u, crc);
}

/* Build a valid KMTK buffer for small dense (V, V) pmi. Caller frees returned pointer. */
static uint8_t *build_kmtk_buf(uint16_t V, uint16_t fill_idx, uint16_t pad_idx,
                               const float *lp_unit, const float *lp_unit0,
                               const uint16_t *vocab_index,
                               const float *pmi_dense,
                               size_t *len_out)
{
    uint32_t *row_ptr;
    float *row_def;
    uint16_t *col_idx;
    float *vals;
    uint32_t nnz = 0u;
    uint32_t r, c;
    uint8_t *dense_bytes;
    uint8_t pmi_sha[32];
    size_t total_len;
    uint8_t *raw;
    size_t off;

    row_ptr = (uint32_t *)calloc((size_t)V + 1u, sizeof(uint32_t));
    row_def = (float *)calloc((size_t)V, sizeof(float));
    col_idx = (uint16_t *)malloc((size_t)V * (size_t)V * sizeof(uint16_t));
    vals = (float *)malloc((size_t)V * (size_t)V * sizeof(float));
    dense_bytes = (uint8_t *)malloc((size_t)V * (size_t)V * 4u);
    assert(row_ptr && row_def && col_idx && vals && dense_bytes);

    for (r = 0u; r < V; r++) {
        /* Mode selection matching spec: first value with highest count (small test rows have obvious mode). */
        float best_val = pmi_dense[(size_t)r * V];
        uint32_t best_cnt = 0u;
        for (c = 0u; c < V; c++) {
            float v = pmi_dense[(size_t)r * V + c];
            uint32_t cnt = 0u;
            uint32_t k;
            write_f32_le(dense_bytes + ((size_t)r * V + c) * 4u, v);
            for (k = 0u; k < V; k++) {
                if (pmi_dense[(size_t)r * V + k] == v) {
                    cnt++;
                }
            }
            if (cnt > best_cnt || (cnt == best_cnt && v > best_val)) {
                best_cnt = cnt;
                best_val = v;
            }
        }
        row_def[r] = best_val;
        for (c = 0u; c < V; c++) {
            float v = pmi_dense[(size_t)r * V + c];
            if (v != best_val) {
                col_idx[nnz] = (uint16_t)c;
                vals[nnz] = v;
                nnz++;
            }
        }
        row_ptr[r + 1u] = nnz;
    }

    kcbs_keys_sha256(dense_bytes, (size_t)V * (size_t)V * 4u, pmi_sha);
    free(dense_bytes);

    total_len = (size_t)(UINT64_C(655428) + UINT64_C(8) * V + UINT64_C(6) * nnz);
    raw = (uint8_t *)calloc(1u, total_len);
    assert(raw != NULL);

    raw[0] = 'K'; raw[1] = 'M'; raw[2] = 'T'; raw[3] = 'K';
    write_le16(raw + 4u, 1u);
    write_le16(raw + 6u, 0u);
    write_le16(raw + 8u, V);
    write_le16(raw + 10u, fill_idx);
    write_le16(raw + 12u, pad_idx);
    write_le16(raw + 14u, 0u);
    write_le32(raw + 16u, nnz);
    write_le32(raw + 20u, 0u);
    memcpy(raw + 24u, pmi_sha, 32u);
    write_le32(raw + 56u, 0u);
    write_le32(raw + 60u, 0u);

    off = 64u;
    for (c = 0u; c < 65536u; c++) {
        write_f32_le(raw + off, lp_unit[c]);
        off += 4u;
    }
    for (c = 0u; c < 65536u; c++) {
        write_f32_le(raw + off, lp_unit0[c]);
        off += 4u;
    }
    for (c = 0u; c < 65536u; c++) {
        write_le16(raw + off, vocab_index[c]);
        off += 2u;
    }
    for (r = 0u; r < V; r++) {
        write_f32_le(raw + off, row_def[r]);
        off += 4u;
    }
    for (r = 0u; r <= V; r++) {
        write_le32(raw + off, row_ptr[r]);
        off += 4u;
    }
    for (c = 0u; c < nnz; c++) {
        write_le16(raw + off, col_idx[c]);
        off += 2u;
    }
    for (c = 0u; c < nnz; c++) {
        write_f32_le(raw + off, vals[c]);
        off += 4u;
    }
    assert(off == total_len);
    fix_kmtk_crc(raw, total_len);

    free(row_ptr);
    free(row_def);
    free(col_idx);
    free(vals);
    *len_out = total_len;
    return raw;
}

static void make_text_rec_bytes(uint8_t b0_hi, uint8_t b1_hi,
                                const uint16_t *u16, size_t n_u16,
                                uint8_t *out, size_t *out_len)
{
    uint16_t L = (uint16_t)(n_u16 * 2u);
    uint8_t b0 = (uint8_t)((b0_hi & 0xF8u) | ((L >> 4) & 0x07u));
    uint8_t b1 = (uint8_t)(((b1_hi & 0x0Fu) << 4) | (L & 0x0Fu));
    size_t base = (((size_t)L + 4u + 15u) / 16u) * 16u;
    int final_bit = (b0 >> 5) & 1;
    size_t i;
    uint16_t crc;

    memset(out, 0, base + (final_bit ? 0u : 16u));
    out[0] = b0;
    out[1] = b1;
    for (i = 0u; i < n_u16; i++) {
        write_le16(out + 2u + 2u * i, u16[i]);
    }
    crc = kcbs_crc16(out, 2u + L);
    write_be16(out + 2u + L, crc);
    if (!final_bit) {
        memset(out + base, 0xBB, 16u);
        *out_len = base + 16u;
    } else {
        *out_len = base;
    }
}

static void test_crypto_and_strings(void)
{
    static const uint8_t chk[9] = {'1', '2', '3', '4', '5', '6', '7', '8', '9'};
    static const uint8_t abc[3] = {'a', 'b', 'c'};
    static const uint8_t exp_empty[32] = {
        0xe3, 0xb0, 0xc4, 0x42, 0x98, 0xfc, 0x1c, 0x14,
        0x9a, 0xfb, 0xf4, 0xc8, 0x99, 0x6f, 0xb9, 0x24,
        0x27, 0xae, 0x41, 0xe4, 0x64, 0x9b, 0x93, 0x4c,
        0xa4, 0x95, 0x99, 0x1b, 0x78, 0x52, 0xb8, 0x55
    };
    static const uint8_t exp_abc[32] = {
        0xba, 0x78, 0x16, 0xbf, 0x8f, 0x01, 0xcf, 0xea,
        0x41, 0x41, 0x40, 0xde, 0x5d, 0xae, 0x22, 0x23,
        0xb0, 0x03, 0x61, 0xa3, 0x96, 0x17, 0x7a, 0x9c,
        0xb4, 0x10, 0xff, 0x61, 0xf2, 0x00, 0x15, 0xad
    };
    uint8_t digest[32];

    assert(kcbs_keys_crc32(chk, 9u) == UINT32_C(0xCBF43926));
    kcbs_keys_sha256(NULL, 0u, digest);
    assert(memcmp(digest, exp_empty, 32u) == 0);
    kcbs_keys_sha256(abc, 3u, digest);
    assert(memcmp(digest, exp_abc, 32u) == 0);

    assert(strcmp(kcbs_keys_version(), "libkcbs-keys 1.0.0") == 0);
    assert(kcbs_keys_strerror(KCBS_OK) != NULL);
    assert(kcbs_keys_strerror(KCBS_EVENT) != NULL);
    assert(kcbs_keys_strerror(KCBS_E_ARG) != NULL);
    assert(kcbs_keys_strerror(KCBS_E_UNSUPPORTED) != NULL);
    assert(kcbs_keys_strerror(KCBS_E_NOMEM) != NULL);
    assert(kcbs_keys_strerror(KCBS_E_LIMIT) != NULL);
    assert(kcbs_keys_strerror(KCBS_E_STATE) != NULL);
    assert(kcbs_keys_strerror(KCBS_E_FORMAT) != NULL);
    assert(kcbs_keys_strerror(-99) != NULL);
}

static void test_kmtk_container_and_overflow(void)
{
    float *lp = (float *)malloc(65536u * sizeof(float));
    float *lp0 = (float *)malloc(65536u * sizeof(float));
    uint16_t *vi = (uint16_t *)calloc(65536u, sizeof(uint16_t));
    float pmi_zero[9];
    float pmi_nz[9];
    uint8_t *base_raw;
    size_t base_len;
    uint8_t *mut;
    size_t i;
    kcbs_keys_model *m = (kcbs_keys_model *)(uintptr_t)1;

    assert(lp && lp0 && vi);
    for (i = 0u; i < 65536u; i++) {
        lp[i] = -10.0f - (float)i * 0.0001f;
        lp0[i] = -10.0f - (float)i * 0.0001f;
    }
    vi[0xBBBBu] = 1u;
    vi[0x0000u] = 2u;
    memset(pmi_zero, 0, sizeof(pmi_zero));

    /* NULL args -> KCBS_E_ARG */
    assert(kcbs_keys_model_open(NULL, 100u, &m) == KCBS_E_ARG);
    assert(m == NULL);
    base_raw = build_kmtk_buf(3u, 1u, 2u, lp, lp0, vi, pmi_zero, &base_len);
    assert(kcbs_keys_model_open(base_raw, base_len, NULL) == KCBS_E_ARG);

    /* Short buffers (< 64 bytes) -> KCBS_E_FORMAT */
    m = (kcbs_keys_model *)(uintptr_t)1;
    assert(kcbs_keys_model_open(base_raw, 0u, &m) == KCBS_E_FORMAT && m == NULL);
    assert(kcbs_keys_model_open(base_raw, 1u, &m) == KCBS_E_FORMAT);
    assert(kcbs_keys_model_open(base_raw, 63u, &m) == KCBS_E_FORMAT);

    /* Valid nnz == 0 model loads cleanly and supports get_info + extended struct_size */
    assert(kcbs_keys_model_open(base_raw, base_len, &m) == KCBS_OK && m != NULL);
    {
        struct {
            kcbs_keys_model_info info;
            uint64_t guard;
        } ext;
        memset(&ext, 0xA5, sizeof(ext));
        assert(kcbs_keys_model_get_info(NULL, &ext.info) == KCBS_E_ARG);
        assert(kcbs_keys_model_get_info(m, NULL) == KCBS_E_ARG);
        ext.info.struct_size = (uint32_t)(sizeof(ext.info) - 1u);
        assert(kcbs_keys_model_get_info(m, &ext.info) == KCBS_E_ARG);
        ext.info.struct_size = (uint32_t)sizeof(ext);
        assert(kcbs_keys_model_get_info(m, &ext.info) == KCBS_OK);
        assert(ext.info.struct_size == sizeof(ext));
        assert(ext.info.version == 1u);
        assert(ext.info.vocab_size == 3u);
        assert(ext.info.fill_idx == 1u);
        assert(ext.info.pad_idx == 2u);
        assert(ext.info.nnz == 0u);
        assert(ext.guard == UINT64_C(0xA5A5A5A5A5A5A5A5));
        assert(kcbs_keys_pmi_at(m, 0u, 2u) == 0.0f);
    }
    kcbs_keys_model_close(m);
    kcbs_keys_model_close(NULL);

    mut = (uint8_t *)malloc(base_len + 16u);
    assert(mut != NULL);

    /* 64-bit overflow test: V=65535, nnz=715740507 => (655428 + 8*V + 6*nnz) mod 2^32 == 655454 == base_len + 2 */
    memcpy(mut, base_raw, base_len);
    memset(mut + base_len, 0, 2u);
    write_le16(mut + 8u, 65535u);
    write_le32(mut + 16u, UINT32_C(715740507));
    fix_kmtk_crc(mut, base_len + 2u);
    assert(kcbs_keys_model_open(mut, base_len + 2u, &m) == KCBS_E_FORMAT && m == NULL);

    /* Reserved fields / flags / bounds in header */
    {
        size_t hdr_checks[][2] = {
            {6u, 1u},   /* flags != 0 */
            {8u, 2u},   /* V < 3 */
            {10u, 0u},  /* fill_idx == 0 */
            {10u, 3u},  /* fill_idx >= V */
            {12u, 0u},  /* pad_idx == 0 */
            {12u, 3u},  /* pad_idx >= V */
            {12u, 1u},  /* pad_idx == fill_idx */
            {14u, 1u}   /* reserved0 != 0 */
        };
        for (i = 0u; i < sizeof(hdr_checks) / sizeof(hdr_checks[0]); i++) {
            memcpy(mut, base_raw, base_len);
            write_le16(mut + hdr_checks[i][0], (uint16_t)hdr_checks[i][1]);
            fix_kmtk_crc(mut, base_len);
            assert(kcbs_keys_model_open(mut, base_len, &m) == KCBS_E_FORMAT);
        }
    }
    memcpy(mut, base_raw, base_len);
    write_le32(mut + 20u, 1u); /* reserved1 */
    fix_kmtk_crc(mut, base_len);
    assert(kcbs_keys_model_open(mut, base_len, &m) == KCBS_E_FORMAT);

    memcpy(mut, base_raw, base_len);
    write_le32(mut + 60u, 1u); /* reserved2 */
    fix_kmtk_crc(mut, base_len);
    assert(kcbs_keys_model_open(mut, base_len, &m) == KCBS_E_FORMAT);

    memcpy(mut, base_raw, base_len);
    write_le32(mut + 16u, 10u); /* nnz > V * V */
    fix_kmtk_crc(mut, base_len);
    assert(kcbs_keys_model_open(mut, base_len, &m) == KCBS_E_FORMAT);

    /* Non-finite floats in lp_unit, lp_unit0, row_default */
    {
        size_t f_offs[4] = {
            64u,
            64u + 65536u * 4u,
            64u + 65536u * 8u + 65536u * 2u,
            64u + 65536u * 8u + 65536u * 2u + 4u
        };
        uint32_t bad_bits[3] = {UINT32_C(0x7F800000), UINT32_C(0xFF800000), UINT32_C(0x7FC00001)};
        size_t bi;
        for (i = 0u; i < 4u; i++) {
            for (bi = 0u; bi < 3u; bi++) {
                memcpy(mut, base_raw, base_len);
                write_le32(mut + f_offs[i], bad_bits[bi]);
                fix_kmtk_crc(mut, base_len);
                assert(kcbs_keys_model_open(mut, base_len, &m) == KCBS_E_FORMAT);
            }
        }
    }

    /* vocab_index checks: >= V, wrong pad_idx */
    memcpy(mut, base_raw, base_len);
    write_le16(mut + 64u + 65536u * 8u + 20u, 3u);
    fix_kmtk_crc(mut, base_len);
    assert(kcbs_keys_model_open(mut, base_len, &m) == KCBS_E_FORMAT);

    memcpy(mut, base_raw, base_len);
    write_le16(mut + 64u + 65536u * 8u, 1u); /* vocab_index[0] != pad_idx */
    fix_kmtk_crc(mut, base_len);
    assert(kcbs_keys_model_open(mut, base_len, &m) == KCBS_E_FORMAT);

    /* Non-zero row_ptr[0] and non-zero nnz CSR checks */
    memcpy(mut, base_raw, base_len);
    write_le32(mut + 64u + 65536u * 10u + 12u, 1u);
    fix_kmtk_crc(mut, base_len);
    assert(kcbs_keys_model_open(mut, base_len, &m) == KCBS_E_FORMAT);
    free(mut);
    free(base_raw);

    /* Build non-zero nnz model to test col_idx ascending / <V / row_ptr monotonic / vals finite */
    for (i = 0u; i < 9u; i++) {
        pmi_nz[i] = 0.0f;
    }
    pmi_nz[0 * 3 + 1] = 1.0f;
    pmi_nz[0 * 3 + 2] = 2.0f;
    base_raw = build_kmtk_buf(3u, 1u, 2u, lp, lp0, vi, pmi_nz, &base_len);
    assert(kcbs_keys_model_open(base_raw, base_len, &m) == KCBS_OK);
    assert(kcbs_keys_pmi_at(m, 0u, 0u) == 0.0f);
    assert(kcbs_keys_pmi_at(m, 0u, 1u) == 1.0f);
    assert(kcbs_keys_pmi_at(m, 0u, 2u) == 2.0f);
    assert(kcbs_keys_cross_pmi_at(m, 0u, 1u) == 0.0f);
    assert(kcbs_keys_cross_pmi_at(m, 0u, 2u) == 0.0f);
    kcbs_keys_model_close(m);

    mut = (uint8_t *)malloc(base_len);
    assert(mut != NULL);
    /* Offsets for V=3, nnz=2:
     * row_ptr: 655424 + 12 = 655436 (4 * 4 bytes)
     * col_idx: 655452 (2 * 2 bytes)
     * vals: 655456 (2 * 4 bytes) */
    memcpy(mut, base_raw, base_len);
    write_le16(mut + 655452u + 2u, 0u); /* col_idx[1] == col_idx[0] (not strictly ascending) */
    fix_kmtk_crc(mut, base_len);
    assert(kcbs_keys_model_open(mut, base_len, &m) == KCBS_E_FORMAT);

    memcpy(mut, base_raw, base_len);
    write_le16(mut + 655452u + 2u, 3u); /* col_idx[1] >= V */
    fix_kmtk_crc(mut, base_len);
    assert(kcbs_keys_model_open(mut, base_len, &m) == KCBS_E_FORMAT);

    memcpy(mut, base_raw, base_len);
    write_le32(mut + 655436u + 4u, 3u); /* non-monotonic row_ptr[1] > nnz */
    fix_kmtk_crc(mut, base_len);
    assert(kcbs_keys_model_open(mut, base_len, &m) == KCBS_E_FORMAT);

    memcpy(mut, base_raw, base_len);
    write_le32(mut + 655436u + 8u, 1u); /* row_ptr[2] < row_ptr[1] */
    fix_kmtk_crc(mut, base_len);
    assert(kcbs_keys_model_open(mut, base_len, &m) == KCBS_E_FORMAT);

    memcpy(mut, base_raw, base_len);
    write_le32(mut + 655436u + 12u, 1u); /* row_ptr[V] != nnz */
    fix_kmtk_crc(mut, base_len);
    assert(kcbs_keys_model_open(mut, base_len, &m) == KCBS_E_FORMAT);

    memcpy(mut, base_raw, base_len);
    write_le32(mut + 655456u, UINT32_C(0x7FC00000)); /* NaN in vals */
    fix_kmtk_crc(mut, base_len);
    assert(kcbs_keys_model_open(mut, base_len, &m) == KCBS_E_FORMAT);

    free(mut);
    free(base_raw);
    free(lp);
    free(lp0);
    free(vi);
}

static void test_stateless_helpers_and_ties(void)
{
    float *lp = (float *)malloc(65536u * sizeof(float));
    float *lp0 = (float *)malloc(65536u * sizeof(float));
    uint16_t *vi = (uint16_t *)calloc(65536u, sizeof(uint16_t));
    float pmi[9];
    uint8_t *raw;
    size_t raw_len;
    kcbs_keys_model *m = NULL;
    uint8_t tails[3][16];
    uint8_t ks[16];
    kcbs_key_solve_opts opts;
    struct {
        kcbs_key_result res;
        uint64_t guard;
    } ext_res;
    uint8_t dec, acc, m8u;
    float nan_f = kcbs_bits_to_f32(UINT32_C(0x7FC00001));
    float inf_f = kcbs_f32_pos_inf();
    float neg_zero_f = kcbs_bits_to_f32(UINT32_C(0x80000000));
    size_t i;

    for (i = 0u; i < 65536u; i++) {
        lp[i] = -5.0f;
        lp0[i] = -5.0f;
    }
    vi[0xBBBBu] = 1u;
    vi[0x0000u] = 2u;
    memset(pmi, 0, sizeof(pmi));
    raw = build_kmtk_buf(3u, 1u, 2u, lp, lp0, vi, pmi, &raw_len);
    assert(kcbs_keys_model_open(raw, raw_len, &m) == KCBS_OK);
    free(raw);
    free(lp);
    free(lp0);
    free(vi);

    /* idle_key NULL checks */
    assert(kcbs_keys_idle_key(NULL, ks) == KCBS_E_ARG);
    assert(kcbs_keys_idle_key((const uint8_t (*)[16])tails, NULL) == KCBS_E_ARG);

    /* solve_group validation & tie-breaking */
    memset(tails, 0, sizeof(tails));
    memset(&ext_res, 0xA5, sizeof(ext_res));
    ext_res.res.struct_size = sizeof(ext_res);

    assert(kcbs_keys_solve_group(NULL, (const uint8_t (*)[16])tails, 7u, NULL, &ext_res.res) == KCBS_E_ARG);
    assert(kcbs_keys_solve_group(m, NULL, 7u, NULL, &ext_res.res) == KCBS_E_ARG);
    assert(kcbs_keys_solve_group(m, (const uint8_t (*)[16])tails, 7u, NULL, NULL) == KCBS_E_ARG);
    ext_res.res.struct_size = (uint32_t)(sizeof(ext_res.res) - 1u);
    assert(kcbs_keys_solve_group(m, (const uint8_t (*)[16])tails, 7u, NULL, &ext_res.res) == KCBS_E_ARG);
    ext_res.res.struct_size = sizeof(ext_res);

    assert(kcbs_keys_solve_group(m, (const uint8_t (*)[16])tails, 0u, NULL, &ext_res.res) == KCBS_E_ARG);
    assert(kcbs_keys_solve_group(m, (const uint8_t (*)[16])tails, 8u, NULL, &ext_res.res) == KCBS_E_ARG);

    memset(&opts, 0, sizeof(opts));
    opts.struct_size = (uint32_t)(sizeof(opts) - 1u);
    assert(kcbs_keys_solve_group(m, (const uint8_t (*)[16])tails, 7u, &opts, &ext_res.res) == KCBS_E_ARG);

    opts.struct_size = sizeof(opts);
    opts.reserved0 = 1u;
    assert(kcbs_keys_solve_group(m, (const uint8_t (*)[16])tails, 7u, &opts, &ext_res.res) == KCBS_E_ARG);
    opts.reserved0 = 0u;
    opts.reserved[2] = 1u;
    assert(kcbs_keys_solve_group(m, (const uint8_t (*)[16])tails, 7u, &opts, &ext_res.res) == KCBS_E_ARG);
    opts.reserved[2] = 0u;

    opts.beam = 1u;
    assert(kcbs_keys_solve_group(m, (const uint8_t (*)[16])tails, 7u, &opts, &ext_res.res) == KCBS_E_ARG);
    opts.beam = 1025u;
    assert(kcbs_keys_solve_group(m, (const uint8_t (*)[16])tails, 7u, &opts, &ext_res.res) == KCBS_E_ARG);
    opts.beam = 8u;
    opts.cycle_beam = 1u;
    assert(kcbs_keys_solve_group(m, (const uint8_t (*)[16])tails, 7u, &opts, &ext_res.res) == KCBS_E_ARG);
    opts.cycle_beam = 9u;
    assert(kcbs_keys_solve_group(m, (const uint8_t (*)[16])tails, 7u, &opts, &ext_res.res) == KCBS_E_ARG);

    /* With all scores tied at -5.0f, deterministic tie-breaker picks key 0x0000 for every column */
    opts.beam = 0u;       /* -> 192 */
    opts.cycle_beam = 0u; /* -> 32 */
    opts.has_prev_unit = 1u;
    opts.has_next_unit = 1u;
    assert(kcbs_keys_solve_group(m, (const uint8_t (*)[16])tails, 0x2u, &opts, &ext_res.res) == KCBS_OK);
    assert(ext_res.res.struct_size == sizeof(ext_res));
    assert(ext_res.guard == UINT64_C(0xA5A5A5A5A5A5A5A5));
    assert(ext_res.res.counter == 0u);
    assert(ext_res.res.present_mask == 0x2u);
    assert(ext_res.res.provenance == KCBS_KEY_PROV_TEXT);
    assert(ext_res.res.needs_audit == 0u);
    assert(ext_res.res.prev_unit_used == 0u); /* phase 0 missing in mask 0x2 */
    assert(ext_res.res.decision == KCBS_KEY_DEC_INCOMPLETE);
    assert(ext_res.res.accepted == 0u);
    assert(ext_res.res.m8_usable == 0u);
    assert(ext_res.res.audit_flags == -1);
    for (i = 0u; i < 16u; i++) {
        assert(ext_res.res.ks[i] == 0u);
    }

    assert(kcbs_keys_solve_group(m, (const uint8_t (*)[16])tails, 0x7u, &opts, &ext_res.res) == KCBS_OK);
    assert(ext_res.res.needs_audit == 1u);
    assert(ext_res.res.prev_unit_used == 1u);
    assert(ext_res.res.decision == KCBS_KEY_DEC_NO_AUDIT);
    kcbs_keys_model_close(m);

    /* evaluate_accept validation and float32 boundaries */
    assert(kcbs_keys_evaluate_accept(8u, 1u, 5.0f, 5.0f, 5.0f, 0, &dec, &acc, &m8u) == KCBS_E_ARG);
    assert(kcbs_keys_evaluate_accept(7u, 3u, 5.0f, 5.0f, 5.0f, 0, &dec, &acc, &m8u) == KCBS_E_ARG);
    assert(kcbs_keys_evaluate_accept(7u, 0u, 5.0f, 5.0f, 5.0f, 0, &dec, &acc, &m8u) == KCBS_E_ARG);
    assert(kcbs_keys_evaluate_accept(7u, 1u, 5.0f, 5.0f, -0.001f, 0, &dec, &acc, &m8u) == KCBS_E_ARG);
    assert(kcbs_keys_evaluate_accept(7u, 1u, 5.0f, 5.0f, nan_f, 0, &dec, &acc, &m8u) == KCBS_E_ARG);
    assert(kcbs_keys_evaluate_accept(7u, 1u, 5.0f, 5.0f, inf_f, 0, &dec, &acc, &m8u) == KCBS_E_ARG);
    assert(kcbs_keys_evaluate_accept(7u, 1u, 5.0f, 5.0f, neg_zero_f, 0, NULL, NULL, NULL) == KCBS_OK);

    assert(kcbs_keys_evaluate_accept(7u, KCBS_KEY_PROV_TEXT, nan_f, 6.0f, 5.0f, 0, &dec, &acc, &m8u) == KCBS_OK);
    assert(dec == KCBS_KEY_DEC_LOW_MARGIN && acc == 0u && m8u == 0u);
    assert(kcbs_keys_evaluate_accept(7u, KCBS_KEY_PROV_TEXT, 5.0f, nan_f, 5.0f, 0, &dec, &acc, &m8u) == KCBS_OK);
    assert(dec == KCBS_KEY_DEC_ACCEPTED && acc == 1u && m8u == 0u);
    assert(kcbs_keys_evaluate_accept(7u, KCBS_KEY_PROV_TEXT, inf_f, inf_f, 5.0f, 0, &dec, &acc, &m8u) == KCBS_OK);
    assert(dec == KCBS_KEY_DEC_ACCEPTED && acc == 1u && m8u == 1u);
    assert(kcbs_keys_evaluate_accept(0u, 0u, 0.0f, 0.0f, 5.0f, -1, &dec, &acc, &m8u) == KCBS_OK);
    assert(dec == KCBS_KEY_DEC_INCOMPLETE && acc == 0u && m8u == 0u);

    /* Unmasking partial known_masks & NULL args */
    {
        uint8_t words[60][33];
        uint8_t states[60];
        uint64_t masks[60];
        uint8_t frames[60 * 33];
        uint8_t bfi[60];

        memset(words, 0x11, sizeof(words));
        for (i = 0u; i < 60u; i++) {
            states[i] = KCBS_WORD_MASKED_UNKNOWN;
            masks[i] = UINT64_C(0x1FFFFFFFF);
        }
        memset(ks, 0xAA, sizeof(ks));

        assert(kcbs_keys_prepare_role0_audit(NULL, ks, frames, bfi) == KCBS_E_ARG);
        assert(kcbs_keys_unmask_role0(NULL, states, masks, ks) == KCBS_E_ARG);
        assert(kcbs_keys_unmask_role1_partial(NULL, masks, ks) == KCBS_E_ARG);

        masks[0] = UINT64_C(0x1FFFFFFFE); /* bit 0 missing -> role-0 word 0 NOT promoted */
        assert(kcbs_keys_unmask_role0(words, states, masks, ks) == 14);
        assert(states[0] == KCBS_WORD_MASKED_UNKNOWN && words[0][1] == 0x11u);
        assert(states[4] == KCBS_WORD_EXACT && words[4][1] == (0x11u ^ 0xAAu));

        masks[1] = UINT64_C(0);           /* no bits known -> role-1 word 1 untouched */
        masks[5] = (UINT64_C(1) << 1);    /* only j=0 known -> word 5 unmasks byte 1 only */
        assert(kcbs_keys_unmask_role1_partial(words, masks, ks) == 14);
        assert(words[1][1] == 0x11u);
        assert(words[5][1] == (0x11u ^ 0xAAu));
        assert(words[5][4] == 0x11u);
        assert(words[5][16] == 0x11u); /* j=5 stays masked */
        assert(states[5] == KCBS_WORD_MASKED_UNKNOWN);
    }

    /* kcbs_text_parse_buffer validation & sizing & UTF-16LE errors */
    {
        uint8_t rec_buf[64];
        size_t rlen = 0u;
        uint16_t u_ok[2] = {0xAC00u, 0xB098u};
        uint16_t u_ad[2] = {0xAC00u, 0x00ADu};
        uint16_t u_high_bad[2] = {0xD800u, 0x0041u};
        uint16_t u_low[1] = {0xDC00u};
        kcbs_text_event evs[2];
        size_t total = 99u;

        make_text_rec_bytes(0x20u, 0x0u, u_ok, 2u, rec_buf, &rlen);
        assert(kcbs_text_parse_buffer(NULL, NULL, 1u, 0u, evs, 2u, &total) == KCBS_E_ARG);
        assert(kcbs_text_parse_buffer(rec_buf, NULL, rlen, 2u, evs, 2u, &total) == KCBS_E_ARG);
        assert(kcbs_text_parse_buffer(rec_buf, NULL, rlen, 0u, NULL, 1u, &total) == KCBS_E_ARG);
        assert(kcbs_text_parse_buffer(NULL, NULL, 0u, 0u, NULL, 0u, &total) == KCBS_OK && total == 0u);

        /* Sizing call without events_out */
        assert(kcbs_text_parse_buffer(rec_buf, NULL, rlen, 0u, NULL, 0u, &total) == KCBS_OK);
        assert(total == 1u);

        /* Caller does NOT pre-fill struct_size in events_out */
        memset(evs, 0x55, sizeof(evs));
        assert(kcbs_text_parse_buffer(rec_buf, NULL, rlen, 0u, evs, 1u, &total) == KCBS_OK);
        assert(total == 1u && evs[0].struct_size == sizeof(kcbs_text_event));
        assert(evs[0].offset == 0u && evs[0].start_counter == 0u && evs[0].start_phase == 0u);

        /* U+00AD rejected by charset gate, admitted with NO_CHARSET_GATE */
        make_text_rec_bytes(0x20u, 0x0u, u_ad, 2u, rec_buf, &rlen);
        assert(kcbs_text_parse_buffer(rec_buf, NULL, rlen, 0u, NULL, 0u, &total) == KCBS_OK && total == 0u);
        assert(kcbs_text_parse_buffer(rec_buf, NULL, rlen, KCBS_TEXT_NO_CHARSET_GATE, NULL, 0u, &total) == KCBS_OK && total == 1u);

        /* Unpaired surrogates rejected even with NO_CHARSET_GATE */
        make_text_rec_bytes(0x20u, 0x0u, u_high_bad, 2u, rec_buf, &rlen);
        assert(kcbs_text_parse_buffer(rec_buf, NULL, rlen, KCBS_TEXT_NO_CHARSET_GATE, NULL, 0u, &total) == KCBS_OK && total == 0u);
        make_text_rec_bytes(0x20u, 0x0u, u_low, 1u, rec_buf, &rlen);
        assert(kcbs_text_parse_buffer(rec_buf, NULL, rlen, KCBS_TEXT_NO_CHARSET_GATE, NULL, 0u, &total) == KCBS_OK && total == 0u);
    }
}

static void test_context_state_machine_wrap_overflow_and_stats(void)
{
    float *lp = (float *)malloc(65536u * sizeof(float));
    float *lp0 = (float *)malloc(65536u * sizeof(float));
    uint16_t *vi = (uint16_t *)calloc(65536u, sizeof(uint16_t));
    float pmi[16];
    uint8_t *raw;
    size_t raw_len;
    kcbs_keys_model *m = NULL;
    kcbs_keys_config cfg;
    kcbs_keys_ctx *ctx = NULL;
    uint8_t rec1[32], rec2[32], rec3[32];
    size_t len1, len2, len3;
    uint16_t txt_ga[1] = {0xAC00u};
    uint16_t txt_na[1] = {0xB098u};
    uint16_t txt_da[1] = {0xB2E4u};
    size_t i;

    make_text_rec_bytes(0x20u, 0x1u, txt_ga, 1u, rec1, &len1); /* 1 block, final=1 */
    make_text_rec_bytes(0x20u, 0x2u, txt_na, 1u, rec2, &len2); /* 1 block, final=1 */
    make_text_rec_bytes(0x20u, 0x3u, txt_da, 1u, rec3, &len3); /* 1 block, final=1 */
    assert(len1 == 16u && len2 == 16u && len3 == 16u);

    for (i = 0u; i < 65536u; i++) {
        lp[i] = -25.0f;
        lp0[i] = -25.0f;
    }
    vi[0xBBBBu] = 1u;
    vi[0x0000u] = 2u;
    lp[0xBBBBu] = -10.0f; lp0[0xBBBBu] = -10.0f;
    lp[0x0000u] = -0.5f;  lp0[0x0000u] = -0.5f;
    for (i = 0u; i < 8u; i++) {
        uint16_t u1 = kcbs_read_le16(rec1 + 2u * i);
        uint16_t u2 = kcbs_read_le16(rec2 + 2u * i);
        uint16_t u3 = kcbs_read_le16(rec3 + 2u * i);
        float *target_lp = (i == 0u) ? lp0 : lp;
        if (u1 != 0u && u1 != 0xBBBBu) { target_lp[u1] = -8.0f; vi[u1] = 3u; }
        if (u2 != 0u && u2 != 0xBBBBu) { target_lp[u2] = -8.0f; vi[u2] = 3u; }
        if (u3 != 0u && u3 != 0xBBBBu) { target_lp[u3] = -8.0f; vi[u3] = 3u; }
    }

    for (i = 0u; i < 16u; i++) {
        pmi[i] = 0.0f;
    }
    pmi[1 * 4 + 0] = -30.0f; pmi[1 * 4 + 2] = -30.0f; pmi[1 * 4 + 3] = -30.0f;
    pmi[0 * 4 + 1] = -30.0f; pmi[2 * 4 + 1] = -30.0f; pmi[3 * 4 + 1] = -30.0f;
    pmi[1 * 4 + 1] = 4.0f;
    pmi[2 * 4 + 0] = -30.0f; pmi[2 * 4 + 3] = -30.0f; pmi[2 * 4 + 2] = 4.0f;
    pmi[3 * 4 + 2] = 4.0f;
    pmi[3 * 4 + 3] = 4.0f;

    raw = build_kmtk_buf(4u, 1u, 2u, lp, lp0, vi, pmi, &raw_len);
    assert(kcbs_keys_model_open(raw, raw_len, &m) == KCBS_OK);
    free(raw);
    free(lp);
    free(lp0);
    free(vi);

    /* Config validation checks */
    kcbs_keys_config_default(NULL);
    kcbs_keys_config_default(&cfg);
    assert(kcbs_keys_open(NULL, m, &ctx) == KCBS_E_ARG);
    assert(kcbs_keys_open(&cfg, NULL, &ctx) == KCBS_E_ARG);
    assert(kcbs_keys_open(&cfg, m, NULL) == KCBS_E_ARG);

    cfg.struct_size = (uint32_t)(sizeof(cfg) - 1u);
    assert(kcbs_keys_open(&cfg, m, &ctx) == KCBS_E_ARG && ctx == NULL);
    cfg.struct_size = sizeof(cfg);
    cfg.abi = 2u;
    assert(kcbs_keys_open(&cfg, m, &ctx) == KCBS_E_ARG);
    cfg.abi = KCBS_KEYS_ABI_VERSION;
    cfg.flags = 8u;
    assert(kcbs_keys_open(&cfg, m, &ctx) == KCBS_E_ARG);
    cfg.flags = 0u;
    cfg.reserved[5] = 1u;
    assert(kcbs_keys_open(&cfg, m, &ctx) == KCBS_E_ARG);
    cfg.reserved[5] = 0u;
    cfg.beam = 1u;
    assert(kcbs_keys_open(&cfg, m, &ctx) == KCBS_E_ARG);
    cfg.beam = 1025u;
    assert(kcbs_keys_open(&cfg, m, &ctx) == KCBS_E_ARG);
    cfg.beam = 16u;
    cfg.cycle_beam = 1u;
    assert(kcbs_keys_open(&cfg, m, &ctx) == KCBS_E_ARG);
    cfg.cycle_beam = 17u;
    assert(kcbs_keys_open(&cfg, m, &ctx) == KCBS_E_ARG);
    cfg.cycle_beam = 4u;
    cfg.text_queue_cap = 4097u;
    assert(kcbs_keys_open(&cfg, m, &ctx) == KCBS_E_ARG);
    cfg.text_queue_cap = 2u;
    cfg.accept_margin = -0.1f;
    assert(kcbs_keys_open(&cfg, m, &ctx) == KCBS_E_ARG);
    cfg.accept_margin = kcbs_f32_pos_inf();
    assert(kcbs_keys_open(&cfg, m, &ctx) == KCBS_E_ARG);
    cfg.accept_margin = KCBS_ACCEPT_MARGIN_F;
    cfg.flags = KCBS_KEYS_CFG_ENABLE_ROLE1_PARTIAL;

    assert(kcbs_keys_open(&cfg, m, &ctx) == KCBS_OK && ctx != NULL);

    {
        uint8_t tails[3][16];
        uint8_t words[60][33];
        uint8_t states[60];
        uint64_t masks[60];
        struct {
            kcbs_key_result r;
            uint64_t guard;
        } ext_beg, ext_fin;
        struct {
            kcbs_text_event ev;
            uint64_t guard;
        } ext_tev;
        struct {
            kcbs_keys_stats st;
            uint64_t guard;
        } ext_st;
        static const uint8_t idle_p12[32] = {
            0x68, 0xf0, 'T', 'e', 'x', 't', 'M', 'e', 's', 's', 'a', 'g', 'e', ' ', 'i', 's',
            ' ', 's', 'e', 'n', 'd', 'i', 'n', 'g', '.', '.', '.', 0x9d, 0xce, 0x00, 0x00, 0x00
        };

        memset(&ext_beg, 0x5A, sizeof(ext_beg));
        ext_beg.r.struct_size = sizeof(ext_beg);
        memset(&ext_fin, 0x5A, sizeof(ext_fin));
        ext_fin.r.struct_size = sizeof(ext_fin);

        /* Precedence: KCBS_E_ARG before KCBS_E_STATE in finish_group in IDLE */
        memset(words, 0x10, sizeof(words));
        for (i = 0u; i < 60u; i++) {
            states[i] = KCBS_WORD_MASKED_UNKNOWN;
            masks[i] = UINT64_C(0x1FFFFFFFF);
        }
        memset(tails, 0, sizeof(tails));
        assert(kcbs_keys_finish_group(ctx, 0u, 8u, (const uint8_t (*)[16])tails, &ext_beg.r, -1,
                                      words, states, masks, &ext_fin.r) == KCBS_E_ARG);
        assert(kcbs_keys_finish_group(ctx, 0u, 7u, (const uint8_t (*)[16])tails, &ext_beg.r, -1,
                                      words, states, masks, &ext_fin.r) == KCBS_E_STATE);

        /* Test wraparound 0xFFFFFFFF -> 0x00000000 in R_complete AND text stream + overflow */
        /* Group 0xFFFFFFFF: 3 final records (each 1 block). Block 0 and Block 1 emit immediately
         * (lookahead != 0xBB), Block 2 waits as final=1 lookahead until Group 0x00000000! */
        memcpy(tails[0], rec1, 16u);
        memcpy(tails[1], rec2, 16u);
        memcpy(tails[2], rec3, 16u);

        assert(kcbs_keys_begin_group(ctx, UINT32_C(0xFFFFFFFF), 7u, (const uint8_t (*)[16])tails, &ext_beg.r) == KCBS_OK);
        assert(ext_beg.guard == UINT64_C(0x5A5A5A5A5A5A5A5A));
        assert(ext_beg.r.prev_unit_used == 0u);
        assert(ext_beg.r.needs_audit == 1u);

        /* State guards while IN_GROUP */
        assert(kcbs_keys_begin_group(ctx, 0u, 7u, (const uint8_t (*)[16])tails, &ext_fin.r) == KCBS_E_STATE);
        assert(kcbs_keys_begin_group(ctx, 0u, 8u, (const uint8_t (*)[16])tails, &ext_fin.r) == KCBS_E_ARG);
        assert(kcbs_keys_epoch(ctx) == KCBS_E_STATE);
        assert(kcbs_keys_flush(ctx) == KCBS_E_STATE);
        assert(kcbs_keys_finish_group(ctx, UINT32_C(0xFFFFFFFE), 7u, (const uint8_t (*)[16])tails, &ext_beg.r, 0,
                                      words, states, masks, &ext_fin.r) == KCBS_E_STATE);
        assert(kcbs_keys_finish_group(ctx, UINT32_C(0xFFFFFFFF), 6u, (const uint8_t (*)[16])tails, &ext_beg.r, 0,
                                      words, states, masks, &ext_fin.r) == KCBS_E_STATE);

        /* Aliased finish_group (begin_res == out) */
        assert(kcbs_keys_finish_group(ctx, UINT32_C(0xFFFFFFFF), 7u, (const uint8_t (*)[16])tails, &ext_beg.r, 0,
                                      words, states, masks, &ext_beg.r) == KCBS_OK);
        assert(ext_beg.guard == UINT64_C(0x5A5A5A5A5A5A5A5A));
        assert(ext_beg.r.accepted == 1u && ext_beg.r.m8_usable == 1u);

        /* Undrained text_queue blocks begin_group/epoch/flush with KCBS_E_STATE */
        assert(kcbs_keys_begin_group(ctx, 0u, 7u, (const uint8_t (*)[16])tails, &ext_fin.r) == KCBS_E_STATE);
        assert(kcbs_keys_epoch(ctx) == KCBS_E_STATE);
        assert(kcbs_keys_flush(ctx) == KCBS_E_STATE);

        memset(&ext_tev, 0x33, sizeof(ext_tev));
        ext_tev.ev.struct_size = (uint32_t)(sizeof(ext_tev.ev) - 1u);
        assert(kcbs_keys_poll_text(ctx, &ext_tev.ev) == KCBS_E_ARG);
        ext_tev.ev.struct_size = sizeof(ext_tev);
        assert(kcbs_keys_poll_text(ctx, &ext_tev.ev) == KCBS_EVENT);
        assert(ext_tev.guard == UINT64_C(0x3333333333333333));
        assert(ext_tev.ev.start_counter == UINT32_C(0xFFFFFFFF) && ext_tev.ev.start_phase == 0u);
        assert(ext_tev.ev.sequence == 1u);
        assert(kcbs_keys_poll_text(ctx, &ext_tev.ev) == KCBS_EVENT);
        assert(ext_tev.ev.start_counter == UINT32_C(0xFFFFFFFF) && ext_tev.ev.start_phase == 1u);
        assert(ext_tev.ev.sequence == 2u);
        assert(kcbs_keys_poll_text(ctx, &ext_tev.ev) == KCBS_OK);

        /* Group 0x00000000: wraps counter, uses prev_unit, emits pending rec3 + rec1 + rec2 -> overflows cap=2! */
        assert(kcbs_keys_begin_group(ctx, 0u, 7u, (const uint8_t (*)[16])tails, &ext_beg.r) == KCBS_OK);
        assert(ext_beg.r.prev_unit_used == 1u);
        assert(kcbs_keys_finish_group(ctx, 0u, 7u, (const uint8_t (*)[16])tails, &ext_beg.r, 0,
                                      words, states, masks, &ext_fin.r) == KCBS_OK);
        assert(ext_fin.r.prev_unit_used == 1u);

        /* Drain cap=2 events: rec3 from (0xFFFFFFFF, 2) and rec1 from (0, 0) survive; rec2 dropped! */
        assert(kcbs_keys_poll_text(ctx, &ext_tev.ev) == KCBS_EVENT);
        assert(ext_tev.ev.start_counter == UINT32_C(0xFFFFFFFF) && ext_tev.ev.start_phase == 2u);
        assert(kcbs_keys_poll_text(ctx, &ext_tev.ev) == KCBS_EVENT);
        assert(ext_tev.ev.start_counter == 0u && ext_tev.ev.start_phase == 0u);
        assert(kcbs_keys_poll_text(ctx, &ext_tev.ev) == KCBS_OK);

        /* Incomplete group clears stored_prev_unit and flushes rec3 lookahead from (0, 2) */
        assert(kcbs_keys_begin_group(ctx, 1u, 3u, (const uint8_t (*)[16])tails, &ext_beg.r) == KCBS_OK);
        assert(ext_beg.r.needs_audit == 0u && ext_beg.r.decision == KCBS_KEY_DEC_INCOMPLETE);
        assert(kcbs_keys_finish_group(ctx, 1u, 3u, (const uint8_t (*)[16])tails, &ext_beg.r, 99,
                                      words, states, masks, &ext_fin.r) == KCBS_OK);
        assert(ext_fin.r.audit_flags == -1);
        assert(kcbs_keys_poll_text(ctx, &ext_tev.ev) == KCBS_EVENT);
        assert(ext_tev.ev.start_counter == 0u && ext_tev.ev.start_phase == 2u);
        assert(kcbs_keys_poll_text(ctx, &ext_tev.ev) == KCBS_OK);

        /* Group 2: prev_unit NOT used because group 1 was incomplete */
        assert(kcbs_keys_begin_group(ctx, 2u, 7u, (const uint8_t (*)[16])tails, &ext_beg.r) == KCBS_OK);
        assert(ext_beg.r.prev_unit_used == 0u);
        assert(kcbs_keys_finish_group(ctx, 2u, 7u, (const uint8_t (*)[16])tails, &ext_beg.r, -1,
                                      words, states, masks, &ext_fin.r) == KCBS_OK);
        assert(ext_fin.r.decision == KCBS_KEY_DEC_NO_AUDIT);
        while (kcbs_keys_poll_text(ctx, &ext_tev.ev) == KCBS_EVENT) {
        }

        /* Epoch clears stored_prev_unit */
        assert(kcbs_keys_epoch(ctx) == KCBS_OK);

        /* Idle group with audit=0 (accepted_idle) and audit=1 (audit_failed, still counts groups_idle) */
        memset(tails[0], 0xFF, 16u);
        memcpy(tails[1], idle_p12, 16u);
        memcpy(tails[2], idle_p12 + 16u, 16u);
        assert(kcbs_keys_begin_group(ctx, 3u, 7u, (const uint8_t (*)[16])tails, &ext_beg.r) == KCBS_OK);
        assert(ext_beg.r.provenance == KCBS_KEY_PROV_IDLE && ext_beg.r.prev_unit_used == 0u);
        assert(kcbs_keys_finish_group(ctx, 3u, 7u, (const uint8_t (*)[16])tails, &ext_beg.r, 0,
                                      words, states, masks, &ext_fin.r) == KCBS_OK);
        assert(ext_fin.r.accepted == 1u && ext_fin.r.m8_usable == 1u);

        assert(kcbs_keys_begin_group(ctx, 4u, 7u, (const uint8_t (*)[16])tails, &ext_beg.r) == KCBS_OK);
        assert(kcbs_keys_finish_group(ctx, 4u, 7u, (const uint8_t (*)[16])tails, &ext_beg.r, 2,
                                      words, states, masks, &ext_fin.r) == KCBS_OK);
        assert(ext_fin.r.decision == KCBS_KEY_DEC_AUDIT_FAILED && ext_fin.r.accepted == 0u);

        /* Audit error */
        assert(kcbs_keys_begin_group(ctx, 5u, 7u, (const uint8_t (*)[16])tails, &ext_beg.r) == KCBS_OK);
        assert(kcbs_keys_finish_group(ctx, 5u, 7u, (const uint8_t (*)[16])tails, &ext_beg.r, -3,
                                      words, states, masks, &ext_fin.r) == KCBS_OK);
        assert(ext_fin.r.decision == KCBS_KEY_DEC_AUDIT_ERROR);

        /* Flush transitions to CLOSED and is idempotent */
        assert(kcbs_keys_flush(ctx) == KCBS_OK);
        assert(kcbs_keys_flush(ctx) == KCBS_OK);
        assert(kcbs_keys_begin_group(ctx, 6u, 7u, (const uint8_t (*)[16])tails, &ext_beg.r) == KCBS_E_STATE);
        assert(kcbs_keys_epoch(ctx) == KCBS_E_STATE);

        memset(&ext_st, 0x77, sizeof(ext_st));
        ext_st.st.struct_size = (uint32_t)(sizeof(ext_st.st) - 1u);
        assert(kcbs_keys_get_stats(ctx, &ext_st.st) == KCBS_E_ARG);
        ext_st.st.struct_size = sizeof(ext_st);
        assert(kcbs_keys_get_stats(ctx, &ext_st.st) == KCBS_OK);
        assert(ext_st.guard == UINT64_C(0x7777777777777777));
        assert(ext_st.st.groups_seen == 7u);
        assert(ext_st.st.groups_incomplete == 1u);
        assert(ext_st.st.groups_idle == 3u);
        assert(ext_st.st.groups_accepted == 3u);
        assert(ext_st.st.groups_accepted_idle == 1u);
        assert(ext_st.st.groups_m8_hi == 2u);
        assert(ext_st.st.groups_m8_lo == 0u);
        assert(ext_st.st.groups_no_audit == 1u);
        assert(ext_st.st.groups_audit_failed == 1u);
        assert(ext_st.st.groups_audit_error == 1u);
        assert(ext_st.st.groups_low_margin == 0u);
        assert(ext_st.st.role0_words_exact == 45u);
        assert(ext_st.st.role1_words_partial == 45u);
        assert(ext_st.st.text_records_emitted == 5u);
        assert(ext_st.st.text_events_dropped == 1u);
        assert(ext_st.st.prev_unit_hints_used == 1u);
        assert(ext_st.st.groups_seen ==
               ext_st.st.groups_incomplete + ext_st.st.groups_audit_error +
               ext_st.st.groups_audit_failed + ext_st.st.groups_low_margin +
               ext_st.st.groups_no_audit + ext_st.st.groups_accepted);
        assert(ext_st.st.groups_accepted ==
               ext_st.st.groups_accepted_idle + ext_st.st.groups_m8_hi +
               ext_st.st.groups_m8_lo);

        kcbs_keys_close(ctx);
    }

    /* Test KCBS_KEYS_CFG_NO_PREV_UNIT disables prev_unit */
    {
        uint8_t tails[3][16];
        uint8_t words[60][33];
        uint8_t states[60];
        uint64_t masks[60];
        kcbs_key_result r;

        memcpy(tails[0], rec1, 16u);
        memcpy(tails[1], rec1, 16u);
        memcpy(tails[2], rec1, 16u);
        memset(words, 0, sizeof(words));
        memset(states, 2, sizeof(states));
        for (i = 0u; i < 60u; i++) masks[i] = UINT64_C(0x1FFFFFFFF);

        kcbs_keys_config_default(&cfg);
        cfg.flags = KCBS_KEYS_CFG_NO_PREV_UNIT;
        assert(kcbs_keys_open(&cfg, m, &ctx) == KCBS_OK);
        r.struct_size = sizeof(r);
        assert(kcbs_keys_begin_group(ctx, 10u, 7u, (const uint8_t (*)[16])tails, &r) == KCBS_OK);
        assert(kcbs_keys_finish_group(ctx, 10u, 7u, (const uint8_t (*)[16])tails, &r, 0, words, states, masks, &r) == KCBS_OK);
        assert(kcbs_keys_begin_group(ctx, 11u, 7u, (const uint8_t (*)[16])tails, &r) == KCBS_OK);
        assert(r.prev_unit_used == 0u);
        kcbs_keys_close(ctx);
    }

    /* Test M8LO (margin5 >= 5.0, margin8 < 5.0), LOW_MARGIN, and flush() -> poll_text() in CLOSED */
    {
        uint8_t tails[3][16];
        uint8_t words[60][33];
        uint8_t states[60];
        uint64_t masks[60];
        kcbs_key_result r;
        kcbs_text_event tev;
        kcbs_keys_stats st;

        memcpy(tails[0], rec1, 16u);
        memcpy(tails[1], rec2, 16u);
        memcpy(tails[2], rec3, 16u);
        /* Column 7 = 3 distinct unknown units -> ties identically -> margin8 == 0.0f */
        write_le16(tails[0] + 14u, 0x1234u);
        write_le16(tails[1] + 14u, 0x5678u);
        write_le16(tails[2] + 14u, 0x9ABCu);

        memset(words, 0, sizeof(words));
        memset(states, KCBS_WORD_MASKED_UNKNOWN, sizeof(states));
        for (i = 0u; i < 60u; i++) {
            masks[i] = UINT64_C(0x1FFFFFFFF);
        }

        kcbs_keys_config_default(&cfg);
        cfg.flags = KCBS_KEYS_CFG_ENABLE_ROLE1_PARTIAL;
        assert(kcbs_keys_open(&cfg, m, &ctx) == KCBS_OK);
        r.struct_size = sizeof(r);
        assert(kcbs_keys_begin_group(ctx, 1u, 7u, (const uint8_t (*)[16])tails, &r) == KCBS_OK);
        assert(kcbs_keys_finish_group(ctx, 1u, 7u, (const uint8_t (*)[16])tails, &r, 0, words, states, masks, &r) == KCBS_OK);
        assert(r.accepted == 1u && r.m8_usable == 0u);
        assert(r.margin5 >= 5.0f && r.margin8 < 5.0f);
        st.struct_size = sizeof(st);
        assert(kcbs_keys_get_stats(ctx, &st) == KCBS_OK);
        assert(st.groups_m8_lo == 1u && st.role0_words_exact == 15u && st.role1_words_partial == 0u);
        kcbs_keys_close(ctx);

        /* LOW_MARGIN + flush() emitting buffered final=1 text polled in CLOSED state */
        kcbs_keys_config_default(&cfg);
        cfg.accept_margin = 100.0f;
        assert(kcbs_keys_open(&cfg, m, &ctx) == KCBS_OK);
        assert(kcbs_keys_begin_group(ctx, 1u, 7u, (const uint8_t (*)[16])tails, &r) == KCBS_OK);
        assert(kcbs_keys_finish_group(ctx, 1u, 7u, (const uint8_t (*)[16])tails, &r, 0, words, states, masks, &r) == KCBS_OK);
        assert(r.decision == KCBS_KEY_DEC_LOW_MARGIN && r.accepted == 0u);
        st.struct_size = sizeof(st);
        assert(kcbs_keys_get_stats(ctx, &st) == KCBS_OK);
        assert(st.groups_low_margin == 1u);
        kcbs_keys_close(ctx);

        /* flush() releases trailing final=1 text, polled in CLOSED */
        kcbs_keys_config_default(&cfg);
        assert(kcbs_keys_open(&cfg, m, &ctx) == KCBS_OK);
        memcpy(tails[0], rec1, 16u);
        memcpy(tails[1], rec2, 16u);
        memcpy(tails[2], rec3, 16u);
        assert(kcbs_keys_begin_group(ctx, 1u, 7u, (const uint8_t (*)[16])tails, &r) == KCBS_OK);
        assert(kcbs_keys_finish_group(ctx, 1u, 7u, (const uint8_t (*)[16])tails, &r, 0, words, states, masks, &r) == KCBS_OK);
        tev.struct_size = sizeof(tev);
        /* 2 emitted immediately, 1 waiting for lookahead */
        assert(kcbs_keys_poll_text(ctx, &tev) == KCBS_EVENT);
        assert(kcbs_keys_poll_text(ctx, &tev) == KCBS_EVENT);
        assert(kcbs_keys_poll_text(ctx, &tev) == KCBS_OK);
        assert(kcbs_keys_flush(ctx) == KCBS_OK);
        assert(kcbs_keys_poll_text(ctx, &tev) == KCBS_EVENT);
        assert(tev.start_counter == 1u && tev.start_phase == 2u);
        assert(kcbs_keys_poll_text(ctx, &tev) == KCBS_OK);
        kcbs_keys_close(ctx);
    }

    kcbs_keys_model_close(m);
}

int main(void)
{
    test_crypto_and_strings();
    test_kmtk_container_and_overflow();
    test_stateless_helpers_and_ties();
    test_context_state_machine_wrap_overflow_and_stats();
    printf("test_abi: PASS\n");
    return 0;
}
