/* SPDX-License-Identifier: GPL-3.0-only
 *
 * test_core_c.c -- hand-built vectors for the KCBS-2 L1 core. Clean-room, derived from
 * core/SPEC.md: every expectation below is written from the SPEC rule it cites, not
 * from any other implementation.
 */
#include "kcbs_core.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int failures, checks;

#define CHECK(cond) do { checks++; if (!(cond)) { failures++; \
    fprintf(stderr, "FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond); } } while (0)

/* ---- builders (SPEC section 2) ---- */

static uint32_t lcg_state = 12345;
static uint8_t rnd(void)
{
    lcg_state = lcg_state * 1664525u + 1013904223u;
    return (uint8_t)(lcg_state >> 24);
}

static void put_crc(uint8_t *pkt)
{
    uint16_t c = kcbs_crc16(pkt, 180);
    pkt[180] = (uint8_t)(c >> 8);
    pkt[181] = (uint8_t)c;
}

/* random data unit with the given phase and (phase 0) counter, valid unit CRC */
static void make_du(uint8_t du[716], unsigned phase, uint32_t counter)
{
    unsigned i;
    uint16_t c;
    for (i = 0; i < 716; i++)
        du[i] = rnd();
    du[1] = (uint8_t)((phase << 4) | (du[1] & 15));
    if (phase == 0) {
        du[664] = (uint8_t)(counter >> 24); du[665] = (uint8_t)(counter >> 16);
        du[666] = (uint8_t)(counter >> 8);  du[667] = (uint8_t)counter;
    }
    c = kcbs_crc16(du, 714);
    du[714] = (uint8_t)(c >> 8);
    du[715] = (uint8_t)c;
}

static void make_rec(uint8_t rec[728], const uint8_t du[716])
{
    unsigned k;
    for (k = 0; k < 4; k++) {
        rec[182 * k] = kcbs_packet_header[k];
        memcpy(rec + 182 * k + 1, du + 179 * k, 179);
        put_crc(rec + 182 * k);
    }
}

static void damage(uint8_t rec[728], unsigned k)   /* make packet k fail its CRC */
{
    rec[182 * k + 1 + 7] ^= 0x10;
}

static int pool_state(kcbs_pool *p, uint32_t c, unsigned ph)
{
    size_t i;
    for (i = 0; i < p->n; i++)
        if (p->e[i].counter == c && p->e[i].phase == ph)
            return p->e[i].state;
    return -1;
}

static int push(kcbs_source *s, const uint8_t *rec, size_t len)
{
    return kcbs_source_push(s, rec, len);
}

/* ---- tests ---- */

static void test_crc(void)
{
    const uint8_t kat[9] = { '1', '2', '3', '4', '5', '6', '7', '8', '9' };
    uint8_t du[716], rec[728];
    CHECK(kcbs_crc16(kat, 9) == 0xD64E);          /* SPEC 2.1: poly 1021, init FFFF, xorout FFFF */
    CHECK(kcbs_crc16(kat, 0) == 0x0000);
    make_du(du, 1, 0);
    CHECK(kcbs_du_crc_ok(du));
    du[100] ^= 1;
    CHECK(!kcbs_du_crc_ok(du));
    make_du(du, 0, 7);
    make_rec(rec, du);
    CHECK(kcbs_packet_crc_ok(rec) && kcbs_packet_crc_ok(rec + 182) &&
          kcbs_packet_crc_ok(rec + 364) && kcbs_packet_crc_ok(rec + 546));
    damage(rec, 2);
    CHECK(!kcbs_packet_crc_ok(rec + 364));
}

static void test_inspect(void)
{
    uint8_t du[716], rec[728];
    kcbs_rec_info in;
    make_du(du, 0, 0x01020304u);
    make_rec(rec, du);
    kcbs_inspect(rec, 728, &in);
    CHECK(in.usable && in.intact && in.pkt_ok == 15 && in.has_phase && in.phase == 0 &&
          in.has_counter && in.counter == 0x01020304u);
    kcbs_inspect(rec, 727, &in);                 /* SPEC 4.2: length != 728 is unusable */
    CHECK(!in.usable && !in.intact);
    rec[182 * 1] = 0x55;                         /* wrong header on a CRC-good packet */
    put_crc(rec + 182);
    kcbs_inspect(rec, 728, &in);
    CHECK(!in.usable);
    make_rec(rec, du);
    rec[182 * 1] = 0x55;                         /* wrong header but the CRC is not recomputed: packet is bad */
    kcbs_inspect(rec, 728, &in);
    CHECK(in.usable && in.pkt_ok == 0x0D);       /* packet 1 is simply CRC-bad */
    make_rec(rec, du);
    du[3] ^= 1;                                  /* unit CRC wrong, all packets good */
    make_rec(rec, du);
    kcbs_inspect(rec, 728, &in);
    CHECK(!in.usable && in.pkt_ok == 15);
    make_du(du, 3, 0);                           /* phase nibble 3 is a valid record with phase 3 */
    make_rec(rec, du);
    kcbs_inspect(rec, 728, &in);
    CHECK(in.usable && in.phase == 3);
    make_du(du, 1, 0);
    make_rec(rec, du);
    damage(rec, 0);
    kcbs_inspect(rec, 728, &in);
    CHECK(in.usable && !in.has_phase && in.pkt_ok == 0x0E);
    CHECK(in.reject == KCBS_REJ_NONE);
}

static void test_reject_reasons(void)
{
    /* SPEC 4.2: why a record is unusable; a header anomaly takes precedence over a bad unit CRC */
    uint8_t du[716], rec[728], dup[716];
    kcbs_rec_info in;
    kcbs_pool pool;
    kcbs_source src;
    make_du(du, 0, 5);
    memcpy(dup, du, 716);
    dup[3] ^= 1;                                     /* unit CRC wrong */
    make_rec(rec, dup);
    kcbs_inspect(rec, 728, &in);
    CHECK(!in.usable && in.reject == KCBS_REJ_DU_CRC);
    rec[182 * 2] = 0x55;
    put_crc(rec + 364);
    kcbs_inspect(rec, 728, &in);
    CHECK(!in.usable && in.reject == KCBS_REJ_HEADER);
    kcbs_inspect(rec, 100, &in);
    CHECK(!in.usable && in.reject == KCBS_REJ_NONE);   /* another length: unusable, not a rejection */
    kcbs_inspect(rec, 728, &in);
    kcbs_pool_init(&pool);
    kcbs_source_init(&src, &pool);
    make_rec(rec, dup);
    push(&src, rec, 728);                            /* du crc */
    push(&src, rec, 728);                            /* du crc */
    damage(rec, 0);                                  /* packet 0 now fails its CRC: usable, not a rejection */
    push(&src, rec, 728);
    push(&src, rec, 100);
    make_rec(rec, du);
    push(&src, rec, 728);                            /* clean */
    make_rec(rec, du);
    rec[182 * 3] = 0x55;
    put_crc(rec + 546);
    push(&src, rec, 728);                            /* header */
    CHECK(src.stats.records == 6 && src.stats.rejected_du_crc == 2 && src.stats.rejected_header == 1);
    CHECK(src.stats.records_unusable == 4);          /* 2 du-crc + the 100-octet record + 1 header */
    kcbs_pool_free(&pool);
}

static void test_runs_and_pool(void)
{
    uint8_t du[3][716], rec[3][728], r0b[728];
    kcbs_pool pool;
    kcbs_source src;
    kcbs_pool_summary sum;
    unsigned ph;

    /* 0/1/2 intact (rule B): three units, one baseline group */
    kcbs_pool_init(&pool);
    kcbs_source_init(&src, &pool);
    for (ph = 0; ph < 3; ph++) { make_du(du[ph], ph, 500); make_rec(rec[ph], du[ph]); }
    for (ph = 0; ph < 3; ph++) CHECK(push(&src, rec[ph], 728) == KCBS_OK);
    CHECK(kcbs_pool_finish(&pool, &sum) == KCBS_OK);
    CHECK(sum.units == 3 && sum.complete_groups == 1 && sum.baseline_groups == 1 && sum.extra_groups == 0);
    CHECK(src.stats.records_assigned == 3);
    kcbs_pool_free(&pool);

    /* 1/2 alone: nothing */
    kcbs_pool_init(&pool);
    kcbs_source_init(&src, &pool);
    push(&src, rec[1], 728);
    push(&src, rec[2], 728);
    kcbs_pool_finish(&pool, &sum);
    CHECK(sum.units == 0 && pool.n == 0);
    kcbs_pool_free(&pool);

    /* rule C: 0(1001) 1(1000) 2(1000) 0'(1001, counter+1): phases 1, 2 are assigned from packet 0 only */
    {
        uint8_t duN[716], recN[728], a[728], b[728], c[728], d[728];
        kcbs_pool_init(&pool);
        kcbs_source_init(&src, &pool);
        make_du(du[0], 0, 900);  make_rec(a, du[0]);  damage(a, 1); damage(a, 2);
        make_du(du[1], 1, 0);    make_rec(b, du[1]);  damage(b, 1); damage(b, 2); damage(b, 3);
        make_du(du[2], 2, 0);    make_rec(c, du[2]);  damage(c, 1); damage(c, 2); damage(c, 3);
        make_du(duN, 0, 901);    make_rec(d, duN);    damage(d, 1); damage(d, 2);
        (void)recN;
        push(&src, a, 728); push(&src, b, 728); push(&src, c, 728); push(&src, d, 728);
        kcbs_pool_finish(&pool, &sum);
        CHECK(pool.n == 4 && sum.units == 0 && sum.rows == 4);
        CHECK(pool_state(&pool, 900, 1) == KCBS_ST_PARTIAL && pool_state(&pool, 900, 2) == KCBS_ST_PARTIAL);
        CHECK(pool_state(&pool, 901, 0) == KCBS_ST_PARTIAL);
        CHECK(src.stats.records_assigned == 4);
        kcbs_pool_free(&pool);

        /* the second counter must be exactly the first + 1 (mod 2^32) */
        kcbs_pool_init(&pool);
        kcbs_source_init(&src, &pool);
        make_du(duN, 0, 902);  make_rec(d, duN);  damage(d, 1); damage(d, 2);
        push(&src, a, 728); push(&src, b, 728); push(&src, c, 728); push(&src, d, 728);
        kcbs_pool_finish(&pool, &sum);
        CHECK(pool.n == 2);                          /* only the two standalone phase-0 records */
        kcbs_pool_free(&pool);

        kcbs_pool_init(&pool);
        kcbs_source_init(&src, &pool);
        make_du(du[0], 0, 0xFFFFFFFFu);  make_rec(a, du[0]);  damage(a, 1); damage(a, 2);
        make_du(duN, 0, 0);              make_rec(d, duN);    damage(d, 1); damage(d, 2);
        push(&src, a, 728); push(&src, b, 728); push(&src, c, 728); push(&src, d, 728);
        kcbs_pool_finish(&pool, &sum);
        CHECK(pool.n == 4);                          /* wrap-around counts as +1 */
        CHECK(pool_state(&pool, 0xFFFFFFFFu, 1) == KCBS_ST_PARTIAL);
        kcbs_pool_free(&pool);
    }

    /* a conflict: the same coordinate observed with a different CRC-good packet quarantines it */
    kcbs_pool_init(&pool);
    kcbs_source_init(&src, &pool);
    make_du(du[0], 0, 77);  make_rec(rec[0], du[0]);
    memcpy(r0b, rec[0], 728);
    r0b[182 * 1 + 20] ^= 0x01;
    put_crc(r0b + 182);                              /* a CRC-good packet 1 that differs */
    {
        kcbs_source other;
        kcbs_source_init(&other, &pool);
        push(&src, rec[0], 728);
        push(&other, r0b, 728);                      /* r0b: unit CRC now wrong, so unusable: no conflict */
        kcbs_pool_finish(&pool, &sum);
        CHECK(sum.units == 1 && sum.quarantined == 0);
        kcbs_pool_free(&pool);

        kcbs_pool_init(&pool);
        kcbs_source_init(&src, &pool);
        kcbs_source_init(&other, &pool);
        memcpy(r0b, rec[0], 728);
        damage(r0b, 2);                              /* packet 2 bad so the record is not 'intact' ... */
        r0b[182 * 1 + 20] ^= 0x01;
        put_crc(r0b + 182);                          /* ... and packet 1 differs but is CRC-good */
        push(&src, rec[0], 728);
        push(&other, r0b, 728);
        kcbs_pool_finish(&pool, &sum);
        CHECK(sum.quarantined == 1 && sum.units == 0 && pool_state(&pool, 77, 0) == KCBS_ST_QUARANTINED);
    }
    kcbs_pool_free(&pool);
}

static void test_merge_and_words(void)
{
    uint8_t du[3][716], dx[716], out[3][716];
    kcbs_merge m;
    unsigned ph, i;
    uint8_t words[60][33], mode[20], payload[20][32];

    kcbs_merge_init(&m);
    for (ph = 0; ph < 3; ph++)
        make_du(du[ph], ph, 40);
    kcbs_merge_begin_source(&m);
    for (ph = 0; ph < 3; ph++) CHECK(kcbs_merge_add(&m, 40, ph, du[ph]) == KCBS_OK);
    memcpy(dx, du[1], 716);
    dx[5] ^= 1;
    CHECK(kcbs_merge_add(&m, 40, 1, dx) == KCBS_OK);   /* same input: first copy wins, no conflict */
    kcbs_merge_begin_source(&m);
    CHECK(kcbs_merge_add(&m, 40, 0, du[0]) == KCBS_OK);   /* identical copy: fine */
    CHECK(kcbs_merge_add(&m, 40, 1, dx) == KCBS_OK);      /* differing copy: conflict */
    CHECK(kcbs_merge_add(&m, 41, 0, du[0]) == KCBS_OK);
    CHECK(kcbs_merge_finish(&m) == KCBS_OK);
    CHECK(m.conflicts == 1 && m.n == 3);                  /* (40,1) dropped; (40,0), (40,2), (41,0) kept */
    CHECK(kcbs_merge_complete_groups(&m) == 0);
    CHECK(!kcbs_merge_group(&m, 40, out));
    kcbs_merge_free(&m);

    /* word extraction layout (SPEC 7): payload of role r, cycle c starts at {7,40,73,106}[r] + 131 c */
    for (ph = 0; ph < 3; ph++)
        for (i = 0; i < 716; i++)
            du[ph][i] = (uint8_t)(i + 37 * ph);
    kcbs_extract_words((const uint8_t (*)[716])du, words);
    {
        unsigned c, r;
        static const unsigned start[4] = { 7, 40, 73, 106 };
        for (ph = 0; ph < 3; ph++)
            for (c = 0; c < 5; c++)
                for (r = 0; r < 4; r++) {
                    unsigned w = ph * 20 + 4 * c + r, b = start[r] + 131 * c, k;
                    unsigned mpos = r == 0 ? 2 + c : b - 1;
                    CHECK(words[w][0] == du[ph][mpos]);
                    for (k = 0; k < 32; k++)
                        CHECK(words[w][1 + k] == du[ph][b + k]);
                }
    }
    kcbs_extract_unit_words(du[0], mode, payload);
    CHECK(mode[0] == du[0][2] && mode[1] == du[0][39] && mode[2] == du[0][72] && mode[3] == du[0][105]);
    CHECK(mode[4] == du[0][3] && mode[19] == du[0][105 + 131 * 4]);
    CHECK(payload[19][31] == du[0][106 + 131 * 4 + 31]);
}

static void test_merge_dropped_list(void)
{
    /* SPEC 6.2: the coordinates the merge drops are kept, sorted, not only counted */
    uint8_t a[716], b[716], c[716], keep[716], out[3][716];
    kcbs_merge m;
    unsigned i;
    make_du(a, 0, 50);
    make_du(b, 0, 50);
    make_du(c, 1, 0);
    make_du(keep, 2, 0);
    kcbs_merge_init(&m);
    kcbs_merge_begin_source(&m);
    CHECK(kcbs_merge_add(&m, 50, 2, a) == KCBS_OK);      /* (50,2) is found first, (40,1) second: the list must sort */
    CHECK(kcbs_merge_add(&m, 40, 1, a) == KCBS_OK);
    CHECK(kcbs_merge_add(&m, 60, 0, keep) == KCBS_OK);
    kcbs_merge_begin_source(&m);
    CHECK(kcbs_merge_add(&m, 50, 2, b) == KCBS_OK);
    CHECK(kcbs_merge_add(&m, 40, 1, c) == KCBS_OK);
    kcbs_merge_begin_source(&m);
    CHECK(kcbs_merge_add(&m, 40, 1, a) == KCBS_OK);      /* a third opinion on a coordinate already flagged */
    CHECK(kcbs_merge_finish(&m) == KCBS_OK);
    CHECK(m.conflicts == 2 && m.n == 1 && m.dropped != NULL);
    CHECK(m.dropped[0].counter == 40 && m.dropped[0].phase == 1);
    CHECK(m.dropped[1].counter == 50 && m.dropped[1].phase == 2);
    CHECK(m.u[0].counter == 60 && m.u[0].phase == 0);
    CHECK(kcbs_merge_finish(&m) == KCBS_OK);              /* a second call changes nothing */
    CHECK(m.conflicts == 2 && m.n == 1 && m.dropped[0].counter == 40 && m.dropped[1].counter == 50);
    kcbs_merge_free(&m);
    CHECK(m.dropped == NULL && m.conflicts == 0);

    /* every unit dropped: the index must not keep pointing at them */
    kcbs_merge_init(&m);
    kcbs_merge_begin_source(&m);
    for (i = 0; i < 3; i++)
        CHECK(kcbs_merge_add(&m, 70, i, a) == KCBS_OK);
    kcbs_merge_begin_source(&m);
    for (i = 0; i < 3; i++)
        CHECK(kcbs_merge_add(&m, 70, i, b) == KCBS_OK);
    CHECK(kcbs_merge_finish(&m) == KCBS_OK);
    CHECK(m.n == 0 && m.conflicts == 3 && m.dropped[0].counter == 70 && m.dropped[2].phase == 2);
    CHECK(kcbs_merge_complete_groups(&m) == 0 && !kcbs_merge_group(&m, 70, out));
    kcbs_merge_free(&m);

    /* no conflicts at all: no list, no failure */
    kcbs_merge_init(&m);
    kcbs_merge_begin_source(&m);
    CHECK(kcbs_merge_add(&m, 80, 0, a) == KCBS_OK);
    CHECK(kcbs_merge_finish(&m) == KCBS_OK);
    CHECK(m.conflicts == 0 && m.dropped == NULL && m.n == 1);
    kcbs_merge_free(&m);
}

static void test_pool_mark_quarantined(void)
{
    uint8_t du[716], rec[728];
    kcbs_pool pool;
    kcbs_source src;
    kcbs_pool_summary sum;
    kcbs_pool_init(&pool);
    CHECK(kcbs_pool_mark_quarantined(&pool, 7, 1) == KCBS_OK);   /* creates an empty, withheld entry */
    CHECK(kcbs_pool_mark_quarantined(&pool, 7, 3) == KCBS_EINVAL);
    make_du(du, 0, 8);
    make_rec(rec, du);
    kcbs_source_init(&src, &pool);
    push(&src, rec, 728);                                    /* (8,0) arrives, then is withheld by the caller */
    CHECK(kcbs_pool_mark_quarantined(&pool, 8, 0) == KCBS_OK);
    CHECK(kcbs_pool_mark_baseline(&pool, 9) == KCBS_OK);     /* an empty baseline entry: counted, never a row */
    CHECK(kcbs_pool_finish(&pool, &sum) == KCBS_OK);
    CHECK(pool_state(&pool, 7, 1) == KCBS_ST_QUARANTINED && pool_state(&pool, 8, 0) == KCBS_ST_QUARANTINED);
    CHECK(sum.quarantined == 2 && sum.units == 0 && sum.rows == 0);
    CHECK(sum.baseline_groups == 1 && sum.baseline_missing == 1 && sum.complete_groups == 0);
    CHECK(kcbs_kct_size(&pool, &sum) == 64 + 2 * 8 + 4);
    kcbs_pool_free(&pool);
}

static void test_kct(void)
{
    uint8_t du[716], rec[728], *blob;
    kcbs_pool pool;
    kcbs_source src;
    kcbs_pool_summary sum;
    size_t need, got;
    make_du(du, 0, 9);
    make_rec(rec, du);
    kcbs_pool_init(&pool);
    kcbs_source_init(&src, &pool);
    push(&src, rec, 728);
    kcbs_pool_finish(&pool, &sum);
    need = kcbs_kct_size(&pool, &sum);
    CHECK(need == 64 + 2 * 724);                     /* one unit + one packet row */
    blob = (uint8_t *)malloc(need);
    got = kcbs_kct_write(&pool, &sum, &src.stats, 1, blob, need);
    CHECK(got == need && memcmp(blob, "KCT1", 4) == 0 && blob[8] == 1 && blob[12] == 1);
    CHECK(kcbs_kct_write(&pool, &sum, &src.stats, 1, blob, need - 1) == 0);
    CHECK(blob[64 + 4] == 0 && memcmp(blob + 64 + 8, du, 716) == 0);
    free(blob);
    kcbs_pool_free(&pool);
}

static void test_growth(void)
{
    /* many coordinates: forces the pool to grow several times; all must survive */
    kcbs_pool pool;
    kcbs_source src;
    kcbs_pool_summary sum;
    uint8_t du[716], rec[728];
    uint32_t c;
    kcbs_pool_init(&pool);
    kcbs_source_init(&src, &pool);
    for (c = 0; c < 3000; c++) {
        make_du(du, 0, c * 7u);
        make_rec(rec, du);
        CHECK(push(&src, rec, 728) == KCBS_OK);
    }
    CHECK(kcbs_pool_finish(&pool, &sum) == KCBS_OK);
    CHECK(sum.units == 3000 && pool.n == 3000);
    CHECK(pool.e[0].counter == 0 && pool.e[2999].counter == 2999u * 7u);
    kcbs_pool_free(&pool);
}

int main(void)
{
    test_crc();
    test_inspect();
    test_reject_reasons();
    test_runs_and_pool();
    test_merge_and_words();
    test_merge_dropped_list();
    test_pool_mark_quarantined();
    test_kct();
    test_growth();
    printf("test_core_c: %d checks, %d failures\n", checks, failures);
    return failures ? 1 : 0;
}
