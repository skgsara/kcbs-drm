/* SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef KCBS_KEYS_INTERNAL_H
#define KCBS_KEYS_INTERNAL_H

#include <stddef.h>
#include <stdint.h>
#include <string.h>

#include "kcbs_keys.h"

#define KCBS_KEYS_TEXT_FIFO_CAP 16u

static inline uint16_t kcbs_read_le16(const uint8_t *p)
{
    return (uint16_t)((uint16_t)p[0] | ((uint16_t)p[1] << 8));
}

static inline uint32_t kcbs_read_le32(const uint8_t *p)
{
    return (uint32_t)p[0]
        | ((uint32_t)p[1] << 8)
        | ((uint32_t)p[2] << 16)
        | ((uint32_t)p[3] << 24);
}

static inline uint32_t kcbs_f32_to_bits(float f)
{
    uint32_t bits;
    memcpy(&bits, &f, sizeof(bits));
    return bits;
}

static inline float kcbs_bits_to_f32(uint32_t bits)
{
    float f;
    memcpy(&f, &bits, sizeof(f));
    return f;
}

static inline double kcbs_bits_to_f64(uint64_t bits)
{
    double d;
    memcpy(&d, &bits, sizeof(d));
    return d;
}

static inline float kcbs_read_f32_le(const uint8_t *p)
{
    return kcbs_bits_to_f32(kcbs_read_le32(p));
}

static inline int kcbs_f32_is_finite(float f)
{
    return (kcbs_f32_to_bits(f) & UINT32_C(0x7F800000)) != UINT32_C(0x7F800000);
}

static inline int kcbs_f32_is_nan(float f)
{
    return (kcbs_f32_to_bits(f) & UINT32_C(0x7FFFFFFF)) > UINT32_C(0x7F800000);
}

static inline float kcbs_f32_pos_inf(void)
{
    return kcbs_bits_to_f32(UINT32_C(0x7F800000));
}

static inline double kcbs_f64_pos_inf(void)
{
    return kcbs_bits_to_f64(UINT64_C(0x7FF0000000000000));
}

static inline double kcbs_f64_neg_inf(void)
{
    return kcbs_bits_to_f64(UINT64_C(0xFFF0000000000000));
}

/* Crypto helpers (kcbs_keys_crypto.c). */
uint32_t kcbs_keys_crc32_init(void);
uint32_t kcbs_keys_crc32_update(uint32_t crc, const uint8_t *data, size_t len);
uint32_t kcbs_keys_crc32_final(uint32_t crc);
uint32_t kcbs_keys_crc32(const uint8_t *data, size_t len);

typedef struct kcbs_keys_sha256_ctx {
    uint32_t state[8];
    uint64_t bitlen;
    uint8_t buf[64];
    size_t buf_len;
} kcbs_keys_sha256_ctx;

void kcbs_keys_sha256_init(kcbs_keys_sha256_ctx *ctx);
void kcbs_keys_sha256_update(kcbs_keys_sha256_ctx *ctx, const uint8_t *data, size_t len);
void kcbs_keys_sha256_final(kcbs_keys_sha256_ctx *ctx, uint8_t out[32]);
void kcbs_keys_sha256(const uint8_t *data, size_t len, uint8_t out[32]);

/* Immutable KMTK model (kcbs_keys_model.c). */
struct kcbs_keys_model {
    uint16_t version;
    uint16_t vocab_size;
    uint16_t fill_idx;
    uint16_t pad_idx;
    uint32_t nnz;
    uint8_t pmi_sha256[32];
    uint8_t kmtk_sha256[32];
    float *lp_unit;        /* 65536 */
    float *lp_unit0;       /* 65536 */
    uint16_t *vocab_index; /* 65536 */
    float *row_default;    /* vocab_size */
    uint32_t *row_ptr;     /* vocab_size + 1 */
    uint16_t *col_idx;     /* nnz, or NULL if nnz == 0 */
    float *vals;           /* nnz, or NULL if nnz == 0 */
};

float kcbs_keys_pmi_at(const kcbs_keys_model *model, uint16_t r, uint16_t c);
float kcbs_keys_cross_pmi_at(const kcbs_keys_model *model, uint16_t r, uint16_t c);

/* Viterbi solver scratch and internal solver (kcbs_keys_solve.c). */
typedef struct kcbs_keys_solve_scratch {
    uint32_t beam_cap;
    float *col_scores; /* 65536 */
    uint16_t *cand;    /* 8 * beam_cap */
    double *emis;      /* 8 * beam_cap */
    double *trans;     /* 7 * beam_cap * beam_cap */
    double *cross;     /* beam_cap * beam_cap */
    double *bwd;       /* beam_cap */
    double *new_bwd;   /* beam_cap */
    double *chain0;    /* beam_cap */
    uint32_t *order;   /* beam_cap */
    double *fwd;       /* 8 * beam_cap */
    double *bw;        /* 8 * beam_cap */
    uint16_t *arg;     /* 7 * beam_cap */
    double *maxmarg;   /* 8 * beam_cap */
} kcbs_keys_solve_scratch;

int kcbs_keys_scratch_init(kcbs_keys_solve_scratch *sc, uint32_t beam_cap);
void kcbs_keys_scratch_free(kcbs_keys_solve_scratch *sc);
void kcbs_keys_solve_with_scratch(const kcbs_keys_model *model,
                                  const uint8_t tails[3][KCBS_TAIL_BYTES],
                                  uint8_t present_mask,
                                  uint32_t beam,
                                  uint32_t cycle_beam,
                                  uint8_t has_prev_unit,
                                  uint16_t prev_unit,
                                  uint8_t has_next_unit,
                                  uint16_t next_unit,
                                  kcbs_keys_solve_scratch *sc,
                                  kcbs_key_result *out);

/* Streaming text sliding FIFO helpers (kcbs_keys_text.c). */
typedef struct kcbs_keys_text_block {
    uint32_t counter;
    uint8_t phase;
    uint8_t bytes[KCBS_TEXT_BLOCK_BYTES];
} kcbs_keys_text_block;

typedef struct kcbs_keys_text_fifo {
    kcbs_keys_text_block blocks[KCBS_KEYS_TEXT_FIFO_CAP];
    uint32_t head;
    uint32_t count;
} kcbs_keys_text_fifo;

void kcbs_keys_text_fifo_init(kcbs_keys_text_fifo *fifo);
void kcbs_keys_text_fifo_clear(kcbs_keys_text_fifo *fifo);
void kcbs_keys_text_fifo_push(kcbs_keys_text_fifo *fifo,
                              uint32_t counter,
                              uint8_t phase,
                              const uint8_t block[KCBS_TEXT_BLOCK_BYTES]);
void kcbs_keys_text_fifo_drain(kcbs_keys_text_fifo *fifo,
                               int at_eof,
                               int no_charset_gate,
                               kcbs_text_event *ring,
                               uint32_t ring_cap,
                               uint32_t *ring_head,
                               uint32_t *ring_count,
                               uint64_t *emitted_out,
                               uint64_t *dropped_out);

#endif /* KCBS_KEYS_INTERNAL_H */
