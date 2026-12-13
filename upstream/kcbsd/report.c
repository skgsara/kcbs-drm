/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "host.h"

void report_init(Report *p)
{
    p->enabled = true;
    sha_init(&p->unit_hash);
    sha_init(&p->row_hash);
    sha_init(&p->word_hash);
}

void free_report(Report *p)
{
    release(&p->units);
    release(&p->rows);
    release(&p->conflicts);
    release(&p->missing);
    release(&p->tails);
}

void collect(Report *p, const kcbs_event *ev)
{
    uint32_t c = ev->counter, phase = ev->phase;
    uint8_t key[6] = {c>>24, c>>16, c>>8, c, phase, ev->ok_mask};
    char hash[65];
    unsigned i;
    if (ev->type == KCBS_EV_GROUP) {
        if (ev->group_flags & KCBS_GROUP_COMPLETE) {
            sha_update(&p->word_hash, key, 4);
            sha_update(&p->word_hash, ev->words, 60*33);
        } else if (ev->group_flags & KCBS_GROUP_BASELINE) {
            comma(&p->missing);
            format(&p->missing, "%" PRIu32, c);
        }
    } else if (ev->type == KCBS_EV_CONFLICT) {
        comma(&p->conflicts);
        format(&p->conflicts, "[%" PRIu32 ",%" PRIu32 "]", c, phase);
    } else if (ev->type == KCBS_EV_UNIT || ev->type == KCBS_EV_ROW) {
        if (ev->type == KCBS_EV_UNIT) {
            sha_update(&p->unit_hash, key, 5);
            sha_update(&p->unit_hash, ev->du, KCBS_UNIT_BYTES);
            digest(ev->du, KCBS_UNIT_BYTES, hash);
            comma(&p->units);
            format(&p->units, "{\"counter\":%u,\"phase\":%u,\"du_sha256\":\"%s\"}",
                   c, phase, hash);
        }
        sha_update(&p->row_hash, key, 6);
        comma(&p->rows);
        format(&p->rows, "{\"counter\":%u,\"phase\":%u,\"ok\":%u,\"bodies_sha256\":[",
               c, phase, ev->ok_mask);
        for (i = 0; i < 4; ++i) {
            const uint8_t *body = ev->du + i*KCBS_BODY_BYTES;
            comma(&p->rows);
            if ((ev->ok_mask >> i) & 1) {
                sha_update(&p->row_hash, body, KCBS_BODY_BYTES);
                digest(body, KCBS_BODY_BYTES, hash);
                string(&p->rows, hash);
            } else string(&p->rows, NULL);
        }
        append(&p->rows, "]}", 2);
    }
}

static void array(Buffer *b, const char *name, const Buffer *v)
{
    format(b, ",\"%s\":[", name);
    append(b, v->s, v->n);
    append(b, "]", 1);
}

void result(Run *r, Buffer *b)
{
    Report *p = &r->report;
    kcbs_stats *s = &r->stats;
    char units[65], rows[65], words[65];
    if (p->error) {
        format(b, "{\"error\":\"%s\"}\n", p->error);
        return;
    }
    sha_final(&p->unit_hash, units);
    sha_final(&p->row_hash, rows);
    sha_final(&p->word_hash, words);
    format(b, "{\"report\":{\"files\":%zu", r->ninputs);
#define FIELD(k) do { comma(b); COUNT(b,s,k); } while (0)
    FIELD(records_read);
    FIELD(records_assigned);
    FIELD(units);
    FIELD(packet_rows);
    FIELD(complete_groups);
    FIELD(baseline_groups);
    FIELD(extra_groups);
    FIELD(reassembly_failures);
#undef FIELD
    array(b, "missing_baseline", &p->missing);
    array(b, "conflicts", &p->conflicts);
    format(b, ",\"rejected\":{\"bad_unit_crc\":%" PRIu64 ",\"unexpected_header\":%" PRIu64 "}",
           s->rejected_bad_unit_crc, s->rejected_unexpected_header);
    array(b, "truncated_tails", &p->tails);
    append(b, "}", 1);
    array(b, "units", &p->units);
    array(b, "packet_rows", &p->rows);
    format(b, ",\"digests\":{\"units\":\"%s\",\"packet_rows\":\"%s\",\"words\":\"%s\"}}\n",
           units, rows, words);
}

static bool valid_hex(const char *s)
{
    size_t n = 0;
    if (!s) return false;
    while (s[n]) if (nibble(s[n++]) < 0) return false;
    return !(n%2);
}

static bool valid_vector(const Json *v)
{
    const char *id = str(get(v, "id"));
    const Json *allow = get(v, "allow_truncated_tail"), *sources = get(v, "sources");
    const Json *exp = get(v, "expected"), *spec = get(v, "spec"), *s;
    if (!id || strlen(id) < 5 || (id[0] != 'S' && id[0] != 'R') ||
        id[1] < '0' || id[1] > '9' || id[2] < '0' || id[2] > '9' || id[3] != '-' ||
        strpbrk(id, " \r\n\t") || !allow || (allow->type != 'f' && allow->type != 't') ||
        !spec || spec->type != '[' || !sources || sources->type != '[' || !sources->size ||
        !exp || exp->type != '{' || !exp->size) return false;
    if (id[0] == 'S') {
        if (atoi(id+1) < 1 || atoi(id+1) > 33) return false;
        if (get(exp, "error") ? exp->size != 1 : exp->size != 4) return false;
    } else if (atoi(id+1) < 1 || atoi(id+1) > 7 || exp->size != 2) return false;
    if (!get(exp, "error") && (!get(exp, "report") || !get(exp, "digests") ||
        (*id == 'S' && (!get(exp, "units") || !get(exp, "packet_rows"))))) return false;
    for (s = sources->child; s; s = s->next) {
        if (s->type != '{' || s->size != 2) return false;
        if (*id == 'S') {
            if (!str(get(s, "name")) || !valid_hex(str(get(s, "hex")))) return false;
        } else {
            const char *path = str(get(s, "path")), *sha = str(get(s, "sha256"));
            if (!path || strncmp(path, "dumps/", 6) || strchr(path+6, '/') ||
                !valid_hex(sha) || strlen(sha) != 64) return false;
        }
    }
    return true;
}

static uint8_t *source_bytes(const Run *r, const Json *s, size_t *n)
{
    const char *data = str(get(s, "hex"));
    uint8_t *p;
    if (data) {
        size_t i;
        *n = strlen(data)/2;
        p = resize(NULL, *n);
        for (i = 0; i < *n; ++i) p[i] = nibble(data[2*i])*16 + nibble(data[2*i+1]);
    } else {
        char actual[65];
        Buffer path = {0};
        format(&path, "%s/%s", r->dir, str(get(s, "path")));
        p = read_file(path.s, n);
        release(&path);
        if (!p) return NULL;
        digest(p, *n, actual);
        if (strcmp(actual, str(get(s, "sha256")))) { free(p); return NULL; }
    }
    return p;
}

int verify(Run *r)
{
    size_t n;
    uint8_t *data = read_file(r->vector, &n);
    Json *v = data ? parse_json(data, n) : NULL;
    const Json *s, *exp;
    const char *id;
    const char *verdict = "pass";
    int code = 0;
    free(data);
    if (!valid_vector(v)) {
        fprintf(stderr, "kcbsd: invalid vector %s\n", r->vector);
        free_json(v);
        return 2;
    }
    id = str(get(v, "id"));
    exp = get(v, "expected");
    report_init(&r->report);
    r->config.finality = KCBS_FINAL_AT_FLUSH;
    r->config.max_held_groups = 0;
    r->stats.struct_size = sizeof r->stats;
    r->allow_tail = get(v, "allow_truncated_tail")->type == 't';
    library_error(r, kcbs_open(&r->config, &r->ctx));
    r->inputs = resize(r->inputs, get(v, "sources")->size * sizeof(Input));
    for (s = get(v, "sources")->child; s && !r->error; s = s->next) {
        Input *in = &r->inputs[r->ninputs];
        Stream stream = {.run = r, .input = in};
        const char *name = str(get(s, *id == 'S' ? "name" : "path"));
        Buffer b = {0};
        data = source_bytes(r, s, &n);
        if (!data) { verdict = "skipped"; goto done; }
        format(&b, "file:%s", strrchr(name, '/') ? strrchr(name, '/')+1 : name);
        *in = (Input){.index = r->ninputs++, .fd = -1, .dump = true, .name = b.s,
                      .id = kcbs_source_id((uint8_t *)b.s, b.n)};
        read_dump(&stream, data, n);
        end_dump(&stream);
        free(data);
    }
    if (!r->error) flush(r, true);
    if (r->error == 5) { free_json(v); return 5; }
    {
        Buffer b = {0};
        Json *actual;
        result(r, &b);
        actual = parse_json(b.s, b.n);
        for (s = exp->child; s; s = s->next) {
            if (!equal(s, get(actual, s->key))) {
                fprintf(stderr, "kcbsd: mismatch in %s\n", s->key);
                code = 1;
                verdict = "fail";
                break;
            }
        }
        free_json(actual);
        release(&b);
    }
done:
    if (*verdict == 's') fprintf(stderr, "skipped %s (missing or changed dump)\n", id);
    printf("%s %s\n", verdict, id);
    free_json(v);
    return code;
}
