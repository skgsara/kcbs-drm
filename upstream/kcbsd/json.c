/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "util.h"

/* Decode escapes to UTF-8. A value may include an escaped zero byte. */
static size_t utf8(const uint8_t *p, size_t n)
{
    unsigned a = p[0];
    size_t len = a < 0x80 ? 1 : a < 0xc2 ? 0 : a < 0xe0 ? 2 :
                 a < 0xf0 ? 3 : a < 0xf5 ? 4 : 0;
    size_t i;
    if (n < len) return 0;
    for (i = 1; i < len; ++i) if ((p[i] & 0xc0) != 0x80) return 0;
    if ((a == 0xe0 && p[1] < 0xa0) || (a == 0xed && p[1] >= 0xa0) ||
        (a == 0xf0 && p[1] < 0x90) || (a == 0xf4 && p[1] >= 0x90)) return 0;
    return len;
}

void quote(Buffer *b, const void *data, size_t n)
{
    const uint8_t *p = data;
    append(b, "\"", 1);
    while (n) {
        size_t k = utf8(p, n);
        if (!k) { append(b, "\\ufffd", 6); k = 1; }
        else if (*p < 32) format(b, "\\u%04x", (unsigned)*p);
        else {
            if (*p == '"' || *p == '\\') append(b, "\\", 1);
            append(b, p, k);
        }
        p += k;
        n -= k;
    }
    append(b, "\"", 1);
}

void string(Buffer *b, const char *s)
{
    if (s) quote(b, s, strlen(s));
    else append(b, "null", 4);
}

typedef struct {
    const uint8_t *p, *end;
} Cursor;

static int peek(Cursor *c) { return c->p < c->end ? *c->p : -1; }
static bool take(Cursor *c, int ch)
{
    if (peek(c) != ch) return false;
    c->p++;
    return true;
}
static void space(Cursor *c)
{
    while (take(c, ' ') || take(c, '\r') || take(c, '\t') || take(c, '\n')) {}
}

static int code(Cursor *c)
{
    int i, u = 0;
    for (i = 0; i < 4; ++i) {
        int d = nibble(peek(c));
        if (d < 0) return -1;
        u = 16 * u + d;
        c->p++;
    }
    return u;
}

static bool escaped(Cursor *c, Buffer *b)
{
    const char *esc = "\"\\/bfnrt", *q;
    int u;
    if (peek(c) <= 0) return false;
    q = strchr(esc, peek(c));
    if (q) {
        append(b, &"\"\\/\b\f\n\r\t"[q-esc], 1);
        c->p++;
        return true;
    }
    if (!take(c, 'u') || (u = code(c)) < 0) return false;
    if (u >= 0xd800 && u < 0xdc00) {
        int lo;
        if (!take(c, '\\') || !take(c, 'u')) return false;
        lo = code(c);
        if (lo < 0xdc00 || lo > 0xdfff) return false;
        u = 0x10000 + (u - 0xd800) * 1024 + lo - 0xdc00;
    } else if (u >= 0xdc00 && u < 0xe000) return false;
    if (u < 128) format(b, "%c", u);
    else {
        if (u < 2048) format(b, "%c", 192 + (u >> 6));
        else {
            if (u < 65536) format(b, "%c", 224 + (u >> 12));
            else format(b, "%c%c", 240 + (u >> 18), 128 + ((u >> 12) & 63));
            format(b, "%c", 128 + ((u >> 6) & 63));
        }
        format(b, "%c", 128 + (u & 63));
    }
    return true;
}

static char *decode(Cursor *c, size_t *n)
{
    Buffer b = {0};
    if (!take(c, '"')) return NULL;
    while (peek(c) >= 32) {
        if (take(c, '"')) {
            append(&b, "", 0);
            *n = b.n;
            return b.s;
        }
        if (take(c, '\\')) {
            if (!escaped(c, &b)) break;
        } else {
            size_t k = utf8(c->p, (size_t)(c->end - c->p));
            if (!k) break;
            append(&b, c->p, k);
            c->p += k;
        }
    }
    release(&b);
    return NULL;
}

static bool digits(Cursor *c)
{
    const uint8_t *p = c->p;
    while (peek(c) >= '0' && peek(c) <= '9') c->p++;
    return p != c->p;
}

static bool number(Cursor *c)
{
    take(c, '-');
    if (!take(c, '0') && !digits(c)) return false;
    if (take(c, '.') && !digits(c)) return false;
    if (take(c, 'e') || take(c, 'E')) {
        if (!take(c, '-')) take(c, '+');
        return digits(c);
    }
    return true;
}

void free_json(Json *j)
{
    while (j) {
        Json *next = j->next;
        free_json(j->child);
        free(j->key);
        free(j->value);
        free(j);
        j = next;
    }
}

static Json *value(Cursor *c, unsigned depth)
{
    Json *j, **tail;
    const uint8_t *start;
    if (depth > 64) return NULL;
    space(c);
    start = c->p;
    j = resize(NULL, sizeof *j);
    *j = (Json){.type = peek(c)};
    if (j->type == '"') {
        if (!(j->value = decode(c, &j->size))) goto fail;
    } else if (take(c, '[') || take(c, '{')) {
        bool object = j->type == '{';
        int end = object ? '}' : ']';
        space(c);
        if (take(c, end)) return j;
        tail = &j->child;
        do {
            char *key = NULL;
            size_t n;
            space(c);
            if (object) {
                key = decode(c, &n);
                space(c);
                if (!key || strlen(key) != n || !take(c, ':')) { free(key); goto fail; }
            }
            *tail = value(c, depth + 1);
            if (!*tail) { free(key); goto fail; }
            (*tail)->key = key;
            tail = &(*tail)->next;
            j->size++;
            space(c);
        } while (take(c, ','));
        if (!take(c, end)) goto fail;
    } else {
        const char *literal = j->type == 'n' ? "null" : j->type == 't' ? "true" :
                              j->type == 'f' ? "false" : NULL;
        if (literal) {
            while (*literal) if (!take(c, *literal++)) goto fail;
        } else {
            j->type = '#';
            if (!number(c)) goto fail;
        }
        j->size = (size_t)(c->p - start);
        j->value = copy_n((const char *)start, j->size);
    }
    return j;
fail:
    free_json(j);
    return NULL;
}

Json *parse_json(const void *p, size_t n)
{
    Cursor c = {p, (const uint8_t *)p + n};
    Json *j = value(&c, 0);
    space(&c);
    if (c.p == c.end) return j;
    free_json(j);
    return NULL;
}

const Json *get(const Json *j, const char *key)
{
    if (j && j->type == '{')
        for (j = j->child; j; j = j->next)
            if (!strcmp(key, j->key)) return j;
    return NULL;
}

const char *str(const Json *j)
{
    return j && j->type == '"' && j->size == strlen(j->value) ? j->value : NULL;
}

bool equal(const Json *a, const Json *b)
{
    const Json *i, *j;
    if (!a || !b || a->type != b->type) return false;
    if (a->type == '#') return strtold(a->value, NULL) == strtold(b->value, NULL);
    if (a->size != b->size) return false;
    if (a->value) return !memcmp(a->value, b->value, a->size);
    j = b->child;
    for (i = a->child; i; i = i->next) {
        if (i->key) j = get(b, i->key);
        if (!equal(i, j)) return false;
        j = j->next;
    }
    return true;
}
