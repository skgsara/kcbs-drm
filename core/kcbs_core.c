/* SPDX-License-Identifier: GPL-3.0-only
 *
 * kcbs_core.c -- KCBS-2 L1 core. Clean-room, derived from core/SPEC.md.
 * See kcbs_core.h for the interface and core/PROVENANCE.md for provenance.
 */
#include "kcbs_core.h"

#include <stdlib.h>
#include <string.h>

/* ------------------------------------------------------------------ CRC */

static const uint16_t crc_table[256] = {
    0x0000, 0x1021, 0x2042, 0x3063, 0x4084, 0x50A5, 0x60C6, 0x70E7,
    0x8108, 0x9129, 0xA14A, 0xB16B, 0xC18C, 0xD1AD, 0xE1CE, 0xF1EF,
    0x1231, 0x0210, 0x3273, 0x2252, 0x52B5, 0x4294, 0x72F7, 0x62D6,
    0x9339, 0x8318, 0xB37B, 0xA35A, 0xD3BD, 0xC39C, 0xF3FF, 0xE3DE,
    0x2462, 0x3443, 0x0420, 0x1401, 0x64E6, 0x74C7, 0x44A4, 0x5485,
    0xA56A, 0xB54B, 0x8528, 0x9509, 0xE5EE, 0xF5CF, 0xC5AC, 0xD58D,
    0x3653, 0x2672, 0x1611, 0x0630, 0x76D7, 0x66F6, 0x5695, 0x46B4,
    0xB75B, 0xA77A, 0x9719, 0x8738, 0xF7DF, 0xE7FE, 0xD79D, 0xC7BC,
    0x48C4, 0x58E5, 0x6886, 0x78A7, 0x0840, 0x1861, 0x2802, 0x3823,
    0xC9CC, 0xD9ED, 0xE98E, 0xF9AF, 0x8948, 0x9969, 0xA90A, 0xB92B,
    0x5AF5, 0x4AD4, 0x7AB7, 0x6A96, 0x1A71, 0x0A50, 0x3A33, 0x2A12,
    0xDBFD, 0xCBDC, 0xFBBF, 0xEB9E, 0x9B79, 0x8B58, 0xBB3B, 0xAB1A,
    0x6CA6, 0x7C87, 0x4CE4, 0x5CC5, 0x2C22, 0x3C03, 0x0C60, 0x1C41,
    0xEDAE, 0xFD8F, 0xCDEC, 0xDDCD, 0xAD2A, 0xBD0B, 0x8D68, 0x9D49,
    0x7E97, 0x6EB6, 0x5ED5, 0x4EF4, 0x3E13, 0x2E32, 0x1E51, 0x0E70,
    0xFF9F, 0xEFBE, 0xDFDD, 0xCFFC, 0xBF1B, 0xAF3A, 0x9F59, 0x8F78,
    0x9188, 0x81A9, 0xB1CA, 0xA1EB, 0xD10C, 0xC12D, 0xF14E, 0xE16F,
    0x1080, 0x00A1, 0x30C2, 0x20E3, 0x5004, 0x4025, 0x7046, 0x6067,
    0x83B9, 0x9398, 0xA3FB, 0xB3DA, 0xC33D, 0xD31C, 0xE37F, 0xF35E,
    0x02B1, 0x1290, 0x22F3, 0x32D2, 0x4235, 0x5214, 0x6277, 0x7256,
    0xB5EA, 0xA5CB, 0x95A8, 0x8589, 0xF56E, 0xE54F, 0xD52C, 0xC50D,
    0x34E2, 0x24C3, 0x14A0, 0x0481, 0x7466, 0x6447, 0x5424, 0x4405,
    0xA7DB, 0xB7FA, 0x8799, 0x97B8, 0xE75F, 0xF77E, 0xC71D, 0xD73C,
    0x26D3, 0x36F2, 0x0691, 0x16B0, 0x6657, 0x7676, 0x4615, 0x5634,
    0xD94C, 0xC96D, 0xF90E, 0xE92F, 0x99C8, 0x89E9, 0xB98A, 0xA9AB,
    0x5844, 0x4865, 0x7806, 0x6827, 0x18C0, 0x08E1, 0x3882, 0x28A3,
    0xCB7D, 0xDB5C, 0xEB3F, 0xFB1E, 0x8BF9, 0x9BD8, 0xABBB, 0xBB9A,
    0x4A75, 0x5A54, 0x6A37, 0x7A16, 0x0AF1, 0x1AD0, 0x2AB3, 0x3A92,
    0xFD2E, 0xED0F, 0xDD6C, 0xCD4D, 0xBDAA, 0xAD8B, 0x9DE8, 0x8DC9,
    0x7C26, 0x6C07, 0x5C64, 0x4C45, 0x3CA2, 0x2C83, 0x1CE0, 0x0CC1,
    0xEF1F, 0xFF3E, 0xCF5D, 0xDF7C, 0xAF9B, 0xBFBA, 0x8FD9, 0x9FF8,
    0x6E17, 0x7E36, 0x4E55, 0x5E74, 0x2E93, 0x3EB2, 0x0ED1, 0x1EF0,
};

uint16_t kcbs_crc16(const uint8_t *p, size_t n)
{
    uint16_t crc = 0xFFFFu;
    size_t i;
    for (i = 0; i < n; i++)
        crc = (uint16_t)((crc << 8) ^ crc_table[(uint8_t)((crc >> 8) ^ p[i])]);
    return (uint16_t)(crc ^ 0xFFFFu);
}

int kcbs_packet_crc_ok(const uint8_t pkt[KCBS_PKT_LEN])
{
    uint16_t want = (uint16_t)((pkt[180] << 8) | pkt[181]);
    return kcbs_crc16(pkt, 180) == want;
}

int kcbs_du_crc_ok(const uint8_t du[KCBS_DU_LEN])
{
    uint16_t want = (uint16_t)((du[714] << 8) | du[715]);
    return kcbs_crc16(du, 714) == want;
}

const uint8_t kcbs_packet_header[KCBS_PKTS] = { 0x80, 0x01, 0x02, 0x43 };

/* ------------------------------------------------------- record inspection */

void kcbs_inspect(const uint8_t *rec, size_t len, kcbs_rec_info *out)
{
    unsigned k;
    uint8_t du1 = 0;
    int header_anomaly = 0;
    uint8_t ok = 0;

    memset(out, 0, sizeof *out);
    if (len != KCBS_REC_LEN)
        return;                         /* usable = 0 */

    for (k = 0; k < KCBS_PKTS; k++) {
        const uint8_t *pk = rec + k * KCBS_PKT_LEN;
        if (kcbs_packet_crc_ok(pk)) {
            ok = (uint8_t)(ok | (1u << k));
            if (pk[0] != kcbs_packet_header[k])
                header_anomaly = 1;
        }
    }
    out->pkt_ok = ok;
    if (header_anomaly) {
        out->reject = KCBS_REJ_HEADER;
        return;                         /* a good packet in the wrong header position */
    }

    if (ok == 0x0F) {                   /* all four good: the unit CRC must hold as well */
        uint8_t du[KCBS_DU_LEN];
        for (k = 0; k < KCBS_PKTS; k++)
            memcpy(du + k * KCBS_PKT_BODY, rec + k * KCBS_PKT_LEN + 1, KCBS_PKT_BODY);
        if (!kcbs_du_crc_ok(du)) {
            out->reject = KCBS_REJ_DU_CRC;
            return;
        }
        out->intact = 1;
    }
    out->usable = 1;

    if (ok & 1u) {
        du1 = rec[1 + 1];               /* packet 0 body octet 1 = du[1] */
        out->has_phase = 1;
        out->phase = (uint8_t)(du1 >> 4);
    }
    if (ok & 8u) {
        /* du[664..667] lies in packet 3 (du[537..715]) at body offsets 127..130 */
        const uint8_t *b = rec + 3 * KCBS_PKT_LEN + 1 + (KCBS_COUNTER_OFF - 3 * KCBS_PKT_BODY);
        out->has_counter = 1;
        out->counter = ((uint32_t)b[0] << 24) | ((uint32_t)b[1] << 16) | ((uint32_t)b[2] << 8) | b[3];
    }
}

/* ------------------------------------------------------------- hash index */

static uint64_t key_of(uint32_t counter, unsigned phase)
{
    return (uint64_t)counter * 4u + phase;
}

static size_t hash_slot(uint64_t key, size_t slot_cap)
{
    key *= 0x9E3779B97F4A7C15ull;
    return (size_t)(key >> 20) & (slot_cap - 1);
}

/* ----------------------------------------------------------------- pool */

void kcbs_pool_init(kcbs_pool *p)
{
    memset(p, 0, sizeof *p);
}

void kcbs_pool_free(kcbs_pool *p)
{
    free(p->e);
    free(p->slot);
    memset(p, 0, sizeof *p);
}

static int pool_rebuild_index(kcbs_pool *p, size_t want_entries)
{
    size_t cap = 64, i;
    uint32_t *slot;
    while (cap < want_entries * 2 + 2)
        cap *= 2;
    slot = (uint32_t *)calloc(cap, sizeof *slot);
    if (!slot)
        return KCBS_ENOMEM;
    for (i = 0; i < p->n; i++) {
        size_t h = hash_slot(key_of(p->e[i].counter, p->e[i].phase), cap);
        while (slot[h])
            h = (h + 1) & (cap - 1);
        slot[h] = (uint32_t)(i + 1);
    }
    free(p->slot);
    p->slot = slot;
    p->slot_cap = cap;
    return KCBS_OK;
}

int kcbs_pool_reserve(kcbs_pool *p, size_t entries)
{
    if (entries > p->cap) {
        kcbs_entry *ne;
        if (entries > 0x7FFFFFFEu / 2u)
            return KCBS_ENOMEM;
        ne = (kcbs_entry *)realloc(p->e, entries * sizeof *ne);
        if (!ne)
            return KCBS_ENOMEM;
        p->e = ne;
        p->cap = entries;
    }
    if (p->slot_cap < entries * 2 + 2)
        return pool_rebuild_index(p, entries);
    return KCBS_OK;
}

static kcbs_entry *pool_find(const kcbs_pool *p, uint32_t counter, unsigned phase)
{
    size_t h;
    if (!p->slot_cap)
        return NULL;
    h = hash_slot(key_of(counter, phase), p->slot_cap);
    while (p->slot[h]) {
        kcbs_entry *e = &p->e[p->slot[h] - 1];
        if (e->counter == counter && e->phase == phase)
            return e;
        h = (h + 1) & (p->slot_cap - 1);
    }
    return NULL;
}

static kcbs_entry *pool_get(kcbs_pool *p, uint32_t counter, unsigned phase, int *err)
{
    kcbs_entry *e = pool_find(p, counter, phase);
    size_t h;
    if (e)
        return e;
    if (p->n + 1 > p->cap || p->slot_cap < (p->n + 1) * 2 + 2) {
        size_t want = p->cap ? p->cap * 2 : 256;
        if (want < p->n + 1)
            want = p->n + 1;
        if (kcbs_pool_reserve(p, want) != KCBS_OK) {
            *err = KCBS_ENOMEM;
            return NULL;
        }
    }
    e = &p->e[p->n];
    memset(e, 0, sizeof *e);
    e->counter = counter;
    e->phase = (uint8_t)phase;
    p->n++;
    h = hash_slot(key_of(counter, phase), p->slot_cap);
    while (p->slot[h])
        h = (h + 1) & (p->slot_cap - 1);
    p->slot[h] = (uint32_t)p->n;
    return e;
}

int kcbs_pool_add_packet(kcbs_pool *p, uint32_t counter, unsigned phase, unsigned q,
                         const uint8_t body[KCBS_PKT_BODY])
{
    int err = KCBS_OK;
    kcbs_entry *e;
    if (phase >= KCBS_PHASES || q >= KCBS_PKTS)
        return KCBS_EINVAL;
    e = pool_get(p, counter, phase, &err);
    if (!e)
        return err;
    if (e->flags & KCBS_E_QUARANTINED)
        return KCBS_OK;
    if (e->got & (1u << q)) {
        if (memcmp(e->pkt[q], body, KCBS_PKT_BODY) != 0)
            e->flags = (uint8_t)(e->flags | KCBS_E_QUARANTINED);   /* two distinct good copies */
        return KCBS_OK;
    }
    memcpy(e->pkt[q], body, KCBS_PKT_BODY);
    e->got = (uint8_t)(e->got | (1u << q));
    return KCBS_OK;
}

int kcbs_pool_mark_baseline(kcbs_pool *p, uint32_t counter)
{
    int err = KCBS_OK;
    kcbs_entry *e = pool_get(p, counter, 0, &err);
    if (!e)
        return err;
    e->flags = (uint8_t)(e->flags | KCBS_E_BASELINE);
    return KCBS_OK;
}

int kcbs_pool_mark_quarantined(kcbs_pool *p, uint32_t counter, unsigned phase)
{
    int err = KCBS_OK;
    kcbs_entry *e;
    if (phase >= KCBS_PHASES)
        return KCBS_EINVAL;
    e = pool_get(p, counter, phase, &err);
    if (!e)
        return err;
    e->flags = (uint8_t)(e->flags | KCBS_E_QUARANTINED);
    return KCBS_OK;
}

void kcbs_entry_du(const kcbs_entry *e, uint8_t du[KCBS_DU_LEN])
{
    unsigned q;
    for (q = 0; q < KCBS_PKTS; q++)
        memcpy(du + q * KCBS_PKT_BODY, e->pkt[q], KCBS_PKT_BODY);
}

static int entry_cmp(const void *a, const void *b)
{
    const kcbs_entry *x = (const kcbs_entry *)a, *y = (const kcbs_entry *)b;
    if (x->counter != y->counter)
        return x->counter < y->counter ? -1 : 1;
    return (int)x->phase - (int)y->phase;
}

/* entry i is phase 0 of a group whose three phases are all assembled units */
static int group_complete_at(const kcbs_pool *p, size_t i)
{
    return i + 2 < p->n && p->e[i].phase == 0 && p->e[i].state == KCBS_ST_UNIT &&
           p->e[i + 1].counter == p->e[i].counter && p->e[i + 1].phase == 1 &&
           p->e[i + 1].state == KCBS_ST_UNIT &&
           p->e[i + 2].counter == p->e[i].counter && p->e[i + 2].phase == 2 &&
           p->e[i + 2].state == KCBS_ST_UNIT;
}

int kcbs_pool_finish(kcbs_pool *p, kcbs_pool_summary *sum)
{
    size_t i;
    kcbs_pool_summary s;
    memset(&s, 0, sizeof s);

    if (p->n > 1)
        qsort(p->e, p->n, sizeof *p->e, entry_cmp);
    for (i = 0; i < p->n; i++) {
        kcbs_entry *e = &p->e[i];
        if (e->flags & KCBS_E_QUARANTINED) {
            e->state = KCBS_ST_QUARANTINED;
            s.quarantined++;
        } else if (e->got == 0x0F) {
            uint8_t du[KCBS_DU_LEN];
            kcbs_entry_du(e, du);
            if (kcbs_du_crc_ok(du)) {
                e->state = KCBS_ST_UNIT;
                s.units++;
                s.rows++;
            } else {
                e->state = KCBS_ST_CRCFAIL;
                s.reassembly_failures++;
            }
        } else {
            e->state = KCBS_ST_PARTIAL;
            if (e->got)
                s.rows++;               /* an entry with no good packet cannot occur; guard anyway */
        }
    }
    for (i = 0; i < p->n; i++) {
        const kcbs_entry *e = &p->e[i];
        int complete = group_complete_at(p, i);
        if (complete)
            s.complete_groups++;
        if (e->phase == 0 && (e->flags & KCBS_E_BASELINE)) {
            s.baseline_groups++;
            if (!complete)
                s.baseline_missing++;
        } else if (complete) {
            s.extra_groups++;
        }
    }
    if (p->n && pool_rebuild_index(p, p->n) != KCBS_OK)
        return KCBS_ENOMEM;
    if (sum)
        *sum = s;
    return KCBS_OK;
}

/* --------------------------------------------------------- salvage source */

void kcbs_source_init(kcbs_source *s, kcbs_pool *pool)
{
    memset(s, 0, sizeof *s);
    s->pool = pool;
}

static kcbs_slot *slot_back(kcbs_source *s, unsigned back)
{
    /* back = 0 is the record just pushed */
    return &s->ring[(s->n - 1 - back) & 3u];
}

static int assign_slot(kcbs_source *s, kcbs_slot *sl, uint32_t counter, unsigned phase)
{
    unsigned q;
    for (q = 0; q < KCBS_PKTS; q++) {
        if (sl->info.pkt_ok & (1u << q)) {
            int rc = kcbs_pool_add_packet(s->pool, counter, phase, q,
                                          sl->rec + q * KCBS_PKT_LEN + 1);
            if (rc != KCBS_OK)
                return rc;
        }
    }
    if (!sl->assigned) {
        sl->assigned = 1;
        s->stats.records_assigned++;
    }
    return KCBS_OK;
}

int kcbs_source_push(kcbs_source *s, const uint8_t *rec, size_t len)
{
    kcbs_slot *cur = &s->ring[s->n & 3u];
    int rc;
    unsigned k;

    memset(&cur->info, 0, sizeof cur->info);
    cur->assigned = 0;
    if (len == KCBS_REC_LEN) {
        memcpy(cur->rec, rec, KCBS_REC_LEN);
        kcbs_inspect(cur->rec, len, &cur->info);
        for (k = 0; k < KCBS_PKTS; k++)
            s->stats.packets_good += (cur->info.pkt_ok >> k) & 1u;
    } else {
        kcbs_inspect(rec, len, &cur->info);
    }
    s->n++;
    s->stats.records++;
    if (!cur->info.usable)
        s->stats.records_unusable++;
    if (cur->info.reject == KCBS_REJ_HEADER)
        s->stats.rejected_header++;
    else if (cur->info.reject == KCBS_REJ_DU_CRC)
        s->stats.rejected_du_crc++;

    /* (a) a usable phase-0 record with its phase and counter packets */
    if (cur->info.usable && cur->info.has_phase && cur->info.phase == 0 && cur->info.has_counter) {
        rc = assign_slot(s, cur, cur->info.counter, 0);
        if (rc != KCBS_OK)
            return rc;
    }

    /* (b) three consecutive intact records with phases 0, 1, 2 */
    if (s->n >= 3) {
        kcbs_slot *r0 = slot_back(s, 2), *r1 = slot_back(s, 1), *r2 = cur;
        if (r0->info.intact && r1->info.intact && r2->info.intact &&
            r0->info.phase == 0 && r1->info.phase == 1 && r2->info.phase == 2) {
            uint32_t c = r0->info.counter;
            if ((rc = assign_slot(s, r0, c, 0)) != KCBS_OK ||
                (rc = assign_slot(s, r1, c, 1)) != KCBS_OK ||
                (rc = assign_slot(s, r2, c, 2)) != KCBS_OK)
                return rc;
            rc = kcbs_pool_mark_baseline(s->pool, c);
            if (rc != KCBS_OK)
                return rc;
        }
    }

    /* (c) four consecutive usable records, packet 0 good in each, phases 0, 1, 2, 0,
     *     packet 3 good in both phase-0 records, second counter = first counter + 1 */
    if (s->n >= 4) {
        kcbs_slot *r0 = slot_back(s, 3), *r1 = slot_back(s, 2), *r2 = slot_back(s, 1), *r3 = cur;
        if (r0->info.usable && r1->info.usable && r2->info.usable && r3->info.usable &&
            r0->info.has_phase && r1->info.has_phase && r2->info.has_phase && r3->info.has_phase &&
            r0->info.phase == 0 && r1->info.phase == 1 && r2->info.phase == 2 && r3->info.phase == 0 &&
            r0->info.has_counter && r3->info.has_counter &&
            (uint32_t)(r3->info.counter - r0->info.counter) == 1u) {
            uint32_t c = r0->info.counter;
            if ((rc = assign_slot(s, r1, c, 1)) != KCBS_OK ||
                (rc = assign_slot(s, r2, c, 2)) != KCBS_OK)
                return rc;
        }
    }
    return KCBS_OK;
}

/* ------------------------------------------------------------ unit merge */

void kcbs_merge_init(kcbs_merge *m)
{
    memset(m, 0, sizeof *m);
}

void kcbs_merge_free(kcbs_merge *m)
{
    free(m->u);
    free(m->slot);
    free(m->dropped);
    memset(m, 0, sizeof *m);
}

void kcbs_merge_begin_source(kcbs_merge *m)
{
    m->source++;
}

static int merge_rebuild_index(kcbs_merge *m, size_t want)
{
    size_t cap = 64, i;
    uint32_t *slot;
    while (cap < want * 2 + 2)
        cap *= 2;
    slot = (uint32_t *)calloc(cap, sizeof *slot);
    if (!slot)
        return KCBS_ENOMEM;
    for (i = 0; i < m->n; i++) {
        size_t h = hash_slot(key_of(m->u[i].counter, m->u[i].phase), cap);
        while (slot[h])
            h = (h + 1) & (cap - 1);
        slot[h] = (uint32_t)(i + 1);
    }
    free(m->slot);
    m->slot = slot;
    m->slot_cap = cap;
    return KCBS_OK;
}

int kcbs_merge_add(kcbs_merge *m, uint32_t counter, unsigned phase, const uint8_t du[KCBS_DU_LEN])
{
    size_t h;
    kcbs_unit *u;
    if (phase >= KCBS_PHASES || m->source == 0)
        return KCBS_EINVAL;
    if (m->slot_cap) {
        h = hash_slot(key_of(counter, phase), m->slot_cap);
        while (m->slot[h]) {
            u = &m->u[m->slot[h] - 1];
            if (u->counter == counter && u->phase == phase) {
                if (u->last_source == m->source)
                    return KCBS_OK;             /* first copy within an input wins */
                if (memcmp(u->du, du, KCBS_DU_LEN) != 0)
                    u->flags = (uint8_t)(u->flags | 1u);
                u->last_source = m->source;
                return KCBS_OK;
            }
            h = (h + 1) & (m->slot_cap - 1);
        }
    }
    if (m->n + 1 > m->cap || m->slot_cap < (m->n + 1) * 2 + 2) {
        size_t want = m->cap ? m->cap * 2 : 256;
        kcbs_unit *nu = (kcbs_unit *)realloc(m->u, want * sizeof *nu);
        if (!nu)
            return KCBS_ENOMEM;
        m->u = nu;
        m->cap = want;
        if (merge_rebuild_index(m, want) != KCBS_OK)
            return KCBS_ENOMEM;
    }
    u = &m->u[m->n];
    memset(u, 0, sizeof *u);
    u->counter = counter;
    u->phase = (uint8_t)phase;
    u->last_source = m->source;
    memcpy(u->du, du, KCBS_DU_LEN);
    m->n++;
    h = hash_slot(key_of(counter, phase), m->slot_cap);
    while (m->slot[h])
        h = (h + 1) & (m->slot_cap - 1);
    m->slot[h] = (uint32_t)m->n;
    return KCBS_OK;
}

int kcbs_merge_add_pool(kcbs_merge *m, const kcbs_pool *p)
{
    size_t i;
    kcbs_merge_begin_source(m);
    for (i = 0; i < p->n; i++) {
        if (p->e[i].state == KCBS_ST_UNIT) {
            uint8_t du[KCBS_DU_LEN];
            int rc;
            kcbs_entry_du(&p->e[i], du);
            rc = kcbs_merge_add(m, p->e[i].counter, p->e[i].phase, du);
            if (rc != KCBS_OK)
                return rc;
        }
    }
    return KCBS_OK;
}

static int unit_cmp(const void *a, const void *b)
{
    const kcbs_unit *x = (const kcbs_unit *)a, *y = (const kcbs_unit *)b;
    if (x->counter != y->counter)
        return x->counter < y->counter ? -1 : 1;
    return (int)x->phase - (int)y->phase;
}

static int coord_cmp(const void *a, const void *b)
{
    const kcbs_coord *x = (const kcbs_coord *)a, *y = (const kcbs_coord *)b;
    if (x->counter != y->counter)
        return x->counter < y->counter ? -1 : 1;
    return (int)x->phase - (int)y->phase;
}

int kcbs_merge_finish(kcbs_merge *m)
{
    size_t i, w = 0, nd = 0;
    for (i = 0; i < m->n; i++)
        if (m->u[i].flags & 1u)
            nd++;
    if (nd) {                                         /* room for the dropped list first: nothing changes on failure */
        kcbs_coord *d = (kcbs_coord *)realloc(m->dropped, (m->conflicts + nd) * sizeof *d);
        if (!d)
            return KCBS_ENOMEM;
        m->dropped = d;
    }
    for (i = 0; i < m->n; i++) {
        if (m->u[i].flags & 1u) {
            m->dropped[m->conflicts].counter = m->u[i].counter;
            m->dropped[m->conflicts].phase = m->u[i].phase;
            m->conflicts++;
            continue;
        }
        if (w != i)
            m->u[w] = m->u[i];
        w++;
    }
    m->n = w;
    if (m->conflicts > 1)
        qsort(m->dropped, m->conflicts, sizeof *m->dropped, coord_cmp);
    if (m->n > 1)
        qsort(m->u, m->n, sizeof *m->u, unit_cmp);
    /* always rebuilt: with every unit dropped (n == 0) the old index would still point at the
     * dropped entries and kcbs_merge_group() would return them */
    return merge_rebuild_index(m, m->n);
}

static const kcbs_unit *merge_find(const kcbs_merge *m, uint32_t counter, unsigned phase)
{
    size_t h;
    if (!m->slot_cap)
        return NULL;
    h = hash_slot(key_of(counter, phase), m->slot_cap);
    while (m->slot[h]) {
        const kcbs_unit *u = &m->u[m->slot[h] - 1];
        if (u->counter == counter && u->phase == phase)
            return u;
        h = (h + 1) & (m->slot_cap - 1);
    }
    return NULL;
}

size_t kcbs_merge_complete_groups(const kcbs_merge *m)
{
    size_t i, n = 0;
    for (i = 0; i < m->n; i++) {
        if (m->u[i].phase == 0 && merge_find(m, m->u[i].counter, 1) && merge_find(m, m->u[i].counter, 2))
            n++;
    }
    return n;
}

int kcbs_merge_group(const kcbs_merge *m, uint32_t counter, uint8_t du[KCBS_PHASES][KCBS_DU_LEN])
{
    const kcbs_unit *u[3];
    unsigned ph;
    for (ph = 0; ph < KCBS_PHASES; ph++) {
        u[ph] = merge_find(m, counter, ph);
        if (!u[ph])
            return 0;
    }
    for (ph = 0; ph < KCBS_PHASES; ph++)
        memcpy(du[ph], u[ph]->du, KCBS_DU_LEN);
    return 1;
}

/* ------------------------------------------------------ word extraction */

static const unsigned payload_start[4] = { 7u, 40u, 73u, 106u };
#define CYCLE_STRIDE 131u

void kcbs_extract_unit_words(const uint8_t du[KCBS_DU_LEN], uint8_t mode[20], uint8_t payload[20][32])
{
    unsigned c, r;
    for (c = 0; c < 5; c++) {
        for (r = 0; r < 4; r++) {
            unsigned begin = payload_start[r] + CYCLE_STRIDE * c;
            unsigned j = 4 * c + r;
            mode[j] = (r == 0) ? du[2 + c] : du[begin - 1];
            memcpy(payload[j], du + begin, 32);
        }
    }
}

void kcbs_extract_words(const uint8_t du[KCBS_PHASES][KCBS_DU_LEN], uint8_t words[KCBS_WORDS][KCBS_WORD_LEN])
{
    unsigned ph, j;
    for (ph = 0; ph < KCBS_PHASES; ph++) {
        uint8_t mode[20], payload[20][32];
        kcbs_extract_unit_words(du[ph], mode, payload);
        for (j = 0; j < 20; j++) {
            words[ph * 20 + j][0] = mode[j];
            memcpy(&words[ph * 20 + j][1], payload[j], 32);
        }
    }
}

/* ------------------------------------------------------------- KCT1 form */

static void put_u16(uint8_t *o, uint16_t v) { o[0] = (uint8_t)v; o[1] = (uint8_t)(v >> 8); }
static void put_u32(uint8_t *o, uint32_t v)
{
    o[0] = (uint8_t)v; o[1] = (uint8_t)(v >> 8); o[2] = (uint8_t)(v >> 16); o[3] = (uint8_t)(v >> 24);
}
static void put_u64(uint8_t *o, uint64_t v)
{
    put_u32(o, (uint32_t)v);
    put_u32(o + 4, (uint32_t)(v >> 32));
}

size_t kcbs_kct_size(const kcbs_pool *p, const kcbs_pool_summary *sum)
{
    (void)p;
    return KCBS_KCT_HEADER_LEN + (sum->units + sum->rows) * KCBS_KCT_ROW_LEN +
           sum->quarantined * 8u + sum->baseline_missing * 4u;
}

size_t kcbs_kct_write(const kcbs_pool *p, const kcbs_pool_summary *sum, const kcbs_stats *st,
                      uint32_t n_files, uint8_t *out, size_t cap)
{
    size_t need = kcbs_kct_size(p, sum), i, off = KCBS_KCT_HEADER_LEN;
    if (cap < need)
        return 0;
    memset(out, 0, KCBS_KCT_HEADER_LEN);
    memcpy(out, "KCT1", 4);
    put_u16(out + 4, 1);
    put_u16(out + 6, KCBS_KCT_HEADER_LEN);
    put_u32(out + 8, (uint32_t)sum->units);
    put_u32(out + 12, (uint32_t)sum->rows);
    put_u32(out + 16, (uint32_t)sum->quarantined);
    put_u32(out + 20, n_files);
    put_u64(out + 24, st->records);
    put_u64(out + 32, st->records_assigned);
    put_u32(out + 40, (uint32_t)sum->reassembly_failures);
    put_u32(out + 44, (uint32_t)sum->baseline_groups);
    put_u32(out + 48, (uint32_t)sum->complete_groups);
    put_u32(out + 52, (uint32_t)sum->extra_groups);
    put_u32(out + 56, (uint32_t)sum->baseline_missing);

    for (i = 0; i < p->n; i++) {                      /* units */
        const kcbs_entry *e = &p->e[i];
        if (e->state != KCBS_ST_UNIT)
            continue;
        put_u32(out + off, e->counter);
        out[off + 4] = e->phase;
        out[off + 5] = 0;
        put_u16(out + off + 6, 0);
        kcbs_entry_du(e, out + off + 8);
        off += KCBS_KCT_ROW_LEN;
    }
    for (i = 0; i < p->n; i++) {                      /* packet rows */
        const kcbs_entry *e = &p->e[i];
        if (e->state != KCBS_ST_UNIT && !(e->state == KCBS_ST_PARTIAL && e->got))
            continue;
        put_u32(out + off, e->counter);
        out[off + 4] = e->phase;
        out[off + 5] = e->got;
        put_u16(out + off + 6, 0);
        kcbs_entry_du(e, out + off + 8);
        off += KCBS_KCT_ROW_LEN;
    }
    for (i = 0; i < p->n; i++) {                      /* conflicts */
        const kcbs_entry *e = &p->e[i];
        if (e->state != KCBS_ST_QUARANTINED)
            continue;
        put_u32(out + off, e->counter);
        out[off + 4] = e->phase;
        out[off + 5] = out[off + 6] = out[off + 7] = 0;
        off += 8;
    }
    for (i = 0; i < p->n; i++) {                      /* baseline groups that are not complete */
        const kcbs_entry *e = &p->e[i];
        if (e->phase == 0 && (e->flags & KCBS_E_BASELINE) && !group_complete_at(p, i)) {
            put_u32(out + off, e->counter);
            off += 4;
        }
    }
    return off;
}
