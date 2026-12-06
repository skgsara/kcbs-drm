/* SPDX-License-Identifier: GPL-3.0-only
 *
 * kcbs_core.h -- KCBS-2 L1 core: packet salvage, counter/phase assignment, data-unit
 * and group assembly, multi-source merge, 60-word extraction.
 *
 * Clean-room, derived from core/SPEC.md (see core/PROVENANCE.md). Portable C99, no
 * dependencies beyond the C library, no global mutable state. All state lives in the
 * structs below; several independent instances can coexist.
 *
 * Allocation: kcbs_pool and kcbs_merge own heap memory that grows only when a NEW
 * (counter, phase) coordinate is first seen (or kcbs_*_reserve() is called). Pushing
 * a record whose coordinates already exist, inspecting records, assembling units and
 * extracting words never allocate. kcbs_source never allocates.
 *
 * Threading: an instance must not be used from two threads at once.
 */
#ifndef KCBS_CORE_H
#define KCBS_CORE_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define KCBS_CORE_ABI    1

/* ---- fixed sizes (SPEC section 2) ---- */
#define KCBS_PKT_LEN     182u   /* header(1) + body(179) + CRC(2) */
#define KCBS_PKT_BODY    179u
#define KCBS_PKTS        4u     /* packets per MSC record and per data unit */
#define KCBS_REC_LEN     728u   /* 4 * 182 */
#define KCBS_DU_LEN      716u   /* 4 * 179 */
#define KCBS_MAX_REC     1048576u /* largest record length the container reader accepts */
#define KCBS_PHASES      3u
#define KCBS_WORDS       60u    /* EVS words per group (3 phases x 20) */
#define KCBS_WORD_LEN    33u    /* mode octet + 32 payload octets */
#define KCBS_TAIL_OFF    698u   /* text tail du[698:714] */
#define KCBS_TAIL_LEN    16u
#define KCBS_COUNTER_OFF 664u   /* big-endian counter du[664:668], phase 0 only */

/* ---- error codes (negative) ---- */
#define KCBS_OK          0
#define KCBS_ENOMEM      (-1)
#define KCBS_EINVAL      (-2)

/* ---- CRC and per-record inspection ---- */

/* CRC-16: poly 0x1021, init 0xFFFF, no reflection, final XOR 0xFFFF. */
uint16_t kcbs_crc16(const uint8_t *p, size_t n);
/* 1 if the CRC stored big-endian in pkt[180..181] matches pkt[0..179]. */
int kcbs_packet_crc_ok(const uint8_t pkt[KCBS_PKT_LEN]);
/* 1 if the CRC stored big-endian in du[714..715] matches du[0..713]. */
int kcbs_du_crc_ok(const uint8_t du[KCBS_DU_LEN]);

/* Expected header octet of each physical packet position: 80 01 02 43. */
extern const uint8_t kcbs_packet_header[KCBS_PKTS];

/* Why a 728-octet record is unusable (kcbs_rec_info.reject; SPEC 4.2). A header anomaly takes
 * precedence over a bad data-unit CRC. A record of another length is unusable with reject 0. */
#define KCBS_REJ_NONE    0u
#define KCBS_REJ_HEADER  1u /* a CRC-good packet carries an unexpected header octet */
#define KCBS_REJ_DU_CRC  2u /* all four packets good, data-unit CRC bad */

typedef struct kcbs_rec_info {
    uint8_t  pkt_ok;      /* bit k set: packet k has a good CRC */
    uint8_t  usable;      /* 0 = record is unusable (see SPEC 4.2) and breaks every run */
    uint8_t  reject;      /* KCBS_REJ_*: the reason, for a 728-octet unusable record */
    uint8_t  intact;      /* usable, all four packets good and the data-unit CRC good */
    uint8_t  has_phase;   /* packet 0 good: phase below is valid */
    uint8_t  phase;       /* du[1] >> 4 (0..15; only 0, 1, 2 are valid phases) */
    uint8_t  has_counter; /* packet 3 good: counter below is valid (meaningful for phase 0) */
    uint32_t counter;     /* big-endian du[664:668] */
} kcbs_rec_info;

/* Inspect one record of `len` octets. len != 728 yields usable = 0. */
void kcbs_inspect(const uint8_t *rec, size_t len, kcbs_rec_info *out);

/* ---- packet pool: all CRC-good packets, keyed by (counter, phase, packet) ---- */

#define KCBS_E_QUARANTINED 0x01u /* two CRC-good copies disagreed: whole coordinate withheld */
#define KCBS_E_BASELINE    0x02u /* coordinate was assigned by an intact 0/1/2 run (SPEC 4.4, rule B) */

enum { KCBS_ST_PARTIAL = 0, KCBS_ST_UNIT = 1, KCBS_ST_CRCFAIL = 2, KCBS_ST_QUARANTINED = 3 };

typedef struct kcbs_entry {
    uint32_t counter;
    uint8_t  phase;       /* 0..2 */
    uint8_t  got;         /* bit q: a CRC-good copy of packet q is pooled */
    uint8_t  flags;       /* KCBS_E_* */
    uint8_t  state;       /* KCBS_ST_*; valid after kcbs_pool_finish */
    uint8_t  pkt[KCBS_PKTS][KCBS_PKT_BODY]; /* pooled bodies; absent packets are zero */
} kcbs_entry;

typedef struct kcbs_pool {
    kcbs_entry *e;        /* entries; sorted by (counter, phase) after kcbs_pool_finish */
    size_t      n, cap;
    uint32_t   *slot;     /* open-addressing index: 0 empty, else entry index + 1 */
    size_t      slot_cap; /* power of two, or 0 */
} kcbs_pool;

typedef struct kcbs_pool_summary {
    size_t units;              /* assembled units with a good data-unit CRC */
    size_t rows;               /* units + incomplete coordinates (packet rows) */
    size_t quarantined;        /* conflicting coordinates */
    size_t reassembly_failures;/* four pooled packets whose assembled unit fails its CRC */
    size_t complete_groups;    /* counters with units in phases 0, 1 and 2 */
    size_t baseline_groups;    /* counters assigned by an intact 0/1/2 run */
    size_t baseline_missing;   /* baseline counters that are not complete groups at the end */
    size_t extra_groups;       /* complete groups that are not baseline groups */
} kcbs_pool_summary;

void kcbs_pool_init(kcbs_pool *p);
void kcbs_pool_free(kcbs_pool *p);
/* Make room for at least `entries` coordinates so later adds do not allocate. */
int  kcbs_pool_reserve(kcbs_pool *p, size_t entries);
/* Pool one CRC-good packet body (179 octets). phase must be 0..2, q 0..3. */
int  kcbs_pool_add_packet(kcbs_pool *p, uint32_t counter, unsigned phase, unsigned q,
                          const uint8_t body[KCBS_PKT_BODY]);
int  kcbs_pool_mark_baseline(kcbs_pool *p, uint32_t counter);
/* Withhold the coordinate exactly as if two CRC-good copies of one of its packets had
 * disagreed (SPEC 5.2): an empty entry is created if needed, and packets offered to it
 * later are ignored. The unit-merge front end uses this to carry the coordinates the
 * merge dropped into the one KCT1 writer. Returns KCBS_EINVAL for phase > 2. */
int  kcbs_pool_mark_quarantined(kcbs_pool *p, uint32_t counter, unsigned phase);
/* Sort entries by (counter, phase), rebuild the index and set every entry's state. */
int  kcbs_pool_finish(kcbs_pool *p, kcbs_pool_summary *sum);
/* Assemble the 716-octet unit of an entry (state KCBS_ST_UNIT) into du. */
void kcbs_entry_du(const kcbs_entry *e, uint8_t du[KCBS_DU_LEN]);
/* After finish, p->e[0..p->n) is the sorted entry list (state per entry). */

/* ---- per-source salvage state machine ---- */

typedef struct kcbs_stats {
    uint64_t records;          /* records pushed (any length) */
    uint64_t records_assigned; /* records that contributed to at least one coordinate */
    uint64_t records_unusable; /* records with usable == 0 */
    uint64_t rejected_header;  /* of those: KCBS_REJ_HEADER */
    uint64_t rejected_du_crc;  /* of those: KCBS_REJ_DU_CRC */
    uint64_t packets_good;     /* CRC-good packets in 728-octet records */
} kcbs_stats;

typedef struct kcbs_slot {
    kcbs_rec_info info;
    uint8_t       assigned;
    uint8_t       rec[KCBS_REC_LEN];
} kcbs_slot;

typedef struct kcbs_source {
    kcbs_pool *pool;
    uint64_t   n;              /* records pushed so far */
    kcbs_slot  ring[4];        /* the last four records */
    kcbs_stats stats;
} kcbs_source;

/* One source is one ordered record sequence (a dump file or a live stream). Sources
 * sharing a pool pool their CRC-good packets. */
void kcbs_source_init(kcbs_source *s, kcbs_pool *pool);
/* Push the next record. Records of any length are accepted (len != 728 is unusable and
 * breaks runs). Returns KCBS_OK or KCBS_ENOMEM. */
int  kcbs_source_push(kcbs_source *s, const uint8_t *rec, size_t len);

/* ---- unit-level merge of several sources (rule of scripts/merge_transports.py) ---- */

typedef struct kcbs_unit {
    uint32_t counter;
    uint8_t  phase;
    uint8_t  flags;            /* bit0: conflicting copies, dropped by kcbs_merge_finish */
    uint32_t last_source;      /* source that last supplied this coordinate */
    uint8_t  du[KCBS_DU_LEN];
} kcbs_unit;

typedef struct kcbs_coord {
    uint32_t counter;
    uint8_t  phase;
} kcbs_coord;

typedef struct kcbs_merge {
    kcbs_unit *u;
    size_t     n, cap;
    uint32_t  *slot;
    size_t     slot_cap;
    uint32_t   source;         /* current source number (1-based); 0 = none begun */
    size_t     conflicts;      /* coordinates dropped for differing copies (after finish) */
    kcbs_coord *dropped;       /* those coordinates, sorted by (counter, phase); conflicts entries */
} kcbs_merge;

void kcbs_merge_init(kcbs_merge *m);
void kcbs_merge_free(kcbs_merge *m);
/* Start the next input. The first copy of a coordinate within one input wins. */
void kcbs_merge_begin_source(kcbs_merge *m);
/* Add one CRC-checked unit of the current input. The caller guarantees the unit's CRC. */
int  kcbs_merge_add(kcbs_merge *m, uint32_t counter, unsigned phase, const uint8_t du[KCBS_DU_LEN]);
/* Add every KCBS_ST_UNIT entry of a finished pool as one input. */
int  kcbs_merge_add_pool(kcbs_merge *m, const kcbs_pool *p);
/* Drop coordinates whose copies differ, sort by (counter, phase). The dropped coordinates are
 * kept in m->dropped (m->conflicts of them, sorted), so a caller can report which units the
 * merge refused to trust. Call it once, after the last input: adding units afterwards is not
 * supported (a second call with nothing added changes nothing). If the dropped list cannot be
 * allocated nothing is modified. */
int  kcbs_merge_finish(kcbs_merge *m);
/* Number of counters holding units in all three phases (after finish). */
size_t kcbs_merge_complete_groups(const kcbs_merge *m);
/* Copy the three units of `counter` into du[3][716]; 1 if complete, else 0 (after finish). */
int  kcbs_merge_group(const kcbs_merge *m, uint32_t counter, uint8_t du[KCBS_PHASES][KCBS_DU_LEN]);

/* ---- group payload extraction (SPEC section 7) ---- */

/* Words of one data unit: index j = 4*cycle + role, j = 0..19. mode[j] and payload[j][0..31]. */
void kcbs_extract_unit_words(const uint8_t du[KCBS_DU_LEN], uint8_t mode[20], uint8_t payload[20][32]);
/* 60 words of a complete group in phase, cycle, position order, each 33 octets
 * (mode octet, then the 32 masked payload octets). */
void kcbs_extract_words(const uint8_t du[KCBS_PHASES][KCBS_DU_LEN], uint8_t words[KCBS_WORDS][KCBS_WORD_LEN]);

/* ---- KCT1 binary transport (SPEC section 8) ---- */

#define KCBS_KCT_HEADER_LEN 64u
#define KCBS_KCT_ROW_LEN    724u

/* Octets needed to serialise a finished pool (kcbs_pool_finish must have run). */
size_t kcbs_kct_size(const kcbs_pool *p, const kcbs_pool_summary *sum);
/* Serialise into out[0..cap). Returns the octets written, or 0 if cap is too small. */
size_t kcbs_kct_write(const kcbs_pool *p, const kcbs_pool_summary *sum, const kcbs_stats *st,
                      uint32_t n_files, uint8_t *out, size_t cap);

#ifdef __cplusplus
}
#endif
#endif /* KCBS_CORE_H */
