/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "host.h"

static void prune(Samples *s, int64_t now)
{
    size_t old = 0;
    while (old < s->n && now-s->v[old].at >= 60000000) ++old;
    if (old) {
        s->n -= old;
        memmove(s->v, s->v+old, s->n*sizeof(Sample));
    }
}

void sample(Run *r, unsigned which, int64_t now, double ms)
{
    Samples *s = r->latency+which;
    if (!r->realtime || (r->socket_fd < 0 && r->out[STATUS].fd < 0)) return;
    if (s->n == s->cap) {
        prune(s, now);
        if (s->n == s->cap) {
            s->cap = s->cap ? 2*s->cap : 64;
            s->v = resize(s->v, s->cap*sizeof(Sample));
        }
    }
    s->v[s->n++] = (Sample){now, ms};
}

static int compare(const void *a, const void *b)
{
    double x = *(const double *)a, y = *(const double *)b;
    return (x > y) - (x < y);
}

static void latency(Run *r, Buffer *b)
{
    static const char *const names[] = {"group_final", "end_to_end", "keys", "evs_audit"};
    unsigned i;
    int64_t now = mono_us();
    format(b, ",\"latency_ms\":{");
    for (i = 0; i < (KCBS_ENABLE_KEYS ? METRICS : 2); ++i) {
        Samples *s = r->latency+i;
        comma(b);
        format(b, "\"%s\":", names[i]);
        prune(s, now);
        if (!s->n) string(b, NULL);
        else {
            size_t j;
            double *v = resize(NULL, s->n * sizeof(double));
            for (j = 0; j < s->n; ++j) v[j] = s->v[j].ms;
            qsort(v, s->n, sizeof(double), compare);
            format(b, "{\"p50\":%.3f,\"p95\":%.3f,\"max\":%.3f}",
                   v[(s->n-1)/2], v[s->n-1-s->n/20], v[s->n-1]);
            free(v);
        }
    }
    append(b, "}", 1);
}

static void counters(Buffer *b, const kcbs_stats *s)
{
    format(b, ",\"horizon\":{\"set\":%s,\"counter\":", BOOL(s->horizon_set));
    if (s->horizon_set) format(b, "%u", s->horizon);
    else string(b, NULL);
    format(b, "},\"counters\":{");
#define FIELD(k) do { comma(b); COUNT(b,s,k); } while (0)
    FIELD(records_read); FIELD(records_assigned);
    FIELD(rejected_bad_unit_crc); FIELD(rejected_unexpected_header);
    FIELD(records_odd_length); FIELD(packets_good); FIELD(packets_bad);
    FIELD(units); FIELD(packet_rows); FIELD(conflicts); FIELD(reassembly_failures);
    FIELD(complete_groups); FIELD(baseline_groups); FIELD(extra_groups);
    FIELD(missing_baseline); FIELD(words_lost); FIELD(words_masked_unknown);
    FIELD(words_partial); FIELD(packets_offered); FIELD(packets_pooled);
    FIELD(late_duplicate); FIELD(late_conflict); FIELD(late_new); FIELD(late_unclassified);
    FIELD(groups_final); FIELD(groups_held); FIELD(epochs); FIELD(groups_final_by_limit);
    FIELD(counters_confirmed);
#undef FIELD
    append(b, "}", 1);
}

static void words(Buffer *b, const uint64_t *v)
{
    format(b, "{\"exact\":%" PRIu64 ",\"masked_unknown\":%" PRIu64
           ",\"partial\":%" PRIu64 ",\"lost\":%" PRIu64 ",\"estimated\":%" PRIu64 "}",
           v[KCBS_WORD_EXACT], v[KCBS_WORD_MASKED_UNKNOWN], v[KCBS_WORD_PARTIAL],
           v[KCBS_WORD_LOST], v[KCBS_WORD_ESTIMATED]);
}

static void optional(Buffer *b, const char *key, int64_t x, int64_t unknown)
{
    format(b, ",\"%s\":", key);
    if (x == unknown) string(b, NULL);
    else format(b, "%" PRId64, x);
}

static void sources(Run *r, Buffer *b)
{
    size_t i, j;
    format(b, ",\"sources\":[");
    for (i = 0; i < r->nsources; ++i) {
        Source *s = r->sources+i;
        kcbs_meta *m = &s->last;
        kcbs_source_stats st = {.struct_size = sizeof st};
        Input *in = s->input;
        if (kcbs_get_source_stats(r->ctx, m->source_id, &st) == KCBS_OK) s->stats = st;
        comma(b);
        format(b, "{\"id\":\"%08x\",\"name\":", m->source_id);
        if (in->dump) string(b, in->name);
        else {
            for (j = 0; j < in->named; ++j) if (in->names[j].id == m->source_id) break;
            format(b, "%s", j == in->named ? "null" : in->names[j].json);
        }
        format(b, ",\"ended\":");
        string(b, s->reason);
        format(b, ",\"last_seq\":%u", m->seq);
        optional(b, "last_rx_time_us", m->rx_time_us, 0);
        optional(b, "freq_hz", m->freq_hz, 0);
        optional(b, "snr_cdb", m->snr_cdb, INT16_MIN);
#define FIELD(k) do { comma(b); COUNT(b,&s->stats,k); } while (0)
        FIELD(records_read); FIELD(records_assigned); FIELD(seq_gaps); FIELD(seq_frames_lost);
        FIELD(seq_duplicates); FIELD(seq_backward); FIELD(seq_resyncs); FIELD(units_contributed);
#undef FIELD
        comma(b); COUNT(b,s,drops);
        comma(b); COUNT(b,s,rejected_input);
        append(b, "}", 1);
    }
    format(b, "],\"drops\":%" PRIu64 ",\"rejected_input\":%" PRIu64 ",\"inputs\":[",
           r->drops, r->rejected_input);
    for (i = 0; i < r->ninputs; ++i) {
        Input *in = r->inputs+i;
        if (in->dump) continue;
        comma(b);
        format(b, "{\"spec\":");
        string(b, in->ep.spec);
#define FIELD(k) do { comma(b); COUNT(b,&in->stats,k); } while (0)
        FIELD(dropped_crc); FIELD(dropped_datagrams); FIELD(dropped_layout);
        FIELD(skipped_unknown); FIELD(truncated_bytes); FIELD(streams); FIELD(streams_stopped);
#undef FIELD
        append(b, "}", 1);
    }
    append(b, "]", 1);
}

static void stage(Buffer *b, const char *name, bool active)
{
    comma(b);
    format(b, "{\"name\":\"%s\",\"active\":%s,\"default\":true}", name, BOOL(active));
}

static void build(Run *r, Buffer *b)
{
    format(b, "\"schema\":\"kcbs-status-%u\",\"cadence\":\"%s\",\"build\":{\"library\":",
           KCBS_ENABLE_KEYS ? 2u : 1u, r->realtime ? "host-500ms" : "group");
    string(b, kcbs_version());
#if KCBS_ENABLE_DEMOD
    format(b, ",\"program\":\"%s " VERSION "\",\"git\":null,\"demod\":true",
           r->is_receiver ? "kcbs-receiver" : "kcbsd");
#else
    format(b, ",\"program\":\"" PROGRAM "\",\"git\":null,\"demod\":false");
#endif
#if KCBS_ENABLE_KEYS
    format(b, ",\"keys\":true,\"evs\":%s,\"evs_audit\":%s,\"keys_library\":",
           BOOL(r->keys.handle), BOOL(r->keys.audit));
    string(b, kcbs_keys_version());
    format(b, ",\"model_sha256\":");
    string(b, r->keys.ctx ? r->keys.sha : NULL);
#else
    format(b, ",\"keys\":false,\"evs\":false");
#endif
    format(b, "},\"service\":{\"id\":");
    if (r->service_seen) format(b, "\"%06X\"", r->service_id);
    else string(b, NULL);
    format(b, ",\"label\":%s,\"detected\":\"%s\"},\"stages\":[",
           r->label_json ? r->label_json : "null",
           r->matched ? "signalling" : r->detected ? "bytes" : "unconfirmed");
    stage(b, "salvage", true);
    stage(b, "pool", true);
#if KCBS_ENABLE_KEYS
    stage(b, "keys", r->keys.ctx != NULL);
    stage(b, "text", r->keys.ctx != NULL);
#endif
    append(b, "]", 1);
}

void status(Run *r)
{
    Buffer b = {0};
    int64_t rx = r->realtime ? utc_us() : r->last_rx;
    int64_t seconds = rx/1000000 - (rx%1000000 < 0);
    int msc = !r->have_group || (r->realtime && mono_us()-r->last_push >= 2400000)
              ? -1 : r->has_unit ? 0 : 1;
    if (r->socket_fd < 0 && r->out[STATUS].fd < 0) return;
    library_error(r, kcbs_get_stats(r->ctx, &r->stats));
#if KCBS_ENABLE_DEMOD
    if (r->is_receiver) receiver_status_prefix(r, &b, seconds, msc);
    else
#endif
    format(&b, "{\"timestamp\":%" PRId64 ",\"drm_time\":{\"valid\":false},"
           "\"status\":{\"io\":-1,\"time\":-1,\"frame\":-1,\"fac\":-1,\"sdc\":-1,\"msc\":%d},"
           "\"signal\":{\"if_level_db\":0.0,\"snr_db\":%.12g},"
           "\"frequency\":{\"dc_offset_hz\":0,\"sample_offset_hz\":0,\"sample_offset_ppm\":0},"
           "\"media\":{\"program_guide\":false,\"journaline\":false,\"slideshow\":false},\"kcbs\":{",
           seconds, msc, r->nsnr ? r->snr/r->nsnr/100 : 0);
    r->nsnr = 0;
    r->snr = 0;
    build(r, &b);
    counters(&b, &r->stats);
    format(&b, ",\"words\":");
    words(&b, r->words);
    format(&b, ",\"last_group\":");
    if (r->have_group) {
        format(&b, "{\"counter\":%u,\"complete\":%s,\"words\":", r->last_counter, BOOL(r->complete));
        words(&b, r->last_words);
        append(&b, "}", 1);
    } else string(&b, NULL);
#if KCBS_ENABLE_KEYS
    key_status(r, &b);
#else
    format(&b, ",\"keys\":{\"enabled\":false}");
#endif
    latency(r, &b);
    sources(r, &b);
    append(&b, "}}\n", 3);
    broadcast(r, &b);
    output(r, STATUS, b.s, b.n);
    release(&b);
}

void summary(Run *r)
{
    ReaderStats sum = {0};
    size_t i;
    for (i = 0; i < r->ninputs; ++i) {
        ReaderStats *s = &r->inputs[i].stats;
        if (r->inputs[i].dump) continue;
        sum.dropped_crc += s->dropped_crc;
        sum.dropped_datagrams += s->dropped_datagrams;
        sum.dropped_layout += s->dropped_layout;
        sum.skipped_unknown += s->skipped_unknown;
        sum.truncated_bytes += s->truncated_bytes;
    }
    fprintf(stderr, "records_read=%" PRIu64 " units=%" PRIu64 " complete_groups=%" PRIu64
            " drops=%" PRIu64 " rejected_input=%" PRIu64 " kcbx_output_drops=%" PRIu64
            " dropped_crc=%" PRIu64 " dropped_datagrams=%" PRIu64 " dropped_layout=%" PRIu64
            " skipped_unknown=%" PRIu64 " truncated_bytes=%" PRIu64,
            r->stats.records_read, r->stats.units, r->stats.complete_groups, r->drops,
            r->rejected_input, r->output_drops, sum.dropped_crc, sum.dropped_datagrams,
            sum.dropped_layout, sum.skipped_unknown, sum.truncated_bytes);
#if KCBS_ENABLE_KEYS
    if (r->keys.ctx)
        fprintf(stderr, " groups_accepted=%" PRIu64 " groups_accepted_idle=%" PRIu64
                " text_records_emitted=%" PRIu64, r->keys.stats.groups_accepted,
                r->keys.stats.groups_accepted_idle, r->keys.stats.text_records_emitted);
#endif
    fputc('\n', stderr);
}
