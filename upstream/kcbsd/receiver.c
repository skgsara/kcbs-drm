/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "host.h"

static Source *source(Run *r, uint32_t id)
{
    size_t i;
    for (i = 0; i < r->nsources; ++i)
        if (r->sources[i].last.source_id == id) return &r->sources[i];
    return NULL;
}

/* A drop or refusal can precede the first accepted record. Keep these
 * counts separately so such ids never create spurious status entries. */
static Pending *pending(Run *r, uint32_t id)
{
    size_t i;
    for (i = 0; i < r->npending; ++i)
        if (r->pending[i].id == id) return r->pending+i;
    if (i == MAX_NAMES) {
        memmove(r->pending, r->pending+1, (MAX_NAMES-1)*sizeof(Pending));
        --r->npending;
    }
    r->pending[r->npending] = (Pending){.id = id};
    return &r->pending[r->npending++];
}

void drop(Run *r, uint32_t id)
{
    Source *s = source(r, id);
    if (s) s->drops++;
    else pending(r, id)->drops++;
    r->drops++;
}

static void refuse(Run *r, uint32_t id, int rc)
{
    Source *s;
    int64_t now;
    if (rc == KCBS_E_NOMEM || rc == KCBS_E_STATE) {
        library_error(r, rc);
        return;
    }
    s = source(r, id);
    if (s) s->rejected_input++;
    else pending(r, id)->rejected_input++;
    r->rejected_input++;
    now = mono_us();
    r->refused++;
    if (!r->last_warning || now - r->last_warning >= 1000000) {
        fprintf(stderr, "kcbsd: refused %" PRIu64 " records, last source %08" PRIx32 ": %s\n",
                r->refused, id, kcbs_strerror(rc));
        r->last_warning = now;
        r->refused = 0;
    }
}

static Source *start_source(Run *r, uint32_t id)
{
    Source *s;
    size_t i;
    r->sources = resize(r->sources, (r->nsources+1)*sizeof(Source));
    s = r->sources + r->nsources++;
    *s = (Source){0};
    for (i = 0; i < r->npending; ++i) {
        if (r->pending[i].id == id) {
            s->drops = r->pending[i].drops;
            s->rejected_input = r->pending[i].rejected_input;
            r->pending[i] = r->pending[--r->npending];
            break;
        }
    }
    return s;
}

static void refresh(Run *r, Source *s)
{
    kcbs_source_stats st = {.struct_size = sizeof st};
    if (kcbs_get_source_stats(r->ctx, s->last.source_id, &st) == KCBS_OK) s->stats = st;
}

void end_source(Run *r, uint32_t id, uint32_t reason)
{
    Source *s = source(r, id);
    int rc = kcbs_end_source(r->ctx, id);
    size_t i, oldest = 0, ended = 0;
    track_source(r, 0, id);
    if (rc) { refuse(r, id, rc); return; }
    if (!s || s->ended) return;
    refresh(r, s);
    s->ended = ++r->ended_serial;
    s->reason = !reason ? "normal" : reason == 1 ? "disconnect" : "error";
    for (i = 0; i < r->nsources; ++i) {
        if (!r->sources[i].ended) continue;
        if (!ended || r->sources[oldest].ended > r->sources[i].ended) oldest = i;
        ++ended;
    }
    if (ended > MAX_ENDED) {
        --r->nsources;
        memmove(r->sources+oldest, r->sources+oldest+1, (r->nsources-oldest)*sizeof(Source));
    }
}

void expire_sources(Run *r, int64_t now)
{
    size_t i = 0;
    if (!r->idle) return;
    while (i < r->nsources) {
        Source *s = r->sources+i;
        if (!s->ended && !s->input->dump && now-s->arrived >= r->idle) {
            end_source(r, s->last.source_id, KCBX_END_DISCONNECT);
            i = 0;
        } else ++i;
    }
}

static Timing *lookup(Run *r, uint32_t c)
{
    size_t i;
    for (i = 0; i < r->ntiming; ++i)
        if (r->timing[i].counter == c) return r->timing+i;
    return NULL;
}

static void remember(Run *r, Timing t)
{
    Timing *slot = lookup(r, t.counter);
    if (slot) { slot->last = t.last; return; }
    if (r->ntiming == r->timing_cap) {
        r->timing_cap = r->timing_cap ? r->timing_cap*2 : 16;
        r->timing = resize(r->timing, r->timing_cap*sizeof(Timing));
    }
    r->timing[r->ntiming++] = t;
}

/* L1 has already classified the record. Only A and C can offer on
 * phase 0, only B on phase 2. Use the offer counts to associate the
 * original receive times, including C's retroactive assignment. */
static void associate(Run *r, Source *s, const Record *rec, uint64_t offered, uint64_t pooled)
{
    const uint8_t *p = rec->bytes;
    Timing t = {0, rec->meta.rx_time_us, rec->meta.rx_time_us};
    unsigned phase = 3;
    if (rec->unit || rec->len == KCBS_RECORD_BYTES) {
        unsigned i = rec->unit ? 664 : 3*182 + 1 + 664 - 3*179;
        phase = p[rec->unit ? 1 : 2] >> 4;
        t.counter = (uint32_t)p[i] << 24 | p[i+1] << 16 | p[i+2] << 8 | p[i+3];
    }
    if (pooled && phase == 0) {
        unsigned i, count = 0;
        for (i = 0; i < 4; ++i) {
            const uint8_t *q = p+i*(rec->unit ? 179 : 182);
            if (rec->unit ? ((rec->ok >> i) & 1) != 0 :
                kcbs_crc16(q, 180) == (uint16_t)(q[180]*256 + q[181])) count++;
        }
        if (offered > count) {
            Timing prev = {t.counter-1, s->window[1].first, s->window[2].last};
            if (pooled > count || lookup(r, prev.counter) ||
                (pooled == offered-count && pooled != count)) {
                remember(r, prev);
                pooled -= offered-count;
            }
        }
        if (pooled) remember(r, t);
    } else if (pooled && phase == 2) {
        Timing prev = s->window[1];
        prev.last = t.last;
        remember(r, prev);
    }
    s->window[0] = s->window[1];
    s->window[1] = s->window[2];
    s->window[2] = t;
}

static void final_group(Run *r, const kcbs_event *ev)
{
    Group g = {.counter = ev->counter, .flags = ev->group_flags};
    Timing *slot = lookup(r, ev->counter);
    Timing t = {.counter = ev->counter};
    Buffer a = {0}, b = {0};
    unsigned i;
    if (slot) { t = *slot; *slot = r->timing[--r->ntiming]; }
    if (r->realtime && t.last)
        sample(r, FINAL_TIME, mono_us(), ((double)utc_us() - (double)t.last)/1000);
    memcpy(g.words, ev->words, sizeof g.words);
    memcpy(g.states, ev->word_states, sizeof g.states);
    memcpy(g.masks, ev->known_masks, sizeof g.masks);
#if KCBS_ENABLE_KEYS
    if (r->keys.ctx) solve(r, &g, t);
#endif
    if (r->out[G192].fd >= 0 || r->out[MIME].fd >= 0) {
        frames(&r->frames, &g, r->out[G192].fd >= 0 ? &a : NULL,
               r->out[MIME].fd >= 0 ? &b : NULL);
        output(r, G192, a.s, a.n);
        output(r, MIME, b.s, b.n);
        release(&a);
        release(&b);
    }
    if (r->out[WIRE].ep.spec) {
        uint8_t payload[KCBX_GROUP_PAYLOAD_BYTES];
        group_payload(&g, payload);
        wire(r, KCBX_KIND_GROUP, r->sequence++, 0, payload, sizeof payload);
    }
#if KCBS_ENABLE_KEYS
    if (r->keys.ctx) text_events(r);
#endif
    memset(r->last_words, 0, sizeof r->last_words);
    for (i = 0; i < 60; ++i) {
        r->words[g.states[i]]++;
        r->last_words[g.states[i]]++;
    }
    r->have_group = true;
    r->complete = (g.flags & KCBS_GROUP_COMPLETE) != 0;
    r->last_counter = g.counter;
    r->has_unit = r->present != 0;
    r->present = 0;
    if (!r->realtime) status(r);
    else {
        if (t.first) sample(r, END_TIME, mono_us(), ((double)utc_us() - (double)t.first)/1000);
        heartbeat(r);
    }
}

static void poll_events(Run *r)
{
    kcbs_event ev = {.struct_size = sizeof ev};
    int rc;
    while ((rc = kcbs_poll(r->ctx, &ev)) == KCBS_EVENT) {
        if (r->report.enabled) collect(&r->report, &ev);
        switch (ev.type) {
        case KCBS_EV_UNIT:
            r->detected = true;
            r->present |= (uint8_t)(1u << ev.phase);
#if KCBS_ENABLE_KEYS
            memcpy(r->keys.tails[ev.phase], ev.du+KCBS_TAIL_OFFSET, 16);
#endif
            break;
        case KCBS_EV_GROUP: final_group(r, &ev); break;
        case KCBS_EV_EPOCH:
            r->frames.started = false;
#if KCBS_ENABLE_KEYS
            if (r->keys.ctx) {
                library_error(r, kcbs_keys_epoch(r->keys.ctx));
                text_events(r);
                r->keys.history = 0;
            }
#endif
            break;
        default: break;
        }
        if (r->error) break;
    }
    if (rc < 0) library_error(r, rc);
    library_error(r, kcbs_get_stats(r->ctx, &r->stats));
}

void push(Run *r, Input *in, const Record *rec)
{
    uint32_t id = rec->meta.source_id;
    Source *s;
    kcbs_stats before = r->stats;
    int rc;
    if (stopping || r->error) { if (r->realtime) drop(r, id); return; }
    rc = rec->unit ? kcbs_push_unit(r->ctx, &rec->meta, rec->bytes, rec->ok)
                   : kcbs_push_msc(r->ctx, &rec->meta, rec->bytes, rec->len);
    if (rc != KCBS_OK) { refuse(r, id, rc); return; }
    library_error(r, kcbs_get_stats(r->ctx, &r->stats));
    s = source(r, id);
    if (!s) s = start_source(r, id);
    s->arrived = rec->arrived;
    if (!in->dump) track_source(r, rec->stream, id);
    if (r->stats.records_read != before.records_read) {
        s->ended = 0;
        s->reason = NULL;
        s->input = in;
        s->last = rec->meta;
        r->last_rx = rec->meta.rx_time_us;
        if (r->realtime) r->last_push = mono_us();
        if (rec->meta.snr_cdb != INT16_MIN) {
            r->snr += rec->meta.snr_cdb;
            r->nsnr++;
        }
        if (r->realtime || r->model_path)
            associate(r, s, rec, r->stats.packets_offered-before.packets_offered,
                      r->stats.packets_pooled-before.packets_pooled);
    }
    if (r->realtime && r->stats.counters_confirmed != before.counters_confirmed)
        r->confirmed = mono_us();
    poll_events(r);
    if (before.units != r->stats.units) {
        size_t i;
        for (i = 0; i < r->nsources; ++i)
            if (r->sources[i].ended) refresh(r, r->sources+i);
    }
    refresh(r, s);
}

void flush(Run *r, bool last)
{
    library_error(r, kcbs_flush(r->ctx));
    if (!r->error) poll_events(r);
    r->ntiming = 0;
#if KCBS_ENABLE_KEYS
    if (last && r->keys.ctx && !r->error) {
        library_error(r, kcbs_keys_flush(r->keys.ctx));
        text_events(r);
    }
#else
    (void)last;
#endif
}
