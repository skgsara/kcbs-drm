/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "host.h"
#include <dlfcn.h>
#include <math.h>
#include <errno.h>
#include <poll.h>
#include <pthread.h>
#include <unistd.h>

static bool symbol(void *handle, const char *name, void *dst, size_t size)
{
    void *p = dlsym(handle, name);
    if (!p || size != sizeof p) return false;
    memcpy(dst, &p, size);
    return true;
}

void load_plugin(Run *r)
{
    Keys *k = &r->keys;
    kcbs_evs_abi_fn abi;
    kcbs_evs_open_fn init;
    kcbs_evs_frame_fn frame;
    kcbs_evs_close_fn close_fn;
    if (!r->evs_path) return;
    k->handle = dlopen(r->evs_path, RTLD_NOW | RTLD_LOCAL);
    if (!k->handle) {
        fprintf(stderr, "kcbsd: cannot load EVS plug-in: %s\n", dlerror());
        return;
    }
    if (!symbol(k->handle, KCBS_EVS_SYM_ABI, &abi, sizeof abi) ||
        !symbol(k->handle, KCBS_EVS_SYM_OPEN, &init, sizeof init) ||
        !symbol(k->handle, KCBS_EVS_SYM_FRAME, &frame, sizeof frame) ||
        !symbol(k->handle, KCBS_EVS_SYM_CLOSE, &close_fn, sizeof close_fn) ||
        abi() < KCBS_EVS_ABI_VERSION) {
        fprintf(stderr, "kcbsd: incompatible EVS plug-in %s (missing symbol or old ABI)\n", r->evs_path);
        dlclose(k->handle);
        k->handle = NULL;
        return;
    }
    symbol(k->handle, KCBS_EVS_SYM_AUDIT, &k->audit, sizeof k->audit);
}

void init_keys(Run *r)
{
    Keys *k = &r->keys;
    kcbs_keys_config cfg;
    kcbs_keys_model_info info = {.struct_size = sizeof info};
    size_t n;
    uint8_t *bytes;
    int rc;
    if (!r->model_path) {
        if (r->evs_path) fprintf(stderr, "kcbsd: --evs-lib without --model disables audit\n");
        return;
    }
    bytes = read_file(r->model_path, &n);
    if (!bytes) { fail(r, 3, "cannot read model"); return; }
    rc = kcbs_keys_model_open(bytes, n, &k->model);
    free(bytes);
    if (rc) { fail(r, rc == KCBS_E_FORMAT ? 3 : 5, kcbs_keys_strerror(rc)); return; }
    library_error(r, kcbs_keys_model_get_info(k->model, &info));
    hex(info.pmi_sha256, 32, k->sha);
    kcbs_keys_config_default(&cfg);
    if (r->no_prev) cfg.flags |= KCBS_KEYS_CFG_NO_PREV_UNIT;
    if (r->no_gate) cfg.flags |= KCBS_KEYS_CFG_NO_TEXT_CHARSET_GATE;
    library_error(r, kcbs_keys_open(&cfg, k->model, &k->ctx));
    k->stats.struct_size = sizeof k->stats;
}

void close_keys(Run *r)
{
    kcbs_keys_close(r->keys.ctx);
    kcbs_keys_model_close(r->keys.model);
    if (r->keys.handle) dlclose(r->keys.handle);
}

/* Only this job touches the key context or the plug-in between begin
 * and join. The host can publish cached status during a long solve. */
typedef struct {
    kcbs_keys_ctx *ctx;
    const Group *g;
    const uint8_t (*tails)[16];
    uint8_t present;
    kcbs_evs_audit_fn audit;
    kcbs_key_result begin;
    int rc, flags, notify;
    int64_t started, solved, audit_start, audited;
} Job;

static void *run_job(void *arg)
{
    Job *j = arg;
    j->started = mono_us();
    j->rc = kcbs_keys_begin_group(j->ctx, j->g->counter, j->present, j->tails, &j->begin);
    j->solved = mono_us();
    if (!j->rc && j->begin.needs_audit && j->audit) {
        uint8_t data[60*33], bfi[60];
        j->rc = kcbs_keys_prepare_role0_audit(j->g->words, j->begin.ks, data, bfi);
        if (!j->rc) {
            j->audit_start = mono_us();
            j->flags = j->audit(data, bfi, 60, NULL);
            j->audited = mono_us();
        }
    }
    if (j->notify >= 0) close(j->notify);
    return NULL;
}

static void run_live(Run *r, Job *j)
{
    int fds[2], rc;
    pthread_t worker;
    sigset_t mask, old;
    struct pollfd p = {.events = POLLIN};
    if (pipe(fds)) { fail(r, 5, strerror(errno)); return; }
    j->notify = fds[1];
    p.fd = fds[0];
    sigemptyset(&mask);
    sigaddset(&mask, SIGINT);
    sigaddset(&mask, SIGTERM);
    pthread_sigmask(SIG_BLOCK, &mask, &old);
    rc = pthread_create(&worker, NULL, run_job, j);
    pthread_sigmask(SIG_SETMASK, &old, NULL);
    if (rc) {
        close(fds[1]);
        fail(r, 5, strerror(rc));
    } else {
        for (;;) {
            int64_t left = r->next_status - mono_us();
            int wait = left <= 0 ? 0 : (int)(left/1000);
            rc = poll(&p, 1, wait);
            if (rc > 0 || (rc < 0 && errno != EINTR)) break;
            heartbeat(r);
        }
        pthread_join(worker, NULL);
    }
    close(fds[0]);
}

void solve(Run *r, Group *g, Timing t)
{
    Keys *k = &r->keys;
    const uint8_t (*tails)[16] = (const uint8_t (*)[16])k->tails;
    Job job = {.ctx = k->ctx, .g = g, .tails = tails, .present = r->present,
               .audit = k->audit, .flags = -1, .notify = -1};
    int rc;
    job.begin.struct_size = sizeof job.begin;
    if (r->realtime && r->present == 7 &&
        (r->socket_fd >= 0 || r->out[STATUS].fd >= 0 || r->out[WIRE].ep.kind))
        run_live(r, &job);
    else run_job(&job);
    if (r->error) return;
    if (job.rc) { library_error(r, job.rc); return; }
    if (job.begin.needs_audit)
        sample(r, SOLVE_TIME, job.solved, (job.solved-job.started)/1000.0);
    if (job.audited)
        sample(r, AUDIT_TIME, job.audited, (job.audited-job.audit_start)/1000.0);
    k->last.struct_size = sizeof k->last;
    rc = kcbs_keys_finish_group(k->ctx, g->counter, r->present, tails, &job.begin, job.flags,
                                g->words, g->states, g->masks, &k->last);
    memset(k->tails, 0, sizeof k->tails);
    if (rc) { library_error(r, rc); return; }
    if (k->last.accepted) {
        g->flags |= KCBX_GROUP_KEY_ACCEPTED;
        if (k->last.m8_usable) g->flags |= KCBX_GROUP_M8_USABLE;
        if (k->last.provenance == KCBS_KEY_PROV_IDLE) g->flags |= KCBX_GROUP_KEY_IDLE;
    }
    if (r->present == 7) {
        if (k->nrecent == MAX_RECENT) {
            --k->nrecent;
            memmove(k->recent, k->recent+1, k->nrecent*sizeof(k->recent[0]));
        }
        k->recent[k->nrecent++] = k->last;
    }
    /* A final record can be emitted on a later lookahead or flush. */
    if (k->history == 8) {
        --k->history;
        memmove(k->completed, k->completed+1, k->history*sizeof(Timing));
    }
    k->completed[k->history++] = t;
}

static void text_json(Buffer *b, const kcbs_text_event *ev)
{
    format(b, "{\"start_counter\":%u,\"start_phase\":%u,\"block_count\":%u,"
           "\"sequence\":%u,\"item_toggle\":%s,\"final\":%s,\"body_length\":%u,\"text\":",
           ev->start_counter, ev->start_phase, ev->block_count, ev->sequence,
           BOOL(ev->flags & KCBS_TEXT_FLAG_ITEM_TOGGLE), BOOL(ev->flags & KCBS_TEXT_FLAG_FINAL),
           ev->body_length);
    quote(b, ev->text, ev->utf8_bytes);
    append(b, "}", 1);
}

static void text_wire(Run *r, const kcbs_text_event *ev)
{
    Keys *k = &r->keys;
    uint8_t p[16+KCBS_TEXT_MAX_UTF8_BYTES] = {0};
    uint32_t end = ev->start_counter + (ev->start_phase+ev->block_count-1u)/3;
    unsigned i;
    int64_t rx = 0;
    for (i = k->history; i; --i) {
        if (k->completed[i-1].counter == end) { rx = k->completed[i-1].last; break; }
    }
    put32(p, ev->start_counter);
    p[4] = ev->start_phase;
    p[5] = ev->block_count;
    p[6] = ev->header0;
    p[7] = ev->header1;
    p[8] = ev->flags;
    p[9] = ev->sequence;
    put16(p+10, ev->body_length);
    put16(p+12, ev->utf8_bytes);
    memcpy(p+16, ev->text, ev->utf8_bytes);
    wire(r, KCBX_KIND_TEXT, k->sequence++, rx, p, 16+ev->utf8_bytes);
}

void text_events(Run *r)
{
    Keys *k = &r->keys;
    kcbs_text_event ev = {.struct_size = sizeof ev};
    int rc;
    while ((rc = kcbs_keys_poll_text(k->ctx, &ev)) == KCBS_EVENT) {
        k->text = ev;
        if (r->out[TEXT].fd >= 0) {
            Buffer b = {0};
            text_json(&b, &ev);
            append(&b, "\n", 1);
            output(r, TEXT, b.s, b.n);
            release(&b);
        }
        text_wire(r, &ev);
    }
    library_error(r, rc);
    library_error(r, kcbs_keys_get_stats(k->ctx, &k->stats));
}

static void margin(Buffer *b, const kcbs_key_result *v, float m)
{
    if (v->provenance == KCBS_KEY_PROV_TEXT && isfinite(m)) format(b, "%.9g", m);
    else string(b, NULL);
}

static void candidate(Buffer *b, const kcbs_key_result *v)
{
    static const char *const decision[] = {
        "incomplete", "no_audit", "audit_error", "audit_failed", "low_margin", "accepted"
    };
    format(b, "{\"counter\":%u,\"provenance\":", v->counter);
    string(b, !v->provenance ? NULL : v->provenance == KCBS_KEY_PROV_IDLE ? "idle" : "text");
    format(b, ",\"decision\":\"%s\",\"accepted\":%s,\"m8_usable\":%s,\"margin5\":",
           decision[v->decision], BOOL(v->accepted), BOOL(v->m8_usable));
    margin(b, v, v->margin5);
    format(b, ",\"margin8\":");
    margin(b, v, v->margin8);
    format(b, ",\"audit_flags\":");
    if (v->audit_flags == -1) string(b, NULL);
    else format(b, "%d", v->audit_flags);
    append(b, "}", 1);
}

void key_status(Run *r, Buffer *b)
{
    Keys *k = &r->keys;
    kcbs_keys_stats *st = &k->stats;
    size_t i;
    format(b, ",\"keys\":{\"enabled\":%s", BOOL(k->ctx));
    if (k->ctx) {
        format(b, ",\"evs_audit\":%s,\"model_sha256\":\"%s\",\"accept_margin\":5.0,"
               "\"prev_unit_context\":%s,\"role1_partial\":false,\"counts\":{",
               BOOL(k->audit), k->sha, BOOL(!r->no_prev));
#define FIELD(x) do { comma(b); COUNT(b,st,x); } while (0)
        FIELD(groups_seen); FIELD(groups_incomplete); FIELD(groups_idle); FIELD(groups_accepted);
        FIELD(groups_accepted_idle); FIELD(groups_m8_hi); FIELD(groups_m8_lo); FIELD(groups_no_audit);
        FIELD(groups_audit_failed); FIELD(groups_audit_error); FIELD(groups_low_margin);
        FIELD(role0_words_exact); FIELD(role1_words_partial); FIELD(text_records_emitted);
        FIELD(text_events_dropped); FIELD(prev_unit_hints_used);
#undef FIELD
        format(b, "},\"last\":");
        if (st->groups_seen) candidate(b, &k->last);
        else string(b, NULL);
        format(b, ",\"candidates\":[");
        for (i = 0; i < k->nrecent; ++i) {
            comma(b);
            candidate(b, k->recent+i);
        }
        append(b, "]", 1);
    }
    format(b, "},\"text\":{\"records\":%" PRIu64 ",\"charset_gate\":%s,\"last\":",
           st->text_records_emitted, BOOL(!r->no_gate));
    if (st->text_records_emitted) text_json(b, &k->text);
    else string(b, NULL);
    append(b, "}", 1);
}
