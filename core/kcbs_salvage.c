/* SPDX-License-Identifier: GPL-3.0-only
 *
 * kcbs_salvage.c -- command-line front end of the KCBS-2 L1 core. Clean-room, derived from
 * core/SPEC.md (see core/PROVENANCE.md).
 *
 *   kcbs_salvage [--allow-truncated-tail] [--unit-merge] [--force] -o OUT.kct IN.msc.bin [IN.msc.bin ...]
 *
 * Input: length-prefixed MSC records, each a little-endian u32 length followed by that many
 * octets (normally 728 = four 182-octet packets). Each input file is one source: its records
 * are an ordered sequence for counter/phase assignment. An input must be a regular file.
 * Default mode pools the CRC-good packets of all inputs by (counter, phase, packet) and
 * quarantines conflicting copies. --unit-merge instead salvages each input separately and
 * merges the resulting units by (counter, phase) with the rule of scripts/merge_transports.py
 * (SPEC 6.2 gives the meaning of every reported counter in that mode).
 * Output: OUT.kct, the KCT1 binary transport described in SPEC.md section 8
 * (core/transport_to_npz.py converts it to data_units.npz), and a JSON report on stdout.
 * OUT must not exist unless --force is given; -o may be given once.
 *
 * Exit status (SPEC 8.3): 0 success; 1 an I/O or format error (cannot open or read an input,
 * input not a regular file, bad or truncated record, output exists without --force, output not
 * writable, out of memory): no report is printed and no OUT is left behind; 2 usage error
 * (unknown option, repeated -o, missing -o or inputs).
 */
#define _POSIX_C_SOURCE 200809L
#include "kcbs_core.h"

#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <unistd.h>

typedef struct tail_note {
    const char *file;
    uint64_t    record;
    int         kind_header;   /* 1: fewer than four octets for the length; 0: payload short */
    uint32_t    declared;
    uint32_t    bytes;
} tail_note;

static int g_allow_tail;

static const char usage_line[] =
    "usage: %s [--allow-truncated-tail] [--unit-merge] [--force] -o OUT.kct IN.msc.bin ...\n";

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

/* Open one input: it must be a regular file (a directory, FIFO or device is refused before it
 * is opened, so a FIFO cannot block), and must not be the output file. Returns NULL after
 * printing an error. */
static FILE *open_input(const char *path, const struct stat *out_st)
{
    struct stat st, fst;
    FILE *f;
    if (stat(path, &st) != 0) {
        fprintf(stderr, "kcbs_salvage: cannot open %s: %s\n", path, strerror(errno));
        return NULL;
    }
    if (!S_ISREG(st.st_mode)) {
        fprintf(stderr, "kcbs_salvage: %s is not a regular file\n", path);
        return NULL;
    }
    f = fopen(path, "rb");
    if (!f) {
        fprintf(stderr, "kcbs_salvage: cannot open %s: %s\n", path, strerror(errno));
        return NULL;
    }
    if (fstat(fileno(f), &fst) != 0 || !S_ISREG(fst.st_mode) || fst.st_dev != st.st_dev || fst.st_ino != st.st_ino) {
        fprintf(stderr, "kcbs_salvage: %s changed while it was being opened\n", path);
        fclose(f);
        return NULL;
    }
    if (out_st && st.st_dev == out_st->st_dev && st.st_ino == out_st->st_ino) {
        fprintf(stderr, "kcbs_salvage: %s is also the output file\n", path);
        fclose(f);
        return NULL;
    }
    return f;
}

/* Read one input into src. Returns 0, or -1 after printing an error. */
static int salvage_file(const char *path, const struct stat *out_st, kcbs_source *src, uint8_t *buf,
                        tail_note *notes, size_t *n_notes, size_t max_notes)
{
    FILE *f = open_input(path, out_st);
    uint64_t index = 0;
    if (!f)
        return -1;
    for (;;) {
        uint8_t hdr[4];
        size_t got = fread(hdr, 1, 4, f);
        uint32_t len;
        if (ferror(f)) {
            fprintf(stderr, "kcbs_salvage: read error in %s\n", path);
            fclose(f);
            return -1;
        }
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
        if (ferror(f)) {
            fprintf(stderr, "kcbs_salvage: read error in %s\n", path);
            fclose(f);
            return -1;
        }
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

static void add_stats(kcbs_stats *t, const kcbs_stats *s)
{
    t->records += s->records;
    t->records_assigned += s->records_assigned;
    t->records_unusable += s->records_unusable;
    t->rejected_header += s->rejected_header;
    t->rejected_du_crc += s->rejected_du_crc;
    t->packets_good += s->packets_good;
}

static int complete_at(const kcbs_pool *p, size_t i)
{
    return i + 2 < p->n && p->e[i].phase == 0 && p->e[i].state == KCBS_ST_UNIT &&
           p->e[i + 1].counter == p->e[i].counter && p->e[i + 1].phase == 1 && p->e[i + 1].state == KCBS_ST_UNIT &&
           p->e[i + 2].counter == p->e[i].counter && p->e[i + 2].phase == 2 && p->e[i + 2].state == KCBS_ST_UNIT;
}

/* `in_quar` is NULL in the default (pooled) mode. In --unit-merge mode it is the finished pool of
 * the coordinates that an input's own salvage quarantined, and two keys are appended after the
 * ones every mode prints (SPEC 8.2). */
static void report(const kcbs_pool *p, const kcbs_pool_summary *sum, const kcbs_stats *st, int nfiles,
                   const tail_note *notes, size_t n_notes, const kcbs_pool *in_quar)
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
    printf("]");
    if (st->rejected_header || st->rejected_du_crc) {   /* only when there is one, as in the oracle's report */
        printf(",\n \"rejected_record_observations\": {");
        if (st->rejected_du_crc)
            printf("\"complete_du_crc\": %lu", (unsigned long)st->rejected_du_crc);
        if (st->rejected_header)
            printf("%s\"unexpected_packet_header\": %lu", st->rejected_du_crc ? ", " : "",
                   (unsigned long)st->rejected_header);
        printf("}");
    }
    if (in_quar) {
        printf(",\n \"unit_merge\": true,\n \"input_quarantined_data_units\": [");
        for (i = 0, first = 1; i < in_quar->n; i++) {
            if (in_quar->e[i].state == KCBS_ST_QUARANTINED) {
                printf("%s[%lu, %u]", first ? "" : ", ", (unsigned long)in_quar->e[i].counter,
                       (unsigned)in_quar->e[i].phase);
                first = 0;
            }
        }
        printf("]");
    }
    printf("\n}\n");
}

/* Create OUT (O_EXCL unless force) and write the transport. On a failed write the partial file is
 * removed; OUT was either created here or, with --force, was checked to be a regular file. */
static int write_file(const char *path, const uint8_t *data, size_t n, int force)
{
    struct stat st;
    FILE *f;
    int fd = open(path, O_WRONLY | O_CREAT | (force ? O_TRUNC : O_EXCL), 0666);
    if (fd < 0) {
        fprintf(stderr, "kcbs_salvage: cannot write %s: %s\n", path, strerror(errno));
        return -1;
    }
    if (fstat(fd, &st) != 0 || !S_ISREG(st.st_mode)) {
        fprintf(stderr, "kcbs_salvage: cannot write %s: not a regular file\n", path);
        close(fd);
        return -1;
    }
    f = fdopen(fd, "wb");
    if (!f) {
        fprintf(stderr, "kcbs_salvage: cannot write %s: %s\n", path, strerror(errno));
        close(fd);
        remove(path);
        return -1;
    }
    if (fwrite(data, 1, n, f) != n || fclose(f) != 0) {
        fprintf(stderr, "kcbs_salvage: cannot write %s\n", path);
        remove(path);
        return -1;
    }
    return 0;
}

/* --unit-merge: what an input's own salvage leaves behind that the unit merge cannot see. */
static int note_input(const kcbs_pool *one, kcbs_pool *baseline_into, kcbs_pool *in_quar)
{
    size_t k;
    int rc;
    for (k = 0; k < one->n; k++) {
        const kcbs_entry *e = &one->e[k];
        if (e->phase == 0 && (e->flags & KCBS_E_BASELINE)) {
            rc = kcbs_pool_mark_baseline(baseline_into, e->counter);
            if (rc != KCBS_OK)
                return rc;
        }
        if (e->state == KCBS_ST_QUARANTINED) {
            rc = kcbs_pool_mark_quarantined(in_quar, e->counter, e->phase);
            if (rc != KCBS_OK)
                return rc;
        }
    }
    return KCBS_OK;
}

static int usage_error(const char *argv0, const char *why)
{
    if (why)
        fprintf(stderr, "kcbs_salvage: %s\n", why);
    fprintf(stderr, usage_line, argv0);
    return 2;
}

int main(int argc, char **argv)
{
    const char *out = NULL;
    const char **inputs = NULL;
    int n_in = 0, unit_merge = 0, force = 0, i, rc = 1, out_exists = 0;
    kcbs_pool pool, merged_pool, in_quar;
    kcbs_merge merge;
    kcbs_stats total;
    kcbs_pool_summary sum;
    struct stat out_st;
    tail_note *notes = NULL;
    size_t n_notes = 0, sz, merge_conflicts = 0, merge_reassembly = 0;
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
        const char *why = NULL;
        if (!strcmp(argv[i], "--allow-truncated-tail")) {
            g_allow_tail = 1;
        } else if (!strcmp(argv[i], "--unit-merge")) {
            unit_merge = 1;
        } else if (!strcmp(argv[i], "--force")) {
            force = 1;
        } else if (!strcmp(argv[i], "-o")) {
            if (i + 1 >= argc)
                why = "-o needs a file name";
            else if (out)
                why = "-o given more than once";
            else
                out = argv[++i];
        } else if (argv[i][0] == '-' && argv[i][1]) {
            why = "unknown option";
        } else {
            inputs[n_in++] = argv[i];
        }
        if (why) {
            int ec = usage_error(argv[0], why);
            free(inputs);
            free(notes);
            return ec;
        }
    }
    if (!out || n_in == 0) {
        int ec = usage_error(argv[0], !out ? "missing -o OUT.kct" : "no input files");
        free(inputs);
        free(notes);
        return ec;
    }

    /* fail before any work if OUT cannot be created */
    if (stat(out, &out_st) == 0) {
        out_exists = 1;
        if (!force) {
            fprintf(stderr, "kcbs_salvage: %s exists (use --force to overwrite it)\n", out);
            free(inputs);
            free(notes);
            return 1;
        }
        if (!S_ISREG(out_st.st_mode)) {
            fprintf(stderr, "kcbs_salvage: %s exists and is not a regular file\n", out);
            free(inputs);
            free(notes);
            return 1;
        }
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
    kcbs_pool_init(&in_quar);
    kcbs_merge_init(&merge);
    memset(&total, 0, sizeof total);
    memset(&sum, 0, sizeof sum);

    if (!unit_merge) {
        for (i = 0; i < n_in; i++) {
            kcbs_source src;
            kcbs_source_init(&src, &pool);
            if (salvage_file(inputs[i], out_exists ? &out_st : NULL, &src, buf, notes, &n_notes, (size_t)argc) != 0)
                goto done;
            add_stats(&total, &src.stats);
        }
        if (kcbs_pool_finish(&pool, &sum) != KCBS_OK)
            goto done;
    } else {
        for (i = 0; i < n_in; i++) {
            kcbs_pool one;
            kcbs_pool_summary one_sum;
            kcbs_source src;
            int r;
            kcbs_pool_init(&one);
            kcbs_source_init(&src, &one);
            if (salvage_file(inputs[i], out_exists ? &out_st : NULL, &src, buf, notes, &n_notes, (size_t)argc) != 0 ||
                kcbs_pool_finish(&one, &one_sum) != KCBS_OK) {
                kcbs_pool_free(&one);
                goto done;
            }
            add_stats(&total, &src.stats);
            merge_reassembly += one_sum.reassembly_failures;
            r = note_input(&one, &merged_pool, &in_quar);
            if (r == KCBS_OK)
                r = kcbs_merge_add_pool(&merge, &one);
            kcbs_pool_free(&one);
            if (r != KCBS_OK)
                goto done;
        }
        if (kcbs_merge_finish(&merge) != KCBS_OK)
            goto done;
        /* Re-express the merged result as a pool so the one KCT1 writer and the one report serve both
         * modes: every surviving unit as four packets; every coordinate the merge dropped as a
         * quarantined one (these are what the KCT1 conflict list and the JSON conflicting_data_units
         * carry in this mode); the baseline counters of the inputs were marked above. */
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
            for (u = 0; u < merge.conflicts; u++) {
                if (kcbs_pool_mark_quarantined(&merged_pool, merge.dropped[u].counter, merge.dropped[u].phase) != KCBS_OK)
                    goto done;
            }
        }
        if (kcbs_pool_finish(&merged_pool, &sum) != KCBS_OK || kcbs_pool_finish(&in_quar, NULL) != KCBS_OK)
            goto done;
        sum.reassembly_failures = merge_reassembly;   /* merged units are CRC-checked: only the inputs can have failures */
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
        if (write_file(out, blob, sz, force) != 0)
            goto done;
        report(fin, &sum, &total, n_in, notes, n_notes, unit_merge ? &in_quar : NULL);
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
    kcbs_pool_free(&in_quar);
    kcbs_merge_free(&merge);
    return rc;
}
