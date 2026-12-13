/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "kcbs.h"
#include "kcbs_internal.h"
#include "sha256.h"

#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* ---- Minimal C99 JSON DOM parser ---- */

typedef enum jtype {
    J_NULL = 0,
    J_BOOL,
    J_INT,
    J_STR,
    J_ARR,
    J_OBJ
} jtype;

typedef struct jval jval;

typedef struct jpair {
    char *key;
    jval *val;
} jpair;

struct jval {
    jtype type;
    union {
        int boolean;
        int64_t num;
        char *str;
        struct {
            jval **items;
            size_t len;
        } arr;
        struct {
            jpair *pairs;
            size_t len;
        } obj;
    } u;
};

static void jfree(jval *v)
{
    size_t i;
    if (!v) {
        return;
    }
    switch (v->type) {
    case J_STR:
        free(v->u.str);
        break;
    case J_ARR:
        for (i = 0u; i < v->u.arr.len; ++i) {
            jfree(v->u.arr.items[i]);
        }
        free(v->u.arr.items);
        break;
    case J_OBJ:
        for (i = 0u; i < v->u.obj.len; ++i) {
            free(v->u.obj.pairs[i].key);
            jfree(v->u.obj.pairs[i].val);
        }
        free(v->u.obj.pairs);
        break;
    default:
        break;
    }
    free(v);
}

static void skip_ws(const char **p)
{
    while (**p == ' ' || **p == '\t' || **p == '\n' || **p == '\r') {
        (*p)++;
    }
}

static char *parse_jstr_raw(const char **p)
{
    const char *s;
    size_t cap = 64u;
    size_t len = 0u;
    char *out;

    if (**p != '"') {
        return NULL;
    }
    (*p)++;
    s = *p;
    out = (char *)malloc(cap);
    if (!out) {
        return NULL;
    }

    while (*s && *s != '"') {
        unsigned char c = (unsigned char)*s++;
        if (c == '\\') {
            char esc = *s++;
            if (!esc) {
                free(out);
                return NULL;
            }
            switch (esc) {
            case '"': c = '"'; break;
            case '\\': c = '\\'; break;
            case '/': c = '/'; break;
            case 'b': c = '\b'; break;
            case 'f': c = '\f'; break;
            case 'n': c = '\n'; break;
            case 'r': c = '\r'; break;
            case 't': c = '\t'; break;
            case 'u': {
                unsigned int code = 0u;
                int k;
                for (k = 0; k < 4; ++k) {
                    char hc = s[k];
                    if (!isxdigit((unsigned char)hc)) {
                        free(out);
                        return NULL;
                    }
                    code <<= 4;
                    if (hc >= '0' && hc <= '9') code |= (unsigned int)(hc - '0');
                    else if (hc >= 'a' && hc <= 'f') code |= (unsigned int)(hc - 'a' + 10);
                    else code |= (unsigned int)(hc - 'A' + 10);
                }
                s += 4;
                c = (unsigned char)(code & 0xFFu);
                break;
            }
            default:
                free(out);
                return NULL;
            }
        }
        if (len + 2u >= cap) {
            char *nb;
            cap *= 2u;
            nb = (char *)realloc(out, cap);
            if (!nb) {
                free(out);
                return NULL;
            }
            out = nb;
        }
        out[len++] = (char)c;
    }
    if (*s != '"') {
        free(out);
        return NULL;
    }
    s++;
    out[len] = '\0';
    *p = s;
    return out;
}

static jval *parse_jval(const char **p);

static jval *parse_jarr(const char **p)
{
    jval *v = (jval *)calloc(1u, sizeof(jval));
    size_t cap = 0u;

    if (!v) {
        return NULL;
    }
    v->type = J_ARR;
    (*p)++; /* '[' */
    skip_ws(p);
    if (**p == ']') {
        (*p)++;
        return v;
    }
    for (;;) {
        jval *item;
        skip_ws(p);
        item = parse_jval(p);
        if (!item) {
            jfree(v);
            return NULL;
        }
        if (v->u.arr.len == cap) {
            size_t nc = cap ? cap * 2u : 8u;
            jval **nb = (jval **)realloc(v->u.arr.items, nc * sizeof(jval *));
            if (!nb) {
                jfree(item);
                jfree(v);
                return NULL;
            }
            v->u.arr.items = nb;
            cap = nc;
        }
        v->u.arr.items[v->u.arr.len++] = item;
        skip_ws(p);
        if (**p == ',') {
            (*p)++;
            continue;
        }
        if (**p == ']') {
            (*p)++;
            return v;
        }
        jfree(v);
        return NULL;
    }
}

static jval *parse_jobj(const char **p)
{
    jval *v = (jval *)calloc(1u, sizeof(jval));
    size_t cap = 0u;

    if (!v) {
        return NULL;
    }
    v->type = J_OBJ;
    (*p)++; /* '{' */
    skip_ws(p);
    if (**p == '}') {
        (*p)++;
        return v;
    }
    for (;;) {
        char *key;
        jval *val;
        skip_ws(p);
        key = parse_jstr_raw(p);
        if (!key) {
            jfree(v);
            return NULL;
        }
        skip_ws(p);
        if (**p != ':') {
            free(key);
            jfree(v);
            return NULL;
        }
        (*p)++;
        skip_ws(p);
        val = parse_jval(p);
        if (!val) {
            free(key);
            jfree(v);
            return NULL;
        }
        if (v->u.obj.len == cap) {
            size_t nc = cap ? cap * 2u : 8u;
            jpair *nb = (jpair *)realloc(v->u.obj.pairs, nc * sizeof(jpair));
            if (!nb) {
                free(key);
                jfree(val);
                jfree(v);
                return NULL;
            }
            v->u.obj.pairs = nb;
            cap = nc;
        }
        v->u.obj.pairs[v->u.obj.len].key = key;
        v->u.obj.pairs[v->u.obj.len].val = val;
        v->u.obj.len++;
        skip_ws(p);
        if (**p == ',') {
            (*p)++;
            continue;
        }
        if (**p == '}') {
            (*p)++;
            return v;
        }
        jfree(v);
        return NULL;
    }
}

static jval *parse_jval(const char **p)
{
    skip_ws(p);
    if (**p == '{') {
        return parse_jobj(p);
    }
    if (**p == '[') {
        return parse_jarr(p);
    }
    if (**p == '"') {
        jval *v = (jval *)calloc(1u, sizeof(jval));
        if (!v) return NULL;
        v->type = J_STR;
        v->u.str = parse_jstr_raw(p);
        if (!v->u.str) {
            free(v);
            return NULL;
        }
        return v;
    }
    if (strncmp(*p, "true", 4) == 0) {
        jval *v = (jval *)calloc(1u, sizeof(jval));
        if (!v) return NULL;
        v->type = J_BOOL;
        v->u.boolean = 1;
        *p += 4;
        return v;
    }
    if (strncmp(*p, "false", 5) == 0) {
        jval *v = (jval *)calloc(1u, sizeof(jval));
        if (!v) return NULL;
        v->type = J_BOOL;
        v->u.boolean = 0;
        *p += 5;
        return v;
    }
    if (strncmp(*p, "null", 4) == 0) {
        jval *v = (jval *)calloc(1u, sizeof(jval));
        if (!v) return NULL;
        v->type = J_NULL;
        *p += 4;
        return v;
    }
    if (**p == '-' || isdigit((unsigned char)**p)) {
        char *endp = NULL;
        long long val = strtoll(*p, &endp, 10);
        jval *v;
        if (endp == *p) {
            return NULL;
        }
        v = (jval *)calloc(1u, sizeof(jval));
        if (!v) return NULL;
        v->type = J_INT;
        v->u.num = (int64_t)val;
        *p = endp;
        return v;
    }
    return NULL;
}

static const jval *jget(const jval *obj, const char *key)
{
    size_t i;
    if (!obj || obj->type != J_OBJ) {
        return NULL;
    }
    for (i = 0u; i < obj->u.obj.len; ++i) {
        if (strcmp(obj->u.obj.pairs[i].key, key) == 0) {
            return obj->u.obj.pairs[i].val;
        }
    }
    return NULL;
}

static int jequal(const jval *a, const jval *b)
{
    size_t i;
    if (!a || !b || a->type != b->type) {
        return 0;
    }
    switch (a->type) {
    case J_NULL:
        return 1;
    case J_BOOL:
        return a->u.boolean == b->u.boolean;
    case J_INT:
        return a->u.num == b->u.num;
    case J_STR:
        return strcmp(a->u.str, b->u.str) == 0;
    case J_ARR:
        if (a->u.arr.len != b->u.arr.len) {
            return 0;
        }
        for (i = 0u; i < a->u.arr.len; ++i) {
            if (!jequal(a->u.arr.items[i], b->u.arr.items[i])) {
                return 0;
            }
        }
        return 1;
    case J_OBJ:
        if (a->u.obj.len != b->u.obj.len) {
            return 0;
        }
        for (i = 0u; i < a->u.obj.len; ++i) {
            const jval *bv = jget(b, a->u.obj.pairs[i].key);
            if (!bv || !jequal(a->u.obj.pairs[i].val, bv)) {
                return 0;
            }
        }
        return 1;
    }
    return 0;
}

/* HARNESS.md equality rule: every top-level key present in expected is present in result with equal value */
static int harness_matches_expected(const jval *actual, const jval *expected)
{
    size_t i;
    if (!actual || !expected || actual->type != J_OBJ || expected->type != J_OBJ) {
        return 0;
    }
    if (jget(expected, "error")) {
        return jequal(actual, expected);
    }
    for (i = 0u; i < expected->u.obj.len; ++i) {
        const jval *av = jget(actual, expected->u.obj.pairs[i].key);
        if (!av || !jequal(av, expected->u.obj.pairs[i].val)) {
            return 0;
        }
    }
    return 1;
}

/* ---- File & Hex helpers ---- */

static char *read_entire_file(const char *path, size_t *out_len)
{
    FILE *f = fopen(path, "rb");
    long sz;
    char *buf;
    size_t got;

    if (!f) {
        return NULL;
    }
    if (fseek(f, 0, SEEK_END) != 0) {
        fclose(f);
        return NULL;
    }
    sz = ftell(f);
    if (sz < 0 || fseek(f, 0, SEEK_SET) != 0) {
        fclose(f);
        return NULL;
    }
    buf = (char *)malloc((size_t)sz + 1u);
    if (!buf) {
        fclose(f);
        return NULL;
    }
    got = fread(buf, 1u, (size_t)sz, f);
    fclose(f);
    if (got != (size_t)sz) {
        free(buf);
        return NULL;
    }
    buf[got] = '\0';
    if (out_len) {
        *out_len = got;
    }
    return buf;
}

static jval *parse_json_file(const char *path, char sha_hex_out[65])
{
    size_t len = 0u;
    char *txt = read_entire_file(path, &len);
    const char *p;
    jval *v;

    if (!txt) {
        return NULL;
    }
    if (sha_hex_out) {
        kcbs_sha256_bytes_hex((const uint8_t *)txt, len, sha_hex_out);
    }
    p = txt;
    v = parse_jval(&p);
    free(txt);
    return v;
}

static int hex_nibble(char c)
{
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}

static int decode_hex(const char *hex, uint8_t *out, size_t *out_len)
{
    size_t n = strlen(hex);
    size_t i;
    if ((n % 2u) != 0u) {
        return -1;
    }
    for (i = 0u; i < n / 2u; ++i) {
        int hi = hex_nibble(hex[i * 2u]);
        int lo = hex_nibble(hex[i * 2u + 1u]);
        if (hi < 0 || lo < 0) {
            return -1;
        }
        out[i] = (uint8_t)((hi << 4) | lo);
    }
    if (out_len) {
        *out_len = n / 2u;
    }
    return 0;
}

static int sha256_file_raw(const char *path, uint8_t digest[32])
{
    FILE *f = fopen(path, "rb");
    uint8_t buf[8192];
    kcbs_sha256_ctx ctx;
    size_t got;

    if (!f) {
        return -1;
    }
    kcbs_sha256_init(&ctx);
    while ((got = fread(buf, 1u, sizeof(buf), f)) > 0u) {
        kcbs_sha256_update(&ctx, buf, got);
    }
    fclose(f);
    kcbs_sha256_final(&ctx, digest);
    return 0;
}

/* ---- Detect vectors ---- */

static int run_detect_vectors(const char *vec_dir, int *passed, int *failed)
{
    char idx_path[1024];
    jval *idx;
    const jval *vecs;
    size_t i;

    snprintf(idx_path, sizeof(idx_path), "%s/detect/INDEX.json", vec_dir);
    idx = parse_json_file(idx_path, NULL);
    if (!idx) {
        fprintf(stderr, "failed to load %s\n", idx_path);
        return -1;
    }
    vecs = jget(idx, "vectors");
    if (!vecs || vecs->type != J_ARR) {
        jfree(idx);
        return -1;
    }

    for (i = 0u; i < vecs->u.arr.len; ++i) {
        const jval *entry = vecs->u.arr.items[i];
        const char *id = jget(entry, "id")->u.str;
        const char *exp_sha = jget(entry, "sha256")->u.str;
        char vpath[1024];
        char got_sha[65];
        jval *vj;
        const jval *inp;
        const jval *exp;
        kcbs_sdc_info info;
        uint8_t app_buf[1024];
        size_t app_len = 0u;
        int got_res;
        int exp_res;

        snprintf(vpath, sizeof(vpath), "%s/detect/%s.json", vec_dir, id);
        vj = parse_json_file(vpath, got_sha);
        if (!vj || strcmp(got_sha, exp_sha) != 0) {
            fprintf(stderr, "detect/%s: SHA-256 mismatch or load error\n", id);
            (*failed)++;
            jfree(vj);
            continue;
        }
        inp = jget(vj, "input");
        exp = jget(vj, "expected");
        memset(&info, 0, sizeof(info));
        info.struct_size = (uint32_t)sizeof(info);
        info.service_id = (uint32_t)jget(inp, "service_id")->u.num;
        info.short_id = (uint8_t)jget(inp, "short_id")->u.num;
        info.packet_mode = (uint8_t)jget(inp, "packet_mode")->u.num;
        info.data_unit_indicator = (uint8_t)jget(inp, "data_unit_indicator")->u.num;
        info.packet_id = (uint8_t)jget(inp, "packet_id")->u.num;
        info.app_domain = (uint8_t)jget(inp, "app_domain")->u.num;
        info.packet_len = (uint32_t)jget(inp, "packet_len")->u.num;
        info.stream_len_a = (uint32_t)jget(inp, "stream_len_a")->u.num;
        info.stream_len_b = (uint32_t)jget(inp, "stream_len_b")->u.num;
        if (decode_hex(jget(inp, "app_data")->u.str, app_buf, &app_len) != 0) {
            (*failed)++;
            jfree(vj);
            continue;
        }
        info.app_data = app_buf;
        info.app_data_len = app_len;

        got_res = kcbs_is_kcbs2(&info);
        exp_res = jget(exp, "kcbs2")->u.boolean;
        if (got_res == exp_res) {
            (*passed)++;
        } else {
            fprintf(stderr, "FAIL detect/%s: got %d expected %d\n", id, got_res, exp_res);
            (*failed)++;
        }
        jfree(vj);
    }

    jfree(idx);
    return 0;
}

/* ---- Words vectors ---- */

static int run_words_vectors(const char *vec_dir, int *passed, int *failed)
{
    char idx_path[1024];
    jval *idx;
    const jval *vecs;
    size_t i;

    snprintf(idx_path, sizeof(idx_path), "%s/words/INDEX.json", vec_dir);
    idx = parse_json_file(idx_path, NULL);
    if (!idx) {
        fprintf(stderr, "failed to load %s\n", idx_path);
        return -1;
    }
    vecs = jget(idx, "vectors");
    if (!vecs || vecs->type != J_ARR) {
        jfree(idx);
        return -1;
    }

    for (i = 0u; i < vecs->u.arr.len; ++i) {
        const jval *entry = vecs->u.arr.items[i];
        const char *id = jget(entry, "id")->u.str;
        const char *exp_sha = jget(entry, "sha256")->u.str;
        char vpath[1024];
        char got_sha[65];
        jval *vj;
        const jval *inp;
        const jval *exp;
        const jval *phases;
        kcbs_group g;
        uint8_t valid[3];
        uint8_t words[60 * 33];
        uint8_t states[60];
        uint64_t masks[60];
        char words_sha[65];
        size_t p, w;
        int ok = 1;

        snprintf(vpath, sizeof(vpath), "%s/words/%s.json", vec_dir, id);
        vj = parse_json_file(vpath, got_sha);
        if (!vj || strcmp(got_sha, exp_sha) != 0) {
            fprintf(stderr, "words/%s: SHA-256 mismatch or load error\n", id);
            (*failed)++;
            jfree(vj);
            continue;
        }
        inp = jget(vj, "input");
        exp = jget(vj, "expected");
        phases = jget(inp, "phases");
        memset(&g, 0, sizeof(g));
        g.counter = (uint32_t)jget(inp, "counter")->u.num;

        for (p = 0u; p < 3u; ++p) {
            const jval *ph = phases->u.arr.items[p];
            if (ph->type == J_NULL) {
                valid[p] = 0u;
            } else if (jget(ph, "unit")) {
                uint8_t du[KCBS_UNIT_BYTES];
                size_t dlen = 0u;
                decode_hex(jget(ph, "unit")->u.str, du, &dlen);
                g.p[p].ok_mask = 15u;
                memcpy(&g.p[p].bodies[0][0], du, KCBS_UNIT_BYTES);
                valid[p] = 1u;
            } else if (jget(ph, "row")) {
                const jval *row = jget(ph, "row");
                const jval *bds = jget(row, "bodies");
                size_t k;
                g.p[p].ok_mask = (uint8_t)jget(row, "ok")->u.num;
                valid[p] = 1u;
                for (k = 0u; k < 4u; ++k) {
                    const jval *bk = bds->u.arr.items[k];
                    if (bk->type == J_STR) {
                        size_t blen = 0u;
                        decode_hex(bk->u.str, g.p[p].bodies[k], &blen);
                    }
                }
            } else {
                valid[p] = 0u;
            }
        }

        kcbs_extract_words(&g, valid, words, states, masks);
        kcbs_sha256_bytes_hex(words, sizeof(words), words_sha);

        {
            const jval *ewords = jget(exp, "words");
            const jval *estates = jget(exp, "states");
            const jval *emasks = jget(exp, "known_masks");
            const char *esha = jget(exp, "words_sha256")->u.str;

            if (strcmp(words_sha, esha) != 0) {
                ok = 0;
            }
            for (w = 0u; w < 60u && ok; ++w) {
                uint8_t ew[33];
                size_t ewlen = 0u;
                decode_hex(ewords->u.arr.items[w]->u.str, ew, &ewlen);
                if (ewlen != 33u || memcmp(words + w * 33u, ew, 33u) != 0) {
                    ok = 0;
                }
                if ((int64_t)states[w] != estates->u.arr.items[w]->u.num) {
                    ok = 0;
                }
                if ((uint64_t)masks[w] != (uint64_t)emasks->u.arr.items[w]->u.num) {
                    ok = 0;
                }
            }
        }

        /* Also test complete group through live kcbs_push_unit when all 3 phases are units */
        if (ok && valid[0] && valid[1] && valid[2] &&
            g.p[0].ok_mask == 15u && g.p[1].ok_mask == 15u && g.p[2].ok_mask == 15u) {
            kcbs_config cfg;
            kcbs_ctx *ctx = NULL;
            kcbs_meta meta;
            kcbs_event ev;
            int got_group = 0;

            kcbs_config_default(&cfg);
            cfg.finality = KCBS_FINAL_AT_FLUSH;
            cfg.max_held_groups = 0u;
            if (kcbs_open(&cfg, &ctx) == KCBS_OK) {
                memset(&meta, 0, sizeof(meta));
                meta.source_id = 1u;
                meta.snr_cdb = INT16_MIN;
                meta.robustness = 255u;
                for (p = 0u; p < 3u; ++p) {
                    meta.seq = (uint32_t)p;
                    kcbs_push_unit(ctx, &meta, &g.p[p].bodies[0][0], 15u);
                }
                kcbs_flush(ctx);
                memset(&ev, 0, sizeof(ev));
                ev.struct_size = (uint32_t)sizeof(ev);
                while (kcbs_poll(ctx, &ev) == KCBS_EVENT) {
                    if (ev.type == KCBS_EV_GROUP) {
                        got_group = 1;
                        if (memcmp(ev.words, words, sizeof(words)) != 0 ||
                            memcmp(ev.word_states, states, sizeof(states)) != 0 ||
                            memcmp(ev.known_masks, masks, sizeof(masks)) != 0) {
                            ok = 0;
                        }
                    }
                }
                if (!got_group) {
                    ok = 0;
                }
                kcbs_close(ctx);
            }
        }

        if (ok) {
            (*passed)++;
        } else {
            fprintf(stderr, "FAIL words/%s\n", id);
            (*failed)++;
        }
        jfree(vj);
    }

    jfree(idx);
    return 0;
}

/* ---- Invoke harness binary and compare JSON ---- */

static int run_harness_on_files(const char *harness_bin, const char *tmp_dir,
                                int allow_tail, const char **files, size_t nfiles,
                                jval **out_json)
{
    size_t cmd_cap = 2048u;
    size_t i;
    char *cmd;
    char out_path[1024];
    int rc;

    for (i = 0u; i < nfiles; ++i) {
        cmd_cap += strlen(files[i]) + 8u;
    }
    cmd = (char *)malloc(cmd_cap);
    if (!cmd) {
        return -1;
    }

    snprintf(out_path, sizeof(out_path), "%s/harness_out.json", tmp_dir);
    snprintf(cmd, cmd_cap, "%s%s --",
             harness_bin,
             allow_tail ? " --allow-truncated-tail" : "");

    for (i = 0u; i < nfiles; ++i) {
        strcat(cmd, " ");
        strcat(cmd, files[i]);
    }
    strcat(cmd, " > ");
    strcat(cmd, out_path);

    rc = system(cmd);
    free(cmd);
    if (rc < 0) {
        return -1;
    }

    *out_json = parse_json_file(out_path, NULL);
    if (!*out_json) {
        return -1;
    }
    return rc;
}

/* ---- L1 synthetic cases S01..S33 ---- */

static int run_l1_cases(const char *vec_dir, const char *harness_bin,
                        const char *tmp_dir, int *passed, int *failed)
{
    char idx_path[1024];
    jval *idx;
    const jval *vecs;
    size_t i;
    uint8_t *hex_buf = (uint8_t *)malloc(2u * 1024u * 1024u);

    if (!hex_buf) {
        return -1;
    }
    snprintf(idx_path, sizeof(idx_path), "%s/l1/INDEX.json", vec_dir);
    idx = parse_json_file(idx_path, NULL);
    if (!idx) {
        free(hex_buf);
        return -1;
    }
    vecs = jget(idx, "vectors");
    if (!vecs || vecs->type != J_ARR) {
        jfree(idx);
        free(hex_buf);
        return -1;
    }

    for (i = 0u; i < vecs->u.arr.len; ++i) {
        const jval *entry = vecs->u.arr.items[i];
        const char *id = jget(entry, "id")->u.str;
        const char *exp_sha = jget(entry, "sha256")->u.str;
        char vpath[1024];
        char got_sha[65];
        jval *vj;
        const jval *srcs;
        const jval *exp;
        int allow_tail;
        const char *file_paths[32];
        char path_bufs[32][1024];
        size_t nfiles;
        size_t s;
        jval *actual = NULL;
        int sys_rc;
        int exp_err;

        snprintf(vpath, sizeof(vpath), "%s/l1/%s.json", vec_dir, id);
        vj = parse_json_file(vpath, got_sha);
        if (!vj || strcmp(got_sha, exp_sha) != 0) {
            fprintf(stderr, "l1/%s: SHA-256 mismatch or load error\n", id);
            (*failed)++;
            jfree(vj);
            continue;
        }

        allow_tail = jget(vj, "allow_truncated_tail")->u.boolean;
        srcs = jget(vj, "sources");
        exp = jget(vj, "expected");
        nfiles = srcs->u.arr.len;
        if (nfiles > 32u) {
            (*failed)++;
            jfree(vj);
            continue;
        }

        for (s = 0u; s < nfiles; ++s) {
            const jval *src = srcs->u.arr.items[s];
            const char *hex = jget(src, "hex")->u.str;
            size_t blen = 0u;
            FILE *f;

            snprintf(path_bufs[s], sizeof(path_bufs[s]), "%s/case_s%llu.bin",
                     tmp_dir, (unsigned long long)s);
            file_paths[s] = path_bufs[s];
            decode_hex(hex, hex_buf, &blen);
            f = fopen(path_bufs[s], "wb");
            if (!f) {
                (*failed)++;
                break;
            }
            if (blen > 0u) {
                fwrite(hex_buf, 1u, blen, f);
            }
            fclose(f);
        }

        sys_rc = run_harness_on_files(harness_bin, tmp_dir, allow_tail,
                                      file_paths, nfiles, &actual);
        exp_err = (jget(exp, "error") != NULL) ? 1 : 0;

        if (!actual) {
            fprintf(stderr, "FAIL l1/%s: harness produced invalid JSON (rc=%d)\n", id, sys_rc);
            (*failed)++;
        } else if (exp_err && sys_rc == 0) {
            fprintf(stderr, "FAIL l1/%s: expected non-zero exit on error\n", id);
            (*failed)++;
        } else if (!exp_err && sys_rc != 0) {
            fprintf(stderr, "FAIL l1/%s: expected zero exit (got %d)\n", id, sys_rc);
            (*failed)++;
        } else if (harness_matches_expected(actual, exp)) {
            (*passed)++;
        } else {
            fprintf(stderr, "FAIL l1/%s: output mismatch\n", id);
            (*failed)++;
        }

        jfree(actual);
        jfree(vj);
    }

    jfree(idx);
    free(hex_buf);
    return 0;
}

/* ---- L1 generated sets x3, x4, fuzz, pool ---- */

static int run_l1_sets(const char *vec_dir, const char *sets_dir,
                       const char *harness_bin, const char *tmp_dir,
                       int *passed, int *failed, int *changed_inputs)
{
    char idx_path[1024];
    jval *idx;
    const jval *sets_idx;
    size_t si;

    snprintf(idx_path, sizeof(idx_path), "%s/l1/INDEX.json", vec_dir);
    idx = parse_json_file(idx_path, NULL);
    if (!idx) {
        return -1;
    }
    sets_idx = jget(idx, "sets");
    if (!sets_idx || sets_idx->type != J_ARR) {
        jfree(idx);
        return -1;
    }

    for (si = 0u; si < sets_idx->u.arr.len; ++si) {
        const jval *sentry = sets_idx->u.arr.items[si];
        const char *set_name = jget(sentry, "set")->u.str;
        const char *exp_sha = jget(sentry, "sha256")->u.str;
        char set_path[1024];
        char runs_path[1024];
        char got_sha[65];
        jval *sj;
        jval *rj;
        const jval *sruns;
        const jval *rruns;
        size_t ri;
        int set_pass = 0;
        int set_fail = 0;
        int set_chg = 0;

        snprintf(set_path, sizeof(set_path), "%s/l1/sets/%s.json", vec_dir, set_name);
        sj = parse_json_file(set_path, got_sha);
        if (!sj || strcmp(got_sha, exp_sha) != 0) {
            fprintf(stderr, "l1/sets/%s: SHA-256 mismatch or load error\n", set_name);
            (*failed)++;
            jfree(sj);
            continue;
        }

        snprintf(runs_path, sizeof(runs_path), "%s/%s/runs.json", sets_dir, set_name);
        rj = parse_json_file(runs_path, NULL);
        if (!rj) {
            fprintf(stderr, "failed to load %s\n", runs_path);
            (*failed)++;
            jfree(sj);
            continue;
        }

        sruns = jget(sj, "runs");
        rruns = jget(rj, "runs");
        if (!sruns || !rruns || sruns->u.arr.len != rruns->u.arr.len) {
            fprintf(stderr, "set %s: run count mismatch\n", set_name);
            (*failed)++;
            jfree(rj);
            jfree(sj);
            continue;
        }

        for (ri = 0u; ri < sruns->u.arr.len; ++ri) {
            const jval *srun = sruns->u.arr.items[ri];
            const jval *rrun = rruns->u.arr.items[ri];
            const char *run_id = jget(srun, "run")->u.str;
            const char *exp_in_sha = jget(srun, "inputs_sha256")->u.str;
            const jval *files = jget(rrun, "files");
            const jval *exp = jget(srun, "expected");
            int allow_tail = jget(srun, "allow_truncated_tail")->u.boolean;
            size_t nf = files->u.arr.len;
            const char **fpaths = (const char **)malloc((nf ? nf : 1u) * sizeof(char *));
            char *pbuf = (char *)malloc((nf ? nf : 1u) * 1024u);
            kcbs_sha256_ctx in_ctx;
            uint8_t in_dig[32];
            char got_in_sha[65];
            size_t fi;
            jval *actual = NULL;
            int sys_rc;
            int exp_err;

            if (!fpaths || !pbuf) {
                free(fpaths);
                free(pbuf);
                jfree(rj);
                jfree(sj);
                jfree(idx);
                return -1;
            }

            kcbs_sha256_init(&in_ctx);
            for (fi = 0u; fi < nf; ++fi) {
                uint8_t fdig[32];
                char *dst = pbuf + fi * 1024u;
                snprintf(dst, 1024u, "%s/%s/%s/%s",
                         sets_dir, set_name, run_id,
                         files->u.arr.items[fi]->u.str);
                fpaths[fi] = dst;
                if (sha256_file_raw(dst, fdig) != 0) {
                    memset(fdig, 0, sizeof(fdig));
                }
                kcbs_sha256_update(&in_ctx, fdig, 32u);
            }
            kcbs_sha256_final(&in_ctx, in_dig);
            kcbs_sha256_hex(in_dig, got_in_sha);

            if (strcmp(got_in_sha, exp_in_sha) != 0) {
                set_chg++;
                (*changed_inputs)++;
                free(fpaths);
                free(pbuf);
                continue;
            }

            sys_rc = run_harness_on_files(harness_bin, tmp_dir, allow_tail,
                                          fpaths, nf, &actual);
            exp_err = (jget(exp, "error") != NULL) ? 1 : 0;

            if (!actual) {
                fprintf(stderr, "FAIL set %s/%s: harness invalid JSON (rc=%d)\n",
                        set_name, run_id, sys_rc);
                set_fail++;
                (*failed)++;
            } else if (exp_err && sys_rc == 0) {
                fprintf(stderr, "FAIL set %s/%s: expected non-zero exit\n",
                        set_name, run_id);
                set_fail++;
                (*failed)++;
            } else if (!exp_err && sys_rc != 0) {
                fprintf(stderr, "FAIL set %s/%s: expected zero exit (got %d)\n",
                        set_name, run_id, sys_rc);
                set_fail++;
                (*failed)++;
            } else if (harness_matches_expected(actual, exp)) {
                set_pass++;
                (*passed)++;
            } else {
                fprintf(stderr, "FAIL set %s/%s: output mismatch\n",
                        set_name, run_id);
                set_fail++;
                (*failed)++;
            }

            jfree(actual);
            free(fpaths);
            free(pbuf);
        }

        printf("set %-4s: %d passed, %d failed, %d changed_inputs\n",
               set_name, set_pass, set_fail, set_chg);
        jfree(rj);
        jfree(sj);
    }

    jfree(idx);
    return 0;
}

/* ---- Recorded vectors index check (skip when dumps absent inside cleanroom) ---- */

static int run_recorded_vectors(const char *vec_dir, int *skipped)
{
    char idx_path[1024];
    jval *idx;
    const jval *vecs;

    snprintf(idx_path, sizeof(idx_path), "%s/recorded/INDEX.json", vec_dir);
    idx = parse_json_file(idx_path, NULL);
    if (!idx) {
        return -1;
    }
    vecs = jget(idx, "vectors");
    if (!vecs || vecs->type != J_ARR) {
        jfree(idx);
        return -1;
    }
    /* Per HARNESS.md 4.3, recorded dumps are not in upstream/vectors/. */
    *skipped += (int)vecs->u.arr.len;
    jfree(idx);
    return 0;
}

int main(int argc, char **argv)
{
    const char *vec_dir = NULL;
    const char *sets_dir = NULL;
    const char *harness_bin = NULL;
    const char *tmp_dir = NULL;
    int i;
    int passed = 0;
    int failed = 0;
    int skipped = 0;
    int changed_inputs = 0;

    for (i = 1; i < argc; ++i) {
        if (strcmp(argv[i], "--vectors") == 0 && i + 1 < argc) {
            vec_dir = argv[++i];
        } else if (strcmp(argv[i], "--sets-dir") == 0 && i + 1 < argc) {
            sets_dir = argv[++i];
        } else if (strcmp(argv[i], "--harness") == 0 && i + 1 < argc) {
            harness_bin = argv[++i];
        } else if (strcmp(argv[i], "--tmp-dir") == 0 && i + 1 < argc) {
            tmp_dir = argv[++i];
        } else {
            fprintf(stderr, "Usage: %s --vectors DIR --harness BIN --tmp-dir DIR [--sets-dir DIR]\n",
                    argv[0]);
            return 2;
        }
    }

    if (!vec_dir || !harness_bin || !tmp_dir) {
        fprintf(stderr, "missing required options\n");
        return 2;
    }

    {
        int dpass = 0, dfail = 0;
        if (run_detect_vectors(vec_dir, &dpass, &dfail) != 0) {
            return 2;
        }
        printf("detect  : %d passed, %d failed\n", dpass, dfail);
        passed += dpass;
        failed += dfail;
    }

    {
        int wpass = 0, wfail = 0;
        if (run_words_vectors(vec_dir, &wpass, &wfail) != 0) {
            return 2;
        }
        printf("words   : %d passed, %d failed\n", wpass, wfail);
        passed += wpass;
        failed += wfail;
    }

    {
        int lpass = 0, lfail = 0;
        if (run_l1_cases(vec_dir, harness_bin, tmp_dir, &lpass, &lfail) != 0) {
            return 2;
        }
        printf("l1 cases: %d passed, %d failed\n", lpass, lfail);
        passed += lpass;
        failed += lfail;
    }

    if (sets_dir) {
        int spass = 0, sfail = 0, schg = 0;
        if (run_l1_sets(vec_dir, sets_dir, harness_bin, tmp_dir,
                        &spass, &sfail, &schg) != 0) {
            return 2;
        }
        passed += spass;
        failed += sfail;
        changed_inputs += schg;
    }

    if (run_recorded_vectors(vec_dir, &skipped) != 0) {
        return 2;
    }
    printf("recorded: %d skipped (bundled dumps absent per HARNESS.md 4.3)\n", skipped);
    printf("TOTAL   : %d passed, %d failed, %d skipped, %d changed_inputs\n",
           passed, failed, skipped, changed_inputs);

    return (failed == 0) ? 0 : 1;
}
