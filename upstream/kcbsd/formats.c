/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "formats.h"

uint32_t crc32(const void *data, size_t n)
{
    const uint8_t *p = data;
    uint32_t c = UINT32_MAX;
    while (n--) {
        unsigned i;
        c ^= *p++;
        for (i = 0; i < 8; ++i)
            c = (c >> 1) ^ ((c & 1) ? KCBX_CRC32_POLY_REFLECTED : 0);
    }
    return ~c;
}

void pack(Buffer *out, unsigned kind, uint32_t id, uint32_t seq, int64_t rx,
          const void *payload, size_t n)
{
    uint8_t h[32] = {'K','C','B','X', KCBX_VERSION, (uint8_t)kind, 32};
    size_t start = out->n;
    put32(h+8, (uint32_t)n);
    put32(h+12, id);
    put32(h+16, seq);
    put64(h+20, (uint64_t)rx);
    append(out, h, sizeof h);
    append(out, payload, n);
    put32((uint8_t *)out->s + start + 28, crc32(out->s + start, 32 + n));
}

static const char *header(const uint8_t *p, size_t *want)
{
    if (memcmp(p, "KCBX", 4)) return "bad_magic";
    if (p[4] != KCBX_VERSION) return "bad_version";
    if (le16(p+6) < 32) return "bad_header_bytes";
    if (le32(p+8) > KCBX_MAX_PAYLOAD_BYTES) return "bad_payload_bytes";
    *want = le16(p+6) + le32(p+8);
    return NULL;
}

static const char *deliver(ReaderStats *s, uint8_t *p, size_t n, Delivery fn, void *arg)
{
    kcbx_header h;
    bool valid;
    uint64_t rx = le32(p+20) | (uint64_t)le32(p+24) << 32;
    h.version = p[4];
    h.kind = p[5];
    h.header_bytes = le16(p+6);
    h.payload_bytes = le32(p+8);
    h.source_id = le32(p+12);
    h.seq = le32(p+16);
    h.rx_time_us = rx <= INT64_MAX ? (int64_t)rx : -1 - (int64_t)~rx;
    h.crc32 = le32(p+28);
    put32(p+28, 0);
    if (crc32(p, n) != h.crc32) { s->dropped_crc++; return "bad_crc"; }
    p += h.header_bytes;
    n = h.payload_bytes;
    switch (h.kind) {
    case KCBX_KIND_MSC: valid = n >= 17; break;
    case KCBX_KIND_UNIT: valid = n == KCBX_UNIT_PAYLOAD_BYTES; break;
    case KCBX_KIND_SERVICE: valid = n >= 22 && n >= 22u + le16(p+20); break;
    case KCBX_KIND_HELLO: valid = true; break;
    case KCBX_KIND_END: valid = n == 4; break;
    case KCBX_KIND_GROUP: valid = n == KCBX_GROUP_PAYLOAD_BYTES; break;
    case KCBX_KIND_TEXT: valid = n >= 16 && n == 16u + le16(p+12); break;
    default: s->skipped_unknown++; return NULL;
    }
    if (valid) fn(arg, &h, p);
    else s->dropped_layout++;
    return NULL;
}

/* Stream readers retain only the unfinished record between calls. */
const char *feed(Reader *r, ReaderStats *s, bool udp, const uint8_t *p, size_t n,
                 Delivery fn, void *arg)
{
    const char *error;
    if (udp) {
        size_t want;
        if (n < 32 || header(p, &want) || n != want) {
            s->dropped_datagrams++;
            return NULL;
        }
        append(&r->bytes, p, n);
        deliver(s, (uint8_t *)r->bytes.s, n, fn, arg);
        r->bytes.n = 0;
        return NULL;
    }
    while (n) {
        size_t left = (r->target ? r->target : 32) - r->bytes.n;
        size_t chunk = n < left ? n : left;
        append(&r->bytes, p, chunk);
        p += chunk;
        n -= chunk;
        if (chunk < left) break;
        if (!r->target) {
            error = header((uint8_t *)r->bytes.s, &r->target);
            if (error) goto stop;
            if (r->target > 32) continue;
        }
        error = deliver(s, (uint8_t *)r->bytes.s, r->bytes.n, fn, arg);
        r->target = r->bytes.n = 0;
        if (error) goto stop;
    }
    return NULL;
stop:
    r->target = r->bytes.n = 0;
    s->streams_stopped++;
    return error;
}

void finish(Reader *r, ReaderStats *s)
{
    s->truncated_bytes += r->bytes.n;
    release(&r->bytes);
    r->target = 0;
}

void group_payload(const Group *g, uint8_t p[KCBX_GROUP_PAYLOAD_BYTES])
{
    unsigned i;
    put32(p, g->counter);
    put32(p+4, g->flags);
    p += 8;
    for (i = 0; i < 60; ++i, p += 42) {
        p[0] = g->states[i];
        memcpy(p+1, g->words[i], 33);
        put64(p+34, g->masks[i]);
    }
}

static void frame(Buffer *g192, Buffer *mime, const uint8_t *w)
{
    if (g192) {
        if (!w) append(g192, "\x20\x6b\0\0", 4);
        else {
            unsigned i;
            uint8_t buf[532] = {0x21, 0x6b, 8, 1};
            for (i = 0; i < 264; ++i)
                buf[4 + i*2] = w[i/8] & (128 >> (i%8)) ? 0x81 : 0x7f;
            append(g192, buf, sizeof buf);
        }
    }
    if (mime) {
        append(mime, w ? "\x04" : "\x0e", 1);
        if (w) append(mime, w, 33);
    }
}

void frames(Frames *f, const Group *g, Buffer *g192, Buffer *mime)
{
    uint32_t d = g->counter - f->counter;
    unsigned i;
    if (f->started && d >= 2 && d <= 65)
        for (i = 0; i < (d-1)*60; ++i) frame(g192, mime, NULL);
    for (i = 0; i < 60; ++i)
        frame(g192, mime, g->states[i] == KCBS_WORD_EXACT ? g->words[i] : NULL);
    f->counter = g->counter;
    f->started = true;
}
