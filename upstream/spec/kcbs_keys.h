/* SPDX-License-Identifier: GPL-2.0-or-later */
/*
 * kcbs_keys.h - the C interface of libkcbs-keys (layer L2), ABI v1.
 *
 * Status: accepted by the independent verifier (L2 rounds 1 and 2);
 * awaiting owner review. Built only when KCBS_ENABLE_KEYS is enabled.
 * The behaviour behind every declaration is in KCBS-KEYS-ABI.md; the byte
 * formats and algorithms are in L2-FORMAT.md. Where this header and the
 * Markdown specifications differ, KCBS-KEYS-ABI.md and L2-FORMAT.md win.
 *
 * Plain C99. The library uses no threads, clocks, files, sockets or dynamic
 * loading and never calls back into the host. One context belongs to one
 * thread at a time. An opened model is immutable and may be shared read-only.
 */
#ifndef KCBS_KEYS_H
#define KCBS_KEYS_H

#include <stddef.h>
#include <stdint.h>

#include "kcbs.h"

#ifdef __cplusplus
extern "C" {
#endif

#define KCBS_KEYS_ABI_VERSION 1u

/* Key and text-tail geometry (L2-FORMAT.md sections 2, 6, 7). */
#define KCBS_KEY_BYTES 16u
#define KCBS_TAIL_BYTES 16u
#define KCBS_TAIL_OFFSET 698u
#define KCBS_TAIL_UNITS 8u
#define KCBS_TEXT_BLOCK_BYTES 16u
#define KCBS_TEXT_MAX_BODY_BYTES 126u
#define KCBS_TEXT_MAX_BLOCKS 10u
#define KCBS_TEXT_MAX_UTF8_BYTES 189u

/* Frozen acceptance margin and default solver beam widths (L2-FORMAT.md 4.2, 5). */
#define KCBS_ACCEPT_MARGIN_F 5.0f
#define KCBS_KEYS_DEFAULT_BEAM 192u
#define KCBS_KEYS_DEFAULT_CYCLE_BEAM 32u
#define KCBS_KEYS_MIN_BEAM 2u
#define KCBS_KEYS_MIN_CYCLE_BEAM 2u
#define KCBS_KEYS_MAX_BEAM 1024u

/* Portable binary text-key model container (L2-FORMAT.md section 4.1). */
#define KCBS_KMTK_MAGIC0 0x4Bu /* 'K' */
#define KCBS_KMTK_MAGIC1 0x4Du /* 'M' */
#define KCBS_KMTK_MAGIC2 0x54u /* 'T' */
#define KCBS_KMTK_MAGIC3 0x4Bu /* 'K' */
#define KCBS_KMTK_VERSION 1u
#define KCBS_KMTK_HEADER_BYTES 64u
#define KCBS_KMTK_VOCAB_MAX 65535u

/* Additional group_flags bits carried in L2/KCBX GROUP records (KCBX.md 3.7). */
#define KCBS_GROUP_KEY_ACCEPTED 0x4u
#define KCBS_GROUP_M8_USABLE 0x8u
#define KCBS_GROUP_KEY_IDLE 0x10u

/* Additional return code for malformed KMTK containers (kcbs.h has -1..-5). */
#define KCBS_E_FORMAT (-6)

/* Key provenance values (L2-FORMAT.md sections 3 and 4). */
#define KCBS_KEY_PROV_TEXT 1u
#define KCBS_KEY_PROV_IDLE 2u

/* Rule LA decision codes (L2-FORMAT.md section 5.1). */
#define KCBS_KEY_DEC_INCOMPLETE 0u
#define KCBS_KEY_DEC_NO_AUDIT 1u
#define KCBS_KEY_DEC_AUDIT_ERROR 2u
#define KCBS_KEY_DEC_AUDIT_FAILED 3u
#define KCBS_KEY_DEC_LOW_MARGIN 4u
#define KCBS_KEY_DEC_ACCEPTED 5u

/* Flags for kcbs_keys_config.flags. */
#define KCBS_KEYS_CFG_NO_PREV_UNIT 0x1u
#define KCBS_KEYS_CFG_NO_TEXT_CHARSET_GATE 0x2u
#define KCBS_KEYS_CFG_ENABLE_ROLE1_PARTIAL 0x4u

/* Flags for kcbs_text_event.flags and kcbs_text_parse_buffer(). */
#define KCBS_TEXT_FLAG_ITEM_TOGGLE 0x1u
#define KCBS_TEXT_FLAG_FINAL 0x2u
#define KCBS_TEXT_FLAG_CHARSET_GATED 0x4u
#define KCBS_TEXT_NO_CHARSET_GATE 0x1u

typedef struct kcbs_keys_model kcbs_keys_model;
typedef struct kcbs_keys_ctx kcbs_keys_ctx;

typedef struct kcbs_keys_model_info {
    uint32_t struct_size;
    uint16_t version;
    uint16_t vocab_size;
    uint16_t fill_idx;
    uint16_t pad_idx;
    uint32_t nnz;
    uint8_t pmi_sha256[32];
    uint8_t kmtk_sha256[32];
} kcbs_keys_model_info;

typedef struct kcbs_keys_config {
    uint32_t struct_size;
    uint32_t abi;              /* KCBS_KEYS_ABI_VERSION */
    uint32_t flags;            /* KCBS_KEYS_CFG_* */
    uint32_t beam;             /* default 192 */
    uint32_t cycle_beam;       /* default 32 */
    float accept_margin;       /* default KCBS_ACCEPT_MARGIN_F (5.0f) */
    uint32_t text_queue_cap;   /* 0 = default 64 */
    uint32_t reserved[6];      /* must be 0 */
} kcbs_keys_config;

typedef struct kcbs_key_solve_opts {
    uint32_t struct_size;
    uint32_t beam;             /* 0 = default 192 */
    uint32_t cycle_beam;       /* 0 = default 32 */
    uint8_t has_prev_unit;     /* non-zero: prev_unit valid */
    uint8_t has_next_unit;     /* non-zero: next_unit valid (stateless only) */
    uint16_t prev_unit;
    uint16_t next_unit;
    uint16_t reserved0;        /* must be 0 */
    uint32_t reserved[3];      /* must be 0 */
} kcbs_key_solve_opts;

typedef struct kcbs_key_result {
    uint32_t struct_size;
    uint32_t counter;
    uint8_t present_mask;      /* 3-bit phase mask (bits 0..2) */
    uint8_t provenance;        /* KCBS_KEY_PROV_* or 0 if not solved */
    uint8_t decision;          /* KCBS_KEY_DEC_* */
    uint8_t accepted;          /* 1 iff decision == KCBS_KEY_DEC_ACCEPTED */
    uint8_t m8_usable;         /* 1 iff Rule RF holds */
    uint8_t needs_audit;       /* 1 iff complete group eligible for audit */
    uint8_t prev_unit_used;    /* 1 iff causal prev_unit entered solve */
    uint8_t reserved0;
    int32_t audit_flags;       /* -1 not run, >=0 flagged frames, <-1 error */
    uint8_t ks[KCBS_KEY_BYTES];
    float margin5;             /* min over columns 0..5 (+inf if idle) */
    float margin8;             /* min over columns 0..7 (+inf if idle) */
    float column_margin[KCBS_TAIL_UNITS];
    double score;              /* total Viterbi cycle score (+inf if idle) */
} kcbs_key_result;

typedef struct kcbs_text_event {
    uint32_t struct_size;
    uint32_t offset;           /* byte offset in buffer API; 0 in stream API */
    uint32_t size;             /* consumed bytes = 16 * block_count */
    uint32_t start_counter;
    uint8_t start_phase;
    uint8_t block_count;       /* 1 to 10 */
    uint8_t header0;
    uint8_t header1;
    uint8_t flags;             /* KCBS_TEXT_FLAG_* */
    uint8_t sequence;          /* 0 to 15 */
    uint16_t body_length;      /* 0 to 126, even */
    uint16_t utf8_bytes;       /* 0 to 189 */
    uint8_t text[KCBS_TEXT_MAX_UTF8_BYTES + 1u]; /* NUL-terminated UTF-8 */
} kcbs_text_event;

typedef struct kcbs_keys_stats {
    uint32_t struct_size;
    uint32_t reserved0;
    uint64_t groups_seen;
    uint64_t groups_incomplete;
    uint64_t groups_idle;
    uint64_t groups_accepted;
    uint64_t groups_accepted_idle;
    uint64_t groups_m8_hi;
    uint64_t groups_m8_lo;
    uint64_t groups_no_audit;
    uint64_t groups_audit_failed;
    uint64_t groups_audit_error;
    uint64_t groups_low_margin;
    uint64_t role0_words_exact;
    uint64_t role1_words_partial;
    uint64_t text_records_emitted;
    uint64_t text_events_dropped;
    uint64_t prev_unit_hints_used;
} kcbs_keys_stats;

/* Immutable KMTK model lifecycle (KCBS-KEYS-ABI.md section 2). */
int kcbs_keys_model_open(const uint8_t *kmtk_bytes, size_t kmtk_len,
                         kcbs_keys_model **out);
void kcbs_keys_model_close(kcbs_keys_model *model);
int kcbs_keys_model_get_info(const kcbs_keys_model *model,
                             kcbs_keys_model_info *info);

/* Streaming context lifecycle and group processing (KCBS-KEYS-ABI.md 3..5). */
void kcbs_keys_config_default(kcbs_keys_config *cfg);
int kcbs_keys_open(const kcbs_keys_config *cfg, const kcbs_keys_model *model,
                   kcbs_keys_ctx **out);
void kcbs_keys_close(kcbs_keys_ctx *ctx);

int kcbs_keys_begin_group(kcbs_keys_ctx *ctx, uint32_t counter,
                          uint8_t present_mask,
                          const uint8_t tails[3][KCBS_TAIL_BYTES],
                          kcbs_key_result *out);
int kcbs_keys_finish_group(kcbs_keys_ctx *ctx, uint32_t counter,
                           uint8_t present_mask,
                           const uint8_t tails[3][KCBS_TAIL_BYTES],
                           const kcbs_key_result *begin_res,
                           int32_t audit_flags,
                           uint8_t words[KCBS_WORDS_PER_GROUP][KCBS_WORD_BYTES],
                           uint8_t word_states[KCBS_WORDS_PER_GROUP],
                           const uint64_t known_masks[KCBS_WORDS_PER_GROUP],
                           kcbs_key_result *out);
int kcbs_keys_epoch(kcbs_keys_ctx *ctx);
int kcbs_keys_flush(kcbs_keys_ctx *ctx);
int kcbs_keys_poll_text(kcbs_keys_ctx *ctx, kcbs_text_event *out);
int kcbs_keys_get_stats(const kcbs_keys_ctx *ctx, kcbs_keys_stats *st);

/* Stateless helpers (KCBS-KEYS-ABI.md section 6). */
int kcbs_keys_idle_key(const uint8_t tails[3][KCBS_TAIL_BYTES],
                       uint8_t ks_out[KCBS_KEY_BYTES]);
int kcbs_keys_solve_group(const kcbs_keys_model *model,
                          const uint8_t tails[3][KCBS_TAIL_BYTES],
                          uint8_t present_mask,
                          const kcbs_key_solve_opts *opts,
                          kcbs_key_result *out);
int kcbs_keys_evaluate_accept(uint8_t present_mask, uint8_t provenance,
                              float margin5, float margin8,
                              float accept_margin, int32_t audit_flags,
                              uint8_t *decision_out, uint8_t *accepted_out,
                              uint8_t *m8_usable_out);
int kcbs_keys_prepare_role0_audit(
    const uint8_t words[KCBS_WORDS_PER_GROUP][KCBS_WORD_BYTES],
    const uint8_t ks[KCBS_KEY_BYTES],
    uint8_t frames_out[60u * KCBS_WORD_BYTES],
    uint8_t bfi_out[60]);
int kcbs_keys_unmask_role0(
    uint8_t words[KCBS_WORDS_PER_GROUP][KCBS_WORD_BYTES],
    uint8_t word_states[KCBS_WORDS_PER_GROUP],
    const uint64_t known_masks[KCBS_WORDS_PER_GROUP],
    const uint8_t ks[KCBS_KEY_BYTES]);
int kcbs_keys_unmask_role1_partial(
    uint8_t words[KCBS_WORDS_PER_GROUP][KCBS_WORD_BYTES],
    const uint64_t known_masks[KCBS_WORDS_PER_GROUP],
    const uint8_t ks[KCBS_KEY_BYTES]);
int kcbs_text_parse_buffer(const uint8_t *buf, const uint8_t *known,
                           size_t len, uint32_t flags,
                           kcbs_text_event *events_out, size_t max_events,
                           size_t *total_found);

const char *kcbs_keys_strerror(int code);
const char *kcbs_keys_version(void);

#ifdef __cplusplus
}
#endif

#endif /* KCBS_KEYS_H */
