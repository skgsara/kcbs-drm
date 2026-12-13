/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "kcbs.h"

#include <assert.h>
#include <limits.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int g_tests_run = 0;
static int g_tests_failed = 0;

#define CHECK(cond)                                                        \
    do {                                                                   \
        if (!(cond)) {                                                     \
            fprintf(stderr, "FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond); \
            g_tests_failed++;                                              \
            return;                                                        \
        }                                                                  \
    } while (0)

#define RUN_TEST(fn)                     \
    do {                                 \
        int before = g_tests_failed;     \
        g_tests_run++;                   \
        fn();                            \
        if (g_tests_failed == before) {  \
            /* pass */                   \
        }                                \
    } while (0)

static void write_be16(uint8_t *p, uint16_t v)
{
    p[0] = (uint8_t)(v >> 8);
    p[1] = (uint8_t)(v);
}

static void write_be32(uint8_t *p, uint32_t v)
{
    p[0] = (uint8_t)(v >> 24);
    p[1] = (uint8_t)(v >> 16);
    p[2] = (uint8_t)(v >> 8);
    p[3] = (uint8_t)(v);
}

static kcbs_meta make_meta(uint32_t src_id, uint32_t seq, uint32_t flags)
{
    kcbs_meta m;
    memset(&m, 0, sizeof(m));
    m.source_id = src_id;
    m.seq = seq;
    m.snr_cdb = INT16_MIN;
    m.robustness = 255u;
    m.flags = flags;
    return m;
}

static void build_du(uint8_t du[KCBS_UNIT_BYTES], uint8_t phase,
                     uint32_t counter, uint8_t seed, int good_unit_crc)
{
    size_t i;
    uint16_t crc;

    for (i = 0u; i < KCBS_UNIT_BYTES - 2u; ++i) {
        du[i] = (uint8_t)((i * 37u + seed + phase * 13u + (counter & 0xFFu)) & 0xFFu);
    }
    du[1] = (uint8_t)((du[1] & 0x0Fu) | ((phase & 0x0Fu) << 4));
    if (phase == 0u) {
        write_be32(du + 664u, counter);
    }
    crc = kcbs_crc16(du, 714u);
    if (!good_unit_crc) {
        crc ^= 0x0001u;
    }
    write_be16(du + 714u, crc);
}

static void build_rec_from_du(uint8_t rec[KCBS_RECORD_BYTES],
                              const uint8_t du[KCBS_UNIT_BYTES],
                              uint32_t ok_mask, uint8_t bad_hdr_mask)
{
    static const uint8_t exp_hdr[4] = {0x80u, 0x01u, 0x02u, 0x43u};
    size_t k;

    for (k = 0u; k < 4u; ++k) {
        uint8_t *pkt = rec + k * KCBS_PACKET_BYTES;
        uint16_t crc;
        pkt[0] = ((bad_hdr_mask & (1u << k)) != 0u) ? 0x55u : exp_hdr[k];
        memcpy(pkt + 1u, du + k * KCBS_BODY_BYTES, KCBS_BODY_BYTES);
        crc = kcbs_crc16(pkt, 1u + KCBS_BODY_BYTES);
        if ((ok_mask & (1u << k)) == 0u) {
            crc ^= 0xFFFFu;
        }
        write_be16(pkt + 1u + KCBS_BODY_BYTES, crc);
    }
}

static void build_rec(uint8_t rec[KCBS_RECORD_BYTES], uint8_t phase,
                      uint32_t counter, uint8_t seed, uint32_t ok_mask,
                      int good_unit_crc, uint8_t bad_hdr_mask)
{
    uint8_t du[KCBS_UNIT_BYTES];
    build_du(du, phase, counter, seed, good_unit_crc);
    build_rec_from_du(rec, du, ok_mask, bad_hdr_mask);
}

static void check_conservation(const kcbs_ctx *ctx)
{
    kcbs_stats st;
    memset(&st, 0, sizeof(st));
    st.struct_size = (uint32_t)sizeof(st);
    assert(kcbs_get_stats(ctx, &st) == KCBS_OK);
    assert(st.packets_offered ==
           st.packets_pooled + st.late_duplicate + st.late_conflict +
           st.late_new + st.late_unclassified);
}

typedef struct ev_log {
    kcbs_event items[256];
    uint8_t dus[256][KCBS_UNIT_BYTES];
    uint8_t words[256][60 * 33];
    uint8_t states[256][60];
    uint64_t masks[256][60];
    size_t count;
} ev_log;

static void drain_events(kcbs_ctx *ctx, ev_log *log)
{
    kcbs_event ev;
    int rc;

    log->count = 0u;
    for (;;) {
        memset(&ev, 0, sizeof(ev));
        ev.struct_size = (uint32_t)sizeof(ev);
        rc = kcbs_poll(ctx, &ev);
        assert(rc == KCBS_OK || rc == KCBS_EVENT);
        if (rc == KCBS_OK) {
            break;
        }
        assert(log->count < 256u);
        log->items[log->count] = ev;
        if (ev.du) {
            memcpy(log->dus[log->count], ev.du, KCBS_UNIT_BYTES);
            log->items[log->count].du = log->dus[log->count];
        }
        if (ev.words) {
            memcpy(log->words[log->count], ev.words, 60u * 33u);
            log->items[log->count].words = log->words[log->count];
        }
        if (ev.word_states) {
            memcpy(log->states[log->count], ev.word_states, 60u);
            log->items[log->count].word_states = log->states[log->count];
        }
        if (ev.known_masks) {
            memcpy(log->masks[log->count], ev.known_masks, 60u * sizeof(uint64_t));
            log->items[log->count].known_masks = log->masks[log->count];
        }
        log->count++;
    }
}

/* ---- Tests ---- */

static void test_helpers_and_constants(void)
{
    static const uint8_t chk[9] = {'1','2','3','4','5','6','7','8','9'};
    static const char *zname = "file:zero-481232604";
    static const char *fname = "file:2026-03-16T19_49_43Z_3205-000__c000.msc.bin";
    uint8_t app[2] = {0u, 0u};
    kcbs_sdc_info info;

    CHECK(kcbs_crc16(chk, 9u) == 0xD64Eu);
    CHECK(kcbs_crc16(NULL, 0u) == 0u);
    CHECK(kcbs_crc16(chk, 0u) == 0u);

    CHECK(kcbs_source_id((const uint8_t *)"", 0u) == 2166136261u);
    CHECK(kcbs_source_id(NULL, 0u) == 2166136261u);
    CHECK(kcbs_source_id((const uint8_t *)zname, strlen(zname)) == 1u);
    CHECK(kcbs_source_id((const uint8_t *)fname, strlen(fname)) == 1990857140u);

    CHECK(strncmp(kcbs_version(), "libkcbs-core ", 13u) == 0);
    CHECK(strcmp(kcbs_strerror(KCBS_OK), "unknown") != 0);
    CHECK(strcmp(kcbs_strerror(KCBS_EVENT), "unknown") != 0);
    CHECK(strcmp(kcbs_strerror(KCBS_E_ARG), "unknown") != 0);
    CHECK(strcmp(kcbs_strerror(KCBS_E_UNSUPPORTED), "unknown") != 0);
    CHECK(strcmp(kcbs_strerror(KCBS_E_NOMEM), "unknown") != 0);
    CHECK(strcmp(kcbs_strerror(KCBS_E_LIMIT), "unknown") != 0);
    CHECK(strcmp(kcbs_strerror(KCBS_E_STATE), "unknown") != 0);
    CHECK(strcmp(kcbs_strerror(-999), "unknown") == 0);

    CHECK(kcbs_is_kcbs2(NULL) == 0);
    memset(&info, 0, sizeof(info));
    info.struct_size = (uint32_t)sizeof(info);
    info.packet_mode = 1u;
    info.data_unit_indicator = 1u;
    info.packet_id = 0u;
    info.app_domain = 1u;
    info.packet_len = 179u;
    info.stream_len_a = 0u;
    info.stream_len_b = 728u;
    info.app_data = app;
    info.app_data_len = 2u;
    CHECK(kcbs_is_kcbs2(&info) == 1);

    /* Larger struct_size allowed */
    info.struct_size = (uint32_t)sizeof(info) + 16u;
    CHECK(kcbs_is_kcbs2(&info) == 1);

    /* Overflow check on stream_len_a + stream_len_b */
    info.struct_size = (uint32_t)sizeof(info);
    info.stream_len_a = 0xFFFFFFFFu;
    info.stream_len_b = 729u;
    CHECK(kcbs_is_kcbs2(&info) == 0);

    info.stream_len_a = 0u;
    info.stream_len_b = 728u;
    info.reserved0[1] = 1u;
    CHECK(kcbs_is_kcbs2(&info) == 0);
    info.reserved0[1] = 0u;

    info.struct_size = (uint32_t)sizeof(info) - 1u;
    CHECK(kcbs_is_kcbs2(&info) == 0);
}

static void test_config_and_validation_precedence(void)
{
    kcbs_config cfg;
    kcbs_ctx *ctx = NULL;
    uint8_t rec[KCBS_RECORD_BYTES];
    uint8_t du[KCBS_UNIT_BYTES];
    kcbs_meta meta;

    kcbs_close(NULL);
    kcbs_config_default(&cfg);
    CHECK(cfg.struct_size == sizeof(kcbs_config));
    CHECK(cfg.abi == 1u);
    CHECK(cfg.flags == 0u);
    CHECK(cfg.finality == KCBS_FINAL_HORIZON);
    CHECK(cfg.horizon_groups == 4u);
    CHECK(cfg.epoch_backward == 512u);
    CHECK(cfg.tombstone_groups == 512u);
    CHECK(cfg.max_sources == 16u);
    CHECK(cfg.max_held_groups == 64u);
    CHECK(cfg.resync_backward == 4u);

    CHECK(kcbs_open(NULL, &ctx) == KCBS_E_ARG);
    CHECK(kcbs_open(&cfg, NULL) == KCBS_E_ARG);

    /* Unsupported checks precede range checks */
    kcbs_config_default(&cfg);
    cfg.struct_size = 4u;
    cfg.max_sources = 0u;
    CHECK(kcbs_open(&cfg, &ctx) == KCBS_E_UNSUPPORTED);

    kcbs_config_default(&cfg);
    cfg.abi = 2u;
    cfg.max_sources = 0u;
    CHECK(kcbs_open(&cfg, &ctx) == KCBS_E_UNSUPPORTED);

    kcbs_config_default(&cfg);
    cfg.flags = 1u;
    cfg.max_sources = 0u;
    CHECK(kcbs_open(&cfg, &ctx) == KCBS_E_UNSUPPORTED);

    kcbs_config_default(&cfg);
    cfg.finality = 99u;
    cfg.max_sources = 0u;
    CHECK(kcbs_open(&cfg, &ctx) == KCBS_E_UNSUPPORTED);

    kcbs_config_default(&cfg);
    cfg.reserved[5] = 1u;
    cfg.max_sources = 0u;
    CHECK(kcbs_open(&cfg, &ctx) == KCBS_E_UNSUPPORTED);

    /* Range checks */
    kcbs_config_default(&cfg);
    cfg.horizon_groups = 0u;
    CHECK(kcbs_open(&cfg, &ctx) == KCBS_E_ARG);
    cfg.horizon_groups = 1025u;
    CHECK(kcbs_open(&cfg, &ctx) == KCBS_E_ARG);

    kcbs_config_default(&cfg);
    cfg.horizon_groups = 4u;
    cfg.epoch_backward = 7u;
    CHECK(kcbs_open(&cfg, &ctx) == KCBS_E_ARG);
    cfg.epoch_backward = (1u << 30) + 1u;
    CHECK(kcbs_open(&cfg, &ctx) == KCBS_E_ARG);

    /* At-flush skips horizon/epoch checks and requires max_held_groups == 0 */
    kcbs_config_default(&cfg);
    cfg.finality = KCBS_FINAL_AT_FLUSH;
    cfg.horizon_groups = 0u;
    cfg.epoch_backward = 0u;
    CHECK(kcbs_open(&cfg, &ctx) == KCBS_E_ARG); /* max_held_groups == 64 */
    cfg.max_held_groups = 0u;
    CHECK(kcbs_open(&cfg, &ctx) == KCBS_OK);
    CHECK(kcbs_finalize_through(ctx, 1u) == KCBS_E_STATE);
    CHECK(kcbs_flush(ctx) == KCBS_OK);
    CHECK(kcbs_flush(ctx) == KCBS_OK); /* second flush is no-op */
    /* Post-flush push returns KCBS_E_STATE regardless of other bad args */
    CHECK(kcbs_push_msc(ctx, NULL, NULL, 0u) == KCBS_E_STATE);
    CHECK(kcbs_push_unit(ctx, NULL, NULL, 99u) == KCBS_E_STATE);
    kcbs_close(ctx);
    ctx = NULL;

    /* 6-step precedence on horizon mode with max_held_groups > 0 */
    kcbs_config_default(&cfg);
    cfg.max_sources = 1u;
    cfg.max_held_groups = 2u;
    CHECK(kcbs_open(&cfg, &ctx) == KCBS_OK);

    /* Step 1: NULL ctx */
    CHECK(kcbs_push_msc(NULL, NULL, NULL, 0u) == KCBS_E_ARG);
    CHECK(kcbs_push_unit(NULL, NULL, NULL, 99u) == KCBS_E_ARG);
    CHECK(kcbs_end_source(NULL, 0u) == KCBS_E_ARG);
    CHECK(kcbs_finalize_through(NULL, 0u) == KCBS_E_ARG);
    CHECK(kcbs_flush(NULL) == KCBS_E_ARG);
    CHECK(kcbs_poll(NULL, NULL) == KCBS_E_ARG);
    CHECK(kcbs_get_stats(NULL, NULL) == KCBS_E_ARG);
    CHECK(kcbs_get_source_stats(NULL, 1u, NULL) == KCBS_E_ARG);

    /* Step 3 (NULL pointers) beats Step 4/5 */
    build_rec(rec, 0u, 100u, 1u, 15u, 1, 0u);
    build_du(du, 0u, 100u, 1u, 1);
    meta = make_meta(0u, 0u, 0x8u);
    meta.reserved0 = 1u;
    CHECK(kcbs_push_msc(ctx, NULL, rec, 0u) == KCBS_E_ARG);
    CHECK(kcbs_push_msc(ctx, &meta, NULL, 0u) == KCBS_E_ARG);

    /* Step 4 (reserved0/1, flags) beats Step 5 (source_id=0, len=0, ok_mask=99) */
    CHECK(kcbs_push_msc(ctx, &meta, rec, 0u) == KCBS_E_UNSUPPORTED);
    meta.reserved0 = 0u;
    meta.reserved1 = 2u;
    CHECK(kcbs_push_unit(ctx, &meta, du, 99u) == KCBS_E_UNSUPPORTED);
    meta.reserved1 = 0u;
    CHECK(kcbs_push_msc(ctx, &meta, rec, 0u) == KCBS_E_UNSUPPORTED);

    /* Step 5 (source_id=0, len, ok_mask) beats Step 6 (KCBS_E_LIMIT) */
    meta = make_meta(1u, 0u, 0u);
    meta.robustness = 42u; /* any robustness passes through */
    CHECK(kcbs_push_msc(ctx, &meta, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    meta = make_meta(0u, 0u, 0u);
    CHECK(kcbs_push_msc(ctx, &meta, rec, KCBS_RECORD_BYTES) == KCBS_E_ARG);
    meta = make_meta(2u, 0u, 0u);
    CHECK(kcbs_push_msc(ctx, &meta, rec, 0u) == KCBS_E_ARG);
    CHECK(kcbs_push_msc(ctx, &meta, rec, KCBS_MAX_RECORD_BYTES + 1u) == KCBS_E_ARG);
    CHECK(kcbs_push_unit(ctx, &meta, du, 16u) == KCBS_E_ARG);
    /* Step 6: max_sources=1 already open */
    CHECK(kcbs_push_msc(ctx, &meta, rec, KCBS_RECORD_BYTES) == KCBS_E_LIMIT);

    /* Step 2 (unpolled events with max_held_groups > 0) beats Step 3/4/5/6 */
    CHECK(kcbs_flush(ctx) == KCBS_OK);
    CHECK(kcbs_push_msc(ctx, NULL, NULL, 0u) == KCBS_E_STATE);
    CHECK(kcbs_push_unit(ctx, NULL, NULL, 99u) == KCBS_E_STATE);
    CHECK(kcbs_finalize_through(ctx, 1u) == KCBS_E_STATE);
    CHECK(kcbs_flush(ctx) == KCBS_E_STATE);
    /* end_source, get_stats, get_source_stats, poll remain allowed */
    CHECK(kcbs_end_source(ctx, 1u) == KCBS_OK);
    CHECK(kcbs_end_source(ctx, 0u) == KCBS_E_ARG);

    /* Larger struct_size leaves trailing sentinel untouched */
    {
        struct { kcbs_event ev; uint64_t guard; } big_ev;
        struct { kcbs_stats st; uint64_t guard; } big_st;
        struct { kcbs_source_stats ss; uint64_t guard; } big_ss;

        memset(&big_ev, 0, sizeof(big_ev));
        big_ev.ev.struct_size = (uint32_t)sizeof(big_ev);
        big_ev.guard = UINT64_C(0x1122334455667788);
        CHECK(kcbs_poll(ctx, &big_ev.ev) == KCBS_EVENT);
        CHECK(big_ev.guard == UINT64_C(0x1122334455667788));
        CHECK(big_ev.ev.struct_size == (uint32_t)sizeof(big_ev));

        memset(&big_st, 0, sizeof(big_st));
        big_st.st.struct_size = (uint32_t)sizeof(big_st);
        big_st.guard = UINT64_C(0xAABBCCDDEEFF0011);
        CHECK(kcbs_get_stats(ctx, &big_st.st) == KCBS_OK);
        CHECK(big_st.guard == UINT64_C(0xAABBCCDDEEFF0011));

        memset(&big_ss, 0, sizeof(big_ss));
        big_ss.ss.struct_size = (uint32_t)sizeof(big_ss);
        big_ss.guard = UINT64_C(0xCAFEBABEDEADBEEF);
        CHECK(kcbs_get_source_stats(ctx, 1u, &big_ss.ss) == KCBS_OK);
        CHECK(big_ss.guard == UINT64_C(0xCAFEBABEDEADBEEF));

        /* Smaller struct_size gives KCBS_E_ARG */
        big_ev.ev.struct_size = sizeof(kcbs_event) - 1u;
        CHECK(kcbs_poll(ctx, &big_ev.ev) == KCBS_E_ARG);
        big_st.st.struct_size = sizeof(kcbs_stats) - 1u;
        CHECK(kcbs_get_stats(ctx, &big_st.st) == KCBS_E_ARG);
        big_ss.ss.struct_size = sizeof(kcbs_source_stats) - 1u;
        CHECK(kcbs_get_source_stats(ctx, 1u, &big_ss.ss) == KCBS_E_ARG);
    }

    kcbs_close(ctx);
}

static void test_counter_timing_and_q5(void)
{
    kcbs_config cfg;
    kcbs_ctx *ctx = NULL;
    uint8_t rec[KCBS_RECORD_BYTES];
    kcbs_meta m;
    kcbs_stats st;
    kcbs_source_stats ss;
    kcbs_event ev;
    uint32_t s = 0u;
    uint32_t c;

    kcbs_config_default(&cfg);
    cfg.horizon_groups = 4u;
    cfg.max_held_groups = 64u;
    CHECK(kcbs_open(&cfg, &ctx) == KCBS_OK);

    /* Push complete group 1000..1003 */
    for (c = 1000u; c <= 1003u; ++c) {
        uint8_t p;
        for (p = 0u; p < 3u; ++p) {
            build_rec(rec, p, c, 7u, 15u, 1, 0u);
            m = make_meta(1u, s++, 0u);
            CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
        }
    }
    /* Push phase 0 of 1004 -> H moves to 1004, finalizing group 1000 */
    build_rec(rec, 0u, 1004u, 7u, 15u, 1, 0u);
    m = make_meta(1u, s++, 0u);
    CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);

    memset(&st, 0, sizeof(st));
    st.struct_size = (uint32_t)sizeof(st);
    CHECK(kcbs_get_stats(ctx, &st) == KCBS_OK);
    CHECK(st.horizon_set == 1u && st.horizon == 1004u);
    CHECK(st.groups_final == 1u && st.groups_held == 4u);
    CHECK(st.counters_confirmed == 5u);
    /* Assembly-derived finality counters MUST still be 0 before kcbs_poll() */
    CHECK(st.units == 0u);
    CHECK(st.packet_rows == 0u);
    CHECK(st.complete_groups == 0u);
    CHECK(st.baseline_groups == 0u);
    CHECK(st.words_masked_unknown == 0u);

    memset(&ss, 0, sizeof(ss));
    ss.struct_size = (uint32_t)sizeof(ss);
    CHECK(kcbs_get_source_stats(ctx, 1u, &ss) == KCBS_OK);
    CHECK(ss.records_read == 13u && ss.records_assigned == 13u);
    CHECK(ss.units_contributed == 0u);

    /* Poll phase 0 UNIT */
    memset(&ev, 0, sizeof(ev));
    ev.struct_size = (uint32_t)sizeof(ev);
    CHECK(kcbs_poll(ctx, &ev) == KCBS_EVENT);
    CHECK(ev.type == KCBS_EV_UNIT && ev.counter == 1000u && ev.phase == 0u);
    CHECK(ev.rules == (KCBS_RULE_A | KCBS_RULE_B));
    CHECK(ev.n_sources == 1u);
    CHECK(kcbs_get_stats(ctx, &st) == KCBS_OK);
    CHECK(st.units == 1u && st.packet_rows == 1u && st.complete_groups == 0u);
    CHECK(kcbs_get_source_stats(ctx, 1u, &ss) == KCBS_OK);
    CHECK(ss.units_contributed == 1u);

    /* Poll phase 1 UNIT, phase 2 UNIT, then GROUP */
    CHECK(kcbs_poll(ctx, &ev) == KCBS_EVENT && ev.type == KCBS_EV_UNIT && ev.phase == 1u);
    CHECK(ev.rules == (KCBS_RULE_B | KCBS_RULE_C));
    CHECK(kcbs_poll(ctx, &ev) == KCBS_EVENT && ev.type == KCBS_EV_UNIT && ev.phase == 2u);
    CHECK(ev.rules == (KCBS_RULE_B | KCBS_RULE_C));
    CHECK(kcbs_poll(ctx, &ev) == KCBS_EVENT && ev.type == KCBS_EV_GROUP && ev.counter == 1000u);
    CHECK(ev.group_flags == (KCBS_GROUP_COMPLETE | KCBS_GROUP_BASELINE));

    CHECK(kcbs_get_stats(ctx, &st) == KCBS_OK);
    CHECK(st.units == 3u && st.complete_groups == 1u && st.baseline_groups == 1u);
    CHECK(st.words_masked_unknown == 60u);
    CHECK(kcbs_poll(ctx, &ev) == KCBS_OK);
    check_conservation(ctx);

    kcbs_close(ctx);
}

static void test_slot_reuse_and_departed_sources_q2(void)
{
    kcbs_config cfg;
    kcbs_ctx *ctx = NULL;
    uint8_t rec[KCBS_RECORD_BYTES];
    kcbs_meta m;
    ev_log log;
    kcbs_source_stats ss;

    /* Part A: max_held_groups = 0 with BOTH held and unpolled finalized coordinates */
    kcbs_config_default(&cfg);
    cfg.max_sources = 1u;
    cfg.max_held_groups = 0u;
    CHECK(kcbs_open(&cfg, &ctx) == KCBS_OK);

    /* Source 10 contributes packet 0,3 to (200, 0) and ends */
    build_rec(rec, 0u, 200u, 1u, 0x9u, 1, 0u);
    m = make_meta(10u, 0u, 0u);
    CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    CHECK(kcbs_end_source(ctx, 10u) == KCBS_OK);

    /* Source 20 reuses slot 0, contributes packets 0,1,3 to (200, 0) and ends */
    build_rec(rec, 0u, 200u, 1u, 0xBu, 1, 0u);
    m = make_meta(20u, 0u, 0u);
    CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    CHECK(kcbs_end_source(ctx, 20u) == KCBS_OK);

    /* Source 10 returns (new lifetime!) and completes (200, 0) with packets 0,2,3 -> Condition 4 confirms 200 */
    build_rec(rec, 0u, 200u, 1u, 0xDu, 1, 0u);
    m = make_meta(10u, 0u, 0u);
    CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    CHECK(kcbs_end_source(ctx, 10u) == KCBS_OK);

    /* Finalize 200 BEFORE polling */
    CHECK(kcbs_finalize_through(ctx, 200u) == KCBS_OK);

    /* Now while 200 is unpolled finalized, Source 30 reuses slot 0 (clearing Source 10's bit!) */
    build_rec(rec, 0u, 205u, 2u, 15u, 1, 0u);
    m = make_meta(30u, 0u, 0u);
    CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);

    drain_events(ctx, &log);
    CHECK(log.count == 2u);
    CHECK(log.items[0].type == KCBS_EV_UNIT && log.items[0].counter == 200u);
    /* 3 source lifetimes contributed: old 10, 20, reopened 10 */
    CHECK(log.items[0].n_sources == 3u);

    /* Source 30 MUST NOT inherit units_contributed from old slot occupant 10 */
    memset(&ss, 0, sizeof(ss));
    ss.struct_size = (uint32_t)sizeof(ss);
    CHECK(kcbs_get_source_stats(ctx, 30u, &ss) == KCBS_OK);
    CHECK(ss.units_contributed == 0u);

    /* Source 10 is gone from slots -> KCBS_E_ARG */
    CHECK(kcbs_get_source_stats(ctx, 10u, &ss) == KCBS_E_ARG);
    kcbs_close(ctx);

    /* Part B: LRU ended source eviction order */
    kcbs_config_default(&cfg);
    cfg.max_sources = 2u;
    cfg.max_held_groups = 16u;
    CHECK(kcbs_open(&cfg, &ctx) == KCBS_OK);

    build_rec(rec, 0u, 1u, 1u, 15u, 1, 0u);
    m = make_meta(100u, 0u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    m = make_meta(200u, 0u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    CHECK(kcbs_end_source(ctx, 200u) == KCBS_OK); /* ended first */
    CHECK(kcbs_end_source(ctx, 100u) == KCBS_OK); /* ended second */
    /* Reopen 200, then end it -> now 100 ended longest ago! */
    m = make_meta(200u, 0u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    CHECK(kcbs_end_source(ctx, 200u) == KCBS_OK);
    /* Source 300 must reuse 100's slot, leaving 200's slot intact! */
    m = make_meta(300u, 0u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    memset(&ss, 0, sizeof(ss)); ss.struct_size = (uint32_t)sizeof(ss);
    CHECK(kcbs_get_source_stats(ctx, 100u, &ss) == KCBS_E_ARG);
    CHECK(kcbs_get_source_stats(ctx, 200u, &ss) == KCBS_OK);
    CHECK(kcbs_get_source_stats(ctx, 300u, &ss) == KCBS_OK);
    kcbs_close(ctx);
}

static void test_bit2_suppression_q3_and_late_rule_b_q4(void)
{
    kcbs_config cfg;
    kcbs_ctx *ctx = NULL;
    uint8_t rec[KCBS_RECORD_BYTES];
    kcbs_meta m;
    ev_log log;
    kcbs_stats st;

    /* Q3: bit 2 set on r1 in (r0, r1, r2) suppresses entire Rule B window */
    kcbs_config_default(&cfg);
    cfg.finality = KCBS_FINAL_AT_FLUSH;
    cfg.max_held_groups = 0u;
    CHECK(kcbs_open(&cfg, &ctx) == KCBS_OK);

    build_rec(rec, 0u, 500u, 1u, 15u, 1, 0u);
    m = make_meta(1u, 0u, 0u);
    CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);

    build_rec(rec, 1u, 500u, 1u, 15u, 1, 0u);
    m = make_meta(1u, 1u, KCBS_META_SEQ_NOT_FRAME_ACCURATE);
    CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);

    build_rec(rec, 2u, 500u, 1u, 15u, 1, 0u);
    m = make_meta(1u, 2u, 0u);
    CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);

    /* Phase 0 of 501 lets Rule C rescue phases 1 and 2 of 500 */
    build_rec(rec, 0u, 501u, 1u, 15u, 1, 0u);
    m = make_meta(1u, 3u, 0u);
    CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);

    CHECK(kcbs_flush(ctx) == KCBS_OK);
    drain_events(ctx, &log);
    memset(&st, 0, sizeof(st));
    st.struct_size = (uint32_t)sizeof(st);
    CHECK(kcbs_get_stats(ctx, &st) == KCBS_OK);
    /* Group 500 is complete via Rule A + Rule C, so extra_groups == 1, baseline_groups == 0 */
    CHECK(st.complete_groups == 1u);
    CHECK(st.baseline_groups == 0u);
    CHECK(st.extra_groups == 1u);
    CHECK(st.missing_baseline == 0u);
    CHECK(log.items[3].type == KCBS_EV_GROUP && log.items[3].counter == 500u);
    CHECK(log.items[3].group_flags == KCBS_GROUP_COMPLETE);
    kcbs_close(ctx);

    /* Q4: Late Rule B window on closed counter leaves baseline/extra/missing unchanged */
    kcbs_config_default(&cfg);
    cfg.horizon_groups = 2u;
    cfg.max_held_groups = 16u;
    CHECK(kcbs_open(&cfg, &ctx) == KCBS_OK);

    /* Source 1 pushes 600 phase 0, then 601, 602 -> closes 600 */
    build_rec(rec, 0u, 600u, 1u, 15u, 1, 0u);
    m = make_meta(1u, 0u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    build_rec(rec, 0u, 601u, 1u, 15u, 1, 0u);
    m = make_meta(1u, 1u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    build_rec(rec, 0u, 602u, 1u, 15u, 1, 0u);
    m = make_meta(1u, 2u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    drain_events(ctx, &log);

    /* Source 2 lags and pushes intact (600, 0..2) matching Rule B while 600 is closed */
    build_rec(rec, 0u, 600u, 1u, 15u, 1, 0u);
    m = make_meta(2u, 0u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    build_rec(rec, 1u, 600u, 1u, 15u, 1, 0u);
    m = make_meta(2u, 1u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    build_rec(rec, 2u, 600u, 1u, 15u, 1, 0u);
    m = make_meta(2u, 2u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    drain_events(ctx, &log);

    CHECK(kcbs_get_stats(ctx, &st) == KCBS_OK);
    CHECK(st.baseline_groups == 0u);
    CHECK(st.missing_baseline == 0u);
    CHECK(st.extra_groups == 0u);
    /* 1 offer by Rule A + 3*4=12 offers by Rule B (4 dup at p0, 8 new at p1/p2) */
    CHECK(st.late_duplicate == 8u); /* 4 at Rule A + 4 at Rule B r0 */
    CHECK(st.late_new == 8u);
    check_conservation(ctx);
    kcbs_close(ctx);
}

static void test_sequence_resync_and_gap_boundaries(void)
{
    kcbs_config cfg;
    kcbs_ctx *ctx = NULL;
    uint8_t rec[KCBS_RECORD_BYTES];
    kcbs_meta m;
    kcbs_source_stats ss;
    kcbs_stats st;

    kcbs_config_default(&cfg);
    cfg.resync_backward = 3u;
    CHECK(kcbs_open(&cfg, &ctx) == KCBS_OK);

    build_rec(rec, 0u, 100u, 1u, 15u, 1, 0u);
    m = make_meta(1u, 10u, 0u);
    CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);

    /* Duplicate (seq == 10) */
    m = make_meta(1u, 10u, 0u);
    CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);

    /* Gap at exact 2^31 boundary (seq = 10 + 0x80000000u) */
    m = make_meta(1u, 10u + UINT32_C(0x80000000), 0u);
    CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);

    memset(&ss, 0, sizeof(ss)); ss.struct_size = (uint32_t)sizeof(ss);
    CHECK(kcbs_get_source_stats(ctx, 1u, &ss) == KCBS_OK);
    CHECK(ss.seq_gaps == 1u);
    CHECK(ss.seq_frames_lost == UINT64_C(0x7FFFFFFF));
    CHECK(ss.seq_duplicates == 1u);
    CHECK(ss.records_read == 2u);

    /* Backward run of 3 with a duplicate in between (duplicate does NOT reset backward_run) */
    m = make_meta(1u, 10u + UINT32_C(0x80000000) - 1u, 0u); /* backward 1 */
    CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    m = make_meta(1u, 10u + UINT32_C(0x80000000), 0u); /* duplicate of last_seq */
    CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    m = make_meta(1u, 10u + UINT32_C(0x80000000) - 2u, 0u); /* backward 2 */
    CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    m = make_meta(1u, 10u + UINT32_C(0x80000000) - 3u, 0u); /* backward 3 -> resync! (Q6.1: seq_backward += 1 AND seq_resyncs += 1 AND records_read += 1) */
    CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);

    CHECK(kcbs_get_source_stats(ctx, 1u, &ss) == KCBS_OK);
    CHECK(ss.seq_duplicates == 2u);
    CHECK(ss.seq_backward == 3u);
    CHECK(ss.seq_resyncs == 1u);
    CHECK(ss.records_read == 3u);

    /* Verify Condition 2 was broken by resync: push damaged phase 0 with counter 101 */
    build_rec(rec, 0u, 101u, 1u, 0x9u, 1, 0u);
    m = make_meta(1u, 6u, 0u);
    CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    memset(&st, 0, sizeof(st)); st.struct_size = (uint32_t)sizeof(st);
    CHECK(kcbs_get_stats(ctx, &st) == KCBS_OK);
    /* Resync record was intact phase 0 (confirmed 100 -> 1); damaged 101 didn't confirm -> still 1 */
    CHECK(st.counters_confirmed == 3u); /* 100 (init), 100 (gap), 100 (resync), NOT 101! */
    kcbs_close(ctx);
}

static void test_epoch_old_band_and_tombstone_wrap(void)
{
    kcbs_config cfg;
    kcbs_ctx *ctx = NULL;
    uint8_t rec[KCBS_RECORD_BYTES];
    kcbs_meta m;
    ev_log log;
    kcbs_stats st;

    /* Test epoch + old band + kept tombstone on step back by > 2^31 - W + 1 */
    kcbs_config_default(&cfg);
    cfg.horizon_groups = 4u;
    cfg.epoch_backward = 8u; /* L = 4 */
    cfg.tombstone_groups = 16u;
    cfg.max_held_groups = 16u;
    CHECK(kcbs_open(&cfg, &ctx) == KCBS_OK);

    /* Set H = 1000 */
    build_rec(rec, 0u, 1000u, 1u, 15u, 1, 0u);
    m = make_meta(1u, 0u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    drain_events(ctx, &log);

    /* Hold unconfirmed damaged group at x = 1000 + 2^31 - 1 (ahead of H_old=1000 by 2^31-1) */
    build_rec(rec, 0u, 1000u + UINT32_C(0x7FFFFFFF), 2u, 0x9u, 1, 0u);
    m = make_meta(2u, 0u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);

    /* Also hold group 1001 */
    build_rec(rec, 0u, 1001u, 3u, 0x9u, 1, 0u);
    m = make_meta(3u, 0u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);

    /* Step back by 2^31 - 1 from H_old=1000: c_new = 1000 + 2^31 + 1 */
    /* Notice: (1000 - c_new) = 2^31 - 1 (> E=8, <= 2^31) -> EPOCH! */
    /* And x = 1000 + 2^31 - 1 satisfies (c_new - x) = 2 (< W=4) and (x - H_old) = 2^31 - 1! */
    build_rec(rec, 0u, 1000u + UINT32_C(0x80000001), 4u, 15u, 1, 0u);
    m = make_meta(4u, 0u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    drain_events(ctx, &log);

    /* Order: held group 1000, held group 1001, held group x, then EPOCH(c_new), then c_new? No, c_new stays held! */
    CHECK(log.count == 7u); /* 3 * (ROW/UNIT + GROUP) + EPOCH = 6 + 1 = 7 */
    CHECK(log.items[0].type == KCBS_EV_UNIT && log.items[0].counter == 1000u);
    CHECK(log.items[1].type == KCBS_EV_GROUP && log.items[1].counter == 1000u);
    CHECK(log.items[2].type == KCBS_EV_ROW && log.items[2].counter == 1001u);
    CHECK(log.items[3].type == KCBS_EV_GROUP && log.items[3].counter == 1001u);
    CHECK(log.items[4].type == KCBS_EV_ROW && log.items[4].counter == 1000u + UINT32_C(0x7FFFFFFF));
    CHECK(log.items[5].type == KCBS_EV_GROUP && log.items[5].counter == 1000u + UINT32_C(0x7FFFFFFF));
    CHECK(log.items[6].type == KCBS_EV_EPOCH && log.items[6].counter == 1000u + UINT32_C(0x80000001));

    /* Tombstone of x MUST be kept (differing packet at x causes late_conflict + LATE event)! */
    build_rec(rec, 0u, 1000u + UINT32_C(0x7FFFFFFF), 99u, 0x9u, 1, 0u);
    m = make_meta(2u, 1u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    drain_events(ctx, &log);
    CHECK(log.count == 2u); /* packets 0 and 3 */
    CHECK(log.items[0].type == KCBS_EV_LATE && log.items[0].position == 0u);
    CHECK(log.items[1].type == KCBS_EV_LATE && log.items[1].position == 3u);

    /* Tombstone of 1000 (which was in old band, NOT ahead of H_old) was dropped, AND 1000 IS in old band! */
    /* Old band is [1000 - 4, 1000 + 3] = [996, 1003]. Pushing intact 1002 confirms nothing and is late_unclassified! */
    build_rec(rec, 0u, 1002u, 5u, 15u, 1, 0u);
    m = make_meta(5u, 0u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    drain_events(ctx, &log);
    CHECK(log.count == 0u);
    memset(&st, 0, sizeof(st)); st.struct_size = (uint32_t)sizeof(st);
    CHECK(kcbs_get_stats(ctx, &st) == KCBS_OK);
    CHECK(st.horizon == 1000u + UINT32_C(0x80000001));
    CHECK(st.late_unclassified == 4u);
    CHECK(st.epochs == 1u);
    check_conservation(ctx);

    kcbs_close(ctx);
}

static void test_limit_eviction_order_and_finalize_empty(void)
{
    kcbs_config cfg;
    kcbs_ctx *ctx = NULL;
    uint8_t rec[KCBS_RECORD_BYTES];
    kcbs_meta m;
    ev_log log;
    kcbs_stats st;

    /* Q6.3: finalize_through on empty pool records F */
    kcbs_config_default(&cfg);
    cfg.horizon_groups = 4u;
    cfg.max_held_groups = 2u;
    cfg.tombstone_groups = 0u;
    CHECK(kcbs_open(&cfg, &ctx) == KCBS_OK);

    CHECK(kcbs_finalize_through(ctx, 50u) == KCBS_OK);
    /* Push at 50 is late_unclassified */
    build_rec(rec, 0u, 50u, 1u, 15u, 1, 0u);
    m = make_meta(1u, 0u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    memset(&st, 0, sizeof(st)); st.struct_size = (uint32_t)sizeof(st);
    CHECK(kcbs_get_stats(ctx, &st) == KCBS_OK);
    CHECK(st.late_unclassified == 4u);
    CHECK(st.horizon == 50u); /* Condition 1 still confirmed 50 and set H = 50, forgetting F! */

    /* Now test max_held_groups = 2 eviction priority: furthest behind H, else at H, else nearest ahead of H */
    /* H is 50. Push damaged 48 (2 behind H), then damaged 52 (2 ahead of H) -> 2 held: {48, 52} */
    build_rec(rec, 0u, 48u, 1u, 0x9u, 1, 0u);
    m = make_meta(1u, 1u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    build_rec(rec, 0u, 52u, 1u, 0x9u, 1, 0u);
    m = make_meta(1u, 2u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    drain_events(ctx, &log);
    CHECK(log.count == 0u);

    /* Offer damaged 51: 48 is furthest behind H, so 48 MUST be evicted! Held becomes {51, 52} */
    build_rec(rec, 0u, 51u, 1u, 0x9u, 1, 0u);
    m = make_meta(1u, 3u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    drain_events(ctx, &log);
    CHECK(log.count == 2u);
    CHECK(log.items[0].counter == 48u && log.items[1].counter == 48u);

    /* Offer damaged 53: 51 (1 ahead) is nearer ahead of H than 52 (2 ahead), so 51 MUST be evicted! */
    build_rec(rec, 0u, 53u, 1u, 0x9u, 1, 0u);
    m = make_meta(1u, 4u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    drain_events(ctx, &log);
    CHECK(log.count == 2u);
    CHECK(log.items[0].counter == 51u && log.items[1].counter == 51u);

    CHECK(kcbs_get_stats(ctx, &st) == KCBS_OK);
    CHECK(st.groups_final_by_limit == 2u);
    check_conservation(ctx);
    kcbs_close(ctx);
}

static void test_max_held_1_worst_case_output_and_late_order(void)
{
    kcbs_config cfg;
    kcbs_ctx *ctx = NULL;
    uint8_t rec[KCBS_RECORD_BYTES];
    kcbs_meta m;
    ev_log log;
    kcbs_stats st;

    /* Test M=1 worst-case output: epoch + 1 held group + Rule C + Rule A */
    kcbs_config_default(&cfg);
    cfg.horizon_groups = 1u;
    cfg.epoch_backward = 2u;
    cfg.max_held_groups = 1u;
    cfg.tombstone_groups = 4u;
    CHECK(kcbs_open(&cfg, &ctx) == KCBS_OK);

    /* Hold group 1000 (H = 1000) */
    build_rec(rec, 0u, 1000u, 1u, 15u, 1, 0u);
    m = make_meta(1u, 0u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    drain_events(ctx, &log);

    /* Source 2 builds Rule C window (r0=900 p0, r1=900 p1, r2=900 p2) */
    build_rec(rec, 0u, 900u, 2u, 0x9u, 1, 0u);
    m = make_meta(2u, 0u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    build_rec(rec, 1u, 900u, 2u, 1u, 1, 0u);
    m = make_meta(2u, 1u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    build_rec(rec, 2u, 900u, 2u, 1u, 1, 0u);
    m = make_meta(2u, 2u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    drain_events(ctx, &log);

    /* Intact phase 0 of 901 on S2 -> epoch finalizes 1000, Rule C offers 900 (late), Rule A holds 901 */
    build_rec(rec, 0u, 901u, 2u, 15u, 1, 0u);
    m = make_meta(2u, 3u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    drain_events(ctx, &log);
    CHECK(log.count == 3u);
    CHECK(log.items[0].type == KCBS_EV_UNIT && log.items[0].counter == 1000u);
    CHECK(log.items[1].type == KCBS_EV_GROUP && log.items[1].counter == 1000u);
    CHECK(log.items[2].type == KCBS_EV_EPOCH && log.items[2].counter == 901u);
    kcbs_close(ctx);

    /* Step 3 finality before Step 4 finality (tombstone order) while Step 4 event precedes Step 3 event */
    kcbs_config_default(&cfg);
    cfg.horizon_groups = 8u;
    cfg.epoch_backward = 16u;
    cfg.max_held_groups = 2u;
    cfg.tombstone_groups = 1u;
    CHECK(kcbs_open(&cfg, &ctx) == KCBS_OK);

    /* H unset: hold damaged 0xFFFFFFFF and damaged 5 */
    build_rec(rec, 0u, UINT32_C(0xFFFFFFFF), 1u, 0x9u, 1, 0u);
    m = make_meta(1u, 0u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    build_rec(rec, 0u, 5u, 2u, 0x9u, 1, 0u);
    m = make_meta(2u, 0u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    drain_events(ctx, &log);
    CHECK(log.count == 0u);

    /* Push intact 10: Step 3 (H unset, B=0) evicts numeric min 5 (tombstone=5); Step 4 sets H=10, finalizing 0xFFFFFFFF (tombstone=0xFFFFFFFF evicts 5!) */
    /* Event order uses B = 10 - 2^31, so 0xFFFFFFFF (11 behind H) MUST come BEFORE 5 (5 behind H)! */
    build_rec(rec, 0u, 10u, 3u, 15u, 1, 0u);
    m = make_meta(3u, 0u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    drain_events(ctx, &log);
    CHECK(log.count == 4u);
    CHECK(log.items[0].type == KCBS_EV_ROW && log.items[0].counter == UINT32_C(0xFFFFFFFF));
    CHECK(log.items[1].type == KCBS_EV_GROUP && log.items[1].counter == UINT32_C(0xFFFFFFFF));
    CHECK(log.items[2].type == KCBS_EV_ROW && log.items[2].counter == 5u);
    CHECK(log.items[3].type == KCBS_EV_GROUP && log.items[3].counter == 5u);

    /* Verify tombstone 5 was evicted (5 is not closed by H=10, nor by tombstone -> late_unclassified=0, starts new held group!) */
    /* Meanwhile 0xFFFFFFFF is closed by H=10 (and has tombstone 0xFFFFFFFF) -> differing packet gives late_conflict! */
    build_rec(rec, 0u, UINT32_C(0xFFFFFFFF), 99u, 0x9u, 1, 0u);
    m = make_meta(4u, 0u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    drain_events(ctx, &log);
    CHECK(log.count == 2u && log.items[0].type == KCBS_EV_LATE);

    build_rec(rec, 0u, 5u, 2u, 0x9u, 1, 0u);
    m = make_meta(5u, 0u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    memset(&st, 0, sizeof(st));
    st.struct_size = (uint32_t)sizeof(st);
    CHECK(kcbs_get_stats(ctx, &st) == KCBS_OK);
    CHECK(st.groups_held == 2u); /* 10 and second copy of 5 */
    check_conservation(ctx);
    kcbs_close(ctx);
}

static void test_confirmation_conditions_1_to_4_and_push_unit(void)
{
    kcbs_config cfg;
    kcbs_ctx *ctx = NULL;
    uint8_t rec[KCBS_RECORD_BYTES];
    uint8_t du[KCBS_UNIT_BYTES];
    kcbs_meta m;
    kcbs_stats st;

    kcbs_config_default(&cfg);
    CHECK(kcbs_open(&cfg, &ctx) == KCBS_OK);

    /* Condition 1: intact phase 0 -> confirms 100 */
    build_rec(rec, 0u, 100u, 1u, 15u, 1, 0u);
    m = make_meta(1u, 0u, 0u);
    CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);

    /* Condition 2: damaged phase 0 with counter 101 consecutive on same source -> confirms 101 */
    build_du(du, 0u, 101u, 2u, 1);
    m = make_meta(1u, 1u, 0u);
    CHECK(kcbs_push_unit(ctx, &m, du, 0x9u) == KCBS_OK);

    /* Condition 3: source 2 pushes damaged 102 (unconfirmed), then source 3 pushes damaged 102 -> confirms 102! */
    build_du(du, 0u, 102u, 3u, 1);
    m = make_meta(2u, 0u, 0u);
    CHECK(kcbs_push_unit(ctx, &m, du, 0x9u) == KCBS_OK);
    memset(&st, 0, sizeof(st)); st.struct_size = (uint32_t)sizeof(st);
    CHECK(kcbs_get_stats(ctx, &st) == KCBS_OK);
    CHECK(st.horizon == 101u && st.counters_confirmed == 2u);

    m = make_meta(3u, 0u, 0u);
    CHECK(kcbs_push_unit(ctx, &m, du, 0x9u) == KCBS_OK);
    CHECK(kcbs_get_stats(ctx, &st) == KCBS_OK);
    CHECK(st.horizon == 102u && st.counters_confirmed == 3u);

    CHECK(kcbs_end_source(ctx, 2u) == KCBS_OK);
    CHECK(kcbs_end_source(ctx, 3u) == KCBS_OK);

    /* Condition 4: source 4 pushes packets 0,1,3 of 103 (not confirmed), source 5 pushes packets 0,2,3 of 103 -> completes unit with good CRC -> confirms 103! */
    build_du(du, 0u, 103u, 4u, 1);
    m = make_meta(4u, 0u, 0u);
    CHECK(kcbs_push_unit(ctx, &m, du, 0xBu) == KCBS_OK); /* 0,1,3 */
    CHECK(kcbs_get_stats(ctx, &st) == KCBS_OK);
    CHECK(st.horizon == 102u && st.counters_confirmed == 3u);

    m = make_meta(5u, 0u, 0u);
    CHECK(kcbs_push_unit(ctx, &m, du, 0xDu) == KCBS_OK); /* 0,2,3 */
    CHECK(kcbs_get_stats(ctx, &st) == KCBS_OK);
    CHECK(st.horizon == 103u && st.counters_confirmed == 4u);

    check_conservation(ctx);
    kcbs_close(ctx);
}

static void test_horizon_vs_batch_parity_invariant2(void)
{
    kcbs_config cfg_h, cfg_b;
    kcbs_ctx *ctx_h = NULL, *ctx_b = NULL;
    ev_log log_b;
    kcbs_stats st_h, st_b;
    uint32_t c;
    uint32_t s1 = 0u, s2 = 0u;
    uint8_t rec[KCBS_RECORD_BYTES];
    kcbs_meta m;
    size_t h_events = 0u;

    kcbs_config_default(&cfg_h);
    cfg_h.horizon_groups = 4u;
    cfg_h.max_held_groups = 16u;

    kcbs_config_default(&cfg_b);
    cfg_b.finality = KCBS_FINAL_AT_FLUSH;
    cfg_b.max_held_groups = 0u;

    CHECK(kcbs_open(&cfg_h, &ctx_h) == KCBS_OK);
    CHECK(kcbs_open(&cfg_b, &ctx_b) == KCBS_OK);

    for (c = 1000u; c < 1030u; ++c) {
        uint8_t p;
        for (p = 0u; p < 3u; ++p) {
            uint32_t ok1 = (c == 1010u && p == 1u) ? 0xDu : 15u;
            uint32_t ok2 = (c == 1010u && p == 1u) ? 0xBu : 15u;
            kcbs_event ev;

            build_rec(rec, p, c, 9u, ok1, 1, 0u);
            m = make_meta(1u, s1++, 0u);
            CHECK(kcbs_push_msc(ctx_h, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
            memset(&ev, 0, sizeof(ev)); ev.struct_size = (uint32_t)sizeof(ev);
            while (kcbs_poll(ctx_h, &ev) == KCBS_EVENT) h_events++;
            CHECK(kcbs_push_msc(ctx_b, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);

            build_rec(rec, p, c, 9u, ok2, 1, 0u);
            m = make_meta(2u, s2++, 0u);
            CHECK(kcbs_push_msc(ctx_h, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
            memset(&ev, 0, sizeof(ev)); ev.struct_size = (uint32_t)sizeof(ev);
            while (kcbs_poll(ctx_h, &ev) == KCBS_EVENT) h_events++;
            CHECK(kcbs_push_msc(ctx_b, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
        }
    }

    CHECK(kcbs_flush(ctx_h) == KCBS_OK);
    {
        kcbs_event ev;
        memset(&ev, 0, sizeof(ev)); ev.struct_size = (uint32_t)sizeof(ev);
        while (kcbs_poll(ctx_h, &ev) == KCBS_EVENT) h_events++;
    }
    CHECK(kcbs_flush(ctx_b) == KCBS_OK);
    drain_events(ctx_b, &log_b);

    memset(&st_h, 0, sizeof(st_h)); st_h.struct_size = (uint32_t)sizeof(st_h);
    memset(&st_b, 0, sizeof(st_b)); st_b.struct_size = (uint32_t)sizeof(st_b);
    CHECK(kcbs_get_stats(ctx_h, &st_h) == KCBS_OK);
    CHECK(kcbs_get_stats(ctx_b, &st_b) == KCBS_OK);

    CHECK(st_h.late_new == 0u && st_h.late_conflict == 0u && st_h.late_unclassified == 0u);
    CHECK(st_h.epochs == 0u && st_h.groups_final_by_limit == 0u);
    CHECK(h_events == log_b.count);
    CHECK(st_h.units == st_b.units && st_h.units == 90u);
    CHECK(st_h.packet_rows == st_b.packet_rows);
    CHECK(st_h.complete_groups == st_b.complete_groups && st_h.complete_groups == 30u);
    CHECK(st_h.baseline_groups == st_b.baseline_groups);

    kcbs_close(ctx_h);
    kcbs_close(ctx_b);
}

static void test_late_classes_and_step3_order(void)
{
    kcbs_config cfg;
    kcbs_ctx *ctx = NULL;
    uint8_t rec[KCBS_RECORD_BYTES];
    kcbs_meta m;
    ev_log log;
    kcbs_stats st;

    kcbs_config_default(&cfg);
    cfg.horizon_groups = 4u;
    cfg.epoch_backward = 8u; /* L = 4 */
    cfg.tombstone_groups = 16u;
    cfg.max_held_groups = 16u;
    CHECK(kcbs_open(&cfg, &ctx) == KCBS_OK);

    /* Group 1000: phase 0 gets packet 0,3 from S1 (seed 1) and conflicting packet 3 from S2 (seed 2) -> quarantined! */
    /* Phase 1 gets packet 0 from S1 via Rule C (so tombstone has p1: ok=0b0001) */
    build_rec(rec, 0u, 1000u, 1u, 0x9u, 1, 0u);
    m = make_meta(1u, 0u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    build_rec(rec, 1u, 1000u, 1u, 0x1u, 1, 0u);
    m = make_meta(1u, 1u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    build_rec(rec, 2u, 1000u, 1u, 0x1u, 1, 0u);
    m = make_meta(1u, 2u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);

    build_rec(rec, 0u, 1000u, 2u, 0x9u, 1, 0u); /* conflicts on p0 k0/k3 -> quarantines (1000,0) */
    m = make_meta(2u, 0u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);

    /* Close 1000 via Rule C completion at 1001, then jump H to 1004 */
    build_rec(rec, 0u, 1001u, 1u, 15u, 1, 0u);
    m = make_meta(1u, 3u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    build_rec(rec, 0u, 1004u, 1u, 15u, 1, 0u);
    m = make_meta(1u, 4u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    drain_events(ctx, &log);

    /* Late packet on quarantined (1000, 0) at EMPTY position 1 (and 0, 3) -> ALL are late_duplicate! */
    build_rec(rec, 0u, 1000u, 77u, 0xBu, 1, 0u); /* packets 0, 1, 3 */
    m = make_meta(3u, 0u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    drain_events(ctx, &log);
    CHECK(log.count == 0u); /* quarantined -> no LATE events! */
    memset(&st, 0, sizeof(st)); st.struct_size = (uint32_t)sizeof(st);
    CHECK(kcbs_get_stats(ctx, &st) == KCBS_OK);
    CHECK(st.late_duplicate == 3u && st.late_conflict == 0u);

    /* Late packet on non-quarantined (1000, 1) via Rule C on S3: */
    /* Wait: S3 pushes (1000,1) matching p0 and NEW p1, and (1000,2) differing p0! */
    build_rec(rec, 1u, 1000u, 1u, 0x3u, 1, 0u); /* k0 matches S1, k1 is new! */
    m = make_meta(3u, 1u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    build_rec(rec, 2u, 1000u, 55u, 0x1u, 1, 0u); /* k0 differs from S1! */
    m = make_meta(3u, 2u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    build_rec(rec, 0u, 1001u, 1u, 15u, 1, 0u); /* 1001 has no tombstone (still held!) -> wait: 1001 is held! Push 1005 to close 1001 first? No, 1001 is closed by F? Let's call finalize_through(1001) BEFORE pushing 1001! */
    CHECK(kcbs_finalize_through(ctx, 1001u) == KCBS_OK);
    drain_events(ctx, &log);
    m = make_meta(3u, 3u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    /* Wait: rec still held 1001 above, so Rule C triggers on S3! */
    drain_events(ctx, &log);
    /* Expect 1 LATE event at (1000, phase=2, pos=0, source=3), and 1001 (which matches tombstone) has 4 late_duplicate */
    CHECK(log.count == 1u);
    CHECK(log.items[0].type == KCBS_EV_LATE && log.items[0].counter == 1000u &&
          log.items[0].phase == 2u && log.items[0].position == 0u &&
          log.items[0].source_id == 3u);

    CHECK(kcbs_get_stats(ctx, &st) == KCBS_OK);
    CHECK(st.late_duplicate == 8u); /* 3 + 1(at 1000,1,0) + 4(at 1001,0) */
    CHECK(st.late_new == 1u);       /* at (1000,1,1) */
    CHECK(st.late_conflict == 1u);  /* at (1000,2,0) */
    check_conservation(ctx);
    kcbs_close(ctx);
}

static void test_h_jump_and_f_forget(void)
{
    kcbs_config cfg;
    kcbs_ctx *ctx = NULL;
    uint8_t rec[KCBS_RECORD_BYTES];
    kcbs_meta m;
    ev_log log;
    kcbs_stats st;

    /* Part A: H unset + finalize_through(500) -> H first set forgets F */
    kcbs_config_default(&cfg);
    cfg.horizon_groups = 4u;
    cfg.tombstone_groups = 16u;
    CHECK(kcbs_open(&cfg, &ctx) == KCBS_OK);

    CHECK(kcbs_finalize_through(ctx, 500u) == KCBS_OK);
    /* Monotonicity: smaller c=400 does nothing */
    CHECK(kcbs_finalize_through(ctx, 400u) == KCBS_OK);
    /* Push intact 100: <= 500 numerically, so late_unclassified, BUT sets H = 100 and forgets F=500! */
    build_rec(rec, 0u, 100u, 1u, 15u, 1, 0u);
    m = make_meta(1u, 0u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    /* Now push damaged 450: since F=500 was forgotten, 450 is NOT closed -> held! */
    build_rec(rec, 0u, 450u, 1u, 0x9u, 1, 0u);
    m = make_meta(2u, 0u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    memset(&st, 0, sizeof(st)); st.struct_size = (uint32_t)sizeof(st);
    CHECK(kcbs_get_stats(ctx, &st) == KCBS_OK);
    CHECK(st.late_unclassified == 4u);
    CHECK(st.groups_held == 1u); /* 450 */
    kcbs_close(ctx);

    /* Part B: H jump by 2^31 - 1 leaves H_old > 2^31 behind -> finalizes it BEFORE Rule 1 groups and forgets F! */
    kcbs_config_default(&cfg);
    cfg.horizon_groups = 4u;
    cfg.epoch_backward = 8u; /* L = 4 */
    cfg.tombstone_groups = 16u;
    cfg.max_held_groups = 16u;
    CHECK(kcbs_open(&cfg, &ctx) == KCBS_OK);

    /* H = 1000, hold 1000 and 1005, set F = 999 */
    build_rec(rec, 0u, 1000u, 1u, 15u, 1, 0u);
    m = make_meta(1u, 0u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    build_rec(rec, 0u, 1005u, 2u, 0x9u, 1, 0u);
    m = make_meta(2u, 0u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    CHECK(kcbs_finalize_through(ctx, 999u) == KCBS_OK);
    drain_events(ctx, &log);

    /* Jump H by 2^31 - 1 to 1000 + 0x7FFFFFFF (sets old band, no epoch, forgets F=999) */
    build_rec(rec, 0u, 1000u + UINT32_C(0x7FFFFFFF), 3u, 15u, 1, 0u);
    m = make_meta(3u, 0u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    drain_events(ctx, &log);

    /* Expect: 1000 first (left > 2^31 behind), then 1005 (Rule 1), no EPOCH! */
    CHECK(log.count == 4u);
    CHECK(log.items[0].type == KCBS_EV_UNIT && log.items[0].counter == 1000u);
    CHECK(log.items[1].type == KCBS_EV_GROUP && log.items[1].counter == 1000u);
    CHECK(log.items[2].type == KCBS_EV_ROW && log.items[2].counter == 1005u);
    CHECK(log.items[3].type == KCBS_EV_GROUP && log.items[3].counter == 1005u);
    CHECK(kcbs_get_stats(ctx, &st) == KCBS_OK);
    CHECK(st.epochs == 0u);
    CHECK(st.horizon == 1000u + UINT32_C(0x7FFFFFFF));
    /* Old band covers [996, 1003] -> push at 997 is late_duplicate (tombstone 997? No, 997 wasn't held -> late_unclassified) */
    build_rec(rec, 0u, 997u, 4u, 15u, 1, 0u);
    m = make_meta(4u, 0u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    CHECK(kcbs_get_stats(ctx, &st) == KCBS_OK);
    CHECK(st.late_unclassified == 4u);
    CHECK(st.horizon == 1000u + UINT32_C(0x7FFFFFFF)); /* 997 in old band -> confirmed nothing */
    kcbs_close(ctx);
}

static void test_stress_conservation(void)
{
    kcbs_config cfg;
    kcbs_ctx *ctx = NULL;
    uint8_t rec[KCBS_RECORD_BYTES];
    kcbs_meta m;
    kcbs_event ev;
    uint32_t step;
    uint32_t rng = 123456789u;

    kcbs_config_default(&cfg);
    cfg.horizon_groups = 4u;
    cfg.epoch_backward = 32u;
    cfg.tombstone_groups = 16u;
    cfg.max_sources = 4u;
    cfg.max_held_groups = 12u;
    CHECK(kcbs_open(&cfg, &ctx) == KCBS_OK);

    for (step = 0u; step < 1500u; ++step) {
        uint32_t sid;
        uint32_t c;
        uint8_t p;
        uint32_t ok;
        uint8_t seed;

        rng = rng * 1664525u + 1013904223u;
        sid = 1u + (rng % 4u);
        c = 1000u + ((step / 3u) % 200u);
        p = (uint8_t)(step % 3u);
        ok = ((rng >> 8) & 15u) | 1u;
        if (p == 0u && ((rng >> 12) & 3u) != 0u) {
            ok = 15u;
        }
        seed = (uint8_t)((rng >> 16) & 1u);
        build_rec(rec, p, c, seed, ok, 1, 0u);
        m = make_meta(sid, step, ((rng >> 20) & 1u) ? KCBS_META_SEQ_NOT_FRAME_ACCURATE : 0u);
        CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);

        memset(&ev, 0, sizeof(ev));
        ev.struct_size = (uint32_t)sizeof(ev);
        while (kcbs_poll(ctx, &ev) == KCBS_EVENT) {
            /* drain */
        }
        check_conservation(ctx);
    }

    CHECK(kcbs_flush(ctx) == KCBS_OK);
    memset(&ev, 0, sizeof(ev));
    ev.struct_size = (uint32_t)sizeof(ev);
    while (kcbs_poll(ctx, &ev) == KCBS_EVENT) {
        /* drain */
    }
    check_conservation(ctx);
    kcbs_close(ctx);
}

static void test_old_band_exact_drop_2L_and_cond2_cond3_epoch(void)
{
    kcbs_config cfg;
    kcbs_ctx *ctx = NULL;
    uint8_t rec[KCBS_RECORD_BYTES];
    kcbs_meta m;
    ev_log log;
    kcbs_stats st;
    uint32_t c;

    /* E = 16 (L = 8), W = 4 */
    kcbs_config_default(&cfg);
    cfg.horizon_groups = 4u;
    cfg.epoch_backward = 16u;
    cfg.tombstone_groups = 0u;
    cfg.max_held_groups = 64u;
    CHECK(kcbs_open(&cfg, &ctx) == KCBS_OK);

    /* Set H_old = 1000 */
    build_rec(rec, 0u, 1000u, 1u, 15u, 1, 0u);
    m = make_meta(1u, 0u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    drain_events(ctx, &log);

    /* Epoch triggered via Condition 3 (two open sources with damaged phase 0 at c = 100) */
    build_rec(rec, 0u, 100u, 2u, 0x9u, 1, 0u);
    m = make_meta(2u, 0u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK); /* unconfirmed */
    m = make_meta(3u, 0u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK); /* Cond 3 -> EPOCH! */
    drain_events(ctx, &log);
    CHECK(log.count == 3u && log.items[2].type == KCBS_EV_EPOCH && log.items[2].counter == 100u);

    /* Band covers [992, 1007]. Advance H by 2L - 1 = 15 steps to H = 115 (p = 15 < 16) */
    for (c = 101u; c <= 115u; ++c) {
        build_rec(rec, 0u, c, 3u, 15u, 1, 0u);
        m = make_meta(4u, c - 101u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
        drain_events(ctx, &log);
    }
    /* At p = 15, band is [992 + 15, 1007] = [1007, 1007] (only 1007!) */
    /* Pushing 1007 MUST be in band (late_unclassified, H stays 115) */
    build_rec(rec, 0u, 1007u, 4u, 15u, 1, 0u);
    m = make_meta(5u, 0u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    drain_events(ctx, &log);
    memset(&st, 0, sizeof(st)); st.struct_size = (uint32_t)sizeof(st);
    CHECK(kcbs_get_stats(ctx, &st) == KCBS_OK);
    CHECK(st.horizon == 115u && st.late_unclassified == 6u);

    /* Advance H to 116 (p = 16 == 2L -> band dropped!) */
    build_rec(rec, 0u, 116u, 3u, 15u, 1, 0u);
    m = make_meta(4u, 15u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    drain_events(ctx, &log);

    /* Now pushing 1007 is NO LONGER in old band -> confirms 1007 and moves H to 1007! */
    build_rec(rec, 0u, 1007u, 4u, 15u, 1, 0u);
    m = make_meta(5u, 1u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    drain_events(ctx, &log);
    CHECK(kcbs_get_stats(ctx, &st) == KCBS_OK);
    CHECK(st.horizon == 1007u);

    /* Condition 2 epoch: source 6 pushes damaged 200, then damaged 201 (Cond 2 -> epoch back to 201!) */
    build_rec(rec, 0u, 200u, 5u, 0x9u, 1, 0u);
    m = make_meta(6u, 0u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    drain_events(ctx, &log);
    build_rec(rec, 0u, 201u, 5u, 0x9u, 1, 0u);
    m = make_meta(6u, 1u, 0u); CHECK(kcbs_push_msc(ctx, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    drain_events(ctx, &log);
    CHECK(kcbs_get_stats(ctx, &st) == KCBS_OK);
    CHECK(st.epochs == 2u && st.horizon == 201u);

    kcbs_close(ctx);
}

static void test_interleaved_invariant1(void)
{
    kcbs_config cfg;
    kcbs_ctx *ctx_seq = NULL, *ctx_int = NULL;
    uint8_t rec[KCBS_RECORD_BYTES];
    kcbs_meta m;
    ev_log log_seq, log_int;
    kcbs_stats st_seq, st_int;
    uint32_t i;

    kcbs_config_default(&cfg);
    cfg.finality = KCBS_FINAL_AT_FLUSH;
    cfg.max_held_groups = 0u;
    cfg.max_sources = 4u;
    CHECK(kcbs_open(&cfg, &ctx_seq) == KCBS_OK);
    CHECK(kcbs_open(&cfg, &ctx_int) == KCBS_OK);

    /* Push 3 groups on S1 and 3 groups on S2 sequentially vs interleaved */
    for (i = 0u; i < 9u; ++i) {
        uint32_t c = 1000u + (i / 3u);
        uint8_t p = (uint8_t)(i % 3u);
        build_rec(rec, p, c, 1u, (i == 4u) ? 0xBu : 15u, 1, 0u);
        m = make_meta(1u, i, 0u);
        CHECK(kcbs_push_msc(ctx_seq, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    }
    for (i = 0u; i < 9u; ++i) {
        uint32_t c = 1000u + (i / 3u);
        uint8_t p = (uint8_t)(i % 3u);
        build_rec(rec, p, c, 1u, (i == 4u) ? 0xDu : 15u, 1, 0u);
        m = make_meta(2u, i, 0u);
        CHECK(kcbs_push_msc(ctx_seq, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    }

    for (i = 0u; i < 9u; ++i) {
        uint32_t c = 1000u + (i / 3u);
        uint8_t p = (uint8_t)(i % 3u);
        build_rec(rec, p, c, 1u, (i == 4u) ? 0xBu : 15u, 1, 0u);
        m = make_meta(1u, i, 0u);
        CHECK(kcbs_push_msc(ctx_int, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
        build_rec(rec, p, c, 1u, (i == 4u) ? 0xDu : 15u, 1, 0u);
        m = make_meta(2u, i, 0u);
        CHECK(kcbs_push_msc(ctx_int, &m, rec, KCBS_RECORD_BYTES) == KCBS_OK);
    }

    CHECK(kcbs_flush(ctx_seq) == KCBS_OK);
    CHECK(kcbs_flush(ctx_int) == KCBS_OK);
    drain_events(ctx_seq, &log_seq);
    drain_events(ctx_int, &log_int);

    memset(&st_seq, 0, sizeof(st_seq)); st_seq.struct_size = (uint32_t)sizeof(st_seq);
    memset(&st_int, 0, sizeof(st_int)); st_int.struct_size = (uint32_t)sizeof(st_int);
    CHECK(kcbs_get_stats(ctx_seq, &st_seq) == KCBS_OK);
    CHECK(kcbs_get_stats(ctx_int, &st_int) == KCBS_OK);

    CHECK(log_seq.count == log_int.count);
    CHECK(st_seq.units == st_int.units && st_seq.units == 9u);
    CHECK(st_seq.complete_groups == st_int.complete_groups && st_seq.complete_groups == 3u);
    CHECK(st_seq.baseline_groups == st_int.baseline_groups && st_seq.baseline_groups == 2u);
    CHECK(st_seq.extra_groups == st_int.extra_groups && st_seq.extra_groups == 1u);
    for (i = 0u; i < log_seq.count; ++i) {
        CHECK(log_seq.items[i].type == log_int.items[i].type);
        CHECK(log_seq.items[i].counter == log_int.items[i].counter);
        CHECK(log_seq.items[i].phase == log_int.items[i].phase);
        if (log_seq.items[i].type == KCBS_EV_UNIT) {
            CHECK(log_seq.items[i].n_sources == 2u && log_int.items[i].n_sources == 2u);
            CHECK(memcmp(log_seq.items[i].du, log_int.items[i].du, KCBS_UNIT_BYTES) == 0);
        }
    }

    kcbs_close(ctx_seq);
    kcbs_close(ctx_int);
}

int main(void)
{
    RUN_TEST(test_helpers_and_constants);
    RUN_TEST(test_config_and_validation_precedence);
    RUN_TEST(test_counter_timing_and_q5);
    RUN_TEST(test_slot_reuse_and_departed_sources_q2);
    RUN_TEST(test_bit2_suppression_q3_and_late_rule_b_q4);
    RUN_TEST(test_sequence_resync_and_gap_boundaries);
    RUN_TEST(test_epoch_old_band_and_tombstone_wrap);
    RUN_TEST(test_limit_eviction_order_and_finalize_empty);
    RUN_TEST(test_max_held_1_worst_case_output_and_late_order);
    RUN_TEST(test_confirmation_conditions_1_to_4_and_push_unit);
    RUN_TEST(test_horizon_vs_batch_parity_invariant2);
    RUN_TEST(test_late_classes_and_step3_order);
    RUN_TEST(test_h_jump_and_f_forget);
    RUN_TEST(test_stress_conservation);
    RUN_TEST(test_old_band_exact_drop_2L_and_cond2_cond3_epoch);
    RUN_TEST(test_interleaved_invariant1);

    printf("test_abi: %d tests run, %d failed\n", g_tests_run, g_tests_failed);
    return (g_tests_failed == 0) ? 0 : 1;
}
