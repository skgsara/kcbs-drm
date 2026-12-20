/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "host.h"
#include <errno.h>
#include <math.h>
#include <netinet/in.h>
#include <poll.h>
#include <unistd.h>

static void receiver_usage(void)
{
    fputs("Usage: kcbs-receiver -c 6 --sigsrate 48000 --audsrate 48000 -I - -O - [options]\n"
          "Recognized options:\n"
          "  -c <n>                   6 (I/Q input positive, 0 Hz IF)\n"
          "  --sigsrate <n>           48000\n"
          "  --audsrate <n>           48000\n"
          "  -I <s>                   - (standard input: 48 kHz signed 16-bit LE I/Q pairs)\n"
          "  -O <s>                   - (standard output: 48 kHz signed 16-bit LE silent stereo pairs)\n"
          "  --status-socket <s>      Unix domain socket path for status broadcast\n"
          "  --g192 <file>            G.192 frame output file\n"
          "  --mime <file>            MIME storage frame output file\n"
          "  --kcbx-out <spec>        KCBX output (file, unix:PATH, loopback tcp:/udp:)\n"
          "  --kcbx-name <name>       KCBX output source name (default: kcbs-receiver)\n"
          "  --status-file <file>     status JSON lines output file\n"
          "  --overwrite              replace existing output files\n"
          "  --finality horizon       horizon finality mode (default)\n"
          "  --horizon-groups <n>     horizon window W (1..256, default: 4)\n"
          "  --max-held-groups <n>    maximum held groups M (0..1048576, default: 64)\n"
          "  --deadline-ms <ms>       stall deadline in ms (default: 4000)\n"
          "  --help                   write usage to standard error and exit\n"
          "  --version                print version information and exit\n", stderr);
}

static bool parse_u32(const char *v, uint32_t lo, uint32_t hi, uint32_t *out)
{
    uint32_t x = 0;
    if (!v || !*v) return false;
    while (*v) {
        unsigned d = (unsigned)(*v++ - '0');
        if (d > 9 || x > (UINT32_MAX - d) / 10) return false;
        x = x * 10 + d;
    }
    if (x < lo || x > hi) return false;
    *out = x;
    return true;
}

static bool is_loopback(const Endpoint *ep)
{
    if (ep->kind == FILE_IO || ep->kind == UNIX_IO) return true;
    if (ep->addr.ss_family == AF_INET) {
        const struct sockaddr_in *a = (const struct sockaddr_in *)&ep->addr;
        return ntohl(a->sin_addr.s_addr) == INADDR_LOOPBACK;
    }
    if (ep->addr.ss_family == AF_INET6) {
        const struct sockaddr_in6 *a = (const struct sockaddr_in6 *)&ep->addr;
        return IN6_IS_ADDR_LOOPBACK(&a->sin6_addr);
    }
    return false;
}

static void cb_service(void *ud, bool matched, uint32_t service_id, const char *label)
{
    Run *r = ud;
    Buffer b = {0};
    free(r->label_json);
    r->label_json = NULL;
    if (!matched) {
        r->service_seen = false;
        r->matched = false;
        r->service_id = 0;
        return;
    }
    r->service_seen = true;
    r->matched = true;
    r->service_id = service_id;
    if (label && *label) {
        string(&b, label);
        r->label_json = b.s;
    }
}

static void cb_msc(void *ud, const kcbs_meta *meta, const uint8_t *bytes, size_t len)
{
    Run *r = ud;
    Record rec = {0};
    rec.meta = *meta;
    rec.meta.source_id = r->inputs[0].id;
    rec.bytes = (uint8_t *)bytes;
    rec.len = len;
    rec.arrived = mono_us();
    push(r, &r->inputs[0], &rec);
}

static void cb_sync_loss(void *ud)
{
    Run *r = ud;
    if (r->error) return;
    end_source(r, r->inputs[0].id, KCBX_END_DISCONNECT);
}

static void emit_finite(Buffer *b, const char *fmt, double x)
{
    if (!isfinite(x)) format(b, fmt, 0.0);
    else format(b, fmt, x);
}

#define APPEND_LIT(b, lit) append((b), (lit), sizeof(lit) - 1)

void receiver_status_prefix(Run *r, Buffer *b, int64_t seconds, int msc)
{
    KcbsDemodStatus s;
    size_t i;
    kcbs_demod_get_status(r->demod, &s);
    r->demod_status = s;
    format(b, "{\"timestamp\":%" PRId64 ",\"drm_time\":", seconds);
    if (!s.drm_time_valid) {
        APPEND_LIT(b, "{\"valid\":false}");
    } else {
        format(b, "{\"valid\":true,\"year\":%d,\"month\":%d,\"day\":%d,\"hour\":%d,\"min\":%d,"
               "\"timestamp\":%" PRId64 ",\"has_local_offset\":%s,\"offset_min\":%d}",
               s.year, s.month, s.day, s.hour, s.min, s.drm_timestamp,
               BOOL(s.has_local_offset), s.offset_min);
    }
    format(b, ",\"status\":{\"io\":%d,\"time\":%d,\"frame\":%d,\"fac\":%d,\"sdc\":%d,\"msc\":%d}",
           s.status_io, s.status_time, s.status_frame, s.status_fac, s.status_sdc, msc);
    APPEND_LIT(b, ",\"signal\":{\"if_level_db\":");
    emit_finite(b, "%.2f", s.if_level_db);
    APPEND_LIT(b, ",\"snr_db\":");
    emit_finite(b, "%.2f", s.has_signal ? s.snr_db : 0.0);
    if (s.has_signal) {
        if (s.has_wmer && isfinite(s.wmer_db)) format(b, ",\"wmer_db\":%.2f", s.wmer_db);
        if (s.has_mer && isfinite(s.mer_db)) format(b, ",\"mer_db\":%.2f", s.mer_db);
        if (s.has_doppler && isfinite(s.doppler_hz)) format(b, ",\"doppler_hz\":%.3f", s.doppler_hz);
        if (s.has_delay && isfinite(s.delay_min_ms) && isfinite(s.delay_max_ms))
            format(b, ",\"delay_min_ms\":%.3f,\"delay_max_ms\":%.3f", s.delay_min_ms, s.delay_max_ms);
    }
    APPEND_LIT(b, "},\"frequency\":{\"dc_offset_hz\":");
    emit_finite(b, "%.2f", s.has_signal ? s.dc_offset_hz : 0.0);
    APPEND_LIT(b, ",\"sample_offset_hz\":");
    emit_finite(b, "%.3f", s.has_signal ? s.sample_offset_hz : 0.0);
    format(b, ",\"sample_offset_ppm\":%" PRId64 "}", s.has_signal ? s.sample_offset_ppm : INT64_C(0));
    if (s.has_signal) {
        format(b, ",\"mode\":{\"robustness\":%d,\"bandwidth\":%d,\"bandwidth_khz\":%.1f,\"interleaver\":%d}"
               ",\"coding\":{\"sdc_qam\":%d,\"msc_qam\":%d,\"protection_a\":%d,\"protection_b\":%d}"
               ",\"services\":{\"audio\":%d,\"data\":%d},\"service_list\":[",
               s.robustness, s.bandwidth, s.bandwidth_khz, s.interleaver,
               s.sdc_qam, s.msc_qam, s.protection_a, s.protection_b,
               s.audio_services, s.data_services);
        for (i = 0; i < s.nservices; ++i) {
            const KcbsDemodService *sv = &s.services[i];
            if (i) APPEND_LIT(b, ",");
            format(b, "{\"id\":\"%06" PRIX32 "\",\"label\":", sv->id);
            string(b, sv->label);
            format(b, ",\"is_audio\":%s,\"bitrate_kbps\":", BOOL(sv->is_audio));
            emit_finite(b, "%.2f", sv->bitrate_kbps);
            APPEND_LIT(b, "}");
        }
        APPEND_LIT(b, "]");
    }
    APPEND_LIT(b, ",\"media\":{\"program_guide\":false,\"journaline\":false,\"slideshow\":false},\"kcbs\":{");
}

#undef APPEND_LIT

static bool write_silence(Run *r, size_t nbytes, bool *sigpipe_end)
{
    static const uint8_t silence[4096] = {0};
    size_t off = 0;
    while (off < nbytes) {
        size_t chunk = nbytes - off;
        if (chunk > sizeof silence) chunk = sizeof silence;
        ssize_t w = write(STDOUT_FILENO, silence, chunk);
        if (w < 0) {
            if (errno == EINTR) continue;
            if (errno == EPIPE) {
                *sigpipe_end = true;
                return false;
            }
            fail(r, 4, strerror(errno));
            return false;
        }
        if (w == 0) {
            fail(r, 4, "short write on stdout");
            return false;
        }
        off += (size_t)w;
    }
    return true;
}

static int16_t decode_le16(const uint8_t *p)
{
    uint16_t u = le16(p);
    return (int16_t)((int)(u ^ 32768u) - 32768);
}

static int receiver_run(Run *r)
{
    static const KcbsDemodCallbacks cb = {cb_msc, cb_sync_loss, cb_service};
    bool started = false, eof = false, sigpipe_end = false;
    uint8_t rem_buf[4] = {0};
    size_t carry = 0;
    int in_fd;

    r->stats.struct_size = sizeof r->stats;
    in_fd = dup(STDIN_FILENO);
    if (in_fd < 0) {
        fail(r, 3, strerror(errno));
        return 3;
    }
    r->inputs = resize(NULL, sizeof(Input));
    r->inputs[0] = (Input){
        .fd = in_fd,
        .dump = true,
        .index = 0,
        .name = copy_n("kcbs-receiver", 13),
        .id = kcbs_source_id((const uint8_t *)"kcbs-receiver", 13),
    };
    r->ninputs = 1;

    library_error(r, kcbs_open(&r->config, &r->ctx));
    if (r->error || !open_outputs(r)) goto done;
    r->demod = kcbs_demod_open(&cb, r);
    if (!r->demod) {
        fail(r, 5, "cannot initialize DRM demodulator");
        goto done;
    }
    started = true;
    start_outputs(r);
    r->confirmed = mono_us();
    r->next_status = r->confirmed + 500000;

    while (!stopping && !r->error && !eof) {
        struct pollfd pfd = {.fd = STDIN_FILENO, .events = POLLIN};
        int64_t now = mono_us();
        int64_t left;
        int wait_ms, rc;

        if (r->deadline && now - r->confirmed >= r->deadline) {
            flush(r, false);
            r->confirmed = now;
        }
        heartbeat(r);
        if (stopping || r->error) break;

        left = r->next_status - mono_us();
        wait_ms = left <= 0 ? 0 : left < 10000 ? (int)(left / 1000) : 10;
        rc = poll(&pfd, 1, wait_ms);
        if (rc < 0) {
            if (errno == EINTR) continue;
            fail(r, 3, strerror(errno));
            break;
        }
        if (rc == 0) continue;
        if (pfd.revents & (POLLIN | POLLHUP | POLLERR)) {
            uint8_t inbuf[4096];
            ssize_t n = read(STDIN_FILENO, inbuf, sizeof inbuf);
            if (n < 0) {
                if (errno == EINTR) continue;
                fail(r, 3, strerror(errno));
                break;
            }
            if (n == 0) {
                eof = true;
                break;
            }
            uint8_t work[4100];
            if (carry > 3) carry = 0;
            if (carry > 0) memcpy(work, rem_buf, carry);
            memcpy(work + carry, inbuf, (size_t)n);
            size_t total = carry + (size_t)n;
            size_t npairs = total / 4;
            size_t rem = total % 4;
            if (npairs > 0) {
                int16_t pairs[2050];
                size_t i;
                for (i = 0; i < npairs; ++i) {
                    pairs[2 * i] = decode_le16(work + 4 * i);
                    pairs[2 * i + 1] = decode_le16(work + 4 * i + 2);
                }
                if (!write_silence(r, npairs * 4, &sigpipe_end)) break;
                if (kcbs_demod_push_iq(r->demod, pairs, npairs, utc_us()) != 0) {
                    fail(r, 5, "demodulator error");
                    break;
                }
            }
            if (rem > 0) memcpy(rem_buf, work + npairs * 4, rem);
            carry = rem;
            now = mono_us();
            if (r->deadline && now - r->confirmed >= r->deadline) {
                flush(r, false);
                r->confirmed = now;
            }
            heartbeat(r);
        }
    }

    if (r->demod && eof && !stopping && !sigpipe_end && !r->error)
        kcbs_demod_flush(r->demod);
    if (!r->error) {
        end_source(r, r->inputs[0].id, KCBX_END_NORMAL);
        flush(r, true);
    }
    if (r->error != 5) status(r);

done:
    close_outputs(r, started);
    if (started) summary(r);
    return sigpipe_end ? 0 : r->error;
}

enum {
    OPT_C, OPT_SIGSRATE, OPT_AUDSRATE, OPT_IN, OPT_OUT, OPT_SOCKET,
    OPT_G192, OPT_MIME, OPT_WIRE, OPT_NAME, OPT_STATUS, OPT_OVER,
    OPT_FINALITY, OPT_HORIZON, OPT_HELD, OPT_DEADLINE, OPT_HELP, OPT_VERSION,
    OPT_COUNT
};

static const char *const rec_names[] = {
    "-c", "--sigsrate", "--audsrate", "-I", "-O", "--status-socket",
    "--g192", "--mime", "--kcbx-out", "--kcbx-name", "--status-file", "--overwrite",
    "--finality", "--horizon-groups", "--max-held-groups", "--deadline-ms",
    "--help", "--version"
};

int receiver_parse(Run *r, int argc, char **argv)
{
    bool seen[OPT_COUNT] = {false};
    const char *bad_arg = "option combination";
    int i;
    kcbs_config *c = &r->config;

    kcbs_config_default(c);
    c->finality = KCBS_FINAL_HORIZON;
    r->is_receiver = true;
    r->realtime = true;
    r->name = "kcbs-receiver";
    r->deadline = 4000000;

    for (i = 1; i < argc; ++i) {
        int opt;
        const char *arg = argv[i];
        const char *v = NULL;
        size_t n = !strncmp(arg, "--", 2) ? strcspn(arg, "=") : strlen(arg);
        uint32_t tmp;

        bad_arg = arg;
        for (opt = 0; opt < OPT_COUNT; ++opt)
            if (strlen(rec_names[opt]) == n && !memcmp(arg, rec_names[opt], n)) break;
        if (opt == OPT_COUNT || seen[opt]) goto bad;
        seen[opt] = true;
        v = arg[n] ? arg + n + 1 : NULL;
        if (opt == OPT_OVER || opt == OPT_HELP || opt == OPT_VERSION) {
            if (v) goto bad;
        } else {
            if (!v) {
                if (++i == argc || !strncmp(argv[i], "--", 2)) goto bad;
                v = argv[i];
            }
            if (!*v && opt != OPT_NAME) goto bad;
        }
        switch (opt) {
        case OPT_C:
            if (strcmp(v, "6")) goto bad;
            break;
        case OPT_SIGSRATE:
        case OPT_AUDSRATE:
            if (strcmp(v, "48000")) goto bad;
            break;
        case OPT_IN:
        case OPT_OUT:
            if (strcmp(v, "-")) goto bad;
            break;
        case OPT_SOCKET:
            r->socket_path = v;
            break;
        case OPT_G192:
            if (!strcmp(v, "-")) goto bad;
            r->out[G192].ep.spec = v;
            break;
        case OPT_MIME:
            if (!strcmp(v, "-")) goto bad;
            r->out[MIME].ep.spec = v;
            break;
        case OPT_STATUS:
            if (!strcmp(v, "-")) goto bad;
            r->out[STATUS].ep.spec = v;
            break;
        case OPT_WIRE:
            if (!strcmp(v, "-") || !endpoint(&r->out[WIRE].ep, v, true) ||
                !is_loopback(&r->out[WIRE].ep)) goto bad;
            break;
        case OPT_NAME:
            r->name = v;
            break;
        case OPT_FINALITY:
            if (strcmp(v, "horizon")) goto bad;
            break;
        case OPT_HORIZON:
            if (!parse_u32(v, 1, 256, &c->horizon_groups)) goto bad;
            break;
        case OPT_HELD:
            if (!parse_u32(v, 0, 1048576, &c->max_held_groups)) goto bad;
            break;
        case OPT_DEADLINE:
            if (!parse_u32(v, 0, UINT32_MAX, &tmp)) goto bad;
            r->deadline = (int64_t)tmp * 1000;
            break;
        default:
            break;
        }
    }

    bad_arg = "option combination";
    if (seen[OPT_HELP]) {
        if (argc != 2) goto bad;
        receiver_usage();
        return 0;
    }
    if (seen[OPT_VERSION]) {
        if (argc != 2) goto bad;
        printf("kcbs-receiver " VERSION "; keys: %s; evs: no; demod: yes\n%s\n%s\n",
               KCBS_ENABLE_KEYS ? "yes" : "no", kcbs_version(), kcbs_demod_version());
        return 0;
    }
    if (!seen[OPT_C]) { bad_arg = "-c"; goto bad; }
    if (!seen[OPT_SIGSRATE]) { bad_arg = "--sigsrate"; goto bad; }
    if (!seen[OPT_AUDSRATE]) { bad_arg = "--audsrate"; goto bad; }
    if (!seen[OPT_IN]) { bad_arg = "-I"; goto bad; }
    if (!seen[OPT_OUT]) { bad_arg = "-O"; goto bad; }
    if (seen[OPT_NAME] && !seen[OPT_WIRE]) { bad_arg = "--kcbx-name"; goto bad; }

    r->overwrite = seen[OPT_OVER];
    return receiver_run(r);

bad:
    fprintf(stderr, "kcbs-receiver: invalid %s (try --help)\n", bad_arg);
    return 2;
}
