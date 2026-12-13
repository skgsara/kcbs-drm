/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "kcbs.h"
#include "sha256.h"

#include <limits.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct tail_entry {
    size_t source;
    uint32_t record;
    int is_payload;
    uint32_t declared;
    size_t bytes;
} tail_entry;

typedef struct unit_entry {
    uint32_t counter;
    uint32_t phase;
    char sha256[65];
} unit_entry;

typedef struct row_entry {
    uint32_t counter;
    uint32_t phase;
    uint32_t ok;
    char bodies_sha256[4][65];
} row_entry;

typedef struct conflict_entry {
    uint32_t counter;
    uint32_t phase;
} conflict_entry;

typedef struct harness_out {
    tail_entry *tails;
    size_t n_tails;
    size_t cap_tails;

    unit_entry *units;
    size_t n_units;
    size_t cap_units;

    row_entry *rows;
    size_t n_rows;
    size_t cap_rows;

    conflict_entry *conflicts;
    size_t n_conflicts;
    size_t cap_conflicts;

    uint32_t *missing_baseline;
    size_t n_missing;
    size_t cap_missing;

    kcbs_sha256_ctx dig_units;
    kcbs_sha256_ctx dig_rows;
    kcbs_sha256_ctx dig_words;
} harness_out;

static void write_be32(uint8_t out[4], uint32_t v)
{
    out[0] = (uint8_t)(v >> 24);
    out[1] = (uint8_t)(v >> 16);
    out[2] = (uint8_t)(v >> 8);
    out[3] = (uint8_t)(v);
}

static int push_tail(harness_out *h, const tail_entry *e)
{
    if (h->n_tails == h->cap_tails) {
        size_t nc = h->cap_tails ? h->cap_tails * 2u : 16u;
        tail_entry *nb = (tail_entry *)realloc(h->tails, nc * sizeof(tail_entry));
        if (!nb) {
            return -1;
        }
        h->tails = nb;
        h->cap_tails = nc;
    }
    h->tails[h->n_tails++] = *e;
    return 0;
}

static int push_unit(harness_out *h, const unit_entry *e)
{
    if (h->n_units == h->cap_units) {
        size_t nc = h->cap_units ? h->cap_units * 2u : 64u;
        unit_entry *nb = (unit_entry *)realloc(h->units, nc * sizeof(unit_entry));
        if (!nb) {
            return -1;
        }
        h->units = nb;
        h->cap_units = nc;
    }
    h->units[h->n_units++] = *e;
    return 0;
}

static int push_row(harness_out *h, const row_entry *e)
{
    if (h->n_rows == h->cap_rows) {
        size_t nc = h->cap_rows ? h->cap_rows * 2u : 64u;
        row_entry *nb = (row_entry *)realloc(h->rows, nc * sizeof(row_entry));
        if (!nb) {
            return -1;
        }
        h->rows = nb;
        h->cap_rows = nc;
    }
    h->rows[h->n_rows++] = *e;
    return 0;
}

static int push_conflict(harness_out *h, uint32_t counter, uint32_t phase)
{
    if (h->n_conflicts == h->cap_conflicts) {
        size_t nc = h->cap_conflicts ? h->cap_conflicts * 2u : 16u;
        conflict_entry *nb = (conflict_entry *)realloc(h->conflicts, nc * sizeof(conflict_entry));
        if (!nb) {
            return -1;
        }
        h->conflicts = nb;
        h->cap_conflicts = nc;
    }
    h->conflicts[h->n_conflicts].counter = counter;
    h->conflicts[h->n_conflicts].phase = phase;
    h->n_conflicts++;
    return 0;
}

static int push_missing(harness_out *h, uint32_t counter)
{
    if (h->n_missing == h->cap_missing) {
        size_t nc = h->cap_missing ? h->cap_missing * 2u : 16u;
        uint32_t *nb = (uint32_t *)realloc(h->missing_baseline, nc * sizeof(uint32_t));
        if (!nb) {
            return -1;
        }
        h->missing_baseline = nb;
        h->cap_missing = nc;
    }
    h->missing_baseline[h->n_missing++] = counter;
    return 0;
}

static void free_harness_out(harness_out *h)
{
    free(h->tails);
    free(h->units);
    free(h->rows);
    free(h->conflicts);
    free(h->missing_baseline);
}

static size_t read_exact(FILE *f, uint8_t *buf, size_t n)
{
    size_t total = 0u;
    while (total < n) {
        size_t got = fread(buf + total, 1u, n - total, f);
        if (got == 0u) {
            break;
        }
        total += got;
    }
    return total;
}

static void print_usage(const char *prog)
{
    fprintf(stderr, "Usage: %s [--allow-truncated-tail] [--] [file ...]\n", prog);
}

int main(int argc, char **argv)
{
    int allow_tail = 0;
    int end_opts = 0;
    const char **files = NULL;
    size_t nfiles = 0u;
    int i;
    kcbs_config cfg;
    kcbs_ctx *ctx = NULL;
    uint8_t *rec_buf = NULL;
    harness_out out;
    const char *container_err = NULL;
    size_t s;
    int rc;
    kcbs_event ev;
    kcbs_stats st;
    uint8_t d_units[32], d_rows[32], d_words[32];
    char hex_units[65], hex_rows[65], hex_words[65];

    if (argc > 1) {
        files = (const char **)malloc((size_t)argc * sizeof(char *));
        if (!files) {
            fprintf(stderr, "out of memory\n");
            return 2;
        }
    }

    for (i = 1; i < argc; ++i) {
        if (!end_opts && strcmp(argv[i], "--") == 0) {
            end_opts = 1;
        } else if (!end_opts && strcmp(argv[i], "--allow-truncated-tail") == 0) {
            allow_tail = 1;
        } else if (!end_opts && (strcmp(argv[i], "--help") == 0 || strcmp(argv[i], "-h") == 0)) {
            print_usage(argv[0]);
            free(files);
            return 0;
        } else if (!end_opts && argv[i][0] == '-' && argv[i][1] != '\0') {
            fprintf(stderr, "unknown option: %s\n", argv[i]);
            free(files);
            return 2;
        } else {
            files[nfiles++] = argv[i];
        }
    }

    memset(&out, 0, sizeof(out));
    kcbs_sha256_init(&out.dig_units);
    kcbs_sha256_init(&out.dig_rows);
    kcbs_sha256_init(&out.dig_words);

    rec_buf = (uint8_t *)malloc(KCBS_MAX_RECORD_BYTES);
    if (!rec_buf) {
        fprintf(stderr, "out of memory\n");
        free(files);
        return 2;
    }

    kcbs_config_default(&cfg);
    cfg.finality = KCBS_FINAL_AT_FLUSH;
    cfg.max_held_groups = 0u;
    if (nfiles == 0u) {
        cfg.max_sources = 1u;
    } else if (nfiles <= 1024u) {
        cfg.max_sources = (uint32_t)nfiles;
    } else {
        cfg.max_sources = 16u;
    }

    rc = kcbs_open(&cfg, &ctx);
    if (rc != KCBS_OK) {
        fprintf(stderr, "kcbs_open failed: %s\n", kcbs_strerror(rc));
        free(rec_buf);
        free(files);
        return 2;
    }

    for (s = 0u; s < nfiles; ++s) {
        FILE *f = fopen(files[s], "rb");
        uint32_t rec_idx = 0u;
        uint32_t source_id = (uint32_t)(s + 1u);

        if (!f) {
            fprintf(stderr, "cannot open %s\n", files[s]);
            kcbs_close(ctx);
            free_harness_out(&out);
            free(rec_buf);
            free(files);
            return 2;
        }

        for (;;) {
            uint8_t len_hdr[4];
            size_t got = read_exact(f, len_hdr, 4u);
            uint32_t n;

            if (got == 0u) {
                break;
            }
            if (got < 4u) {
                if (!allow_tail) {
                    container_err = "truncated_header";
                    break;
                }
                {
                    tail_entry te;
                    memset(&te, 0, sizeof(te));
                    te.source = s;
                    te.record = rec_idx;
                    te.is_payload = 0;
                    te.bytes = got;
                    if (push_tail(&out, &te) != 0) {
                        fprintf(stderr, "out of memory\n");
                        fclose(f);
                        kcbs_close(ctx);
                        free_harness_out(&out);
                        free(rec_buf);
                        free(files);
                        return 2;
                    }
                }
                break;
            }

            n = (uint32_t)len_hdr[0] |
                ((uint32_t)len_hdr[1] << 8) |
                ((uint32_t)len_hdr[2] << 16) |
                ((uint32_t)len_hdr[3] << 24);

            if (n == 0u || n > KCBS_MAX_RECORD_BYTES) {
                container_err = "bad_record_length";
                break;
            }

            got = read_exact(f, rec_buf, (size_t)n);
            if (got < (size_t)n) {
                if (!allow_tail) {
                    container_err = "truncated_record";
                    break;
                }
                {
                    tail_entry te;
                    memset(&te, 0, sizeof(te));
                    te.source = s;
                    te.record = rec_idx;
                    te.is_payload = 1;
                    te.declared = n;
                    te.bytes = got;
                    if (push_tail(&out, &te) != 0) {
                        fprintf(stderr, "out of memory\n");
                        fclose(f);
                        kcbs_close(ctx);
                        free_harness_out(&out);
                        free(rec_buf);
                        free(files);
                        return 2;
                    }
                }
                break;
            }

            {
                kcbs_meta meta;
                memset(&meta, 0, sizeof(meta));
                meta.source_id = source_id;
                meta.seq = rec_idx;
                meta.snr_cdb = INT16_MIN;
                meta.robustness = 255u;
                meta.flags = KCBS_META_FROM_FILE;
                rc = kcbs_push_msc(ctx, &meta, rec_buf, (size_t)n);
                if (rc != KCBS_OK) {
                    fprintf(stderr, "kcbs_push_msc failed: %s\n", kcbs_strerror(rc));
                    fclose(f);
                    kcbs_close(ctx);
                    free_harness_out(&out);
                    free(rec_buf);
                    free(files);
                    return 2;
                }
            }
            rec_idx++;
        }

        fclose(f);
        if (container_err) {
            break;
        }
        if (nfiles > 1024u) {
            kcbs_end_source(ctx, source_id);
        }
    }

    if (container_err) {
        printf("{\"error\":\"%s\"}\n", container_err);
        kcbs_close(ctx);
        free_harness_out(&out);
        free(rec_buf);
        free(files);
        return 1;
    }

    rc = kcbs_flush(ctx);
    if (rc != KCBS_OK) {
        fprintf(stderr, "kcbs_flush failed: %s\n", kcbs_strerror(rc));
        kcbs_close(ctx);
        free_harness_out(&out);
        free(rec_buf);
        free(files);
        return 2;
    }

    memset(&ev, 0, sizeof(ev));
    ev.struct_size = (uint32_t)sizeof(ev);
    while ((rc = kcbs_poll(ctx, &ev)) == KCBS_EVENT) {
        uint8_t be4[4];
        uint8_t ph = (uint8_t)ev.phase;

        if (ev.type == KCBS_EV_UNIT) {
            unit_entry ue;
            row_entry re;
            uint8_t okb = 15u;
            size_t k;

            ue.counter = ev.counter;
            ue.phase = ev.phase;
            kcbs_sha256_bytes_hex(ev.du, KCBS_UNIT_BYTES, ue.sha256);

            re.counter = ev.counter;
            re.phase = ev.phase;
            re.ok = 15u;
            for (k = 0u; k < 4u; ++k) {
                kcbs_sha256_bytes_hex(ev.du + k * KCBS_BODY_BYTES, KCBS_BODY_BYTES,
                                      re.bodies_sha256[k]);
            }

            if (push_unit(&out, &ue) != 0 || push_row(&out, &re) != 0) {
                fprintf(stderr, "out of memory\n");
                kcbs_close(ctx);
                free_harness_out(&out);
                free(rec_buf);
                free(files);
                return 2;
            }

            write_be32(be4, ev.counter);
            kcbs_sha256_update(&out.dig_units, be4, 4u);
            kcbs_sha256_update(&out.dig_units, &ph, 1u);
            kcbs_sha256_update(&out.dig_units, ev.du, KCBS_UNIT_BYTES);

            kcbs_sha256_update(&out.dig_rows, be4, 4u);
            kcbs_sha256_update(&out.dig_rows, &ph, 1u);
            kcbs_sha256_update(&out.dig_rows, &okb, 1u);
            kcbs_sha256_update(&out.dig_rows, ev.du, KCBS_UNIT_BYTES);
        } else if (ev.type == KCBS_EV_ROW) {
            row_entry re;
            uint8_t okb = (uint8_t)ev.ok_mask;
            size_t k;

            re.counter = ev.counter;
            re.phase = ev.phase;
            re.ok = ev.ok_mask;

            write_be32(be4, ev.counter);
            kcbs_sha256_update(&out.dig_rows, be4, 4u);
            kcbs_sha256_update(&out.dig_rows, &ph, 1u);
            kcbs_sha256_update(&out.dig_rows, &okb, 1u);

            for (k = 0u; k < 4u; ++k) {
                if ((ev.ok_mask & (1u << k)) != 0u) {
                    const uint8_t *bp = ev.du + k * KCBS_BODY_BYTES;
                    kcbs_sha256_bytes_hex(bp, KCBS_BODY_BYTES, re.bodies_sha256[k]);
                    kcbs_sha256_update(&out.dig_rows, bp, KCBS_BODY_BYTES);
                } else {
                    re.bodies_sha256[k][0] = '\0';
                }
            }

            if (push_row(&out, &re) != 0) {
                fprintf(stderr, "out of memory\n");
                kcbs_close(ctx);
                free_harness_out(&out);
                free(rec_buf);
                free(files);
                return 2;
            }
        } else if (ev.type == KCBS_EV_CONFLICT) {
            if (push_conflict(&out, ev.counter, ev.phase) != 0) {
                fprintf(stderr, "out of memory\n");
                kcbs_close(ctx);
                free_harness_out(&out);
                free(rec_buf);
                free(files);
                return 2;
            }
        } else if (ev.type == KCBS_EV_GROUP) {
            if ((ev.group_flags & KCBS_GROUP_BASELINE) != 0u &&
                (ev.group_flags & KCBS_GROUP_COMPLETE) == 0u) {
                if (push_missing(&out, ev.counter) != 0) {
                    fprintf(stderr, "out of memory\n");
                    kcbs_close(ctx);
                    free_harness_out(&out);
                    free(rec_buf);
                    free(files);
                    return 2;
                }
            }
            if ((ev.group_flags & KCBS_GROUP_COMPLETE) != 0u) {
                write_be32(be4, ev.counter);
                kcbs_sha256_update(&out.dig_words, be4, 4u);
                kcbs_sha256_update(&out.dig_words, ev.words,
                                   KCBS_WORDS_PER_GROUP * KCBS_WORD_BYTES);
            }
        }
    }

    if (rc != KCBS_OK) {
        fprintf(stderr, "kcbs_poll failed: %s\n", kcbs_strerror(rc));
        kcbs_close(ctx);
        free_harness_out(&out);
        free(rec_buf);
        free(files);
        return 2;
    }

    memset(&st, 0, sizeof(st));
    st.struct_size = (uint32_t)sizeof(st);
    rc = kcbs_get_stats(ctx, &st);
    if (rc != KCBS_OK) {
        fprintf(stderr, "kcbs_get_stats failed: %s\n", kcbs_strerror(rc));
        kcbs_close(ctx);
        free_harness_out(&out);
        free(rec_buf);
        free(files);
        return 2;
    }

    kcbs_sha256_final(&out.dig_units, d_units);
    kcbs_sha256_final(&out.dig_rows, d_rows);
    kcbs_sha256_final(&out.dig_words, d_words);
    kcbs_sha256_hex(d_units, hex_units);
    kcbs_sha256_hex(d_rows, hex_rows);
    kcbs_sha256_hex(d_words, hex_words);

    /* Emit JSON output per HARNESS.md section 2 */
    printf("{\n");
    printf("  \"report\": {\n");
    printf("    \"files\": %llu,\n", (unsigned long long)nfiles);
    printf("    \"records_read\": %llu,\n", (unsigned long long)st.records_read);
    printf("    \"records_assigned\": %llu,\n", (unsigned long long)st.records_assigned);
    printf("    \"units\": %llu,\n", (unsigned long long)st.units);
    printf("    \"packet_rows\": %llu,\n", (unsigned long long)st.packet_rows);
    printf("    \"complete_groups\": %llu,\n", (unsigned long long)st.complete_groups);
    printf("    \"baseline_groups\": %llu,\n", (unsigned long long)st.baseline_groups);
    printf("    \"extra_groups\": %llu,\n", (unsigned long long)st.extra_groups);

    printf("    \"missing_baseline\": [");
    for (s = 0u; s < out.n_missing; ++s) {
        if (s > 0u) {
            printf(", ");
        }
        printf("%u", out.missing_baseline[s]);
    }
    printf("],\n");

    printf("    \"conflicts\": [");
    for (s = 0u; s < out.n_conflicts; ++s) {
        if (s > 0u) {
            printf(", ");
        }
        printf("[%u, %u]", out.conflicts[s].counter, out.conflicts[s].phase);
    }
    printf("],\n");

    printf("    \"reassembly_failures\": %llu,\n", (unsigned long long)st.reassembly_failures);
    printf("    \"rejected\": {\"bad_unit_crc\": %llu, \"unexpected_header\": %llu},\n",
           (unsigned long long)st.rejected_bad_unit_crc,
           (unsigned long long)st.rejected_unexpected_header);

    printf("    \"truncated_tails\": [");
    for (s = 0u; s < out.n_tails; ++s) {
        const tail_entry *te = &out.tails[s];
        if (s > 0u) {
            printf(", ");
        }
        if (te->is_payload) {
            printf("{\"source\": %llu, \"record\": %u, \"kind\": \"payload\", \"declared\": %u, \"bytes\": %llu}",
                   (unsigned long long)te->source,
                   te->record,
                   te->declared,
                   (unsigned long long)te->bytes);
        } else {
            printf("{\"source\": %llu, \"record\": %u, \"kind\": \"header\", \"bytes\": %llu}",
                   (unsigned long long)te->source,
                   te->record,
                   (unsigned long long)te->bytes);
        }
    }
    printf("]\n");
    printf("  },\n");

    printf("  \"units\": [");
    for (s = 0u; s < out.n_units; ++s) {
        if (s > 0u) {
            printf(", ");
        }
        printf("{\"counter\": %u, \"phase\": %u, \"du_sha256\": \"%s\"}",
               out.units[s].counter, out.units[s].phase, out.units[s].sha256);
    }
    printf("],\n");

    printf("  \"packet_rows\": [");
    for (s = 0u; s < out.n_rows; ++s) {
        size_t k;
        if (s > 0u) {
            printf(", ");
        }
        printf("{\"counter\": %u, \"phase\": %u, \"ok\": %u, \"bodies_sha256\": [",
               out.rows[s].counter, out.rows[s].phase, out.rows[s].ok);
        for (k = 0u; k < 4u; ++k) {
            if (k > 0u) {
                printf(", ");
            }
            if (out.rows[s].bodies_sha256[k][0] != '\0') {
                printf("\"%s\"", out.rows[s].bodies_sha256[k]);
            } else {
                printf("null");
            }
        }
        printf("]}");
    }
    printf("],\n");

    printf("  \"digests\": {\"units\": \"%s\", \"packet_rows\": \"%s\", \"words\": \"%s\"}\n",
           hex_units, hex_rows, hex_words);
    printf("}\n");

    kcbs_close(ctx);
    free_harness_out(&out);
    free(rec_buf);
    free(files);
    return 0;
}
