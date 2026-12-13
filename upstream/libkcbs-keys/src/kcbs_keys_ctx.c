/* SPDX-License-Identifier: GPL-2.0-or-later */
#include <stdlib.h>

#include "kcbs_keys_internal.h"

#define KCBS_KEYS_DEFAULT_TEXT_CAP 64u
#define KCBS_KEYS_MAX_TEXT_CAP 4096u

typedef enum kcbs_keys_state {
    KCBS_KEYS_STATE_IDLE = 0,
    KCBS_KEYS_STATE_IN_GROUP = 1,
    KCBS_KEYS_STATE_CLOSED = 2
} kcbs_keys_state;

struct kcbs_keys_ctx {
    kcbs_keys_config cfg;
    const kcbs_keys_model *model;
    kcbs_keys_state state;

    /* Pending group state between begin_group and finish_group. */
    uint32_t pending_counter;
    uint8_t pending_present_mask;
    uint8_t pending_needs_audit;
    uint16_t pending_prev_unit;

    /* Causal R_complete previous-unit state. */
    uint8_t has_stored_prev;
    uint16_t stored_prev_unit;
    uint32_t prev_counter;

    /* Streaming scrolling text state and 16-block sliding FIFO. */
    uint8_t has_text_stream;
    uint32_t text_last_counter;
    kcbs_keys_text_fifo text_fifo;

    /* Fixed-capacity text output event ring allocated once in open(). */
    kcbs_text_event *text_q;
    uint32_t text_q_cap;
    uint32_t text_q_head;
    uint32_t text_q_count;

    /* Preallocated solver scratch sized for cfg.beam. */
    kcbs_keys_solve_scratch scratch;

    /* Cumulative L2 counters. */
    kcbs_keys_stats stats;
};

void kcbs_keys_config_default(kcbs_keys_config *cfg)
{
    if (cfg == NULL) {
        return;
    }
    memset(cfg, 0, sizeof(*cfg));
    cfg->struct_size = (uint32_t)sizeof(*cfg);
    cfg->abi = KCBS_KEYS_ABI_VERSION;
    cfg->flags = 0u;
    cfg->beam = KCBS_KEYS_DEFAULT_BEAM;
    cfg->cycle_beam = KCBS_KEYS_DEFAULT_CYCLE_BEAM;
    cfg->accept_margin = KCBS_ACCEPT_MARGIN_F;
    cfg->text_queue_cap = 0u;
}

int kcbs_keys_open(const kcbs_keys_config *cfg, const kcbs_keys_model *model,
                   kcbs_keys_ctx **out)
{
    uint32_t qcap;
    size_t i;
    kcbs_keys_ctx *ctx;
    int rc;

    if (out != NULL) {
        *out = NULL;
    }
    if (cfg == NULL || model == NULL || out == NULL ||
        cfg->struct_size < sizeof(*cfg)) {
        return KCBS_E_ARG;
    }
    if (cfg->abi != KCBS_KEYS_ABI_VERSION) {
        return KCBS_E_ARG;
    }
    if ((cfg->flags & ~(KCBS_KEYS_CFG_NO_PREV_UNIT
                        | KCBS_KEYS_CFG_NO_TEXT_CHARSET_GATE
                        | KCBS_KEYS_CFG_ENABLE_ROLE1_PARTIAL)) != 0u) {
        return KCBS_E_ARG;
    }
    for (i = 0u; i < 6u; i++) {
        if (cfg->reserved[i] != 0u) {
            return KCBS_E_ARG;
        }
    }
    if (cfg->beam < KCBS_KEYS_MIN_BEAM || cfg->beam > KCBS_KEYS_MAX_BEAM) {
        return KCBS_E_ARG;
    }
    if (cfg->cycle_beam < KCBS_KEYS_MIN_CYCLE_BEAM || cfg->cycle_beam > cfg->beam) {
        return KCBS_E_ARG;
    }
    if (cfg->text_queue_cap > KCBS_KEYS_MAX_TEXT_CAP) {
        return KCBS_E_ARG;
    }
    if (!kcbs_f32_is_finite(cfg->accept_margin) || cfg->accept_margin < 0.0f) {
        return KCBS_E_ARG;
    }

    qcap = (cfg->text_queue_cap == 0u) ? KCBS_KEYS_DEFAULT_TEXT_CAP : cfg->text_queue_cap;

    ctx = (kcbs_keys_ctx *)calloc(1u, sizeof(*ctx));
    if (ctx == NULL) {
        return KCBS_E_NOMEM;
    }

    ctx->text_q = (kcbs_text_event *)calloc((size_t)qcap, sizeof(kcbs_text_event));
    if (ctx->text_q == NULL) {
        free(ctx);
        return KCBS_E_NOMEM;
    }

    rc = kcbs_keys_scratch_init(&ctx->scratch, cfg->beam);
    if (rc != KCBS_OK) {
        free(ctx->text_q);
        free(ctx);
        return rc;
    }

    memcpy(&ctx->cfg, cfg, sizeof(ctx->cfg));
    ctx->cfg.struct_size = (uint32_t)sizeof(ctx->cfg);
    ctx->model = model;
    ctx->state = KCBS_KEYS_STATE_IDLE;
    ctx->text_q_cap = qcap;
    kcbs_keys_text_fifo_init(&ctx->text_fifo);

    *out = ctx;
    return KCBS_OK;
}

void kcbs_keys_close(kcbs_keys_ctx *ctx)
{
    if (ctx == NULL) {
        return;
    }
    kcbs_keys_scratch_free(&ctx->scratch);
    free(ctx->text_q);
    free(ctx);
}

int kcbs_keys_evaluate_accept(uint8_t present_mask, uint8_t provenance,
                              float margin5, float margin8,
                              float accept_margin, int32_t audit_flags,
                              uint8_t *decision_out, uint8_t *accepted_out,
                              uint8_t *m8_usable_out)
{
    uint8_t dec;
    uint8_t acc = 0u;
    uint8_t m8u = 0u;

    if (present_mask > 7u || provenance > KCBS_KEY_PROV_IDLE) {
        return KCBS_E_ARG;
    }
    if (present_mask == 0x7u && provenance == 0u) {
        return KCBS_E_ARG;
    }
    if (!kcbs_f32_is_finite(accept_margin) || accept_margin < 0.0f) {
        return KCBS_E_ARG;
    }

    if (present_mask != 0x7u) {
        dec = KCBS_KEY_DEC_INCOMPLETE;
    } else if (audit_flags < -1) {
        dec = KCBS_KEY_DEC_AUDIT_ERROR;
    } else if (audit_flags > 0) {
        dec = KCBS_KEY_DEC_AUDIT_FAILED;
    } else if (provenance == KCBS_KEY_PROV_TEXT &&
               (kcbs_f32_is_nan(margin5) || margin5 < accept_margin)) {
        dec = KCBS_KEY_DEC_LOW_MARGIN;
    } else if (audit_flags == -1) {
        dec = KCBS_KEY_DEC_NO_AUDIT;
    } else {
        dec = KCBS_KEY_DEC_ACCEPTED;
        acc = 1u;
        if (provenance == KCBS_KEY_PROV_IDLE ||
            (!kcbs_f32_is_nan(margin8) && margin8 >= accept_margin)) {
            m8u = 1u;
        }
    }

    if (decision_out != NULL) {
        *decision_out = dec;
    }
    if (accepted_out != NULL) {
        *accepted_out = acc;
    }
    if (m8_usable_out != NULL) {
        *m8_usable_out = m8u;
    }
    return KCBS_OK;
}

int kcbs_keys_prepare_role0_audit(
    const uint8_t words[KCBS_WORDS_PER_GROUP][KCBS_WORD_BYTES],
    const uint8_t ks[KCBS_KEY_BYTES],
    uint8_t frames_out[60u * KCBS_WORD_BYTES],
    uint8_t bfi_out[60])
{
    size_t w;

    if (words == NULL || ks == NULL || frames_out == NULL || bfi_out == NULL) {
        return KCBS_E_ARG;
    }

    for (w = 0u; w < KCBS_WORDS_PER_GROUP; w++) {
        uint8_t *dst = frames_out + w * KCBS_WORD_BYTES;
        if ((w % 4u) == 0u) {
            size_t j;
            bfi_out[w] = 0u;
            memcpy(dst, words[w], KCBS_WORD_BYTES);
            for (j = 0u; j < 11u; j++) {
                dst[1u + 3u * j] ^= ks[j];
            }
        } else {
            bfi_out[w] = 1u;
            memset(dst, 0, KCBS_WORD_BYTES);
        }
    }
    return KCBS_OK;
}

int kcbs_keys_unmask_role0(
    uint8_t words[KCBS_WORDS_PER_GROUP][KCBS_WORD_BYTES],
    uint8_t word_states[KCBS_WORDS_PER_GROUP],
    const uint64_t known_masks[KCBS_WORDS_PER_GROUP],
    const uint8_t ks[KCBS_KEY_BYTES])
{
    int count = 0;
    size_t w;

    if (words == NULL || word_states == NULL || known_masks == NULL || ks == NULL) {
        return KCBS_E_ARG;
    }

    for (w = 0u; w < KCBS_WORDS_PER_GROUP; w += 4u) {
        if (known_masks[w] == UINT64_C(0x1FFFFFFFF)) {
            size_t j;
            for (j = 0u; j < 11u; j++) {
                words[w][1u + 3u * j] ^= ks[j];
            }
            word_states[w] = KCBS_WORD_EXACT;
            count++;
        }
    }
    return count;
}

int kcbs_keys_unmask_role1_partial(
    uint8_t words[KCBS_WORDS_PER_GROUP][KCBS_WORD_BYTES],
    const uint64_t known_masks[KCBS_WORDS_PER_GROUP],
    const uint8_t ks[KCBS_KEY_BYTES])
{
    int count = 0;
    size_t w;

    if (words == NULL || known_masks == NULL || ks == NULL) {
        return KCBS_E_ARG;
    }

    for (w = 1u; w < KCBS_WORDS_PER_GROUP; w += 4u) {
        int touched = 0;
        size_t j;

        for (j = 0u; j < 5u; j++) {
            unsigned bit = 1u + 3u * (unsigned)j;
            if ((known_masks[w] & (UINT64_C(1) << bit)) != UINT64_C(0)) {
                words[w][bit] ^= ks[11u + j];
                touched = 1;
            }
        }
        if (touched) {
            count++;
        }
    }
    return count;
}

int kcbs_keys_begin_group(kcbs_keys_ctx *ctx, uint32_t counter,
                          uint8_t present_mask,
                          const uint8_t tails[3][KCBS_TAIL_BYTES],
                          kcbs_key_result *out)
{
    uint32_t saved_size;
    kcbs_key_result res;
    uint16_t p1_u7 = 0u;

    if (ctx == NULL || tails == NULL || out == NULL ||
        out->struct_size < sizeof(*out)) {
        return KCBS_E_ARG;
    }
    if (present_mask > 7u) {
        return KCBS_E_ARG;
    }
    if (ctx->state != KCBS_KEYS_STATE_IDLE || ctx->text_q_count != 0u) {
        return KCBS_E_STATE;
    }

    saved_size = out->struct_size;
    memset(&res, 0, sizeof(res));

    if (present_mask != 0x7u) {
        res.struct_size = saved_size;
        res.counter = counter;
        res.present_mask = present_mask;
        res.provenance = 0u;
        res.decision = KCBS_KEY_DEC_INCOMPLETE;
        res.accepted = 0u;
        res.m8_usable = 0u;
        res.needs_audit = 0u;
        res.prev_unit_used = 0u;
        res.audit_flags = -1;

        memcpy(out, &res, sizeof(*out));
        ctx->pending_counter = counter;
        ctx->pending_present_mask = present_mask;
        ctx->pending_needs_audit = 0u;
        ctx->pending_prev_unit = 0u;
        ctx->state = KCBS_KEYS_STATE_IN_GROUP;
        return KCBS_OK;
    }

    /* Pass 1: solve without neighbour hints. */
    kcbs_keys_solve_with_scratch(ctx->model, tails, present_mask,
                                 ctx->cfg.beam, ctx->cfg.cycle_beam,
                                 0u, 0u, 0u, 0u,
                                 &ctx->scratch, &res);

    p1_u7 = (uint16_t)(((uint16_t)(tails[2][14] ^ res.ks[14]))
                       | ((uint16_t)(tails[2][15] ^ res.ks[15]) << 8));

    /* Pass 2: causal R_complete prev_unit hint from prior consecutive complete group. */
    if ((ctx->cfg.flags & KCBS_KEYS_CFG_NO_PREV_UNIT) == 0u &&
        ctx->has_stored_prev &&
        counter == (uint32_t)(ctx->prev_counter + 1u)) {
        kcbs_keys_solve_with_scratch(ctx->model, tails, present_mask,
                                     ctx->cfg.beam, ctx->cfg.cycle_beam,
                                     1u, ctx->stored_prev_unit, 0u, 0u,
                                     &ctx->scratch, &res);
    }

    res.struct_size = saved_size;
    res.counter = counter;
    res.present_mask = present_mask;
    res.decision = KCBS_KEY_DEC_NO_AUDIT;
    res.accepted = 0u;
    res.m8_usable = 0u;
    res.needs_audit = 1u;
    res.audit_flags = -1;
    res.reserved0 = 0u;

    memcpy(out, &res, sizeof(*out));
    ctx->pending_counter = counter;
    ctx->pending_present_mask = present_mask;
    ctx->pending_needs_audit = 1u;
    ctx->pending_prev_unit = p1_u7;
    ctx->state = KCBS_KEYS_STATE_IN_GROUP;
    return KCBS_OK;
}

int kcbs_keys_finish_group(kcbs_keys_ctx *ctx, uint32_t counter,
                           uint8_t present_mask,
                           const uint8_t tails[3][KCBS_TAIL_BYTES],
                           const kcbs_key_result *begin_res,
                           int32_t audit_flags,
                           uint8_t words[KCBS_WORDS_PER_GROUP][KCBS_WORD_BYTES],
                           uint8_t word_states[KCBS_WORDS_PER_GROUP],
                           const uint64_t known_masks[KCBS_WORDS_PER_GROUP],
                           kcbs_key_result *out)
{
    kcbs_key_result br;
    uint32_t out_sz;
    uint8_t decision = 0u;
    uint8_t accepted = 0u;
    uint8_t m8_usable = 0u;
    int rc;
    int no_gate;

    if (ctx == NULL || tails == NULL || begin_res == NULL ||
        words == NULL || word_states == NULL || known_masks == NULL ||
        out == NULL) {
        return KCBS_E_ARG;
    }
    if (begin_res->struct_size < sizeof(*begin_res) ||
        out->struct_size < sizeof(*out)) {
        return KCBS_E_ARG;
    }
    if (present_mask > 7u) {
        return KCBS_E_ARG;
    }
    if (ctx->state != KCBS_KEYS_STATE_IN_GROUP ||
        counter != ctx->pending_counter ||
        present_mask != ctx->pending_present_mask) {
        return KCBS_E_STATE;
    }

    memcpy(&br, begin_res, sizeof(br));
    out_sz = out->struct_size;

    rc = kcbs_keys_evaluate_accept(present_mask, br.provenance,
                                   br.margin5, br.margin8,
                                   ctx->cfg.accept_margin, audit_flags,
                                   &decision, &accepted, &m8_usable);
    if (rc != KCBS_OK) {
        return rc;
    }

    /* Update R_complete state. */
    if (present_mask == 0x7u) {
        ctx->stored_prev_unit = ctx->pending_prev_unit;
        ctx->prev_counter = counter;
        ctx->has_stored_prev = 1u;
    } else {
        ctx->has_stored_prev = 0u;
    }

    /* Unmasking and word counters. */
    if (accepted == 1u) {
        int r0 = kcbs_keys_unmask_role0(words, word_states, known_masks, br.ks);
        if (r0 > 0) {
            ctx->stats.role0_words_exact += (uint64_t)r0;
        }
        if (m8_usable == 1u &&
            (ctx->cfg.flags & KCBS_KEYS_CFG_ENABLE_ROLE1_PARTIAL) != 0u) {
            int r1 = kcbs_keys_unmask_role1_partial(words, known_masks, br.ks);
            if (r1 > 0) {
                ctx->stats.role1_words_partial += (uint64_t)r1;
            }
        }
    }

    /* Incremental scrolling text parser (L2-FORMAT.md section 7.6). */
    no_gate = ((ctx->cfg.flags & KCBS_KEYS_CFG_NO_TEXT_CHARSET_GATE) != 0u);
    if (accepted == 1u && br.provenance != KCBS_KEY_PROV_IDLE) {
        uint8_t p;

        if (ctx->has_text_stream &&
            counter != (uint32_t)(ctx->text_last_counter + 1u)) {
            kcbs_keys_text_fifo_drain(&ctx->text_fifo, 1, no_gate,
                                      ctx->text_q, ctx->text_q_cap,
                                      &ctx->text_q_head, &ctx->text_q_count,
                                      &ctx->stats.text_records_emitted,
                                      &ctx->stats.text_events_dropped);
            kcbs_keys_text_fifo_clear(&ctx->text_fifo);
        }

        for (p = 0u; p < 3u; p++) {
            uint8_t plain[KCBS_TEXT_BLOCK_BYTES];
            size_t i;
            for (i = 0u; i < KCBS_TEXT_BLOCK_BYTES; i++) {
                plain[i] = (uint8_t)(tails[p][i] ^ br.ks[i]);
            }
            kcbs_keys_text_fifo_push(&ctx->text_fifo, counter, p, plain);
        }

        kcbs_keys_text_fifo_drain(&ctx->text_fifo, 0, no_gate,
                                  ctx->text_q, ctx->text_q_cap,
                                  &ctx->text_q_head, &ctx->text_q_count,
                                  &ctx->stats.text_records_emitted,
                                  &ctx->stats.text_events_dropped);
        ctx->has_text_stream = 1u;
        ctx->text_last_counter = counter;
    } else {
        if (ctx->has_text_stream) {
            kcbs_keys_text_fifo_drain(&ctx->text_fifo, 1, no_gate,
                                      ctx->text_q, ctx->text_q_cap,
                                      &ctx->text_q_head, &ctx->text_q_count,
                                      &ctx->stats.text_records_emitted,
                                      &ctx->stats.text_events_dropped);
            kcbs_keys_text_fifo_clear(&ctx->text_fifo);
            ctx->has_text_stream = 0u;
        }
    }

    /* Update remaining L2 counters. */
    ctx->stats.groups_seen++;
    if (present_mask == 0x7u) {
        if (br.provenance == KCBS_KEY_PROV_IDLE) {
            ctx->stats.groups_idle++;
        }
        if (br.prev_unit_used != 0u) {
            ctx->stats.prev_unit_hints_used++;
        }
    }

    switch (decision) {
    case KCBS_KEY_DEC_INCOMPLETE:
        ctx->stats.groups_incomplete++;
        break;
    case KCBS_KEY_DEC_NO_AUDIT:
        ctx->stats.groups_no_audit++;
        break;
    case KCBS_KEY_DEC_AUDIT_ERROR:
        ctx->stats.groups_audit_error++;
        break;
    case KCBS_KEY_DEC_AUDIT_FAILED:
        ctx->stats.groups_audit_failed++;
        break;
    case KCBS_KEY_DEC_LOW_MARGIN:
        ctx->stats.groups_low_margin++;
        break;
    case KCBS_KEY_DEC_ACCEPTED:
        ctx->stats.groups_accepted++;
        if (br.provenance == KCBS_KEY_PROV_IDLE) {
            ctx->stats.groups_accepted_idle++;
        } else if (m8_usable != 0u) {
            ctx->stats.groups_m8_hi++;
        } else {
            ctx->stats.groups_m8_lo++;
        }
        break;
    default:
        break;
    }

    br.struct_size = out_sz;
    br.counter = counter;
    br.present_mask = present_mask;
    br.needs_audit = (present_mask == 0x7u) ? 1u : 0u;
    br.audit_flags = (present_mask == 0x7u) ? audit_flags : -1;
    br.decision = decision;
    br.accepted = accepted;
    br.m8_usable = m8_usable;
    br.reserved0 = 0u;

    memcpy(out, &br, sizeof(*out));
    ctx->state = KCBS_KEYS_STATE_IDLE;
    return KCBS_OK;
}

int kcbs_keys_epoch(kcbs_keys_ctx *ctx)
{
    int no_gate;

    if (ctx == NULL) {
        return KCBS_E_ARG;
    }
    if (ctx->state != KCBS_KEYS_STATE_IDLE || ctx->text_q_count != 0u) {
        return KCBS_E_STATE;
    }

    ctx->has_stored_prev = 0u;
    if (ctx->has_text_stream) {
        no_gate = ((ctx->cfg.flags & KCBS_KEYS_CFG_NO_TEXT_CHARSET_GATE) != 0u);
        kcbs_keys_text_fifo_drain(&ctx->text_fifo, 1, no_gate,
                                  ctx->text_q, ctx->text_q_cap,
                                  &ctx->text_q_head, &ctx->text_q_count,
                                  &ctx->stats.text_records_emitted,
                                  &ctx->stats.text_events_dropped);
        kcbs_keys_text_fifo_clear(&ctx->text_fifo);
        ctx->has_text_stream = 0u;
    }
    return KCBS_OK;
}

int kcbs_keys_flush(kcbs_keys_ctx *ctx)
{
    int no_gate;

    if (ctx == NULL) {
        return KCBS_E_ARG;
    }
    if (ctx->state == KCBS_KEYS_STATE_CLOSED) {
        return KCBS_OK;
    }
    if (ctx->state != KCBS_KEYS_STATE_IDLE || ctx->text_q_count != 0u) {
        return KCBS_E_STATE;
    }

    ctx->has_stored_prev = 0u;
    if (ctx->has_text_stream) {
        no_gate = ((ctx->cfg.flags & KCBS_KEYS_CFG_NO_TEXT_CHARSET_GATE) != 0u);
        kcbs_keys_text_fifo_drain(&ctx->text_fifo, 1, no_gate,
                                  ctx->text_q, ctx->text_q_cap,
                                  &ctx->text_q_head, &ctx->text_q_count,
                                  &ctx->stats.text_records_emitted,
                                  &ctx->stats.text_events_dropped);
        kcbs_keys_text_fifo_clear(&ctx->text_fifo);
        ctx->has_text_stream = 0u;
    }
    ctx->state = KCBS_KEYS_STATE_CLOSED;
    return KCBS_OK;
}

int kcbs_keys_poll_text(kcbs_keys_ctx *ctx, kcbs_text_event *out)
{
    uint32_t saved_size;

    if (ctx == NULL || out == NULL || out->struct_size < sizeof(*out)) {
        return KCBS_E_ARG;
    }
    if (ctx->text_q_count == 0u) {
        return KCBS_OK;
    }

    saved_size = out->struct_size;
    memcpy(out, &ctx->text_q[ctx->text_q_head], sizeof(*out));
    out->struct_size = saved_size;
    ctx->text_q_head = (ctx->text_q_head + 1u) % ctx->text_q_cap;
    ctx->text_q_count--;
    return KCBS_EVENT;
}

int kcbs_keys_get_stats(const kcbs_keys_ctx *ctx, kcbs_keys_stats *st)
{
    uint32_t saved_size;

    if (ctx == NULL || st == NULL || st->struct_size < sizeof(*st)) {
        return KCBS_E_ARG;
    }
    saved_size = st->struct_size;
    memcpy(st, &ctx->stats, sizeof(*st));
    st->struct_size = saved_size;
    st->reserved0 = 0u;
    return KCBS_OK;
}

const char *kcbs_keys_strerror(int code)
{
    switch (code) {
    case KCBS_OK:
        return "ok";
    case KCBS_EVENT:
        return "event";
    case KCBS_E_ARG:
        return "invalid argument";
    case KCBS_E_UNSUPPORTED:
        return "unsupported";
    case KCBS_E_NOMEM:
        return "out of memory";
    case KCBS_E_LIMIT:
        return "limit exceeded";
    case KCBS_E_STATE:
        return "invalid state";
    case KCBS_E_FORMAT:
        return "invalid KMTK format";
    default:
        return "unknown error";
    }
}

const char *kcbs_keys_version(void)
{
    return "libkcbs-keys 1.0.0";
}
