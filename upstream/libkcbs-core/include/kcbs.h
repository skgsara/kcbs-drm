/* SPDX-License-Identifier: GPL-2.0-or-later */
/*
 * kcbs.h - the C interface of libkcbs-core, ABI v1.
 *
 * Status: reviewed and confirmed by the owner on 2026-12-13; accepted by the
 * independent verifiers (rounds 29 and 30). The behaviour behind every
 * declaration is in KCBS-ABI.md; the byte formats are in L1-FORMAT.md. Where
 * this header and KCBS-ABI.md differ, KCBS-ABI.md wins.
 *
 * Plain C99. The library uses no threads, clocks, files or sockets and never
 * calls back into the host. One context belongs to one thread at a time.
 */
#ifndef KCBS_H
#define KCBS_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define KCBS_ABI_VERSION 1u

/* Sizes, in bytes (L1-FORMAT.md section 2). */
#define KCBS_PACKET_BYTES 182u
#define KCBS_BODY_BYTES 179u
#define KCBS_RECORD_BYTES 728u
#define KCBS_UNIT_BYTES 716u
#define KCBS_MAX_RECORD_BYTES 1048576u
#define KCBS_WORD_BYTES 33u
#define KCBS_WORDS_PER_UNIT 20u
#define KCBS_WORDS_PER_GROUP 60u

/* Return values (KCBS-ABI.md section 11). */
#define KCBS_OK 0
#define KCBS_EVENT 1
#define KCBS_E_ARG (-1)
#define KCBS_E_UNSUPPORTED (-2)
#define KCBS_E_NOMEM (-3)
#define KCBS_E_LIMIT (-4)
#define KCBS_E_STATE (-5)

/* Finality modes (KCBS-ABI.md section 4.1). */
#define KCBS_FINAL_HORIZON 1u
#define KCBS_FINAL_AT_FLUSH 2u

typedef struct kcbs_ctx kcbs_ctx;

/* KCBS-ABI.md section 2. Fill with kcbs_config_default() first. */
typedef struct kcbs_config {
    uint32_t struct_size;      /* sizeof(kcbs_config) */
    uint32_t abi;              /* KCBS_ABI_VERSION */
    uint32_t flags;            /* none defined in v1; must be 0 */
    uint32_t finality;         /* KCBS_FINAL_HORIZON or KCBS_FINAL_AT_FLUSH */
    uint32_t horizon_groups;   /* W, default 4 */
    uint32_t epoch_backward;   /* E, default 512 */
    uint32_t tombstone_groups; /* T, default 512 */
    uint32_t max_sources;      /* default 16 */
    uint32_t max_held_groups;  /* default 64; 0 = no limit; 0 in at-flush mode */
    uint32_t resync_backward;  /* N, default 4 */
    uint32_t reserved[6];      /* must be 0 */
} kcbs_config;

/* Metadata flags (KCBS-ABI.md section 3.3). Bits 3 to 31 must be 0. */
#define KCBS_META_CLOCK_SYNCED 0x1u
#define KCBS_META_FROM_FILE 0x2u
#define KCBS_META_SEQ_NOT_FRAME_ACCURATE 0x4u

/* KCBS-ABI.md section 3.1. 32 bytes. source_id, seq and rx_time_us are the
 * KCBX header fields of the same names (KCBX.md section 2); freq_hz, snr_cdb,
 * robustness and flags are the KCBX meta block (KCBX.md section 3.1). */
typedef struct kcbs_meta {
    uint32_t source_id;  /* non-zero */
    uint32_t seq;        /* DRM frame number at this source */
    int64_t rx_time_us;  /* microseconds since 1970-01-01 UTC; 0 = unknown */
    uint32_t freq_hz;    /* 0 = unknown */
    int16_t snr_cdb;     /* hundredths of a dB; INT16_MIN = unknown */
    uint8_t robustness;  /* 0 to 3 for modes A to D; 255 = unknown */
    uint8_t reserved0;   /* must be 0 */
    uint32_t flags;      /* KCBS_META_* */
    uint32_t reserved1;  /* must be 0 */
} kcbs_meta;

/* Event types (KCBS-ABI.md section 7.1). Hosts ignore unknown types. */
#define KCBS_EV_UNIT 1u
#define KCBS_EV_ROW 2u
#define KCBS_EV_CONFLICT 3u
#define KCBS_EV_GROUP 4u
#define KCBS_EV_LATE 5u
#define KCBS_EV_EPOCH 6u

/* Bits of kcbs_event.rules. */
#define KCBS_RULE_A 0x1u
#define KCBS_RULE_B 0x2u
#define KCBS_RULE_C 0x4u

/* Bits of kcbs_event.group_flags. */
#define KCBS_GROUP_COMPLETE 0x1u
#define KCBS_GROUP_BASELINE 0x2u

/* Word states (L1-FORMAT.md section 9.1). */
#define KCBS_WORD_LOST 0u
#define KCBS_WORD_EXACT 1u
#define KCBS_WORD_MASKED_UNKNOWN 2u
#define KCBS_WORD_PARTIAL 3u
#define KCBS_WORD_ESTIMATED 4u

/* One event. The host sets struct_size before kcbs_poll(): below the v1
 * size gives KCBS_E_ARG; above it, the library fills the v1 fields only
 * (KCBS-ABI.md section 2). Pointers stay valid until the next call on the
 * same context. Fields that an event type does not use are 0 or NULL. */
typedef struct kcbs_event {
    uint32_t struct_size;
    uint32_t type;           /* KCBS_EV_* */
    uint32_t counter;        /* all types */
    uint32_t phase;          /* UNIT, ROW, CONFLICT, LATE */
    uint32_t position;       /* LATE: packet position 0 to 3 */
    uint32_t source_id;      /* LATE */
    uint32_t ok_mask;        /* UNIT (always 15), ROW */
    uint32_t rules;          /* UNIT, ROW: KCBS_RULE_* */
    uint32_t n_sources;      /* UNIT, ROW */
    uint32_t group_flags;    /* GROUP: KCBS_GROUP_* */
    const uint8_t *du;       /* UNIT, ROW: 716 bytes; absent bodies are 0 */
    const uint8_t *words;    /* GROUP: 60 words of 33 bytes */
    const uint8_t *word_states;  /* GROUP: 60 values KCBS_WORD_* */
    const uint64_t *known_masks; /* GROUP: 60 masks, bit i = byte i known */
} kcbs_event;

/* KCBS-ABI.md section 8 and L1-FORMAT.md section 11. */
typedef struct kcbs_stats {
    uint32_t struct_size;
    uint32_t horizon_set;
    uint32_t horizon;
    uint32_t reserved0;
    /* L1 counters */
    uint64_t records_read;
    uint64_t records_assigned;
    uint64_t rejected_bad_unit_crc;
    uint64_t rejected_unexpected_header;
    uint64_t records_odd_length;
    uint64_t packets_good;
    uint64_t packets_bad;
    uint64_t units;
    uint64_t packet_rows;
    uint64_t conflicts;
    uint64_t reassembly_failures;
    uint64_t complete_groups;
    uint64_t baseline_groups;
    uint64_t extra_groups;
    uint64_t missing_baseline;
    uint64_t words_lost;
    uint64_t words_masked_unknown;
    uint64_t words_partial;
    /* live counters */
    uint64_t packets_offered;
    uint64_t packets_pooled;
    uint64_t late_duplicate;
    uint64_t late_conflict;
    uint64_t late_new;
    uint64_t late_unclassified;
    uint64_t groups_final;
    uint64_t groups_held;
    uint64_t epochs;
    uint64_t groups_final_by_limit;
    uint64_t counters_confirmed;
} kcbs_stats;

typedef struct kcbs_source_stats {
    uint32_t struct_size;
    uint32_t source_id;
    uint64_t records_read;
    uint64_t records_assigned;
    uint64_t seq_gaps;
    uint64_t seq_frames_lost;
    uint64_t seq_duplicates;
    uint64_t seq_backward;
    uint64_t seq_resyncs;
    uint64_t units_contributed;
} kcbs_source_stats;

/* KCBS-ABI.md section 10 and L1-FORMAT.md section 4.2. */
typedef struct kcbs_sdc_info {
    uint32_t struct_size;
    uint32_t service_id;          /* 24 bits, from the FAC */
    uint8_t short_id;             /* 0 to 3 */
    uint8_t packet_mode;          /* SDC type 5 */
    uint8_t data_unit_indicator;  /* SDC type 5 */
    uint8_t packet_id;            /* SDC type 5 */
    uint8_t app_domain;           /* SDC type 5 */
    uint8_t reserved0[3];         /* must be 0 */
    uint32_t packet_len;          /* SDC type 5, data field bytes */
    uint32_t stream_len_a;        /* SDC type 0, part A bytes */
    uint32_t stream_len_b;        /* SDC type 0, part B bytes */
    const uint8_t *app_data;      /* SDC type 5 application data */
    size_t app_data_len;
} kcbs_sdc_info;

/* Contexts (KCBS-ABI.md section 2). */
void kcbs_config_default(kcbs_config *cfg);
int kcbs_open(const kcbs_config *cfg, kcbs_ctx **out);
void kcbs_close(kcbs_ctx *ctx);                          /* NULL: does nothing */

/* Input (KCBS-ABI.md sections 3 and 9). */
int kcbs_push_msc(kcbs_ctx *ctx, const kcbs_meta *meta, const uint8_t *rec, size_t len);
int kcbs_push_unit(kcbs_ctx *ctx, const kcbs_meta *meta, const uint8_t *du, uint32_t ok_mask); /* ok_mask <= 15 */

/* Finality (KCBS-ABI.md section 4). */
int kcbs_end_source(kcbs_ctx *ctx, uint32_t source_id);
int kcbs_finalize_through(kcbs_ctx *ctx, uint32_t counter);
int kcbs_flush(kcbs_ctx *ctx);

/* Output (KCBS-ABI.md sections 7 and 8). kcbs_poll returns KCBS_EVENT when
 * it filled *ev, KCBS_OK when no event is waiting. */
int kcbs_poll(kcbs_ctx *ctx, kcbs_event *ev);
int kcbs_get_stats(const kcbs_ctx *ctx, kcbs_stats *st);
int kcbs_get_source_stats(const kcbs_ctx *ctx, uint32_t source_id, kcbs_source_stats *st);

/* Helpers that need no context. */
int kcbs_is_kcbs2(const kcbs_sdc_info *info);            /* 1 match, 0 no match or bad input */
uint32_t kcbs_source_id(const uint8_t *name, size_t len); /* KCBX.md section 4 */
uint16_t kcbs_crc16(const uint8_t *data, size_t len);     /* L1-FORMAT.md 2.1 */
const char *kcbs_strerror(int code);
const char *kcbs_version(void);

#ifdef __cplusplus
}
#endif

#endif /* KCBS_H */
