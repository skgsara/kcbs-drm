/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "host.h"
#include <errno.h>
#include <unistd.h>

volatile sig_atomic_t stopping;

static void stop(int sig)
{
    if (stopping) {
        if (sig == SIGINT) {
            if (write(2, "second SIGINT\n", 14) < 0) {}
            _exit(130);
        }
        if (write(2, "second SIGTERM\n", 15) < 0) {}
        _exit(143);
    }
    stopping = 1;
}

void fail(Run *r, int code, const char *message)
{
    if (!r->error) {
        fprintf(stderr, "kcbsd: %s\n", message);
        r->error = code;
    }
}

void library_error(Run *r, int rc)
{
    if (rc != KCBS_OK) fail(r, 5, kcbs_strerror(rc));
}

static void version(Run *r, bool receiver)
{
    bool evs = false;
#if KCBS_ENABLE_KEYS
    evs = r->keys.handle != NULL;
#else
    (void)r;
#endif
    printf("%s " VERSION "; keys: %s; evs: %s; demod: %s\n%s\n",
           receiver ? "kcbs-receiver" : "kcbsd", KCBS_ENABLE_KEYS ? "yes" : "no",
           evs ? "yes" : "no", KCBS_ENABLE_DEMOD ? "yes" : "no", kcbs_version());
#if KCBS_ENABLE_KEYS
    puts(kcbs_keys_version());
#endif
    if (receiver) {
#if KCBS_ENABLE_DEMOD
        puts(kcbs_demod_version());
#else
        puts("none");
#endif
    }
}

static void usage(void)
{
    puts("Usage: kcbsd (--dump FILE | --kcbx SPEC)... [options]\n"
         "       kcbsd --verify VECTOR [--dumps DIR]\n"
         "       kcbsd --help | --version\n"
         "Inputs:  --allow-truncated-tail\n"
         "Outputs: --g192 FILE --mime FILE --kcbx-out SPEC --kcbx-name NAME\n"
         "         --status-socket PATH --status-file FILE --result FILE --overwrite\n"
         "Modes:   --replay | --realtime --finality at-flush|horizon\n"
         "         --horizon-groups W --max-held-groups M --max-sources N\n"
         "         --deadline-ms MS --idle-ms MS\n"
#if KCBS_ENABLE_KEYS
         "Keys:    --model FILE --evs-lib PATH --text-out FILE --no-prev-unit\n"
         "         --no-text-charset-gate (--evs-lib also works with --version)\n"
#endif
         "SPEC is FILE, tcp:ADDR:PORT, udp:ADDR:PORT or unix:PATH.\n"
         "Use - for standard input or standard output.");
}

static bool number(const char *v, uint32_t lo, uint32_t hi, uint32_t *out)
{
    uint32_t x = 0;
    if (!v || !*v) return false;
    while (*v) {
        unsigned digit = (unsigned)(*v++ - '0');
        if (digit > 9 || x > (UINT32_MAX - digit) / 10) return false;
        x = x*10 + digit;
    }
    if (x < lo || x > hi) return false;
    *out = x;
    return true;
}

static const char *basename_of(const char *s)
{
    const char *p = strrchr(s, '/');
    return p ? p + 1 : s;
}

static bool add_input(Run *r, const char *v, bool dump)
{
    Input *in = &r->inputs[r->ninputs];
    size_t i;
    *in = (Input){.fd = -1, .index = r->ninputs++, .dump = dump};
    if (dump) {
        Buffer b = {0};
        format(&b, "file:%s", basename_of(v));
        in->name = b.s;
        in->id = kcbs_source_id((const uint8_t *)b.s, b.n);
        in->ep.spec = v;
        for (i = 0; i < in->index; ++i)
            if (in->id == r->inputs[i].id) return false;
    } else if (!endpoint(&in->ep, v, false)) return false;
    return true;
}

enum {
    DUMP, KCBX, ALLOW, OUT_G, OUT_M, OUT_S, OUT_R, OUT_X, NAME, SOCKET, OVER,
    REPLAY, REALTIME, FINALITY, HORIZON, HELD, SOURCES, DEADLINE, IDLE, VERIFY,
    DUMPS, HELP, VERSION_OPT, MODEL, EVS, OUT_T, PREV, GATE, OPTIONS
};
static const char *const names[] = {
    "--dump", "--kcbx", "--allow-truncated-tail", "--g192", "--mime", "--status-file",
    "--result", "--kcbx-out", "--kcbx-name", "--status-socket", "--overwrite",
    "--replay", "--realtime", "--finality", "--horizon-groups", "--max-held-groups",
    "--max-sources", "--deadline-ms", "--idle-ms", "--verify", "--dumps", "--help",
    "--version", "--model", "--evs-lib", "--text-out", "--no-prev-unit", "--no-text-charset-gate"
};

int parse(Run *r, int argc, char **argv)
{
    bool seen[OPTIONS] = {false}, socket_input = false, kcbx = false;
    const char *base = basename_of(argv[0]), *arg = NULL;
    int i, stdouts = 0;
    kcbs_config *c = &r->config;
    if (!strcmp(base, "dream") || !strcmp(base, "kcbs-receiver")) {
#if KCBS_ENABLE_DEMOD
        return receiver_parse(r, argc, argv);
#else
        if (argc == 2 && !strcmp(argv[1], "--version")) { version(r, true); return 0; }
        fprintf(stderr, "kcbs-receiver: this build has no DRM demodulator\n");
        return 2;
#endif
    }
    kcbs_config_default(c);
    r->inputs = resize(NULL, (size_t)argc * sizeof(Input));
    r->name = "kcbsd";
    r->deadline = 4000000;
    r->idle = 10000000;
    r->dir = ".";
    for (i = 1; i < argc; ++i) {
        int opt;
        const char *v;
        uint32_t ms;
        size_t n;
        arg = argv[i];
        n = strcspn(arg, "=");
        for (opt = 0; opt < OPTIONS; ++opt)
            if (strlen(names[opt]) == n && !memcmp(arg, names[opt], n)) break;
        if (opt == OPTIONS || (!KCBS_ENABLE_KEYS && opt >= MODEL) ||
            (seen[opt] && opt > KCBX)) goto bad;
        seen[opt] = true;
        v = arg[n] ? arg+n+1 : NULL;
        if (opt == ALLOW || opt == OVER || opt == REALTIME || opt == REPLAY ||
            opt == HELP || opt == VERSION_OPT || opt == PREV || opt == GATE) {
            if (v) goto bad;
        } else {
            if (!v) {
                if (++i == argc || !strncmp(argv[i], "--", 2)) goto bad;
                v = argv[i];
            }
            if (!*v && opt != NAME) goto bad;
        }
        switch (opt) {
        case DUMP: case KCBX:
            if (!add_input(r, v, opt == DUMP)) goto bad;
            socket_input |= r->inputs[r->ninputs-1].ep.kind != FILE_IO;
            kcbx |= opt == KCBX;
            break;
        case OUT_G: r->out[G192].ep.spec = v; break;
        case OUT_M: r->out[MIME].ep.spec = v; break;
        case OUT_S: r->out[STATUS].ep.spec = v; break;
        case OUT_R: r->out[RESULT].ep.spec = v; break;
        case OUT_T: r->out[TEXT].ep.spec = v; break;
        case OUT_X: if (!endpoint(&r->out[WIRE].ep, v, true)) goto bad; break;
        case NAME: r->name = v; break;
        case SOCKET: r->socket_path = v; break;
        case FINALITY:
            if (!strcmp(v, "horizon")) c->finality = KCBS_FINAL_HORIZON;
            else if (!strcmp(v, "at-flush")) c->finality = KCBS_FINAL_AT_FLUSH;
            else goto bad;
            break;
        case HORIZON: if (!number(v, 1, 256, &c->horizon_groups)) goto bad; break;
        case HELD: if (!number(v, 0, 1048576, &c->max_held_groups)) goto bad; break;
        case SOURCES: if (!number(v, 1, 1024, &c->max_sources)) goto bad; break;
        case DEADLINE: case IDLE:
            if (!number(v, 0, UINT32_MAX, &ms)) goto bad;
            if (opt == IDLE) r->idle = (int64_t)ms * 1000;
            else r->deadline = (int64_t)ms * 1000;
            break;
        case VERIFY: r->vector = v; break;
        case DUMPS: r->dir = v; break;
        case MODEL: r->model_path = v; break;
        case EVS: r->evs_path = v; break;
        default: break;
        }
    }
    arg = "option combination";
    if (seen[HELP]) {
        if (argc != 2) goto bad;
        usage();
        return 0;
    }
    if (seen[VERSION_OPT]) {
        for (i = 0; i < OPTIONS; ++i)
            if (seen[i] && i != VERSION_OPT && i != EVS) goto bad;
#if KCBS_ENABLE_KEYS
        load_plugin(r);
#endif
        version(r, false);
        return 0;
    }
    if (seen[VERIFY]) {
        for (i = 0; i < OPTIONS; ++i)
            if (seen[i] && i != VERIFY && i != DUMPS) goto bad;
        return verify(r);
    }
    for (i = 0; i < OUTPUTS; ++i)
        if (r->out[i].ep.spec && !strcmp(r->out[i].ep.spec, "-")) stdouts++;
    r->realtime = socket_input || seen[REALTIME];
    r->allow_tail = seen[ALLOW];
    r->overwrite = seen[OVER];
    r->no_prev = seen[PREV];
    r->no_gate = seen[GATE];
    if (!seen[FINALITY]) c->finality = r->realtime ? KCBS_FINAL_HORIZON : KCBS_FINAL_AT_FLUSH;
    if (!seen[HELD] && c->finality == KCBS_FINAL_AT_FLUSH) c->max_held_groups = 0;
    if (!r->ninputs || seen[DUMPS] || stdouts > 1 || (seen[NAME] && !seen[OUT_X]) ||
        (r->realtime && seen[REPLAY]) || (!r->realtime && (seen[DEADLINE] || seen[IDLE])) ||
        (seen[IDLE] && !kcbx) || (!seen[MODEL] && (seen[OUT_T] || seen[PREV] || seen[GATE])) ||
        (c->finality == KCBS_FINAL_AT_FLUSH && (r->realtime || seen[HORIZON] || c->max_held_groups)) ||
        (seen[OUT_R] && (c->finality != KCBS_FINAL_AT_FLUSH || kcbx || seen[MODEL]))) goto bad;
    return process(r);
bad:
    fprintf(stderr, "kcbsd: invalid %s (try --help)\n", arg);
    return 2;
}

int process(Run *r)
{
    bool started = false;
    Buffer b = {0};
    r->stats.struct_size = sizeof r->stats;
    if (r->out[RESULT].ep.spec) report_init(&r->report);
    if (!open_inputs(r)) goto done;
#if KCBS_ENABLE_KEYS
    load_plugin(r);
    init_keys(r);
    if (r->error) goto done;
#endif
    library_error(r, kcbs_open(&r->config, &r->ctx));
    if (r->error || !open_outputs(r)) goto done;
    started = true;
    start_outputs(r);
    if (!r->error) read_inputs(r);
    if (!r->error) flush(r, true);
    if (r->report.enabled && (!r->error || r->report.error)) {
        result(r, &b);
        output(r, RESULT, b.s, b.n);
        release(&b);
    }
    if (r->error != 5) status(r);
done:
    close_outputs(r, started);
    if (started) summary(r);
    return r->error;
}

void cleanup(Run *r)
{
    size_t i;
    close_inputs(r);
    free_report(&r->report);
    kcbs_close(r->ctx);
#if KCBS_ENABLE_KEYS
    close_keys(r);
#endif
#if KCBS_ENABLE_DEMOD
    kcbs_demod_close(r->demod);
    r->demod = NULL;
#endif
    for (i = 0; i < METRICS; ++i) free(r->latency[i].v);
    free(r->timing);
    free(r->sources);
    free(r->label_json);
    free(r->inputs);
}

int main(int argc, char **argv)
{
    Run r = {0};
    int rc, i;
    struct sigaction action = {0};
    sigemptyset(&action.sa_mask);
    sigaddset(&action.sa_mask, SIGINT);
    sigaddset(&action.sa_mask, SIGTERM);
    action.sa_handler = stop;
    sigaction(SIGINT, &action, NULL);
    sigaction(SIGTERM, &action, NULL);
    signal(SIGPIPE, SIG_IGN);
    r.socket_fd = -1;
    for (i = 0; i < OUTPUTS; ++i) r.out[i].fd = -1;
    rc = parse(&r, argc, argv);
    cleanup(&r);
    return rc;
}
