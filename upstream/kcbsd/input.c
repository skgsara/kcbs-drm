/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "host.h"
#include <errno.h>
#include <fcntl.h>
#include <netdb.h>
#include <poll.h>
#include <sys/un.h>
#include <unistd.h>

bool endpoint(Endpoint *ep, const char *v, bool sending)
{
    const char *p = v, *sep, *port;
    struct addrinfo hint = {0}, *result;
    unsigned number = 0;
    size_t len;
    char *host;
    int rc;
    ep->spec = v;
    if (!strncmp(v, "unix:", 5)) {
        struct sockaddr_un addr = {0};
        ep->kind = UNIX_IO;
        if (!v[5] || strlen(v+5) >= sizeof addr.sun_path) return false;
        addr.sun_family = AF_UNIX;
        strcpy(addr.sun_path, v+5);
        memcpy(&ep->addr, &addr, sizeof addr);
        ep->len = sizeof addr;
        return true;
    }
    if (!strncmp(v, "tcp:", 4)) ep->kind = TCP;
    else if (!strncmp(v, "udp:", 4)) ep->kind = UDP;
    else return true;
    p += 4;
    sep = strrchr(p, ':');
    if (!sep || !sep[1]) return false;
    for (port = sep+1; *port; ++port) {
        if (*port < '0' || *port > '9') return false;
        number = number * 10 + (unsigned)(*port - '0');
        if (number > 65535) return false;
    }
    if (sending && !number) return false;
    len = (size_t)(sep-p);
    if (*p == '[') {
        if (len < 3 || sep[-1] != ']') return false;
        ++p;
        len -= 2;
    }
    host = len ? copy_n(p, len) : copy_n("127.0.0.1", 9);
    hint.ai_flags = AI_NUMERICSERV;
    hint.ai_socktype = ep->kind == UDP ? SOCK_DGRAM : SOCK_STREAM;
    rc = getaddrinfo(host, sep+1, &hint, &result);
    free(host);
    if (rc) return false;
    memcpy(&ep->addr, result->ai_addr, result->ai_addrlen);
    ep->len = result->ai_addrlen;
    freeaddrinfo(result);
    return true;
}

int listener(const Endpoint *ep)
{
    int fd = socket(ep->addr.ss_family, ep->kind == UDP ? SOCK_DGRAM : SOCK_STREAM, 0);
    int yes = 1;
    if (fd < 0) return -1;
    if (ep->kind == TCP) setsockopt(fd, SOL_SOCKET, SO_REUSEADDR, &yes, sizeof yes);
    if (fcntl(fd, F_SETFL, O_NONBLOCK) ||
        bind(fd, (const struct sockaddr *)&ep->addr, ep->len) ||
        (ep->kind != UDP && listen(fd, SOMAXCONN))) {
        int err = errno;
        close(fd);
        errno = err;
        return -1;
    }
    return fd;
}

static Stream *new_stream(Run *r, Input *in, int fd)
{
    Stream *s = resize(NULL, sizeof *s);
    *s = (Stream){.run = r, .input = in, .fd = fd, .id = ++r->stream_serial,
                  .next = r->streams};
    r->streams = s;
    if (in->ep.kind != UDP) in->stats.streams++;
    return s;
}

bool open_inputs(Run *r)
{
    size_t i;
    for (i = 0; i < r->ninputs; ++i) {
        Input *in = r->inputs+i;
        const char *v = in->ep.spec;
        if (in->ep.kind == FILE_IO) {
            struct stat st;
            in->fd = strcmp(v, "-") ? open(v, O_RDONLY) : dup(STDIN_FILENO);
            if (in->fd >= 0 && (fstat(in->fd, &st) || S_ISDIR(st.st_mode))) {
                close(in->fd);
                in->fd = -1;
                errno = EISDIR;
            }
        } else {
            in->fd = listener(&in->ep);
            in->bound = in->ep.kind == UNIX_IO && in->fd >= 0 &&
                        !lstat(v+5, &in->socket_info);
        }
        if (in->fd < 0) {
            perror(v);
            r->error = 3;
            return false;
        }
    }
    return true;
}

static void forget(Stream *s)
{
    Stream **link = &s->run->streams;
    while (*link != s) link = &(*link)->next;
    *link = s->next;
    if (s->fd != s->input->fd) close(s->fd);
    finish(&s->reader, &s->input->stats);
    free(s->active);
    free(s);
}

void close_inputs(Run *r)
{
    size_t i, j;
    while (r->streams) forget(r->streams);
    for (i = 0; i < r->ninputs; ++i) {
        Input *in = r->inputs+i;
        if (in->fd >= 0) close(in->fd);
        if (in->bound) {
            struct stat st;
            if (!lstat(in->ep.spec+5, &st) && in->socket_info.st_dev == st.st_dev &&
                in->socket_info.st_ino == st.st_ino) unlink(in->ep.spec+5);
        }
        for (j = 0; j < in->named; ++j) free(in->names[j].json);
        free(in->names);
        free(in->name);
    }
}

static void pop(Run *r, Input *in, bool discard)
{
    Record *rec = in->queue + in->head;
    if (discard || stopping) drop(r, rec->meta.source_id);
    else if (!r->error) push(r, in, rec);
    free(rec->bytes);
    in->head = (in->head + 1) % CAPACITY;
    in->count--;
}

/* END and stream closure are barriers. Keep global order across the FIFOs. */
static bool dispatch(Run *r)
{
    Input *first = NULL;
    size_t i;
    for (i = 0; i < r->ninputs; ++i) {
        Input *in = &r->inputs[i];
        if (in->count && (!first || in->queue[in->head].order < first->queue[first->head].order))
            first = in;
    }
    if (first) pop(r, first, false);
    return first != NULL;
}

static void enqueue(Stream *s, Record *rec, const uint8_t *bytes)
{
    Run *r = s->run;
    Input *in = s->input;
    if (stopping || r->error) return;
    rec->stream = s->id;
    if (!r->realtime) {
        rec->bytes = (uint8_t *)bytes;
        push(r, in, rec);
        return;
    }
    if (in->count == CAPACITY) pop(r, in, true);
    rec->bytes = resize(NULL, rec->len);
    memcpy(rec->bytes, bytes, rec->len);
    rec->arrived = mono_us();
    rec->order = ++r->order;
    in->queue[(in->head + in->count++) % CAPACITY] = *rec;
}

static void container_error(Run *r, const char *message)
{
    r->report.error = message;
    if (!r->vector) fail(r, 3, message);
    else r->error = 3;
}

void read_dump(Stream *s, const uint8_t *p, size_t n)
{
    Reader *d = &s->reader;
    Input *in = s->input;
    while (n && !s->run->error && !stopping) {
        size_t need = (d->target ? d->target : 4) - d->bytes.n;
        size_t part = n < need ? n : need;
        append(&d->bytes, p, part);
        n -= part;
        p += part;
        if (part < need) break;
        if (!d->target) {
            d->target = le32((const uint8_t *)d->bytes.s);
            if (!d->target || d->target > KCBS_MAX_RECORD_BYTES) {
                container_error(s->run, "bad_record_length");
                break;
            }
        } else {
            Record rec = {.len = d->target};
            rec.meta = (kcbs_meta){.source_id = in->id, .seq = (uint32_t)in->index_in_file++,
                                  .snr_cdb = INT16_MIN, .robustness = 255,
                                  .flags = KCBS_META_FROM_FILE};
            enqueue(s, &rec, (const uint8_t *)d->bytes.s);
            d->target = 0;
        }
        d->bytes.n = 0;
    }
}

void end_dump(Stream *s)
{
    Run *r = s->run;
    Reader *d = &s->reader;
    Input *in = s->input;
    if ((d->bytes.n || d->target) && !r->error && !stopping) {
        if (!r->allow_tail) container_error(r, d->target ? "truncated_record" : "truncated_header");
        else if (r->report.enabled) {
            Buffer *b = &r->report.tails;
            comma(b);
            format(b, "{\"source\":%zu,\"record\":%" PRIu64 ",\"kind\":\"%s\",\"bytes\":%zu",
                   in->index, in->index_in_file, d->target ? "payload" : "header", d->bytes.n);
            if (d->target) format(b, ",\"declared\":%zu", d->target);
            append(b, "}", 1);
        }
    }
    release(&d->bytes);
    end_source(r, in->id, KCBX_END_NORMAL);
}

static void hello(Input *in, uint32_t id, const uint8_t *p, size_t n)
{
    Json *j = parse_json(p, n);
    const Json *name = get(j, "name");
    if (name && name->type == '"') {
        Buffer b = {0};
        size_t i, oldest = 0;
        for (i = 0; i < in->named; ++i) {
            if (in->names[i].id == id) break;
            if (in->names[i].age < in->names[oldest].age) oldest = i;
        }
        if (i == MAX_NAMES) i = oldest;
        if (i == in->named) {
            in->names = resize(in->names, ++in->named * sizeof(Name));
        } else free(in->names[i].json);
        quote(&b, name->value, name->size);
        in->names[i] = (Name){id, b.s, ++in->age};
    }
    free_json(j);
}

static void service(Run *r, const uint8_t *p, size_t n)
{
    Buffer b = {0};
    kcbs_sdc_info info = {.struct_size = sizeof info, .service_id = le32(p) & 0xffffff,
        .short_id = p[4], .packet_mode = p[5], .data_unit_indicator = p[6], .packet_id = p[7],
        .app_domain = p[8], .packet_len = le16(p+10), .stream_len_a = le32(p+12),
        .stream_len_b = le32(p+16), .app_data_len = le16(p+20), .app_data = p+22};
    r->service_seen = true;
    r->matched = kcbs_is_kcbs2(&info) != 0;
    r->service_id = info.service_id;
    quote(&b, p+22+info.app_data_len, n-22-info.app_data_len);
    free(r->label_json);
    r->label_json = b.s;
}

static void receive(void *arg, const kcbx_header *h, const uint8_t *p)
{
    Stream *s = arg;
    Run *r = s->run;
    Record rec = {0};
    if (stopping || r->error) return;
    switch (h->kind) {
    case KCBX_KIND_HELLO: hello(s->input, h->source_id, p, h->payload_bytes); break;
    case KCBX_KIND_SERVICE: service(r, p, h->payload_bytes); break;
    case KCBX_KIND_END:
        while (dispatch(r)) {}
        end_source(r, h->source_id, le32(p));
        break;
    case KCBX_KIND_MSC:
    case KCBX_KIND_UNIT:
        rec.meta.source_id = h->source_id;
        rec.meta.seq = h->seq;
        rec.meta.rx_time_us = h->rx_time_us;
        rec.meta.freq_hz = le32(p);
        rec.meta.snr_cdb = (int16_t)((int)(le16(p+4) ^ 32768) - 32768);
        rec.meta.robustness = p[6];
        rec.meta.flags = le32(p+8) & 7;
        rec.unit = h->kind == KCBX_KIND_UNIT;
        if (rec.unit) rec.ok = p[16] & 15;
        rec.len = h->payload_bytes - (rec.unit ? 20 : 16);
        enqueue(s, &rec, p + (rec.unit ? 20 : 16));
        break;
    default: s->input->stats.skipped_unknown++; break;
    }
}

/* Several connections may carry one source. A close on any of them
 * ends its current lifetime. An explicit END also clears all memberships. */
void track_source(Run *r, uint64_t stream_id, uint32_t id)
{
    Stream *s;
    for (s = r->streams; s; s = s->next) {
        size_t i;
        if (stream_id && stream_id != s->id) continue;
        for (i = 0; i < s->nactive && s->active[i] != id; ++i) {}
        if (!stream_id) {
            if (i < s->nactive) {
                --s->nactive;
                memmove(s->active+i, s->active+i+1, (s->nactive-i)*sizeof(uint32_t));
            }
        } else if (i == s->nactive) {
            s->active = resize(s->active, (s->nactive+1)*sizeof(uint32_t));
            s->active[s->nactive++] = id;
        }
    }
}

static void end_stream(Stream *s)
{
    Run *r = s->run;
    while (dispatch(r)) {}
    if (s->input->dump) end_dump(s);
    else while (s->nactive)
        end_source(r, s->active[0], s->input->ep.kind ? KCBX_END_DISCONNECT : KCBX_END_NORMAL);
    forget(s);
}

/* One read per ready descriptor. A short read never ends a stream. */
static void read_ready(Stream *s)
{
    uint8_t data[65536];
    Input *in = s->input;
    Run *r = s->run;
    bool udp = in->ep.kind == UDP;
    const char *message = NULL;
    ssize_t n = read(s->fd, data, sizeof data);
    if (n < 0) {
        if (errno == EINTR || errno == EAGAIN || errno == EWOULDBLOCK) return;
        perror(in->ep.spec);
        if (!in->ep.kind) r->error = 3;
        if (udp) return;
    } else if (n > 0 || udp) {
        if (in->dump) read_dump(s, data, (size_t)n);
        else message = feed(&s->reader, &in->stats, udp, data, (size_t)n, receive, s);
        if (!message) return;
        fprintf(stderr, "%s: %s\n", in->ep.spec, message);
        if (in->ep.kind == FILE_IO) r->error = 3;
    }
    end_stream(s);
}

static bool listening(const Input *in)
{
    return in->ep.kind == TCP || in->ep.kind == UNIX_IO;
}

static void timers(Run *r, int64_t now)
{
    expire_sources(r, now);
    if (r->deadline && now-r->confirmed >= r->deadline) {
        flush(r, false);
        r->confirmed = now;
    }
    heartbeat(r);
}

/* Solving and flushing can also span one or more timer ticks. */
void heartbeat(Run *r)
{
    int64_t now;
    if (!r->realtime || r->error) return;
    now = mono_us();
    reconnect(r, now);
    if (now >= r->next_status) {
        status(r);
        do r->next_status += 500000; while (r->next_status <= now);
    }
}

static void pump(Run *r, bool listeners)
{
    struct pollfd *fds = NULL;
    size_t cap = 0;
    while (!stopping && !r->error && (r->streams || listeners)) {
        Stream *s;
        size_t i, n = 0;
        int rc;
        if (r->realtime) timers(r, mono_us());
        for (s = r->streams; s; s = s->next) ++n;
        if (n + r->ninputs > cap) {
            cap = n + r->ninputs;
            fds = resize(fds, cap * sizeof *fds);
        }
        n = 0;
        for (s = r->streams; s; s = s->next)
            fds[n++] = (struct pollfd){.fd = s->fd, .events = POLLIN};
        if (listeners) for (i = 0; i < r->ninputs; ++i)
            if (listening(r->inputs+i))
                fds[n++] = (struct pollfd){.fd = r->inputs[i].fd, .events = POLLIN};
        if (stopping || r->error) break;
        if (r->realtime) {
            int64_t left = r->next_status - mono_us();
            rc = poll(fds, n, left <= 0 ? 0 : left < 10000 ? (int)(left/1000) : 10);
        } else rc = poll(fds, n, 100);
        if (rc < 0 && errno != EINTR) { fail(r, 3, strerror(errno)); break; }
        if (rc <= 0) continue;
        n = 0;
        for (s = r->streams; s && !stopping && !r->error; ) {
            Stream *next = s->next;
            if (fds[n++].revents) read_ready(s);
            s = next;
        }
        if (listeners) for (i = 0; i < r->ninputs && !stopping && !r->error; ++i) {
            Input *in = r->inputs+i;
            if (listening(in) && fds[n++].revents) {
                int fd = accept(in->fd, NULL, NULL);
                if (fd >= 0) new_stream(r, in, fd);
                else if (errno != EAGAIN && errno != EINTR && errno != ECONNABORTED)
                    fail(r, 3, strerror(errno));
            }
        }
        while (dispatch(r)) {}
    }
    free(fds);
}

void read_inputs(Run *r)
{
    size_t i;
    bool listeners = false;
    r->confirmed = mono_us();
    r->next_status = r->confirmed + 500000;
    for (i = 0; i < r->ninputs && !stopping && !r->error; ++i) {
        Input *in = r->inputs+i;
        if (listening(in)) listeners = true;
        else new_stream(r, in, in->fd);
        if (!r->realtime) pump(r, false);
    }
    if (r->realtime) pump(r, listeners);
    while (dispatch(r)) {}
    while (r->streams) end_stream(r->streams);
}
