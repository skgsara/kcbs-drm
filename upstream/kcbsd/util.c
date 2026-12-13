/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "util.h"
#include <stdarg.h>
#include <time.h>
#include <limits.h>

void *resize(void *p, size_t n)
{
    p = realloc(p, n ? n : 1);
    if (!p) {
        fprintf(stderr, "kcbsd: out of memory\n");
        exit(5);
    }
    return p;
}

char *copy_n(const char *s, size_t n)
{
    char *p = resize(NULL, n + 1);
    memcpy(p, s, n);
    p[n] = 0;
    return p;
}

static int64_t now(clockid_t clock)
{
    struct timespec t;
    if (clock_gettime(clock, &t) != 0) {
        perror("clock_gettime");
        exit(5);
    }
    return t.tv_sec * INT64_C(1000000) + t.tv_nsec / 1000;
}

int64_t mono_us(void) { return now(CLOCK_MONOTONIC); }
int64_t utc_us(void) { return now(CLOCK_REALTIME); }

uint16_t le16(const uint8_t *p) { return p[0] | p[1] << 8; }
uint32_t le32(const uint8_t *p) { return le16(p) | (uint32_t)le16(p + 2) << 16; }
void put16(uint8_t *p, uint16_t x) { p[0] = (uint8_t)x; p[1] = x >> 8; }
void put32(uint8_t *p, uint32_t x) { put16(p, x); put16(p + 2, x >> 16); }
void put64(uint8_t *p, uint64_t x) { put32(p, x); put32(p + 4, x >> 32); }

void hex(const uint8_t *p, size_t n, char *out)
{
    static const char digits[] = "0123456789abcdef";
    while (n--) {
        *out++ = digits[*p >> 4];
        *out++ = digits[*p++ & 15];
    }
    *out = 0;
}

int nibble(int c)
{
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}

static void room(Buffer *b, size_t extra)
{
    if (extra >= SIZE_MAX / 2 - b->n) {
        fprintf(stderr, "kcbsd: buffer too large\n");
        exit(5);
    }
    if (b->n + extra + 1 > b->capacity) {
        b->capacity = 2 * (b->n + extra) + 1;
        b->s = resize(b->s, b->capacity);
    }
}

void append(Buffer *b, const void *p, size_t n)
{
    room(b, n);
    if (n) memcpy(b->s + b->n, p, n);
    b->n += n;
    b->s[b->n] = 0;
}

void format(Buffer *b, const char *fmt, ...)
{
    va_list ap, again;
    int n;
    room(b, 64);
    va_start(ap, fmt);
    va_copy(again, ap);
    n = vsnprintf(b->s + b->n, b->capacity - b->n, fmt, ap);
    va_end(ap);
    if (n < 0) {
        fprintf(stderr, "kcbsd: formatting failed\n");
        exit(5);
    }
    if ((size_t)n >= b->capacity - b->n) {
        room(b, (size_t)n);
        vsnprintf(b->s + b->n, b->capacity - b->n, fmt, again);
    }
    va_end(again);
    b->n += (size_t)n;
}

void release(Buffer *b) { free(b->s); *b = (Buffer){0}; }
void comma(Buffer *b)
{
    if (b->n && b->s[b->n-1] != '[' && b->s[b->n-1] != '{') append(b, ",", 1);
}

uint8_t *read_file(const char *path, size_t *len)
{
    Buffer b = {0};
    char buf[16384];
    FILE *f = fopen(path, "rb");
    if (!f) return NULL;
    for (;;) {
        size_t n = fread(buf, 1, sizeof buf, f);
        append(&b, buf, n);
        if (n < sizeof buf) break;
    }
    if (ferror(f)) release(&b);
    fclose(f);
    *len = b.n;
    return (uint8_t *)b.s;
}
