/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "kcbs_internal.h"

#include <stdlib.h>
#include <string.h>

static size_t next_pow2_sz(size_t v)
{
    size_t p = 1u;
    while (p < v) {
        if (p > (SIZE_MAX >> 1)) {
            return 0u;
        }
        p <<= 1;
    }
    return p;
}

static uint32_t popcount64(uint64_t x)
{
    x = x - ((x >> 1) & UINT64_C(0x5555555555555555));
    x = (x & UINT64_C(0x3333333333333333)) +
        ((x >> 2) & UINT64_C(0x3333333333333333));
    x = (x + (x >> 4)) & UINT64_C(0x0f0f0f0f0f0f0f0f);
    return (uint32_t)((x * UINT64_C(0x0101010101010101)) >> 56);
}

void kcbs_config_default(kcbs_config *cfg)
{
    if (!cfg) {
        return;
    }
    memset(cfg, 0, sizeof(*cfg));
    cfg->struct_size = (uint32_t)sizeof(kcbs_config);
    cfg->abi = KCBS_ABI_VERSION;
    cfg->flags = 0u;
    cfg->finality = KCBS_FINAL_HORIZON;
    cfg->horizon_groups = 4u;
    cfg->epoch_backward = 512u;
    cfg->tombstone_groups = 512u;
    cfg->max_sources = 16u;
    cfg->max_held_groups = 64u;
    cfg->resync_backward = 4u;
}

int kcbs_open(const kcbs_config *cfg, kcbs_ctx **out)
{
    kcbs_ctx *ctx;
    size_t i;

    if (!cfg || !out) {
        return KCBS_E_ARG;
    }

    if (cfg->struct_size < (uint32_t)sizeof(kcbs_config)) {
        return KCBS_E_UNSUPPORTED;
    }
    if (cfg->abi != KCBS_ABI_VERSION || cfg->flags != 0u) {
        return KCBS_E_UNSUPPORTED;
    }
    if (cfg->finality != KCBS_FINAL_HORIZON &&
        cfg->finality != KCBS_FINAL_AT_FLUSH) {
        return KCBS_E_UNSUPPORTED;
    }
    for (i = 0u; i < 6u; ++i) {
        if (cfg->reserved[i] != 0u) {
            return KCBS_E_UNSUPPORTED;
        }
    }

    if (cfg->finality == KCBS_FINAL_HORIZON) {
        if (cfg->horizon_groups < 1u || cfg->horizon_groups > 1024u) {
            return KCBS_E_ARG;
        }
        if (cfg->epoch_backward < 2u * cfg->horizon_groups ||
            cfg->epoch_backward > (UINT32_C(1) << 30)) {
            return KCBS_E_ARG;
        }
    } else {
        if (cfg->max_held_groups != 0u) {
            return KCBS_E_ARG;
        }
    }

    if (cfg->tombstone_groups > 65536u ||
        cfg->max_sources < 1u || cfg->max_sources > 1024u ||
        cfg->max_held_groups > 1048576u ||
        cfg->resync_backward < 1u || cfg->resync_backward > 1024u) {
        return KCBS_E_ARG;
    }

    ctx = (kcbs_ctx *)calloc(1u, sizeof(kcbs_ctx));
    if (!ctx) {
        return KCBS_E_NOMEM;
    }

    ctx->cfg = *cfg;
    ctx->cfg.struct_size = (uint32_t)sizeof(kcbs_config);
    ctx->contrib_words = (cfg->max_sources + 63u) / 64u;
    ctx->stats.struct_size = (uint32_t)sizeof(kcbs_stats);

    ctx->sources = (kcbs_source_slot *)calloc(
        (size_t)cfg->max_sources, sizeof(kcbs_source_slot));
    if (!ctx->sources) {
        kcbs_close(ctx);
        return KCBS_E_NOMEM;
    }

    if (cfg->max_held_groups > 0u) {
        size_t total_g = (size_t)cfg->max_held_groups + 2u;
        size_t slab_words;
        size_t q_cap = (size_t)cfg->max_held_groups + 15u;

        if (total_g > SIZE_MAX / sizeof(kcbs_group) ||
            total_g > SIZE_MAX / (size_t)(3u * ctx->contrib_words) ||
            q_cap > SIZE_MAX / sizeof(kcbs_qitem)) {
            kcbs_close(ctx);
            return KCBS_E_NOMEM;
        }
        slab_words = total_g * (size_t)3u * (size_t)ctx->contrib_words;
        if (slab_words > SIZE_MAX / sizeof(uint64_t)) {
            kcbs_close(ctx);
            return KCBS_E_NOMEM;
        }

        ctx->fixed_groups = (kcbs_group *)calloc(total_g, sizeof(kcbs_group));
        ctx->fixed_contrib_slab = (uint64_t *)calloc(slab_words, sizeof(uint64_t));
        ctx->tmp_groups = (kcbs_group **)malloc(total_g * sizeof(kcbs_group *));
        ctx->ev_queue = (kcbs_qitem *)malloc(q_cap * sizeof(kcbs_qitem));
        if (!ctx->fixed_groups || !ctx->fixed_contrib_slab ||
            !ctx->tmp_groups || !ctx->ev_queue) {
            kcbs_close(ctx);
            return KCBS_E_NOMEM;
        }
        ctx->tmp_groups_cap = total_g;
        ctx->ev_cap = q_cap;

        for (i = 0u; i < total_g; ++i) {
            size_t p;
            kcbs_group *g = &ctx->fixed_groups[i];
            uint64_t *base_bits = ctx->fixed_contrib_slab +
                                  i * (size_t)3u * (size_t)ctx->contrib_words;
            for (p = 0u; p < 3u; ++p) {
                g->p[p].contrib_bits = base_bits + p * (size_t)ctx->contrib_words;
            }
            g->free_next = ctx->free_head;
            ctx->free_head = g;
        }

        if (cfg->tombstone_groups > 0u) {
            size_t tcap = (size_t)cfg->tombstone_groups;
            size_t ht_cap = next_pow2_sz(tcap * 2u);
            if (ht_cap == 0u ||
                tcap > SIZE_MAX / sizeof(kcbs_tombstone) ||
                ht_cap > SIZE_MAX / sizeof(int32_t)) {
                kcbs_close(ctx);
                return KCBS_E_NOMEM;
            }
            ctx->tomb_ring = (kcbs_tombstone *)malloc(tcap * sizeof(kcbs_tombstone));
            ctx->tomb_ht = (int32_t *)malloc(ht_cap * sizeof(int32_t));
            if (!ctx->tomb_ring || !ctx->tomb_ht) {
                kcbs_close(ctx);
                return KCBS_E_NOMEM;
            }
            ctx->tomb_cap = tcap;
            ctx->tomb_ht_cap = ht_cap;
            for (i = 0u; i < ht_cap; ++i) {
                ctx->tomb_ht[i] = -1;
            }
            if (cfg->horizon_groups > 1u) {
                size_t kcap = (size_t)(cfg->horizon_groups - 1u);
                if (kcap > tcap) {
                    kcap = tcap;
                }
                ctx->epoch_keep_buf = (kcbs_tombstone *)malloc(
                    kcap * sizeof(kcbs_tombstone));
                if (!ctx->epoch_keep_buf) {
                    kcbs_close(ctx);
                    return KCBS_E_NOMEM;
                }
                ctx->epoch_keep_cap = kcap;
            }
        }
    }

    *out = ctx;
    return KCBS_OK;
}

void kcbs_close(kcbs_ctx *ctx)
{
    if (!ctx) {
        return;
    }

    if (ctx->cfg.max_held_groups == 0u) {
        kcbs_group *n = ctx->held_root;
        size_t i;

        while (n) {
            if (n->left) {
                kcbs_group *l = n->left;
                n->left = l->right;
                l->right = n;
                n = l;
            } else {
                kcbs_group *r = n->right;
                free(n);
                n = r;
            }
        }

        for (i = 0u; i < ctx->ev_count; ++i) {
            size_t idx = (ctx->ev_head + i) % ctx->ev_cap;
            if (ctx->ev_queue[idx].kind == KCBS_Q_GROUP &&
                ctx->ev_queue[idx].group) {
                free(ctx->ev_queue[idx].group);
            }
        }

        n = ctx->spare_head;
        while (n) {
            kcbs_group *next = n->free_next;
            free(n);
            n = next;
        }
    }

    free(ctx->fixed_groups);
    free(ctx->fixed_contrib_slab);
    free(ctx->tmp_groups);
    free(ctx->ev_queue);
    free(ctx->tomb_ring);
    free(ctx->tomb_ht);
    free(ctx->epoch_keep_buf);
    free(ctx->sources);
    free(ctx);
}

static int find_slot_for_push(const kcbs_ctx *ctx, uint32_t source_id,
                              uint32_t *out_idx, int *out_reuse_diff)
{
    uint32_t i;
    uint32_t free_idx = UINT32_MAX;
    uint32_t ended_idx = UINT32_MAX;
    uint64_t oldest_end = 0u;

    for (i = 0u; i < ctx->cfg.max_sources; ++i) {
        const kcbs_source_slot *s = &ctx->sources[i];
        if (s->source_id == source_id) {
            *out_idx = i;
            *out_reuse_diff = 0;
            return KCBS_OK;
        }
        if (s->source_id == 0u) {
            if (free_idx == UINT32_MAX) {
                free_idx = i;
            }
        } else if (!s->open) {
            if (ended_idx == UINT32_MAX || s->end_order < oldest_end) {
                ended_idx = i;
                oldest_end = s->end_order;
            }
        }
    }

    if (free_idx != UINT32_MAX) {
        *out_idx = free_idx;
        *out_reuse_diff = 0;
        return KCBS_OK;
    }
    if (ended_idx != UINT32_MAX) {
        *out_idx = ended_idx;
        *out_reuse_diff = 1;
        return KCBS_OK;
    }
    return KCBS_E_LIMIT;
}

static void offer_record(kcbs_ctx *ctx, uint32_t slot_idx, uint32_t source_id,
                         const kcbs_win_rec *rec, uint32_t counter,
                         uint32_t phase, uint8_t rule_bit, int mark_baseline,
                         int *completed_p0)
{
    uint32_t k;
    uint32_t word_idx = slot_idx / 64u;
    uint64_t bit_mask = UINT64_C(1) << (slot_idx % 64u);

    for (k = 0u; k < 4u; ++k) {
        if ((rec->ok_mask & (1u << k)) == 0u) {
            continue;
        }
        ctx->stats.packets_offered++;

        if (kcbs_counter_is_closed(ctx, counter)) {
            const kcbs_tombstone *ts = kcbs_tomb_find(ctx, counter);
            if (!ts) {
                ctx->stats.late_unclassified++;
            } else if ((ts->quarantined_mask & (1u << phase)) != 0u) {
                ctx->stats.late_duplicate++;
            } else if ((ts->present_mask[phase] & (1u << k)) == 0u) {
                ctx->stats.late_new++;
            } else {
                uint64_t dig = kcbs_fnv1a_64(rec->bodies[k], KCBS_BODY_BYTES);
                if (dig == ts->digests[phase][k]) {
                    ctx->stats.late_duplicate++;
                } else {
                    kcbs_qitem item;
                    ctx->stats.late_conflict++;
                    memset(&item, 0, sizeof(item));
                    item.kind = KCBS_Q_LATE;
                    item.counter = counter;
                    item.phase = phase;
                    item.position = k;
                    item.source_id = source_id;
                    kcbs_queue_push(ctx, &item);
                }
            }
        } else {
            kcbs_group *g = kcbs_rb_find(ctx, counter);
            kcbs_coord *c;
            uint8_t was_mask;

            ctx->stats.packets_pooled++;
            if (!g) {
                if (ctx->cfg.max_held_groups > 0u &&
                    ctx->held_count >= (size_t)ctx->cfg.max_held_groups) {
                    uint32_t b_evict = ctx->horizon_set
                        ? (ctx->horizon - UINT32_C(0x80000000))
                        : 0u;
                    kcbs_group *victim = kcbs_rb_lower_bound(ctx, b_evict);
                    if (!victim) {
                        victim = kcbs_rb_min(ctx->held_root);
                    }
                    ctx->stats.groups_final_by_limit++;
                    kcbs_finalize_group_now(ctx, victim, 1);
                }
                g = kcbs_group_acquire(ctx, counter);
                kcbs_rb_insert(ctx, g);
            }
            if (mark_baseline) {
                g->baseline = 1u;
            }
            c = &g->p[phase];
            was_mask = c->ok_mask;
            if (!c->quarantined) {
                if ((c->ok_mask & (1u << k)) == 0u) {
                    memcpy(c->bodies[k], rec->bodies[k], KCBS_BODY_BYTES);
                    c->ok_mask = (uint8_t)(c->ok_mask | (1u << k));
                    c->rules = (uint8_t)(c->rules | rule_bit);
                    c->contrib_bits[word_idx] |= bit_mask;
                } else {
                    if (memcmp(c->bodies[k], rec->bodies[k], KCBS_BODY_BYTES) == 0) {
                        c->rules = (uint8_t)(c->rules | rule_bit);
                        c->contrib_bits[word_idx] |= bit_mask;
                    } else {
                        c->quarantined = 1u;
                    }
                }
            }
            if (phase == 0u && was_mask != 15u && c->ok_mask == 15u &&
                !c->quarantined && completed_p0) {
                *completed_p0 = 1;
            }
        }
    }
}

static void collect_cyclic_all(kcbs_ctx *ctx, uint32_t b_base)
{
    kcbs_group *start = kcbs_rb_lower_bound(ctx, b_base);
    kcbs_group *g = start;

    ctx->tmp_groups_len = 0u;
    while (g) {
        ctx->tmp_groups[ctx->tmp_groups_len++] = g;
        g = kcbs_rb_next(g);
    }
    g = kcbs_rb_min(ctx->held_root);
    while (g && g != start) {
        ctx->tmp_groups[ctx->tmp_groups_len++] = g;
        g = kcbs_rb_next(g);
    }
}

static void collect_cyclic_range(kcbs_ctx *ctx, uint32_t b_base, uint32_t max_dist,
                                 size_t append_offset)
{
    kcbs_group *start = kcbs_rb_lower_bound(ctx, b_base);
    kcbs_group *g = start;
    size_t len = append_offset;

    while (g && (uint32_t)(g->counter - b_base) <= max_dist) {
        ctx->tmp_groups[len++] = g;
        g = kcbs_rb_next(g);
    }
    if (!g) {
        g = kcbs_rb_min(ctx->held_root);
        while (g && g != start && (uint32_t)(g->counter - b_base) <= max_dist) {
            ctx->tmp_groups[len++] = g;
            g = kcbs_rb_next(g);
        }
    }
    ctx->tmp_groups_len = len;
}

static int push_common(kcbs_ctx *ctx, const kcbs_meta *meta, int is_unit,
                       const uint8_t *rec, size_t len,
                       const uint8_t *unit_du, uint32_t unit_ok_mask)
{
    uint32_t slot_idx = 0u;
    int reuse_diff = 0;
    kcbs_source_slot *src;
    kcbs_win_rec cur;
    int rule_a_match;
    int step2_confirmed = 0;
    uint32_t h_before_step4;
    uint8_t h_was_set_before_step4;
    int cond4_candidate = 0;
    int rc;

    rc = find_slot_for_push(ctx, meta->source_id, &slot_idx, &reuse_diff);
    if (rc != KCBS_OK) {
        return rc;
    }

    if (kcbs_reserve_for_push(ctx) != 0) {
        return KCBS_E_NOMEM;
    }

    if (reuse_diff) {
        kcbs_clear_slot_contrib(ctx, slot_idx);
        memset(&ctx->sources[slot_idx], 0, sizeof(kcbs_source_slot));
        ctx->sources[slot_idx].source_id = meta->source_id;
        ctx->sources[slot_idx].stats.source_id = meta->source_id;
        ctx->sources[slot_idx].open = 1u;
    } else if (ctx->sources[slot_idx].source_id == 0u) {
        memset(&ctx->sources[slot_idx], 0, sizeof(kcbs_source_slot));
        ctx->sources[slot_idx].source_id = meta->source_id;
        ctx->sources[slot_idx].stats.source_id = meta->source_id;
        ctx->sources[slot_idx].open = 1u;
    } else if (!ctx->sources[slot_idx].open) {
        ctx->sources[slot_idx].open = 1u;
    }

    src = &ctx->sources[slot_idx];

    /* Step 1: sequence checks */
    if (!src->seq_started) {
        src->seq_started = 1u;
        src->last_seq = meta->seq;
        src->backward_run = 0u;
    } else {
        uint32_t d = (uint32_t)(meta->seq - src->last_seq);
        if (d == 1u) {
            src->last_seq = meta->seq;
            src->backward_run = 0u;
        } else if (d >= 2u && d <= UINT32_C(0x80000000)) {
            src->win_len = 0;
            src->rule_a_contiguous = 0u;
            src->stats.seq_gaps++;
            src->stats.seq_frames_lost += (uint64_t)(d - 1u);
            src->last_seq = meta->seq;
            src->backward_run = 0u;
        } else if (d == 0u) {
            src->stats.seq_duplicates++;
            return KCBS_OK;
        } else {
            src->stats.seq_backward++;
            src->backward_run++;
            if (src->backward_run < ctx->cfg.resync_backward) {
                return KCBS_OK;
            }
            src->win_len = 0;
            src->rule_a_contiguous = 0u;
            src->last_seq = meta->seq;
            src->backward_run = 0u;
            src->stats.seq_resyncs++;
        }
    }

    ctx->stats.records_read++;
    src->stats.records_read++;

    if (!is_unit && len != KCBS_RECORD_BYTES) {
        ctx->stats.records_odd_length++;
        src->win_len = 0;
        return KCBS_OK;
    }

    /* Decode 728-byte record or unit */
    memset(&cur, 0, sizeof(cur));
    cur.not_frame_accurate = ((meta->flags & KCBS_META_SEQ_NOT_FRAME_ACCURATE) != 0u) ? 1u : 0u;

    {
        static const uint8_t exp_hdr[4] = {0x80u, 0x01u, 0x02u, 0x43u};
        int anomaly = 0;
        uint32_t k;

        if (!is_unit) {
            for (k = 0u; k < 4u; ++k) {
                const uint8_t *pkt = rec + (size_t)k * KCBS_PACKET_BYTES;
                uint16_t got_crc = kcbs_read_be16(pkt + 1u + KCBS_BODY_BYTES);
                uint16_t calc_crc = kcbs_crc16(pkt, 1u + KCBS_BODY_BYTES);
                if (got_crc == calc_crc) {
                    cur.ok_mask = (uint8_t)(cur.ok_mask | (1u << k));
                    memcpy(cur.bodies[k], pkt + 1u, KCBS_BODY_BYTES);
                    ctx->stats.packets_good++;
                    if (pkt[0] != exp_hdr[k]) {
                        anomaly = 1;
                    }
                } else {
                    ctx->stats.packets_bad++;
                }
            }
        } else {
            for (k = 0u; k < 4u; ++k) {
                if ((unit_ok_mask & (1u << k)) != 0u) {
                    cur.ok_mask = (uint8_t)(cur.ok_mask | (1u << k));
                    memcpy(cur.bodies[k], unit_du + (size_t)k * KCBS_BODY_BYTES,
                           KCBS_BODY_BYTES);
                    ctx->stats.packets_good++;
                } else {
                    ctx->stats.packets_bad++;
                }
            }
        }

        if (anomaly) {
            ctx->stats.rejected_unexpected_header++;
            src->win_len = 0;
            return KCBS_OK;
        }
        if (cur.ok_mask == 15u) {
            uint16_t ugot = kcbs_read_be16(&cur.bodies[3][177]);
            if (kcbs_crc16(&cur.bodies[0][0], 714u) != ugot) {
                ctx->stats.rejected_bad_unit_crc++;
                src->win_len = 0;
                return KCBS_OK;
            }
            cur.intact = 1u;
        }
    }

    if ((cur.ok_mask & 1u) != 0u) {
        cur.phase_known = 1u;
        cur.phase = (uint8_t)(cur.bodies[0][1] >> 4);
    }
    if ((cur.ok_mask & 8u) != 0u) {
        cur.counter_known = 1u;
        cur.counter = kcbs_read_be32(&cur.bodies[3][127]);
    }

    rule_a_match = (cur.phase_known && cur.phase == 0u && cur.counter_known);

    /* Step 2: epoch check */
    if (ctx->cfg.finality == KCBS_FINAL_HORIZON && rule_a_match) {
        int cond1 = cur.intact ? 1 : 0;
        int cond2 = (src->rule_a_contiguous &&
                     cur.counter == src->last_rule_a_counter + 1u) ? 1 : 0;
        int cond3 = 0;
        uint32_t j;

        for (j = 0u; j < ctx->cfg.max_sources; ++j) {
            if (j != slot_idx && ctx->sources[j].open &&
                ctx->sources[j].has_last_rule_a &&
                ctx->sources[j].last_rule_a_counter == cur.counter) {
                cond3 = 1;
                break;
            }
        }

        if ((cond1 || cond2 || cond3) && !kcbs_in_old_band(ctx, cur.counter)) {
            step2_confirmed = 1;
            if (ctx->horizon_set) {
                uint32_t back = (uint32_t)(ctx->horizon - cur.counter);
                if (back > ctx->cfg.epoch_backward && back <= UINT32_C(0x80000000)) {
                    uint32_t h_old = ctx->horizon;
                    uint32_t b_old = h_old - UINT32_C(0x80000000);
                    uint32_t l = ctx->cfg.epoch_backward / 2u;
                    kcbs_qitem eitem;
                    size_t i;

                    collect_cyclic_all(ctx, b_old);
                    for (i = 0u; i < ctx->tmp_groups_len; ++i) {
                        kcbs_finalize_group_now(ctx, ctx->tmp_groups[i], 0);
                    }
                    ctx->tmp_groups_len = 0u;

                    ctx->has_F = 0u;
                    kcbs_tomb_epoch_filter(ctx, cur.counter, h_old);

                    memset(&eitem, 0, sizeof(eitem));
                    eitem.kind = KCBS_Q_EPOCH;
                    eitem.counter = cur.counter;
                    kcbs_queue_push(ctx, &eitem);

                    ctx->stats.epochs++;
                    ctx->horizon = cur.counter;
                    ctx->stats.horizon = cur.counter;
                    ctx->band_active = 1u;
                    ctx->band_base = h_old - l;
                    ctx->band_c = cur.counter;
                }
            }
        }
    }

    /* Step 3: window rules and packet offers */
    ctx->tmp_groups_len = 0u;
    h_before_step4 = ctx->horizon;
    h_was_set_before_step4 = ctx->horizon_set;

    if (src->win_len >= 2) {
        kcbs_win_rec *r0 = &src->win[src->win_len - 2];
        kcbs_win_rec *r1 = &src->win[src->win_len - 1];
        if (r0->intact && r1->intact && cur.intact &&
            r0->phase_known && r0->phase == 0u &&
            r1->phase_known && r1->phase == 1u &&
            cur.phase_known && cur.phase == 2u &&
            !r0->not_frame_accurate &&
            !r1->not_frame_accurate &&
            !cur.not_frame_accurate) {
            uint32_t bc = r0->counter;
            if (!r0->assigned) {
                r0->assigned = 1u;
                ctx->stats.records_assigned++;
                src->stats.records_assigned++;
            }
            if (!r1->assigned) {
                r1->assigned = 1u;
                ctx->stats.records_assigned++;
                src->stats.records_assigned++;
            }
            if (!cur.assigned) {
                cur.assigned = 1u;
                ctx->stats.records_assigned++;
                src->stats.records_assigned++;
            }
            offer_record(ctx, slot_idx, meta->source_id, r0, bc, 0u, KCBS_RULE_B, 1, NULL);
            offer_record(ctx, slot_idx, meta->source_id, r1, bc, 1u, KCBS_RULE_B, 0, NULL);
            offer_record(ctx, slot_idx, meta->source_id, &cur, bc, 2u, KCBS_RULE_B, 0, NULL);
        }
    }

    if (src->win_len == 3) {
        kcbs_win_rec *r0 = &src->win[0];
        kcbs_win_rec *r1 = &src->win[1];
        kcbs_win_rec *r2 = &src->win[2];
        if (r0->phase_known && r0->phase == 0u &&
            r1->phase_known && r1->phase == 1u &&
            r2->phase_known && r2->phase == 2u &&
            cur.phase_known && cur.phase == 0u &&
            r0->counter_known && cur.counter_known &&
            (uint32_t)(cur.counter - r0->counter) == 1u) {
            uint32_t cc = r0->counter;
            if (!r1->assigned) {
                r1->assigned = 1u;
                ctx->stats.records_assigned++;
                src->stats.records_assigned++;
            }
            if (!r2->assigned) {
                r2->assigned = 1u;
                ctx->stats.records_assigned++;
                src->stats.records_assigned++;
            }
            offer_record(ctx, slot_idx, meta->source_id, r1, cc, 1u, KCBS_RULE_C, 0, NULL);
            offer_record(ctx, slot_idx, meta->source_id, r2, cc, 2u, KCBS_RULE_C, 0, NULL);
        }
    }

    if (rule_a_match) {
        if (!cur.assigned) {
            cur.assigned = 1u;
            ctx->stats.records_assigned++;
            src->stats.records_assigned++;
        }
        src->has_last_rule_a = 1u;
        src->rule_a_contiguous = 1u;
        src->last_rule_a_counter = cur.counter;
        offer_record(ctx, slot_idx, meta->source_id, &cur, cur.counter, 0u,
                     KCBS_RULE_A, 0, &cond4_candidate);
    }

    if (src->win_len < 3) {
        src->win[src->win_len++] = cur;
    } else {
        src->win[0] = src->win[1];
        src->win[1] = src->win[2];
        src->win[2] = cur;
    }

    /* Step 4: confirmation and move of H */
    if (ctx->cfg.finality == KCBS_FINAL_HORIZON) {
        int cond4_confirmed = 0;

        if (rule_a_match && cond4_candidate && !kcbs_in_old_band(ctx, cur.counter)) {
            kcbs_group *g0 = kcbs_rb_find(ctx, cur.counter);
            if (g0 && !g0->p[0].quarantined && g0->p[0].ok_mask == 15u) {
                uint16_t ugot = kcbs_read_be16(&g0->p[0].bodies[3][177]);
                if (kcbs_crc16(&g0->p[0].bodies[0][0], 714u) == ugot) {
                    cond4_confirmed = 1;
                }
            }
        }

        if (step2_confirmed || cond4_confirmed) {
            ctx->stats.counters_confirmed++;
            if (!ctx->horizon_set) {
                uint32_t b_new = cur.counter - UINT32_C(0x80000000);
                uint32_t end_dist = UINT32_C(0x80000000) - ctx->cfg.horizon_groups;
                size_t start_off = ctx->tmp_groups_len;
                size_t i;

                ctx->horizon_set = 1u;
                ctx->horizon = cur.counter;
                ctx->stats.horizon_set = 1u;
                ctx->stats.horizon = cur.counter;
                ctx->has_F = 0u;

                collect_cyclic_range(ctx, b_new, end_dist, start_off);
                for (i = start_off; i < ctx->tmp_groups_len; ++i) {
                    kcbs_rb_remove(ctx, ctx->tmp_groups[i]);
                    kcbs_tomb_record(ctx, ctx->tmp_groups[i]);
                    ctx->stats.groups_final++;
                    ctx->tmp_groups[i]->next_step = 0u;
                }
            } else {
                uint32_t h_old = ctx->horizon;
                uint32_t d = (uint32_t)(cur.counter - h_old);
                if (d > 0u && d < UINT32_C(0x80000000)) {
                    uint32_t l = ctx->cfg.epoch_backward / 2u;
                    uint32_t b_old = h_old - UINT32_C(0x80000000);
                    uint32_t end_dist = (uint32_t)((cur.counter - ctx->cfg.horizon_groups) - b_old);
                    size_t start_off = ctx->tmp_groups_len;
                    size_t i;

                    ctx->horizon = cur.counter;
                    ctx->stats.horizon = cur.counter;

                    if (ctx->has_F) {
                        int f_at_or_behind = ((uint32_t)(h_old - ctx->F) <= UINT32_C(0x80000000)) ? 1 : 0;
                        int took_ahead = ((uint32_t)(ctx->F - h_old) > 0u &&
                                          (uint32_t)(ctx->F - h_old) < d) ? 1 : 0;
                        if ((uint32_t)(cur.counter - ctx->F) >= ctx->cfg.horizon_groups &&
                            (f_at_or_behind || took_ahead)) {
                            ctx->has_F = 0u;
                        }
                    }

                    if (d > l) {
                        ctx->band_active = 1u;
                        ctx->band_base = h_old - l;
                        ctx->band_c = cur.counter;
                    } else if (ctx->band_active) {
                        if ((uint32_t)(cur.counter - ctx->band_c) >= 2u * l) {
                            ctx->band_active = 0u;
                        }
                    }

                    collect_cyclic_range(ctx, b_old, end_dist, start_off);
                    for (i = start_off; i < ctx->tmp_groups_len; ++i) {
                        kcbs_rb_remove(ctx, ctx->tmp_groups[i]);
                        kcbs_tomb_record(ctx, ctx->tmp_groups[i]);
                        ctx->stats.groups_final++;
                        ctx->tmp_groups[i]->next_step = 0u;
                    }
                }
            }
        }
    }

    if (ctx->tmp_groups_len > 0u) {
        uint32_t b_ev;
        size_t i;

        if (h_was_set_before_step4) {
            b_ev = h_before_step4 - UINT32_C(0x80000000);
        } else if (ctx->horizon_set) {
            b_ev = ctx->horizon - UINT32_C(0x80000000);
        } else {
            b_ev = 0u;
        }
        kcbs_sort_groups_by_base(ctx->tmp_groups, ctx->tmp_groups_len, b_ev);
        for (i = 0u; i < ctx->tmp_groups_len; ++i) {
            kcbs_qitem item;
            memset(&item, 0, sizeof(item));
            item.kind = KCBS_Q_GROUP;
            item.counter = ctx->tmp_groups[i]->counter;
            item.group = ctx->tmp_groups[i];
            kcbs_queue_push(ctx, &item);
        }
        ctx->tmp_groups_len = 0u;
    }

    return KCBS_OK;
}

static int validate_push_common(const kcbs_ctx *ctx, const kcbs_meta *meta,
                                const void *buf)
{
    if (!ctx) {
        return KCBS_E_ARG;
    }
    if (ctx->cfg.finality == KCBS_FINAL_AT_FLUSH && ctx->flushed) {
        return KCBS_E_STATE;
    }
    if (ctx->cfg.max_held_groups > 0u && ctx->ev_count > 0u) {
        return KCBS_E_STATE;
    }
    if (!meta || !buf) {
        return KCBS_E_ARG;
    }
    if (meta->reserved0 != 0u || meta->reserved1 != 0u ||
        (meta->flags & ~UINT32_C(0x7)) != 0u) {
        return KCBS_E_UNSUPPORTED;
    }
    if (meta->source_id == 0u) {
        return KCBS_E_ARG;
    }
    return KCBS_OK;
}

int kcbs_push_msc(kcbs_ctx *ctx, const kcbs_meta *meta,
                  const uint8_t *rec, size_t len)
{
    int rc = validate_push_common(ctx, meta, rec);
    if (rc != KCBS_OK) {
        return rc;
    }
    if (len == 0u || len > KCBS_MAX_RECORD_BYTES) {
        return KCBS_E_ARG;
    }
    return push_common(ctx, meta, 0, rec, len, NULL, 0u);
}

int kcbs_push_unit(kcbs_ctx *ctx, const kcbs_meta *meta,
                   const uint8_t *du, uint32_t ok_mask)
{
    int rc = validate_push_common(ctx, meta, du);
    if (rc != KCBS_OK) {
        return rc;
    }
    if (ok_mask > 15u) {
        return KCBS_E_ARG;
    }
    return push_common(ctx, meta, 1, NULL, KCBS_RECORD_BYTES, du, ok_mask);
}

int kcbs_end_source(kcbs_ctx *ctx, uint32_t source_id)
{
    uint32_t i;

    if (!ctx) {
        return KCBS_E_ARG;
    }
    if (source_id == 0u) {
        return KCBS_E_ARG;
    }
    for (i = 0u; i < ctx->cfg.max_sources; ++i) {
        kcbs_source_slot *s = &ctx->sources[i];
        if (s->source_id == source_id) {
            if (s->open) {
                s->open = 0u;
                s->end_order = ++ctx->end_seq_counter;
                s->seq_started = 0u;
                s->backward_run = 0u;
                s->win_len = 0;
                s->has_last_rule_a = 0u;
                s->rule_a_contiguous = 0u;
            }
            break;
        }
    }
    return KCBS_OK;
}

int kcbs_finalize_through(kcbs_ctx *ctx, uint32_t counter)
{
    uint32_t b;
    uint32_t max_dist;
    size_t i;

    if (!ctx) {
        return KCBS_E_ARG;
    }
    if (ctx->cfg.finality == KCBS_FINAL_AT_FLUSH) {
        return KCBS_E_STATE;
    }
    if (ctx->cfg.max_held_groups > 0u && ctx->ev_count > 0u) {
        return KCBS_E_STATE;
    }

    b = ctx->horizon_set ? (ctx->horizon - UINT32_C(0x80000000)) : 0u;
    if (ctx->has_F && (uint32_t)(counter - b) < (uint32_t)(ctx->F - b)) {
        return KCBS_OK;
    }

    if (kcbs_reserve_for_finalize(ctx) != 0) {
        return KCBS_E_NOMEM;
    }

    max_dist = (uint32_t)(counter - b);
    collect_cyclic_range(ctx, b, max_dist, 0u);
    for (i = 0u; i < ctx->tmp_groups_len; ++i) {
        kcbs_finalize_group_now(ctx, ctx->tmp_groups[i], 0);
    }
    ctx->tmp_groups_len = 0u;

    ctx->has_F = 1u;
    ctx->F = counter;

    if (ctx->horizon_set) {
        uint32_t back = (uint32_t)(ctx->horizon - ctx->F);
        if (back >= ctx->cfg.horizon_groups && back <= UINT32_C(0x80000000)) {
            ctx->has_F = 0u;
        }
    }
    return KCBS_OK;
}

int kcbs_flush(kcbs_ctx *ctx)
{
    uint32_t b;
    size_t i;

    if (!ctx) {
        return KCBS_E_ARG;
    }
    if (ctx->cfg.max_held_groups > 0u && ctx->ev_count > 0u) {
        return KCBS_E_STATE;
    }
    if (ctx->cfg.finality == KCBS_FINAL_AT_FLUSH && ctx->flushed) {
        return KCBS_OK;
    }

    if (kcbs_reserve_for_finalize(ctx) != 0) {
        return KCBS_E_NOMEM;
    }

    if (ctx->cfg.finality == KCBS_FINAL_AT_FLUSH) {
        ctx->flushed = 1u;
        b = 0u;
    } else {
        b = ctx->horizon_set ? (ctx->horizon - UINT32_C(0x80000000)) : 0u;
        if (ctx->horizon_set) {
            if (!ctx->has_F ||
                (uint32_t)(ctx->horizon - b) >= (uint32_t)(ctx->F - b)) {
                ctx->has_F = 1u;
                ctx->F = ctx->horizon;
            }
        }
    }

    collect_cyclic_all(ctx, b);
    for (i = 0u; i < ctx->tmp_groups_len; ++i) {
        kcbs_finalize_group_now(ctx, ctx->tmp_groups[i], 0);
    }
    ctx->tmp_groups_len = 0u;
    return KCBS_OK;
}

static uint32_t coord_count_sources(const kcbs_ctx *ctx, const kcbs_coord *c)
{
    uint32_t n = c->departed_sources;
    uint32_t w;

    for (w = 0u; w < ctx->contrib_words; ++w) {
        n += popcount64(c->contrib_bits[w]);
    }
    return n;
}

static void coord_credit_sources(kcbs_ctx *ctx, const kcbs_coord *c)
{
    uint32_t w;

    for (w = 0u; w < ctx->contrib_words; ++w) {
        uint64_t bits = c->contrib_bits[w];
        uint32_t bit = 0u;
        while (bits != 0u) {
            if ((bits & UINT64_C(1)) != 0u) {
                uint32_t slot = w * 64u + bit;
                if (slot < ctx->cfg.max_sources) {
                    ctx->sources[slot].stats.units_contributed++;
                }
            }
            bits >>= 1;
            bit++;
        }
    }
}

int kcbs_poll(kcbs_ctx *ctx, kcbs_event *ev)
{
    uint32_t saved_size;
    kcbs_qitem *it;

    if (!ctx || !ev) {
        return KCBS_E_ARG;
    }
    if (ev->struct_size < (uint32_t)sizeof(kcbs_event)) {
        return KCBS_E_ARG;
    }
    if (ctx->ev_count == 0u) {
        return KCBS_OK;
    }

    saved_size = ev->struct_size;
    memset(ev, 0, sizeof(*ev));
    ev->struct_size = saved_size;

    it = &ctx->ev_queue[ctx->ev_head];
    if (it->kind == KCBS_Q_EPOCH) {
        ev->type = KCBS_EV_EPOCH;
        ev->counter = it->counter;
        ctx->ev_head = (ctx->ev_head + 1u) % ctx->ev_cap;
        ctx->ev_count--;
        return KCBS_EVENT;
    }
    if (it->kind == KCBS_Q_LATE) {
        ev->type = KCBS_EV_LATE;
        ev->counter = it->counter;
        ev->phase = it->phase;
        ev->position = it->position;
        ev->source_id = it->source_id;
        ctx->ev_head = (ctx->ev_head + 1u) % ctx->ev_cap;
        ctx->ev_count--;
        return KCBS_EVENT;
    }

    {
        kcbs_group *g = it->group;
        while (g->next_step < 3u) {
            uint8_t p = g->next_step++;
            kcbs_coord *c = &g->p[p];

            if (c->quarantined) {
                c->outcome = KCBS_OUTCOME_CONFLICT;
                ctx->stats.conflicts++;
                ev->type = KCBS_EV_CONFLICT;
                ev->counter = g->counter;
                ev->phase = (uint32_t)p;
                return KCBS_EVENT;
            }
            if (c->ok_mask == 0u) {
                c->outcome = KCBS_OUTCOME_NONE;
                continue;
            }
            if (c->ok_mask == 15u) {
                uint16_t ugot = kcbs_read_be16(&c->bodies[3][177]);
                if (kcbs_crc16(&c->bodies[0][0], 714u) != ugot) {
                    c->outcome = KCBS_OUTCOME_REASSEMBLY_FAIL;
                    ctx->stats.reassembly_failures++;
                    continue;
                }
                c->outcome = KCBS_OUTCOME_UNIT;
                ctx->stats.units++;
                ctx->stats.packet_rows++;
                memcpy(ctx->ev_du_buf, &c->bodies[0][0], KCBS_UNIT_BYTES);
                coord_credit_sources(ctx, c);
                ev->type = KCBS_EV_UNIT;
                ev->counter = g->counter;
                ev->phase = (uint32_t)p;
                ev->ok_mask = 15u;
                ev->rules = (uint32_t)c->rules;
                ev->n_sources = coord_count_sources(ctx, c);
                ev->du = ctx->ev_du_buf;
                return KCBS_EVENT;
            }

            {
                uint32_t k;
                c->outcome = KCBS_OUTCOME_ROW;
                ctx->stats.packet_rows++;
                for (k = 0u; k < 4u; ++k) {
                    uint8_t *dst = ctx->ev_du_buf + (size_t)k * KCBS_BODY_BYTES;
                    if ((c->ok_mask & (1u << k)) != 0u) {
                        memcpy(dst, c->bodies[k], KCBS_BODY_BYTES);
                    } else {
                        memset(dst, 0, KCBS_BODY_BYTES);
                    }
                }
                ev->type = KCBS_EV_ROW;
                ev->counter = g->counter;
                ev->phase = (uint32_t)p;
                ev->ok_mask = (uint32_t)c->ok_mask;
                ev->rules = (uint32_t)c->rules;
                ev->n_sources = coord_count_sources(ctx, c);
                ev->du = ctx->ev_du_buf;
                return KCBS_EVENT;
            }
        }

        /* Emit KCBS_EV_GROUP */
        {
            uint8_t valid[3];
            uint32_t w;
            int complete;
            uint32_t gflags = 0u;

            for (w = 0u; w < 3u; ++w) {
                valid[w] = (g->p[w].outcome == KCBS_OUTCOME_UNIT ||
                            g->p[w].outcome == KCBS_OUTCOME_ROW) ? 1u : 0u;
            }
            kcbs_extract_words(g, valid, ctx->ev_words_buf,
                               ctx->ev_word_states_buf, ctx->ev_known_masks_buf);

            for (w = 0u; w < KCBS_WORDS_PER_GROUP; ++w) {
                switch (ctx->ev_word_states_buf[w]) {
                case KCBS_WORD_LOST:
                    ctx->stats.words_lost++;
                    break;
                case KCBS_WORD_MASKED_UNKNOWN:
                    ctx->stats.words_masked_unknown++;
                    break;
                case KCBS_WORD_PARTIAL:
                    ctx->stats.words_partial++;
                    break;
                default:
                    break;
                }
            }

            complete = (g->p[0].outcome == KCBS_OUTCOME_UNIT &&
                        g->p[1].outcome == KCBS_OUTCOME_UNIT &&
                        g->p[2].outcome == KCBS_OUTCOME_UNIT) ? 1 : 0;
            if (complete) {
                gflags |= KCBS_GROUP_COMPLETE;
                ctx->stats.complete_groups++;
            }
            if (g->baseline) {
                gflags |= KCBS_GROUP_BASELINE;
                ctx->stats.baseline_groups++;
            }
            if (complete && !g->baseline) {
                ctx->stats.extra_groups++;
            }
            if (!complete && g->baseline) {
                ctx->stats.missing_baseline++;
            }

            ev->type = KCBS_EV_GROUP;
            ev->counter = g->counter;
            ev->group_flags = gflags;
            ev->words = ctx->ev_words_buf;
            ev->word_states = ctx->ev_word_states_buf;
            ev->known_masks = ctx->ev_known_masks_buf;

            ctx->ev_head = (ctx->ev_head + 1u) % ctx->ev_cap;
            ctx->ev_count--;
            kcbs_group_release(ctx, g);
            return KCBS_EVENT;
        }
    }
}

int kcbs_get_stats(const kcbs_ctx *ctx, kcbs_stats *st)
{
    uint32_t saved_size;

    if (!ctx || !st) {
        return KCBS_E_ARG;
    }
    if (st->struct_size < (uint32_t)sizeof(kcbs_stats)) {
        return KCBS_E_ARG;
    }
    saved_size = st->struct_size;
    *st = ctx->stats;
    st->struct_size = saved_size;
    st->reserved0 = 0u;
    return KCBS_OK;
}

int kcbs_get_source_stats(const kcbs_ctx *ctx, uint32_t source_id,
                          kcbs_source_stats *st)
{
    uint32_t i;

    if (!ctx || !st) {
        return KCBS_E_ARG;
    }
    if (st->struct_size < (uint32_t)sizeof(kcbs_source_stats)) {
        return KCBS_E_ARG;
    }
    if (source_id == 0u) {
        return KCBS_E_ARG;
    }
    for (i = 0u; i < ctx->cfg.max_sources; ++i) {
        if (ctx->sources[i].source_id == source_id) {
            uint32_t saved_size = st->struct_size;
            *st = ctx->sources[i].stats;
            st->struct_size = saved_size;
            st->source_id = source_id;
            return KCBS_OK;
        }
    }
    return KCBS_E_ARG;
}
