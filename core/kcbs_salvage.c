/* SPDX-License-Identifier: GPL-3.0-only
 *
 * kcbs_salvage.c -- command-line front end of the KCBS-2 L1 core. Clean-room, derived from
 * core/SPEC.md (see core/PROVENANCE.md).
 *
 *   kcbs_salvage [--allow-truncated-tail] [--unit-merge] -o OUT.kct IN.msc.bin [IN.msc.bin ...]
 *
 * Input: length-prefixed MSC records, each a little-endian u32 length followed by that many
 * octets (normally 728 = four 182-octet packets). Each input file is one source: its records
 * are an ordered sequence for counter/phase assignment.
 * Default mode pools the CRC-good packets of all inputs by (counter, phase, packet) and
 * quarantines conflicting copies. --unit-merge instead salvages each input separately and
 * merges the resulting units by (counter, phase) with the rule of scripts/merge_transports.py.
 * Output: OUT.kct, the KCT1 binary transport described in SPEC.md section 8
 * (core/transport_to_npz.py converts it to data_units.npz), and a JSON report on stdout.
 * Exit status 0 on success, 1 on a bad or truncated input (nothing is written).
 */
#include "kcbs_core.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct tail_note {
    const char *file;
    uint64_t    record;
    int         kind_header;   /* 1: fewer than four octets for the length; 0: payload short */
    uint32_t    declared;
    uint32_t    bytes;
} tail_note;

static int g_allow_tail;

static void json_str(FILE *f, const char *s)
{
    fputc('"', f);
    for (; *s; s++) {
        if (*s == '"' || *s == '\\')
            fputc('\\', f);
        if ((unsigned char)*s < 0x20)
            fprintf(f, "\\u%04x", (unsigned char)*s);
        else
            fputc(*s, f);
    }
    fputc('"', f);
}

/* Read one input into src. Returns 0, or -1 after printing an error. */
static int salvage_file(const char *path, kcbs_source *src, uint8_t *buf, tail_note *notes,
                        size_t *n_notes, size_t max_notes)
{
    FILE *f = fopen(path, "rb");
    uint64_t index = 0;
    if (!f) {
        fprintf(stderr, "kcbs_salvage: cannot open %s\n", path);
        return -1;
    }
    for (;;) {
        uint8_t hdr[4];
        size_t got = fread(hdr, 1, 4, f);
        uint32_t len;
        if (got == 0)
            break;
        if (got < 4) {
            if (!g_allow_tail) {
                fprintf(stderr, "kcbs_salvage: truncated record header in %s\n", path);
                fclose(f);
                return -1;
            }
            if (*n_notes < max_notes) {
                notes[*n_notes].file = path;
                notes[*n_notes].record = index;
                notes[*n_notes].kind_header = 1;
                notes[*n_notes].declared = 0;
                notes[*n_notes].bytes = (uint32_t)got;
                (*n_notes)++;
            }
            break;
        }
        len = (uint32_t)hdr[0] | ((uint32_t)hdr[1] << 8) | ((uint32_t)hdr[2] << 16) | ((uint32_t)hdr[3] << 24);
        if (len == 0 || len > KCBS_MAX_REC) {
            fprintf(stderr, "kcbs_salvage: bad record length %lu in %s\n", (unsigned long)len, path);
            fclose(f);
            return -1;
        }
        got = fread(buf, 1, len, f);
        if (got < len) {
            if (!g_allow_tail) {
                fprintf(stderr, "kcbs_salvage: truncated record in %s\n", path);
                fclose(f);
                return -1;
            }
            if (*n_notes < max_notes) {
                notes[*n_notes].file = path;
                notes[*n_notes].record = index;
                notes[*n_notes].kind_header = 0;
                notes[*n_notes].declared = len;
                notes[*n_notes].bytes = (uint32_t)got;
                (*n_notes)++;
            }
            break;
        }
        if (kcbs_source_push(src, buf, len) != KCBS_OK) {
            fprintf(stderr, "kcbs_salvage: out of memory\n");
            fclose(f);
            return -1;
        }
        index++;
    }
    fclose(f);
    return 0;
}

static int complete_at(const kcbs_pool *p, size_t i)
{
    return i + 2 < p->n && p->e[i].phase == 0 && p->e[i].state == KCBS_ST_UNIT &&
           p->e[i + 1].counter == p->e[i].counter && p->e[i + 1].phase == 1 && p->e[i + 1].state == KCBS_ST_UNIT &&
           p->e[i + 2].counter == p->e[i].counter && p->e[i + 2].phase == 2 && p->e[i + 2].state == KCBS_ST_UNIT;
}

static void report(const kcbs_pool *p, const kcbs_pool_summary *sum, const kcbs_stats *st, int nfiles,
                   const tail_note *notes, size_t n_notes)
{
    size_t i;
    int first;
    printf("{\n \"files\": %d,\n \"records\": %lu,\n \"assigned_record_observations\": %lu,\n",
           nfiles, (unsigned long)st->records, (unsigned long)st->records_assigned);
    printf(" \"original_complete_groups\": %lu,\n \"salvaged_complete_groups\": %lu,\n \"extra_groups\": %lu,\n",
           (unsigned long)sum->baseline_groups, (unsigned long)sum->complete_groups, (unsigned long)sum->extra_groups);
    printf(" \"missing_baseline_groups\": [");
    for (i = 0, first = 1; i < p->n; i++) {
        if (p->e[i].phase == 0 && (p->e[i].flags & KCBS_E_BASELINE) && !complete_at(p, i)) {
            printf("%s%lu", first ? "" : ", ", (unsigned long)p->e[i].counter);
            first = 0;
        }
    }
    printf("],\n \"crc_good_data_units\": %lu,\n \"conflicting_data_units\": [", (unsigned long)sum->units);
    for (i = 0, first = 1; i < p->n; i++) {
        if (p->e[i].state == KCBS_ST_QUARANTINED) {
            printf("%s[%lu, %u]", first ? "" : ", ", (unsigned long)p->e[i].counter, (unsigned)p->e[i].phase);
            first = 0;
        }
    }
    printf("],\n \"reassembly_crc_failures\": %lu,\n \"truncated_tails_ignored\": [", (unsigned long)sum->reassembly_failures);
    for (i = 0; i < n_notes; i++) {
        printf("%s{\"file\": ", i ? ", " : "");
        json_str(stdout, notes[i].file);
        printf(", \"record\": %lu, \"kind\": \"%s\"", (unsigned long)notes[i].record,
               notes[i].kind_header ? "header" : "payload");
        if (!notes[i].kind_header)
            printf(", \"declared\": %lu", (unsigned long)notes[i].declared);
        printf(", \"bytes\": %lu}", (unsigned long)notes[i].bytes);
    }
    printf("]\n}\n");
}

static int write_file(const char *path, const uint8_t *data, size_t n)
{
    FILE *f = fopen(path, "wb");
    if (!f || fwrite(data, 1, n, f) != n || fclose(f) != 0) {
        fprintf(stderr, "kcbs_salvage: cannot write %s\n", path);
        return -1;
    }
    return 0;
}

int main(int argc, char **argv)
{
    const char *out = NULL;
    const char **inputs = NULL;
    int n_in = 0, unit_merge = 0, i, rc = 1;
    kcbs_pool pool, merged_pool;
    kcbs_merge merge;
    kcbs_stats total;
    kcbs_pool_summary sum;
    tail_note *notes = NULL;
    size_t n_notes = 0, sz, merge_conflicts = 0;
    uint8_t *buf = NULL, *blob = NULL;

    inputs = (const char **)malloc((size_t)argc * sizeof *inputs);
    notes = (tail_note *)calloc((size_t)argc, sizeof *notes);   /* each input yields at most one note */
    if (!inputs || !notes) {
        fprintf(stderr, "kcbs_salvage: out of memory\n");
        free(inputs);
        free(notes);
        return 1;
    }
    for (i = 1; i < argc; i++) {
        if (!strcmp(argv[i], "--allow-truncated-tail")) {
            g_allow_tail = 1;
        } else if (!strcmp(argv[i], "--unit-merge")) {
            unit_merge = 1;
        } else if (!strcmp(argv[i], "-o") && i + 1 < argc) {
            out = argv[++i];
        } else if (argv[i][0] == '-' && argv[i][1]) {
            fprintf(stderr, "usage: %s [--allow-truncated-tail] [--unit-merge] -o OUT.kct IN.msc.bin ...\n", argv[0]);
            free(inputs);
            free(notes);
            return 2;
        } else {
            inputs[n_in++] = argv[i];
        }
    }
    if (!out || n_in == 0) {
        fprintf(stderr, "usage: %s [--allow-truncated-tail] [--unit-merge] -o OUT.kct IN.msc.bin ...\n", argv[0]);
        free(inputs);
        free(notes);
        return 2;
    }

    buf = (uint8_t *)malloc(KCBS_MAX_REC);
    if (!buf) {
        fprintf(stderr, "kcbs_salvage: out of memory\n");
        free(inputs);
        free(notes);
        return 1;
    }
    kcbs_pool_init(&pool);
    kcbs_pool_init(&merged_pool);
    kcbs_merge_init(&merge);
    memset(&total, 0, sizeof total);

    if (!unit_merge) {
        for (i = 0; i < n_in; i++) {
            kcbs_source src;
            kcbs_source_init(&src, &pool);
            if (salvage_file(inputs[i], &src, buf, notes, &n_notes, (size_t)argc) != 0)
                goto done;
            total.records += src.stats.records;
            total.records_assigned += src.stats.records_assigned;
            total.records_unusable += src.stats.records_unusable;
            total.packets_good += src.stats.packets_good;
        }
        if (kcbs_pool_finish(&pool, &sum) != KCBS_OK)
            goto done;
    } else {
        for (i = 0; i < n_in; i++) {
            kcbs_pool one;
            kcbs_source src;
            int r;
            kcbs_pool_init(&one);
            kcbs_source_init(&src, &one);
            if (salvage_file(inputs[i], &src, buf, notes, &n_notes, (size_t)argc) != 0 ||
                kcbs_pool_finish(&one, NULL) != KCBS_OK) {
                kcbs_pool_free(&one);
                goto done;
            }
            total.records += src.stats.records;
            total.records_assigned += src.stats.records_assigned;
            total.records_unusable += src.stats.records_unusable;
            total.packets_good += src.stats.packets_good;
            r = kcbs_merge_add_pool(&merge, &one);
            kcbs_pool_free(&one);
            if (r != KCBS_OK)
                goto done;
        }
        if (kcbs_merge_finish(&merge) != KCBS_OK)
            goto done;
        /* re-express the merged units as a pool so the one KCT1 writer serves both modes */
        {
            size_t u;
            for (u = 0; u < merge.n; u++) {
                unsigned q;
                for (q = 0; q < KCBS_PKTS; q++) {
                    if (kcbs_pool_add_packet(&merged_pool, merge.u[u].counter, merge.u[u].phase, q,
                                             merge.u[u].du + q * KCBS_PKT_BODY) != KCBS_OK)
                        goto done;
                }
            }
        }
        if (kcbs_pool_finish(&merged_pool, &sum) != KCBS_OK)
            goto done;
        merge_conflicts = merge.conflicts;
    }

    {
        const kcbs_pool *fin = unit_merge ? &merged_pool : &pool;
        sz = kcbs_kct_size(fin, &sum);
        blob = (uint8_t *)malloc(sz ? sz : 1);
        if (!blob) {
            fprintf(stderr, "kcbs_salvage: out of memory\n");
            goto done;
        }
        if (kcbs_kct_write(fin, &sum, &total, (uint32_t)n_in, blob, sz) != sz) {
            fprintf(stderr, "kcbs_salvage: internal size error\n");
            goto done;
        }
        if (write_file(out, blob, sz) != 0)
            goto done;
        report(fin, &sum, &total, n_in, notes, n_notes);
        if (unit_merge)
            fprintf(stderr, "kcbs_salvage: --unit-merge dropped %lu conflicting coordinates\n",
                    (unsigned long)merge_conflicts);
    }
    rc = 0;
done:
    free(blob);
    free(buf);
    free(inputs);
    free(notes);
    kcbs_pool_free(&pool);
    kcbs_pool_free(&merged_pool);
    kcbs_merge_free(&merge);
    return rc;
}
