/* SPDX-License-Identifier: GPL-2.0-or-later */
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "kcbs.h"
#include "kcbs_keys.h"
#include "kcbs_keys_internal.h"

/* ---- Minimal strict JSON DOM parser for test vectors ---- */

typedef enum json_type {
    J_NULL = 0,
    J_BOOL,
    J_NUM,
    J_STR,
    J_ARR,
    J_OBJ
} json_type;

typedef struct json_val json_val;

typedef struct json_kv {
    char *key;
    json_val *val;
} json_kv;

struct json_val {
    json_type type;
    int bool_v;
    double num_v;
    uint64_t u64_v;
    int64_t i64_v;
    char *str;
    size_t str_len;
    json_val **items;
    size_t count;
    json_kv *kvs;
};

static void json_free(json_val *v)
{
    size_t i;
    if (v == NULL) {
        return;
    }
    if (v->type == J_STR) {
        free(v->str);
    } else if (v->type == J_ARR) {
        for (i = 0u; i < v->count; i++) {
            json_free(v->items[i]);
        }
        free(v->items);
    } else if (v->type == J_OBJ) {
        for (i = 0u; i < v->count; i++) {
            free(v->kvs[i].key);
            json_free(v->kvs[i].val);
        }
        free(v->kvs);
    }
    free(v);
}

static const char *skip_ws(const char *p)
{
    while (*p == ' ' || *p == '\t' || *p == '\n' || *p == '\r') {
        p++;
    }
    return p;
}

static int hex_nibble(char c)
{
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return 10 + (c - 'a');
    if (c >= 'A' && c <= 'F') return 10 + (c - 'A');
    return -1;
}

static uint16_t parse_u4(const char **pp)
{
    const char *p = *pp;
    uint16_t v = 0u;
    int i;
    for (i = 0; i < 4; i++) {
        int d = hex_nibble(p[i]);
        assert(d >= 0);
        v = (uint16_t)((v << 4) | (uint16_t)d);
    }
    *pp = p + 4;
    return v;
}

static char *parse_json_str(const char **pp, size_t *len_out)
{
    const char *p = *pp;
    size_t cap = 64u;
    size_t len = 0u;
    char *buf = (char *)malloc(cap);

    assert(buf != NULL);
    assert(*p == '"');
    p++;

    while (*p != '\0' && *p != '"') {
        uint8_t ch = (uint8_t)*p++;
        if (len + 8u >= cap) {
            cap *= 2u;
            buf = (char *)realloc(buf, cap);
            assert(buf != NULL);
        }
        if (ch == '\\') {
            char esc = *p++;
            if (esc == '"' || esc == '\\' || esc == '/') {
                buf[len++] = esc;
            } else if (esc == 'b') {
                buf[len++] = '\b';
            } else if (esc == 'f') {
                buf[len++] = '\f';
            } else if (esc == 'n') {
                buf[len++] = '\n';
            } else if (esc == 'r') {
                buf[len++] = '\r';
            } else if (esc == 't') {
                buf[len++] = '\t';
            } else if (esc == 'u') {
                uint16_t u1 = parse_u4(&p);
                uint32_t cp = u1;
                if (u1 >= 0xD800u && u1 <= 0xDBFFu) {
                    assert(p[0] == '\\' && p[1] == 'u');
                    p += 2;
                    {
                        uint16_t u2 = parse_u4(&p);
                        assert(u2 >= 0xDC00u && u2 <= 0xDFFFu);
                        cp = UINT32_C(0x10000)
                            + ((((uint32_t)u1 - UINT32_C(0xD800)) << 10)
                               | ((uint32_t)u2 - UINT32_C(0xDC00)));
                    }
                }
                if (cp <= 0x7Fu) {
                    buf[len++] = (char)cp;
                } else if (cp <= 0x7FFu) {
                    buf[len++] = (char)(0xC0u | (cp >> 6));
                    buf[len++] = (char)(0x80u | (cp & 0x3Fu));
                } else if (cp <= 0xFFFFu) {
                    buf[len++] = (char)(0xE0u | (cp >> 12));
                    buf[len++] = (char)(0x80u | ((cp >> 6) & 0x3Fu));
                    buf[len++] = (char)(0x80u | (cp & 0x3Fu));
                } else {
                    buf[len++] = (char)(0xF0u | (cp >> 18));
                    buf[len++] = (char)(0x80u | ((cp >> 12) & 0x3Fu));
                    buf[len++] = (char)(0x80u | ((cp >> 6) & 0x3Fu));
                    buf[len++] = (char)(0x80u | (cp & 0x3Fu));
                }
            } else {
                assert(0 && "bad json escape");
            }
        } else {
            buf[len++] = (char)ch;
        }
    }
    assert(*p == '"');
    p++;
    buf[len] = '\0';
    *pp = p;
    if (len_out != NULL) {
        *len_out = len;
    }
    return buf;
}

static json_val *parse_json_val(const char **pp)
{
    const char *p = skip_ws(*pp);
    json_val *v = (json_val *)calloc(1u, sizeof(*v));
    assert(v != NULL);

    if (*p == 'n') {
        assert(strncmp(p, "null", 4u) == 0);
        v->type = J_NULL;
        *pp = p + 4;
    } else if (*p == 't') {
        assert(strncmp(p, "true", 4u) == 0);
        v->type = J_BOOL;
        v->bool_v = 1;
        *pp = p + 4;
    } else if (*p == 'f') {
        assert(strncmp(p, "false", 5u) == 0);
        v->type = J_BOOL;
        v->bool_v = 0;
        *pp = p + 5;
    } else if (*p == '"') {
        v->type = J_STR;
        v->str = parse_json_str(&p, &v->str_len);
        *pp = p;
    } else if (*p == '[') {
        size_t cap = 8u;
        v->type = J_ARR;
        v->items = (json_val **)malloc(cap * sizeof(json_val *));
        assert(v->items != NULL);
        p = skip_ws(p + 1);
        if (*p != ']') {
            for (;;) {
                if (v->count == cap) {
                    cap *= 2u;
                    v->items = (json_val **)realloc(v->items, cap * sizeof(json_val *));
                    assert(v->items != NULL);
                }
                v->items[v->count++] = parse_json_val(&p);
                p = skip_ws(p);
                if (*p == ',') {
                    p = skip_ws(p + 1);
                    continue;
                }
                break;
            }
        }
        assert(*p == ']');
        *pp = p + 1;
    } else if (*p == '{') {
        size_t cap = 8u;
        v->type = J_OBJ;
        v->kvs = (json_kv *)malloc(cap * sizeof(json_kv));
        assert(v->kvs != NULL);
        p = skip_ws(p + 1);
        if (*p != '}') {
            for (;;) {
                size_t klen = 0u;
                if (v->count == cap) {
                    cap *= 2u;
                    v->kvs = (json_kv *)realloc(v->kvs, cap * sizeof(json_kv));
                    assert(v->kvs != NULL);
                }
                assert(*p == '"');
                v->kvs[v->count].key = parse_json_str(&p, &klen);
                p = skip_ws(p);
                assert(*p == ':');
                p = skip_ws(p + 1);
                v->kvs[v->count].val = parse_json_val(&p);
                v->count++;
                p = skip_ws(p);
                if (*p == ',') {
                    p = skip_ws(p + 1);
                    continue;
                }
                break;
            }
        }
        assert(*p == '}');
        *pp = p + 1;
    } else {
        char *endp = NULL;
        v->type = J_NUM;
        v->num_v = strtod(p, &endp);
        assert(endp != p);
        v->i64_v = (int64_t)strtoll(p, NULL, 10);
        v->u64_v = (uint64_t)strtoull(p, NULL, 10);
        *pp = endp;
    }
    return v;
}

static const json_val *jget(const json_val *obj, const char *key)
{
    size_t i;
    assert(obj != NULL && obj->type == J_OBJ);
    for (i = 0u; i < obj->count; i++) {
        if (strcmp(obj->kvs[i].key, key) == 0) {
            return obj->kvs[i].val;
        }
    }
    assert(0 && "missing json key");
    return NULL;
}

static char *read_entire_file(const char *path, size_t *len_out)
{
    FILE *fp = fopen(path, "rb");
    long sz;
    char *buf;
    size_t rd;

    assert(fp != NULL);
    assert(fseek(fp, 0L, SEEK_END) == 0);
    sz = ftell(fp);
    assert(sz >= 0L);
    assert(fseek(fp, 0L, SEEK_SET) == 0);
    buf = (char *)malloc((size_t)sz + 1u);
    assert(buf != NULL);
    rd = fread(buf, 1u, (size_t)sz, fp);
    assert(rd == (size_t)sz);
    buf[rd] = '\0';
    fclose(fp);
    if (len_out != NULL) {
        *len_out = rd;
    }
    return buf;
}

static json_val *load_json_file(const char *dir, const char *rel)
{
    char path[1024];
    char *raw;
    const char *p;
    json_val *doc;

    snprintf(path, sizeof(path), "%s/%s", dir, rel);
    raw = read_entire_file(path, NULL);
    p = raw;
    doc = parse_json_val(&p);
    free(raw);
    return doc;
}

static uint8_t *decode_hex(const char *hex, size_t hex_len, size_t *out_len)
{
    size_t n;
    uint8_t *buf;
    size_t i;

    assert((hex_len % 2u) == 0u);
    n = hex_len / 2u;
    buf = (uint8_t *)malloc(n > 0u ? n : 1u);
    assert(buf != NULL);
    for (i = 0u; i < n; i++) {
        int hi = hex_nibble(hex[2u * i]);
        int lo = hex_nibble(hex[2u * i + 1u]);
        assert(hi >= 0 && lo >= 0);
        buf[i] = (uint8_t)((hi << 4) | lo);
    }
    *out_len = n;
    return buf;
}

static void sha256_hex(const uint8_t *data, size_t len, char out_hex[65])
{
    static const char hx[] = "0123456789abcdef";
    uint8_t dig[32];
    size_t i;

    kcbs_keys_sha256(data, len, dig);
    for (i = 0u; i < 32u; i++) {
        out_hex[2u * i] = hx[dig[i] >> 4];
        out_hex[2u * i + 1u] = hx[dig[i] & 0xFu];
    }
    out_hex[64] = '\0';
}

static double d_abs(double x) { return (x < 0.0) ? -x : x; }
static float f_abs(float x) { return (x < 0.0f) ? -x : x; }

/* ---- Text vectors T01..T17 + T18 ---- */

static void test_t01_to_t17(const char *vec_dir)
{
    static const char *const files[17] = {
        "text/T01-single-nonfinal.json",
        "text/T02-carousel-final-sequence.json",
        "text/T03-b0-bits-and-long-body.json",
        "text/T04-exact-block-zero-pad.json",
        "text/T05-bad-crc-and-bad-pad.json",
        "text/T06-missing-fill-after-nonfinal.json",
        "text/T07-final-followed-by-fill-rejected.json",
        "text/T08-final-eof-and-partial-tail.json",
        "text/T09-known-bytes-map.json",
        "text/T10-charset-gate-hangul-ascii-hanja-units.json",
        "text/T11-charset-gate-rejects-and-ubbbb-pair.json",
        "text/T12-koryofront-extended-excluded.json",
        "text/T13-no-charset-gate-flag.json",
        "text/T14-max-length-and-utf8.json",
        "text/T15-nested-record-advance.json",
        "text/T16-unaligned-trailing-bytes.json",
        "text/T17-odd-length-rejected.json"
    };
    size_t idx;

    for (idx = 0u; idx < 17u; idx++) {
        json_val *doc = load_json_file(vec_dir, files[idx]);
        const json_val *inp_hex = jget(doc, "input_hex");
        const json_val *known_v = jget(doc, "known_hex");
        const json_val *no_gate = jget(doc, "no_charset_gate");
        const json_val *exp = jget(jget(doc, "expected"), "records");
        size_t in_len = 0u;
        uint8_t *in_buf = decode_hex(inp_hex->str, inp_hex->str_len, &in_len);
        uint8_t *known_buf = NULL;
        size_t known_len = 0u;
        uint32_t flags = no_gate->bool_v ? KCBS_TEXT_NO_CHARSET_GATE : 0u;
        kcbs_text_event events[16];
        size_t total = 0u;
        size_t j;

        if (known_v->type == J_STR) {
            known_buf = decode_hex(known_v->str, known_v->str_len, &known_len);
            assert(known_len == in_len);
        }

        assert(kcbs_text_parse_buffer(in_buf, known_buf, in_len, flags,
                                      events, 16u, &total) == KCBS_OK);
        assert(total == exp->count);

        for (j = 0u; j < total; j++) {
            const json_val *er = exp->items[j];
            const kcbs_text_event *got = &events[j];
            const json_val *txt = jget(er, "text");
            uint8_t exp_flags = (uint8_t)(
                (jget(er, "item_toggle")->i64_v ? KCBS_TEXT_FLAG_ITEM_TOGGLE : 0u) |
                (jget(er, "final")->bool_v ? KCBS_TEXT_FLAG_FINAL : 0u) |
                (jget(er, "charset_gated")->bool_v ? KCBS_TEXT_FLAG_CHARSET_GATED : 0u));

            assert(got->struct_size == sizeof(*got));
            assert(got->offset == (uint32_t)jget(er, "offset")->u64_v);
            assert(got->size == (uint32_t)jget(er, "size")->u64_v);
            assert(got->start_counter == 0u);
            assert(got->start_phase == 0u);
            assert(got->block_count == (uint8_t)jget(er, "block_count")->u64_v);
            assert(got->header0 == (uint8_t)jget(er, "header0")->u64_v);
            assert(got->header1 == (uint8_t)jget(er, "header1")->u64_v);
            assert(got->flags == exp_flags);
            assert(got->sequence == (uint8_t)jget(er, "sequence")->u64_v);
            assert(got->body_length == (uint16_t)jget(er, "body_length")->u64_v);
            assert(got->utf8_bytes == (uint16_t)jget(er, "utf8_bytes")->u64_v);
            assert(got->utf8_bytes == txt->str_len);
            assert(memcmp(got->text, txt->str, txt->str_len) == 0);
            assert(got->text[got->utf8_bytes] == '\0');
        }

        free(in_buf);
        free(known_buf);
        json_free(doc);
    }
    printf("vectors T01..T17: PASS\n");
}

static kcbs_keys_model *build_t18_model(const json_val *groups)
{
    /* Build a V=4 KMTK model where ks=0 uniquely wins all accepted non-idle T18 groups. */
    float *lp = (float *)malloc(65536u * sizeof(float));
    uint16_t *vi = (uint16_t *)calloc(65536u, sizeof(uint16_t));
    size_t i, g, p, u;
    uint32_t row_ptr[5] = {0u, 3u, 6u, 9u, 12u};
    float row_def[4] = {0.0f, 0.0f, 0.0f, 0.0f};
    uint16_t col_idx[12] = {1u, 2u, 3u, 1u, 2u, 3u, 1u, 2u, 3u, 1u, 2u, 3u};
    float vals[12] = {
        0.0f, 0.0f, 0.0f,
        4.0f, -30.0f, -30.0f,
        -30.0f, 4.0f, -30.0f,
        -30.0f, -30.0f, 4.0f
    };
    uint8_t pmi_dense[16 * 4];
    uint8_t pmi_sha[32];
    size_t kmtk_len = (size_t)(655428u + 8u * 4u + 6u * 12u);
    uint8_t *raw = (uint8_t *)calloc(1u, kmtk_len);
    size_t off;
    kcbs_keys_model *m = NULL;

    assert(lp && vi && raw);
    for (i = 0u; i < 65536u; i++) {
        uint32_t h = (uint32_t)((i * UINT32_C(40503) + UINT32_C(12345)) & UINT32_C(0xFFFF));
        lp[i] = -100.0f - (float)h / 16384.0f;
    }
    for (g = 0u; g < groups->count; g++) {
        const json_val *gr = groups->items[g];
        if (jget(gr, "accepted")->bool_v && !jget(gr, "idle")->bool_v) {
            const json_val *blks = jget(gr, "plain_blocks");
            for (p = 0u; p < 3u; p++) {
                size_t blen = 0u;
                uint8_t *b = decode_hex(blks->items[p]->str, blks->items[p]->str_len, &blen);
                assert(blen == 16u);
                for (u = 0u; u < 8u; u++) {
                    uint16_t unit = kcbs_read_le16(b + 2u * u);
                    lp[unit] = -1.0f;
                    vi[unit] = 3u;
                }
                free(b);
            }
        }
    }
    vi[0xBBBBu] = 1u;
    vi[0x0000u] = 2u;

    memset(pmi_dense, 0, sizeof(pmi_dense));
    for (i = 0u; i < 12u; i++) {
        size_t r = i / 3u;
        size_t c = col_idx[i];
        uint32_t bits;
        memcpy(&bits, &vals[i], 4u);
        off = (r * 4u + c) * 4u;
        pmi_dense[off] = (uint8_t)(bits & 0xFFu);
        pmi_dense[off + 1u] = (uint8_t)((bits >> 8) & 0xFFu);
        pmi_dense[off + 2u] = (uint8_t)((bits >> 16) & 0xFFu);
        pmi_dense[off + 3u] = (uint8_t)((bits >> 24) & 0xFFu);
    }
    kcbs_keys_sha256(pmi_dense, sizeof(pmi_dense), pmi_sha);

    raw[0] = 'K'; raw[1] = 'M'; raw[2] = 'T'; raw[3] = 'K';
    raw[4] = 1u; /* version */
    raw[8] = 4u; /* V */
    raw[10] = 1u; /* fill_idx */
    raw[12] = 2u; /* pad_idx */
    raw[16] = 12u; /* nnz */
    memcpy(raw + 24u, pmi_sha, 32u);

    off = 64u;
    for (i = 0u; i < 65536u; i++) {
        uint32_t bits;
        memcpy(&bits, &lp[i], 4u);
        raw[off++] = (uint8_t)(bits & 0xFFu);
        raw[off++] = (uint8_t)((bits >> 8) & 0xFFu);
        raw[off++] = (uint8_t)((bits >> 16) & 0xFFu);
        raw[off++] = (uint8_t)((bits >> 24) & 0xFFu);
    }
    memcpy(raw + 64u + 65536u * 4u, raw + 64u, 65536u * 4u);
    off = 64u + 65536u * 8u;
    for (i = 0u; i < 65536u; i++) {
        raw[off++] = (uint8_t)(vi[i] & 0xFFu);
        raw[off++] = (uint8_t)(vi[i] >> 8);
    }
    for (i = 0u; i < 4u; i++) {
        uint32_t bits;
        memcpy(&bits, &row_def[i], 4u);
        raw[off++] = (uint8_t)(bits & 0xFFu);
        raw[off++] = (uint8_t)((bits >> 8) & 0xFFu);
        raw[off++] = (uint8_t)((bits >> 16) & 0xFFu);
        raw[off++] = (uint8_t)((bits >> 24) & 0xFFu);
    }
    for (i = 0u; i < 5u; i++) {
        raw[off++] = (uint8_t)(row_ptr[i] & 0xFFu);
        raw[off++] = (uint8_t)((row_ptr[i] >> 8) & 0xFFu);
        raw[off++] = (uint8_t)((row_ptr[i] >> 16) & 0xFFu);
        raw[off++] = (uint8_t)((row_ptr[i] >> 24) & 0xFFu);
    }
    for (i = 0u; i < 12u; i++) {
        raw[off++] = (uint8_t)(col_idx[i] & 0xFFu);
        raw[off++] = (uint8_t)(col_idx[i] >> 8);
    }
    for (i = 0u; i < 12u; i++) {
        uint32_t bits;
        memcpy(&bits, &vals[i], 4u);
        raw[off++] = (uint8_t)(bits & 0xFFu);
        raw[off++] = (uint8_t)((bits >> 8) & 0xFFu);
        raw[off++] = (uint8_t)((bits >> 16) & 0xFFu);
        raw[off++] = (uint8_t)((bits >> 24) & 0xFFu);
    }
    assert(off == kmtk_len);

    {
        uint32_t crc = kcbs_keys_crc32(raw, kmtk_len);
        raw[56] = (uint8_t)(crc & 0xFFu);
        raw[57] = (uint8_t)((crc >> 8) & 0xFFu);
        raw[58] = (uint8_t)((crc >> 16) & 0xFFu);
        raw[59] = (uint8_t)((crc >> 24) & 0xFFu);
    }

    assert(kcbs_keys_model_open(raw, kmtk_len, &m) == KCBS_OK);
    free(raw);
    free(lp);
    free(vi);
    return m;
}

static void test_t18(const char *vec_dir)
{
    json_val *doc = load_json_file(vec_dir, "text/T18-streaming-groups.json");
    const json_val *groups = jget(doc, "groups");
    const json_val *exp_events = jget(jget(doc, "expected"), "events");
    kcbs_keys_model *m = build_t18_model(groups);
    kcbs_keys_config cfg;
    kcbs_keys_ctx *ctx = NULL;
    kcbs_text_event got_events[16];
    size_t got_count = 0u;
    size_t g, p, i;
    uint8_t words[60][33];
    uint8_t states[60];
    uint64_t masks[60];

    memset(words, 0, sizeof(words));
    memset(states, KCBS_WORD_MASKED_UNKNOWN, sizeof(states));
    for (i = 0u; i < 60u; i++) {
        masks[i] = UINT64_C(0x1FFFFFFFF);
    }

    kcbs_keys_config_default(&cfg);
    cfg.beam = 8u;
    cfg.cycle_beam = 4u;
    assert(kcbs_keys_open(&cfg, m, &ctx) == KCBS_OK);

    for (g = 0u; g < groups->count; g++) {
        const json_val *gr = groups->items[g];
        uint32_t counter = (uint32_t)jget(gr, "counter")->u64_v;
        int want_acc = jget(gr, "accepted")->bool_v;
        const json_val *blks = jget(gr, "plain_blocks");
        uint8_t tails[3][16];
        kcbs_key_result res;
        kcbs_text_event ev;

        for (p = 0u; p < 3u; p++) {
            size_t blen = 0u;
            uint8_t *b = decode_hex(blks->items[p]->str, blks->items[p]->str_len, &blen);
            assert(blen == 16u);
            memcpy(tails[p], b, 16u);
            free(b);
        }

        res.struct_size = sizeof(res);
        assert(kcbs_keys_begin_group(ctx, counter, 7u, (const uint8_t (*)[16])tails, &res) == KCBS_OK);
        assert(kcbs_keys_finish_group(ctx, counter, 7u, (const uint8_t (*)[16])tails, &res,
                                      want_acc ? 0 : 1,
                                      words, states, masks, &res) == KCBS_OK);
        assert((int)res.accepted == want_acc);

        ev.struct_size = sizeof(ev);
        while (kcbs_keys_poll_text(ctx, &ev) == KCBS_EVENT) {
            assert(got_count < 16u);
            got_events[got_count++] = ev;
        }
    }

    assert(kcbs_keys_flush(ctx) == KCBS_OK);
    {
        kcbs_text_event ev;
        ev.struct_size = sizeof(ev);
        while (kcbs_keys_poll_text(ctx, &ev) == KCBS_EVENT) {
            assert(got_count < 16u);
            got_events[got_count++] = ev;
        }
    }

    assert(got_count == exp_events->count);
    for (i = 0u; i < got_count; i++) {
        const json_val *er = exp_events->items[i];
        const kcbs_text_event *got = &got_events[i];
        const json_val *txt = jget(er, "text");
        uint8_t exp_flags = (uint8_t)(
            (jget(er, "item_toggle")->i64_v ? KCBS_TEXT_FLAG_ITEM_TOGGLE : 0u) |
            (jget(er, "final")->bool_v ? KCBS_TEXT_FLAG_FINAL : 0u) |
            (jget(er, "charset_gated")->bool_v ? KCBS_TEXT_FLAG_CHARSET_GATED : 0u));

        assert(got->offset == 0u);
        assert(got->start_counter == (uint32_t)jget(er, "start_counter")->u64_v);
        assert(got->start_phase == (uint8_t)jget(er, "start_phase")->u64_v);
        assert(got->block_count == (uint8_t)jget(er, "block_count")->u64_v);
        assert(got->size == (uint32_t)jget(er, "size")->u64_v);
        assert(got->header0 == (uint8_t)jget(er, "header0")->u64_v);
        assert(got->header1 == (uint8_t)jget(er, "header1")->u64_v);
        assert(got->flags == exp_flags);
        assert(got->sequence == (uint8_t)jget(er, "sequence")->u64_v);
        assert(got->body_length == (uint16_t)jget(er, "body_length")->u64_v);
        assert(got->utf8_bytes == (uint16_t)jget(er, "utf8_bytes")->u64_v);
        assert(got->utf8_bytes == txt->str_len);
        assert(memcmp(got->text, txt->str, txt->str_len) == 0);
        assert(got->text[got->utf8_bytes] == '\0');
    }

    kcbs_keys_close(ctx);
    kcbs_keys_model_close(m);
    json_free(doc);
    printf("vector T18: PASS\n");
}

/* ---- L2 vectors L201..L205 ---- */

static void test_l201(const char *vec_dir)
{
    json_val *doc = load_json_file(vec_dir, "l2/L201-idle-message.json");
    const json_val *cases = jget(doc, "cases");
    size_t i, p;

    for (i = 0u; i < cases->count; i++) {
        const json_val *c = cases->items[i];
        const json_val *th = jget(c, "tails_hex");
        const json_val *exp = jget(c, "expected");
        uint8_t tails[3][16];
        uint8_t ks[16];
        int got;

        for (p = 0u; p < 3u; p++) {
            size_t blen = 0u;
            uint8_t *b = decode_hex(th->items[p]->str, th->items[p]->str_len, &blen);
            assert(blen == 16u);
            memcpy(tails[p], b, 16u);
            free(b);
        }
        got = kcbs_keys_idle_key((const uint8_t (*)[16])tails, ks);
        if (jget(exp, "is_idle")->bool_v) {
            size_t klen = 0u;
            uint8_t *eks = decode_hex(jget(exp, "ks_hex")->str, jget(exp, "ks_hex")->str_len, &klen);
            assert(got == 1 && klen == 16u);
            assert(memcmp(ks, eks, 16u) == 0);
            free(eks);
        } else {
            assert(got == 0);
        }
    }
    json_free(doc);
    printf("vector L201: PASS\n");
}

static void test_l202(const char *vec_dir)
{
    json_val *doc = load_json_file(vec_dir, "l2/L202-rule-la-and-rule-rf.json");
    const json_val *cases = jget(doc, "cases");
    size_t i;

    for (i = 0u; i < cases->count; i++) {
        const json_val *c = cases->items[i];
        const json_val *inp = jget(c, "input");
        const json_val *exp = jget(c, "expected");
        uint8_t mask = (uint8_t)jget(inp, "present_mask")->u64_v;
        uint8_t prov = (uint8_t)jget(inp, "provenance")->u64_v;
        const json_val *m5v = jget(inp, "margin5");
        const json_val *m8v = jget(inp, "margin8");
        float m5 = (m5v->type == J_NULL) ? 0.0f : (float)m5v->num_v;
        float m8 = (m8v->type == J_NULL) ? 0.0f : (float)m8v->num_v;
        float am = (float)jget(inp, "accept_margin")->num_v;
        int32_t af = (int32_t)jget(inp, "audit_flags")->i64_v;
        uint8_t dec = 0u, acc = 0u, m8u = 0u;

        assert(kcbs_keys_evaluate_accept(mask, prov, m5, m8, am, af, &dec, &acc, &m8u) == KCBS_OK);
        assert(dec == (uint8_t)jget(exp, "decision")->u64_v);
        assert(acc == (uint8_t)jget(exp, "accepted")->u64_v);
        assert(m8u == (uint8_t)jget(exp, "m8_usable")->u64_v);
    }
    json_free(doc);
    printf("vector L202: PASS\n");
}

static void test_l203(const char *vec_dir)
{
    json_val *doc = load_json_file(vec_dir, "l2/L203-unmasking-role0-and-role1-partial.json");
    const json_val *inp = jget(doc, "input");
    const json_val *exp = jget(doc, "expected");
    const json_val *wh = jget(inp, "words_hex");
    const json_val *st_in = jget(inp, "states");
    const json_val *km_in = jget(inp, "known_masks");
    size_t klen = 0u;
    uint8_t *ks = decode_hex(jget(inp, "ks_hex")->str, jget(inp, "ks_hex")->str_len, &klen);
    uint8_t words[60][33];
    uint8_t states[60];
    uint64_t masks[60];
    uint8_t frames[60u * 33u];
    uint8_t bfi[60];
    char hex_buf[65];
    size_t w;
    int r0, r1;

    assert(klen == 16u);
    for (w = 0u; w < 60u; w++) {
        size_t wlen = 0u;
        uint8_t *wb = decode_hex(wh->items[w]->str, wh->items[w]->str_len, &wlen);
        assert(wlen == 33u);
        memcpy(words[w], wb, 33u);
        free(wb);
        states[w] = (uint8_t)st_in->items[w]->u64_v;
        masks[w] = km_in->items[w]->u64_v;
    }

    assert(kcbs_keys_prepare_role0_audit((const uint8_t (*)[33])words, ks, frames, bfi) == KCBS_OK);
    sha256_hex(frames, sizeof(frames), hex_buf);
    assert(strcmp(hex_buf, jget(exp, "audit_frames_sha256")->str) == 0);
    {
        const json_val *ebfi = jget(exp, "audit_bfi");
        for (w = 0u; w < 60u; w++) {
            assert(bfi[w] == (uint8_t)ebfi->items[w]->u64_v);
        }
    }

    {
        const json_val *er0 = jget(exp, "after_role0");
        const json_val *es0 = jget(er0, "states");
        r0 = kcbs_keys_unmask_role0(words, states, masks, ks);
        assert(r0 == (int)jget(er0, "exact_count")->i64_v);
        sha256_hex(&words[0][0], sizeof(words), hex_buf);
        assert(strcmp(hex_buf, jget(er0, "words_sha256")->str) == 0);
        for (w = 0u; w < 60u; w++) {
            assert(states[w] == (uint8_t)es0->items[w]->u64_v);
        }
    }

    {
        const json_val *er1 = jget(exp, "after_role1_partial");
        const json_val *es1 = jget(er1, "states");
        r1 = kcbs_keys_unmask_role1_partial(words, masks, ks);
        assert(r1 == (int)jget(er1, "partial_words")->i64_v);
        sha256_hex(&words[0][0], sizeof(words), hex_buf);
        assert(strcmp(hex_buf, jget(er1, "words_sha256")->str) == 0);
        for (w = 0u; w < 60u; w++) {
            assert(states[w] == (uint8_t)es1->items[w]->u64_v);
        }
    }

    free(ks);
    json_free(doc);
    printf("vector L203: PASS\n");
}

static void hex_to_bytes_expected(const uint8_t dig[32], const char *hex_str)
{
    static const char hx[] = "0123456789abcdef";
    char got[65];
    size_t i;
    for (i = 0u; i < 32u; i++) {
        got[2u * i] = hx[dig[i] >> 4];
        got[2u * i + 1u] = hx[dig[i] & 0xFu];
    }
    got[64] = '\0';
    assert(strcmp(got, hex_str) == 0);
}

static void test_l204_and_l205(const char *vec_dir, const char *tiny_kmtk_path)
{
    json_val *d204 = load_json_file(vec_dir, "l2/L204-kmtk-container-checks.json");
    json_val *d205 = load_json_file(vec_dir, "l2/L205-tiny-model-solve-and-prev-unit.json");
    const json_val *vk = jget(d204, "valid_kmtk_hex");
    const json_val *einfo = jget(d204, "expected_info");
    const json_val *inval = jget(d204, "invalid_cases");
    size_t kmtk_len = 0u;
    uint8_t *kmtk_buf = decode_hex(vk->str, vk->str_len, &kmtk_len);
    kcbs_keys_model *m = NULL;
    kcbs_keys_model_info info;
    size_t i;

    if (tiny_kmtk_path != NULL) {
        size_t file_len = 0u;
        char *file_buf = read_entire_file(tiny_kmtk_path, &file_len);
        assert(file_len == kmtk_len);
        assert(memcmp(file_buf, kmtk_buf, kmtk_len) == 0);
        free(file_buf);
    }

    assert(kcbs_keys_model_open(kmtk_buf, kmtk_len, &m) == KCBS_OK && m != NULL);
    info.struct_size = sizeof(info);
    assert(kcbs_keys_model_get_info(m, &info) == KCBS_OK);
    assert(info.version == 1u);
    assert(info.vocab_size == (uint16_t)jget(einfo, "vocab_size")->u64_v);
    assert(info.fill_idx == (uint16_t)jget(einfo, "fill_idx")->u64_v);
    assert(info.pad_idx == (uint16_t)jget(einfo, "pad_idx")->u64_v);
    assert(info.nnz == (uint32_t)jget(einfo, "nnz")->u64_v);
    hex_to_bytes_expected(info.pmi_sha256, jget(einfo, "pmi_sha256")->str);
    hex_to_bytes_expected(info.kmtk_sha256, jget(einfo, "kmtk_sha256")->str);

    for (i = 0u; i < inval->count; i++) {
        const json_val *ic = inval->items[i];
        const json_val *ih = jget(ic, "hex");
        size_t ilen = 0u;
        uint8_t *ibuf = decode_hex(ih->str, ih->str_len, &ilen);
        kcbs_keys_model *bad_m = (kcbs_keys_model *)(uintptr_t)1;
        int rc = kcbs_keys_model_open(ibuf, ilen, &bad_m);
        assert(rc == (int)jget(ic, "expected_code")->i64_v);
        assert(bad_m == NULL);
        free(ibuf);
    }
    printf("vector L204: PASS\n");

    /* L205: stateless solve_group on all 4 cases */
    {
        const json_val *cases = jget(d205, "cases");
        uint8_t tails_g1[3][16];
        uint8_t tails_g2[3][16];

        for (i = 0u; i < cases->count; i++) {
            const json_val *c = cases->items[i];
            const json_val *th = jget(c, "tails_hex");
            const json_val *exp = jget(c, "expected");
            uint8_t tails[3][16];
            kcbs_key_solve_opts opts;
            kcbs_key_result res;
            size_t p, u;
            size_t eks_len = 0u;
            uint8_t *eks = decode_hex(jget(exp, "ks")->str, jget(exp, "ks")->str_len, &eks_len);
            const json_val *ecm = jget(exp, "column_margin");

            assert(eks_len == 16u);
            for (p = 0u; p < 3u; p++) {
                size_t blen = 0u;
                uint8_t *b = decode_hex(th->items[p]->str, th->items[p]->str_len, &blen);
                assert(blen == 16u);
                memcpy(tails[p], b, 16u);
                free(b);
            }
            if (i == 0u) memcpy(tails_g1, tails, sizeof(tails));
            if (i == 2u) memcpy(tails_g2, tails, sizeof(tails));

            memset(&opts, 0, sizeof(opts));
            opts.struct_size = sizeof(opts);
            opts.beam = (uint32_t)jget(c, "beam")->u64_v;
            opts.cycle_beam = (uint32_t)jget(c, "cycle_beam")->u64_v;
            opts.has_prev_unit = jget(c, "has_prev_unit")->bool_v ? 1u : 0u;
            opts.prev_unit = (uint16_t)jget(c, "prev_unit")->u64_v;
            opts.has_next_unit = jget(c, "has_next_unit")->bool_v ? 1u : 0u;
            opts.next_unit = (uint16_t)jget(c, "next_unit")->u64_v;

            res.struct_size = sizeof(res);
            assert(kcbs_keys_solve_group(m, (const uint8_t (*)[16])tails, (uint8_t)jget(c, "present_mask")->u64_v,
                                         &opts, &res) == KCBS_OK);
            assert(memcmp(res.ks, eks, 16u) == 0);
            assert(res.provenance == KCBS_KEY_PROV_TEXT);
            assert(res.prev_unit_used == opts.has_prev_unit);
            assert(d_abs(res.score - jget(exp, "score")->num_v) <= 1e-6);
            assert(f_abs(res.margin5 - (float)jget(exp, "margin5")->num_v) <= 1e-5f);
            assert(f_abs(res.margin8 - (float)jget(exp, "margin8")->num_v) <= 1e-5f);
            for (u = 0u; u < 8u; u++) {
                assert(f_abs(res.column_margin[u] - (float)ecm->items[u]->num_v) <= 1e-5f);
            }
            free(eks);
        }

        /* Also verify causal R_complete context across g1 -> g2 matches L205 case 4 */
        {
            kcbs_keys_config cfg;
            kcbs_keys_ctx *ctx = NULL;
            kcbs_key_result r1, r2;
            uint8_t words[60][33];
            uint8_t states[60];
            uint64_t masks[60];
            const json_val *exp4 = jget(cases->items[3], "expected");
            size_t w;

            memset(words, 0, sizeof(words));
            memset(states, KCBS_WORD_MASKED_UNKNOWN, sizeof(states));
            for (w = 0u; w < 60u; w++) masks[w] = UINT64_C(0x1FFFFFFFF);

            kcbs_keys_config_default(&cfg);
            assert(kcbs_keys_open(&cfg, m, &ctx) == KCBS_OK);
            r1.struct_size = sizeof(r1);
            r2.struct_size = sizeof(r2);

            assert(kcbs_keys_begin_group(ctx, 100u, 7u, (const uint8_t (*)[16])tails_g1, &r1) == KCBS_OK);
            assert(r1.prev_unit_used == 0u);
            /* Even when g1 fails audit, R_complete records pass-1 phase-2 unit 7 */
            assert(kcbs_keys_finish_group(ctx, 100u, 7u, (const uint8_t (*)[16])tails_g1, &r1, 1,
                                          words, states, masks, &r1) == KCBS_OK);
            assert(r1.accepted == 0u);

            assert(kcbs_keys_begin_group(ctx, 101u, 7u, (const uint8_t (*)[16])tails_g2, &r2) == KCBS_OK);
            assert(r2.prev_unit_used == 1u);
            assert(d_abs(r2.score - jget(exp4, "score")->num_v) <= 1e-6);
            assert(f_abs(r2.margin5 - (float)jget(exp4, "margin5")->num_v) <= 1e-5f);
            assert(f_abs(r2.margin8 - (float)jget(exp4, "margin8")->num_v) <= 1e-5f);
            kcbs_keys_close(ctx);
        }
    }

    kcbs_keys_model_close(m);
    free(kmtk_buf);
    json_free(d204);
    json_free(d205);
    printf("vector L205: PASS\n");
}

int main(int argc, char **argv)
{
    const char *vec_dir = (argc >= 2) ? argv[1] : "../vectors";
    const char *tiny_kmtk = (argc >= 3) ? argv[2] : NULL;

    test_t01_to_t17(vec_dir);
    test_t18(vec_dir);
    test_l201(vec_dir);
    test_l202(vec_dir);
    test_l203(vec_dir);
    test_l204_and_l205(vec_dir, tiny_kmtk);
    printf("test_vectors: PASS\n");
    return 0;
}
