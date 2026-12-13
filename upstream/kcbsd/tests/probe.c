/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "formats.h"
#include <assert.h>

static void record(void *arg, const kcbx_header *h, const uint8_t *p)
{
    Buffer *b = arg;
    char *value = resize(NULL, 2*h->payload_bytes + 1);
    hex(p, h->payload_bytes, value);
    comma(b);
    format(b, "{\"kind\":%u,\"source_id\":%u,\"seq\":%u,\"rx_time_us\":%" PRId64
           ",\"payload_bytes\":%u,\"crc32\":%u,\"payload_hex\":\"%s\"}",
           h->kind, h->source_id, h->seq, h->rx_time_us, h->payload_bytes, h->crc32, value);
    free(value);
}

static void reader(const uint8_t *p, size_t n, bool udp)
{
    Buffer b = {0};
    Reader r = {0};
    ReaderStats s = {0};
    const char *error = NULL;
    size_t i;
    format(&b, "{\"records\":[");
    if (udp) error = feed(&r, &s, true, p, n, record, &b);
    else for (i = 0; i < n && !error; ++i)
        error = feed(&r, &s, false, p+i, 1, record, &b);
    finish(&r, &s);
    format(&b, "],\"error\":");
    string(&b, error);
    comma(&b); COUNT(&b,&s,dropped_crc);
    comma(&b); COUNT(&b,&s,dropped_datagrams);
    comma(&b); COUNT(&b,&s,dropped_layout);
    comma(&b); COUNT(&b,&s,skipped_unknown);
    comma(&b); COUNT(&b,&s,truncated_bytes);
    printf("%s}\n", b.s);
    release(&b);
}

static void write_frames(const uint8_t *p, size_t n, bool mime)
{
    Buffer b = {0};
    Frames f = {0};
    if (mime) append(&b, MIME_HEADER, sizeof MIME_HEADER-1);
    while (n) {
        Group g = {0};
        assert(n >= 2045);
        if (p[0]) f.started = false;
        g.counter = le32(p+1);
        memcpy(g.states, p+5, 60);
        memcpy(g.words, p+65, 1980);
        frames(&f, &g, mime ? NULL : &b, mime ? &b : NULL);
        p += 2045;
        n -= 2045;
    }
    if (b.n) fwrite(b.s, 1, b.n, stdout);
    release(&b);
}

int main(int argc, char **argv)
{
    uint8_t *p = resize(NULL, 1<<21);
    size_t n = fread(p, 1, 1<<21, stdin);
    assert(argc >= 2 && n < (1<<21));
    if (!strcmp(argv[1], "write")) {
        Buffer b = {0};
        assert(argc == 6);
        pack(&b, atoi(argv[2]), strtoul(argv[3], NULL, 10), strtoul(argv[4], NULL, 10),
             strtoll(argv[5], NULL, 10), p, n);
        fwrite(b.s, 1, b.n, stdout);
        release(&b);
    } else if (!strcmp(argv[1], "crc")) printf("%u\n", crc32(p, n));
    else if (!strcmp(argv[1], "id")) printf("%u\n", kcbs_source_id(p, n));
    else if (!strcmp(argv[1], "g192") || !strcmp(argv[1], "mime"))
        write_frames(p, n, !strcmp(argv[1], "mime"));
    else reader(p, n, !strcmp(argv[1], "datagram"));
    free(p);
    return 0;
}
