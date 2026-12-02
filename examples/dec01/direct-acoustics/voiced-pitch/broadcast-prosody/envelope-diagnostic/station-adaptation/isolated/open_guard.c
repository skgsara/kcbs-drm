/* Linux/glibc dynamic-open audit for a staged receiver replay. The caller
 * supplies canonical absolute guard roots. This observes the named libc APIs. */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/syscall.h>
#include <unistd.h>

static int joined(char *dest, const char *base, const char *tail)
{
    int n = snprintf(dest, PATH_MAX, "%s%s%s", base,
                     base[0] && base[strlen(base) - 1] != '/' ? "/" : "", tail);
    return n >= 0 && n < PATH_MAX;
}

/* realpath() covers existing paths. For a new file also resolve symlinks,
 * including a dangling final link, before applying the same path policy. */
static int resolved(int dir, const char *path, char *out)
{
    char pending[PATH_MAX], base[PATH_MAX], target[PATH_MAX], rest[PATH_MAX];
    int links = 0;
    if (!path || !*path)
        return 0;
    if (path[0] == '/') {
        if (strlen(path) >= sizeof pending)
            return 0;
        strcpy(pending, path);
    } else {
        if (dir == AT_FDCWD) {
            if (!getcwd(base, sizeof base))
                return 0;
        } else {
            char proc[64];
            snprintf(proc, sizeof proc, "/proc/self/fd/%d", dir);
            ssize_t n = readlink(proc, base, sizeof base);
            if (n <= 0 || n >= (ssize_t)sizeof base)
                return 0;
            base[n] = 0;
            if (base[0] != '/')
                return 0;
        }
        if (!joined(pending, base, path))
            return 0;
    }
    if (realpath(pending, out))
        return 1;
    strcpy(out, "/");
    char *p = pending;
    while (*p) {
        while (*p == '/') ++p;
        if (!*p) break;
        char *end = strchr(p, '/');
        if (end) *end = 0;
        char *next = end ? end + 1 : p + strlen(p);
        if (strcmp(p, "..") == 0) {
            char *last = strrchr(out, '/');
            if (last) last[last == out ? 1 : 0] = 0;
        } else if (strcmp(p, ".") != 0) {
            if (!joined(base, out, p))
                return 0;
            ssize_t n = readlink(base, target, sizeof target);
            if (n >= 0) {
                if (n == (ssize_t)sizeof target || ++links > 40)
                    return 0;
                target[n] = 0;
                if (!joined(rest, target, next))
                    return 0;
                strcpy(pending, rest);
                if (target[0] == '/') strcpy(out, "/");
                p = pending;
                continue;
            }
            strcpy(out, base);
        }
        p = next;
    }
    return 1;
}

static int inside(const char *path, const char *root)
{
    size_t n = strlen(root);
    return n && strncmp(path, root, n) == 0 &&
           (root[n-1] == '/' || path[n] == 0 || path[n] == '/');
}

static int suffix(const char *path, const char *extension)
{
    size_t n = strlen(path), m = strlen(extension);
    return n >= m && strcasecmp(path + n - m, extension) == 0;
}

static void record(const char *action, const char *reason, const char *path)
{
    const char *log = getenv("KCBS_OPEN_LOG");
    int saved = errno;
    if (log) {
        int fd = syscall(SYS_openat, AT_FDCWD, log, O_WRONLY|O_APPEND|O_CREAT|O_CLOEXEC, 0600);
        if (fd >= 0) {
            char line[PATH_MAX + 64];
            int n = snprintf(line, sizeof line, "%s\t%s\t%s\n", action, reason, path);
            if (n > 0 && n < (int)sizeof line)
                (void)syscall(SYS_write, fd, line, (size_t)n);
            (void)syscall(SYS_close, fd);
        }
    }
    errno = saved;
}

static int inspect(int dir, const char *path, char *canonical, const char **watch)
{
    const char *stage = getenv("KCBS_STAGE");
    const char *exclude = getenv("KCBS_EXCLUDED_CHECKOUT");
    const char *graph = getenv("KCBS_GRAPH");
    const char *reason = NULL;
    static const char *signals[] = {".m4a",".mp3",".wav",".flac",".cf32",".cs8",
                                    ".pcm",".192",".g192",".ogg",".aac"};
    *watch = NULL;
    if (!stage || !exclude || !graph || !resolved(dir, path, canonical)) {
        reason = "unresolved";
        snprintf(canonical, PATH_MAX, "%s", path ? path : "(null)");
    } else if (inside(canonical, exclude)) {
        reason = "checkout";
    } else if (suffix(canonical, ".onnx")) {
        if (strcmp(canonical, graph) == 0 && inside(canonical, stage)) *watch = "graph";
        else reason = "graph";
    } else if (!inside(canonical, stage)) {
        for (size_t i = 0; i < sizeof signals / sizeof signals[0]; i++)
            if (suffix(canonical, signals[i])) { reason = "signal"; break; }
    } else {
        const char *name = strrchr(canonical, '/') + 1;
        char expected[PATH_MAX];
        if (joined(expected, stage, "input.cf32") && !strcmp(canonical, expected))
            *watch = "input";
        else if (!strcmp(name, "weights.npz") || (strcasestr(name, "station") && suffix(name, ".npz")))
            *watch = "weights";
    }
    if (reason) {
        record("DENY", reason, canonical);
        errno = EACCES;
        return 0;
    }
    return 1;
}

static mode_t open_mode(int flags, va_list args)
{
    return (flags & O_CREAT) || ((flags & O_TMPFILE) == O_TMPFILE) ? va_arg(args, mode_t) : 0;
}

static int open_checked(int dir, const char *path, int flags, mode_t mode)
{
    char canonical[PATH_MAX];
    const char *watch;
    if (!inspect(dir, path, canonical, &watch))
        return -1;
    int result = syscall(SYS_openat, dir, path, flags, mode);
    if (result >= 0 && watch) record("ALLOW", watch, canonical);
    return result;
}

#define OPEN_WRAPPER(NAME, EXTRA) \
int NAME(const char *path, int flags, ...) { \
    va_list args; va_start(args, flags); mode_t mode = open_mode(flags, args); va_end(args); \
    return open_checked(AT_FDCWD, path, flags|(EXTRA), mode); \
}
#define OPENAT_WRAPPER(NAME, EXTRA) \
int NAME(int dir, const char *path, int flags, ...) { \
    va_list args; va_start(args, flags); mode_t mode = open_mode(flags, args); va_end(args); \
    return open_checked(dir, path, flags|(EXTRA), mode); \
}
OPEN_WRAPPER(open, 0)
OPEN_WRAPPER(open64, O_LARGEFILE)
OPENAT_WRAPPER(openat, 0)
OPENAT_WRAPPER(openat64, O_LARGEFILE)

static FILE *fopen_checked(const char *symbol, const char *path, const char *mode)
{
    char canonical[PATH_MAX];
    const char *watch;
    if (!inspect(AT_FDCWD, path, canonical, &watch))
        return NULL;
    FILE *(*next)(const char *, const char *) = dlsym(RTLD_NEXT, symbol);
    if (!next) { errno = ENOSYS; return NULL; }
    FILE *result = next(path, mode);
    if (result && watch) record("ALLOW", watch, canonical);
    return result;
}

FILE *fopen(const char *path, const char *mode) { return fopen_checked("fopen", path, mode); }
FILE *fopen64(const char *path, const char *mode) { return fopen_checked("fopen64", path, mode); }
