/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "host.h"
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <unistd.h>
#include <sys/ioctl.h>

static bool same(const struct stat *a, const struct stat *b)
{
    return a->st_dev == b->st_dev && a->st_ino == b->st_ino;
}

static bool collides(Run *r, const struct stat *info, int index)
{
    size_t j;
    int k;
    struct stat st;
    if (r->model_path && !stat(r->model_path, &st) && same(info, &st)) return true;
    if (r->evs_path && !stat(r->evs_path, &st) && same(info, &st)) return true;
    for (j = 0; j < r->ninputs; ++j)
        if (!fstat(r->inputs[j].fd, &st) && same(info, &st)) return true;
    for (k = 0; k < index; ++k)
        if (r->out[k].fd >= 0 && same(info, &r->out[k].info)) return true;
    return false;
}

/* Open without truncating. Check the actual descriptors, including hard
 * links, before changing any existing file. */
static bool open_files(Run *r)
{
    int k;
    for (k = 0; k < OUTPUTS; ++k) {
        Sink *s = r->out+k;
        const char *path = s->ep.spec;
        if (!path || s->ep.kind) continue;
        if (!strcmp(path, "-")) s->fd = dup(STDOUT_FILENO);
        else {
            s->fd = open(path, O_WRONLY | O_CREAT | O_EXCL, 0666);
            if (s->fd >= 0) s->created = true;
            else if (errno == EEXIST) {
                if (!r->overwrite) { fail(r, 2, "output exists (use --overwrite)"); return false; }
                if (stat(path, &s->info) == 0 && collides(r, &s->info, k)) {
                    fail(r, 2, "output aliases an input or another output");
                    return false;
                }
                s->fd = open(path, O_WRONLY | O_NOFOLLOW);
            }
        }
        if (s->fd < 0 || fstat(s->fd, &s->info)) {
            perror(path);
            r->error = 4;
            return false;
        }
        if (S_ISREG(s->info.st_mode) && collides(r, &s->info, k)) {
            fail(r, 2, "output aliases an input or another output");
            return false;
        }
    }
    return true;
}

static bool open_status_socket(Run *r)
{
    Endpoint ep = {0};
    Buffer spec = {0};
    const char *path = r->socket_path;
    struct stat st;
    size_t i;
    format(&spec, "unix:%s", path);
    if (!endpoint(&ep, spec.s, false)) fail(r, 4, "invalid status socket path");
    if (!r->error && !lstat(path, &st)) {
        for (i = 0; i < r->ninputs; ++i) {
            Input *in = r->inputs+i;
            struct stat existing;
            if (in->bound && !lstat(in->ep.spec+5, &existing) && same(&existing, &st))
                fail(r, 2, "status socket aliases an input");
        }
        if (collides(r, &st, OUTPUTS)) fail(r, 2, "status socket aliases another file");
        if (!r->error && (!S_ISSOCK(st.st_mode) || unlink(path)))
            fail(r, 4, "cannot remove stale status socket");
    }
    if (!r->error) {
        r->socket_fd = listener(&ep);
        if (r->socket_fd < 0 || lstat(path, &r->socket_info)) fail(r, 4, strerror(errno));
    }
    release(&spec);
    return !r->error;
}

bool open_outputs(Run *r)
{
    int k;
    if (!open_files(r) || (r->socket_path && !open_status_socket(r))) return false;
    for (k = 0; k < OUTPUTS; ++k) {
        Sink *s = r->out+k;
        if (s->fd >= 0 && !s->created && strcmp(s->ep.spec, "-") &&
            S_ISREG(s->info.st_mode) && ftruncate(s->fd, 0)) {
            fail(r, 4, strerror(errno));
            return false;
        }
    }
    return true;
}

void output(Run *r, int k, const void *data, size_t len)
{
    Sink *s = r->out+k;
    const uint8_t *p = data;
    while (s->fd >= 0 && len) {
        ssize_t n = write(s->fd, p, len);
        if (n < 0 && errno == EINTR) continue;
        if (n <= 0) {
            perror(s->ep.spec);
            close(s->fd);
            s->fd = -1;
            if (!r->realtime && !r->error) r->error = 4;
            break;
        }
        p += n;
        len -= (size_t)n;
    }
}

static void disconnected(Run *r)
{
    Sink *s = &r->out[WIRE];
    perror(s->ep.spec);
    if (s->fd >= 0) close(s->fd);
    s->fd = -1;
    r->connecting = false;
    if (r->realtime) r->retry = mono_us() + 2000000;
    else if (!r->error) r->error = 4;
}

void wire(Run *r, unsigned kind, uint32_t seq, int64_t rx, const void *data, size_t len)
{
    Sink *s = &r->out[WIRE];
    Buffer b = {0};
    if (!s->ep.spec) return;
    if (s->fd >= 0 && !r->connecting) {
        pack(&b, kind, r->sender, seq, rx, data, len);
        if (s->ep.kind == FILE_IO) output(r, WIRE, b.s, b.n);
        else {
            size_t off = 0;
            while (off < b.n) {
                ssize_t n = send(s->fd, b.s+off, b.n-off, 0);
                if (n < 0 && errno == EINTR) continue;
                if (n <= 0) { disconnected(r); break; }
                off += (size_t)n;
            }
        }
        release(&b);
    }
    if (s->fd < 0 || r->connecting) r->output_drops++;
}

static void announce(Run *r)
{
    Buffer b = {0};
    format(&b, "{\"name\":");
    string(&b, r->name);
    format(&b, ",\"host\":\"" PROGRAM "\",\"freq_hz\":0,\"clock\":\"none\"}");
    wire(r, KCBX_KIND_HELLO, 0, 0, b.s, b.n);
    release(&b);
    r->next_hello = mono_us() + 10000000;
}

void reconnect(Run *r, int64_t now)
{
    Sink *s = &r->out[WIRE];
    Endpoint *ep = &s->ep;
    if (ep->kind == FILE_IO) return;
    if (s->fd >= 0 && !r->connecting) {
        if (ep->kind == UDP) {
            if (now >= r->next_hello) announce(r);
        } else {
            char ch;
            ssize_t n = recv(s->fd, &ch, 1, MSG_PEEK | MSG_DONTWAIT);
            if (n == 0 || (n < 0 && errno != EAGAIN && errno != EINTR && errno != EWOULDBLOCK)) {
                if (!n) errno = ECONNRESET;
                disconnected(r);
            }
        }
        return;
    }
    if (r->connecting) {
        struct pollfd p = {.fd = s->fd, .events = POLLOUT};
        int err = 0;
        socklen_t len = sizeof err;
        if (poll(&p, 1, 0) < 1) {
            if (now >= r->retry) { errno = ETIMEDOUT; disconnected(r); r->retry = now; }
            return;
        }
        if (getsockopt(s->fd, SOL_SOCKET, SO_ERROR, &err, &len) || err) {
            if (err) errno = err;
            disconnected(r);
            return;
        }
        r->connecting = false;
    } else {
        if (now < r->retry) return;
        s->fd = socket(ep->addr.ss_family, ep->kind == UDP ? SOCK_DGRAM : SOCK_STREAM, 0);
        if (s->fd < 0 || (r->realtime && fcntl(s->fd, F_SETFL, O_NONBLOCK))) {
            disconnected(r);
            return;
        }
        if (connect(s->fd, (struct sockaddr *)&ep->addr, ep->len)) {
            if (r->realtime && errno == EINPROGRESS) {
                r->connecting = true;
                r->retry = now + 2000000;
                reconnect(r, now);
            } else disconnected(r);
            return;
        }
    }
    announce(r);
}

void start_outputs(Run *r)
{
    r->sender = kcbs_source_id((const uint8_t *)r->name, strlen(r->name));
    if (r->out[WIRE].ep.kind) reconnect(r, mono_us());
    else if (r->out[WIRE].ep.spec) announce(r);
    output(r, MIME, MIME_HEADER, sizeof MIME_HEADER - 1);
}

/* Give each client a complete line in one nonblocking send. Reserve
 * space for socket bookkeeping before admitting the line. */
static bool send_line(int fd, const Buffer *line)
{
    int cap, pending = 0;
    socklen_t n = sizeof cap;
    if (getsockopt(fd, SOL_SOCKET, SO_SNDBUF, &cap, &n)) return false;
#ifdef TIOCOUTQ
    if (ioctl(fd, TIOCOUTQ, &pending)) return false;
#endif
    if (pending > cap/2 || line->n > (size_t)(cap/2-pending)) return false;
    return send(fd, line->s, line->n, MSG_DONTWAIT) == (ssize_t)line->n;
}

void broadcast(Run *r, const Buffer *line)
{
    size_t i = 0;
    if (r->socket_fd < 0) return;
    for (;;) {
        int fd = accept(r->socket_fd, NULL, NULL);
        int cap = 2097152;
        if (fd < 0) break;
        setsockopt(fd, SOL_SOCKET, SO_SNDBUF, &cap, sizeof cap);
        r->clients = resize(r->clients, (r->nclients+1)*sizeof(int));
        r->clients[r->nclients++] = fd;
    }
    while (i < r->nclients) {
        if (send_line(r->clients[i], line)) ++i;
        else {
            close(r->clients[i]);
            r->clients[i] = r->clients[--r->nclients];
        }
    }
}

void close_outputs(Run *r, bool started)
{
    int i;
    struct stat st;
    for (i = 0; i < OUTPUTS; ++i) {
        Sink *s = &r->out[i];
        if (i == WIRE && started) {
            uint8_t reason[4] = {r->error ? KCBX_END_ERROR : KCBX_END_NORMAL};
            wire(r, KCBX_KIND_END, 0, 0, reason, sizeof reason);
        }
        if (s->fd >= 0 && close(s->fd) && !r->realtime) fail(r, 4, strerror(errno));
        if (!started && s->created && !lstat(s->ep.spec, &st) && same(&st, &s->info))
            unlink(s->ep.spec);
    }
    while (r->nclients) close(r->clients[--r->nclients]);
    free(r->clients);
    if (r->socket_fd >= 0) {
        close(r->socket_fd);
        if (!lstat(r->socket_path, &st) && same(&st, &r->socket_info))
            unlink(r->socket_path);
    }
}
