/* SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef KCBS_INTERNAL_H
#define KCBS_INTERNAL_H

#include "kcbs.h"

#include <stddef.h>
#include <stdint.h>

#define KCBS_RB_RED 0u
#define KCBS_RB_BLACK 1u

#define KCBS_OUTCOME_NONE 0u
#define KCBS_OUTCOME_UNIT 1u
#define KCBS_OUTCOME_ROW 2u
#define KCBS_OUTCOME_CONFLICT 3u
#define KCBS_OUTCOME_REASSEMBLY_FAIL 4u

typedef struct kcbs_coord {
    uint8_t ok_mask;
    uint8_t quarantined;
    uint8_t rules;
    uint8_t outcome;
    uint32_t departed_sources;
    uint64_t *contrib_bits;
    uint8_t bodies[4][KCBS_BODY_BYTES];
} kcbs_coord;

typedef struct kcbs_group {
    uint32_t counter;
    uint8_t baseline;
    uint8_t color;
    uint8_t next_step;
    uint8_t pad;
    struct kcbs_group *left;
    struct kcbs_group *right;
    struct kcbs_group *parent;
    struct kcbs_group *free_next;
    kcbs_coord p[3];
} kcbs_group;

typedef struct kcbs_win_rec {
    uint8_t bodies[4][KCBS_BODY_BYTES];
    uint8_t ok_mask;
    uint8_t intact;
    uint8_t phase_known;
    uint8_t phase;
    uint8_t counter_known;
    uint8_t not_frame_accurate;
    uint8_t assigned;
    uint8_t pad;
    uint32_t counter;
} kcbs_win_rec;

typedef struct kcbs_source_slot {
    uint32_t source_id;
    uint8_t open;
    uint8_t seq_started;
    uint8_t has_last_rule_a;
    uint8_t rule_a_contiguous;
    uint32_t last_seq;
    uint32_t backward_run;
    uint32_t last_rule_a_counter;
    uint64_t end_order;
    int win_len;
    kcbs_win_rec win[3];
    kcbs_source_stats stats;
} kcbs_source_slot;

typedef struct kcbs_tombstone {
    uint32_t counter;
    uint8_t quarantined_mask;
    uint8_t present_mask[3];
    uint64_t seq;
    uint64_t digests[3][4];
} kcbs_tombstone;

typedef enum kcbs_qitem_kind {
    KCBS_Q_GROUP = 1,
    KCBS_Q_EPOCH = 2,
    KCBS_Q_LATE = 3
} kcbs_qitem_kind;

typedef struct kcbs_qitem {
    kcbs_qitem_kind kind;
    uint32_t counter;
    uint32_t phase;
    uint32_t position;
    uint32_t source_id;
    kcbs_group *group;
} kcbs_qitem;

struct kcbs_ctx {
    kcbs_config cfg;
    uint32_t contrib_words;

    uint8_t flushed;
    uint8_t horizon_set;
    uint8_t has_F;
    uint8_t band_active;
    uint32_t horizon;
    uint32_t F;
    uint32_t band_base;
    uint32_t band_c;

    uint64_t end_seq_counter;
    uint64_t tomb_seq_counter;

    kcbs_source_slot *sources;

    kcbs_group *held_root;
    size_t held_count;

    kcbs_group *fixed_groups;
    uint64_t *fixed_contrib_slab;
    kcbs_group *free_head;

    kcbs_group *spare_head;
    size_t spare_count;

    kcbs_group **tmp_groups;
    size_t tmp_groups_cap;
    size_t tmp_groups_len;

    kcbs_qitem *ev_queue;
    size_t ev_head;
    size_t ev_count;
    size_t ev_cap;

    kcbs_tombstone *tomb_ring;
    size_t tomb_head;
    size_t tomb_count;
    size_t tomb_cap;
    int32_t *tomb_ht;
    size_t tomb_ht_cap;
    kcbs_tombstone *epoch_keep_buf;
    size_t epoch_keep_cap;

    uint8_t ev_du_buf[KCBS_UNIT_BYTES];
    uint8_t ev_words_buf[KCBS_WORDS_PER_GROUP * KCBS_WORD_BYTES];
    uint8_t ev_word_states_buf[KCBS_WORDS_PER_GROUP];
    uint64_t ev_known_masks_buf[KCBS_WORDS_PER_GROUP];

    kcbs_stats stats;
};

/* kcbs_crc.c */
uint64_t kcbs_fnv1a_64(const uint8_t *data, size_t len);
uint16_t kcbs_read_be16(const uint8_t *p);
uint32_t kcbs_read_be32(const uint8_t *p);
void kcbs_extract_words(const kcbs_group *g, const uint8_t valid[3],
                        uint8_t *words_out, uint8_t *states_out,
                        uint64_t *masks_out);

/* kcbs_pool.c */
kcbs_group *kcbs_rb_find(const kcbs_ctx *ctx, uint32_t counter);
kcbs_group *kcbs_rb_min(kcbs_group *n);
kcbs_group *kcbs_rb_next(const kcbs_group *n);
kcbs_group *kcbs_rb_lower_bound(const kcbs_ctx *ctx, uint32_t key);
void kcbs_rb_insert(kcbs_ctx *ctx, kcbs_group *node);
void kcbs_rb_remove(kcbs_ctx *ctx, kcbs_group *node);

kcbs_group *kcbs_group_acquire(kcbs_ctx *ctx, uint32_t counter);
void kcbs_group_release(kcbs_ctx *ctx, kcbs_group *g);

void kcbs_tomb_record(kcbs_ctx *ctx, const kcbs_group *g);
const kcbs_tombstone *kcbs_tomb_find(const kcbs_ctx *ctx, uint32_t counter);
void kcbs_tomb_epoch_filter(kcbs_ctx *ctx, uint32_t c_new, uint32_t h_old);

int kcbs_in_old_band(const kcbs_ctx *ctx, uint32_t x);
int kcbs_counter_is_closed(const kcbs_ctx *ctx, uint32_t c);

void kcbs_sort_groups_by_base(kcbs_group **arr, size_t n, uint32_t base);
int kcbs_queue_push(kcbs_ctx *ctx, const kcbs_qitem *item);
void kcbs_finalize_group_now(kcbs_ctx *ctx, kcbs_group *g, int to_tmp);
void kcbs_clear_slot_contrib(kcbs_ctx *ctx, uint32_t slot_idx);

int kcbs_reserve_for_push(kcbs_ctx *ctx);
int kcbs_reserve_for_finalize(kcbs_ctx *ctx);

#endif /* KCBS_INTERNAL_H */
