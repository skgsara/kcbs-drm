/* SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef KCBS_HOST_H
#define KCBS_HOST_H
#include "formats.h"
#include <signal.h>
#include <sys/socket.h>
#include <sys/stat.h>
#if KCBS_ENABLE_KEYS
#include "kcbs_keys.h"
#include "kcbs_evs.h"
#endif
#if KCBS_ENABLE_DEMOD
#include "demod.h"
#endif

#define VERSION "1.0.0"
#define PROGRAM "kcbsd " VERSION
#define CAPACITY 64
#define MAX_NAMES 1024
#define MAX_ENDED 64
#define MAX_RECENT 16

enum { FILE_IO, TCP, UNIX_IO, UDP };
enum { G192, MIME, STATUS, RESULT, TEXT, WIRE, OUTPUTS };
typedef struct Run Run;
typedef struct Input Input;
typedef struct Stream Stream;

typedef struct {
    const char *spec;
    int kind;
    struct sockaddr_storage addr;
    socklen_t len;
} Endpoint;

typedef struct {
    int fd;
    Endpoint ep;
    struct stat info;
    bool created;
} Sink;

typedef struct {
    kcbs_meta meta;
    uint8_t *bytes;
    size_t len;
    bool unit;
    unsigned ok;
    uint64_t order, stream;
    int64_t arrived;
} Record;

typedef struct {
    uint32_t id;
    char *json;
    uint64_t age;
} Name;

struct Input {
    Endpoint ep;
    int fd;
    bool dump, bound;
    struct stat socket_info;
    size_t index;
    char *name;
    uint32_t id;
    uint64_t index_in_file;
    ReaderStats stats;
    Record queue[CAPACITY];
    unsigned head, count;
    Name *names;
    size_t named;
    uint64_t age;
};

struct Stream {
    Stream *next;
    Run *run;
    Input *input;
    int fd;
    uint64_t id;
    Reader reader;
    uint32_t *active;
    size_t nactive;
};

typedef struct {
    uint32_t counter;
    int64_t first, last;
} Timing;

typedef struct {
    kcbs_meta last;
    kcbs_source_stats stats;
    Input *input;
    uint64_t ended, drops, rejected_input;
    const char *reason;
    int64_t arrived;
    /* The previous three records can be assigned retroactively by L1. */
    Timing window[3];
} Source;

typedef struct {
    uint32_t id;
    uint64_t drops, rejected_input;
} Pending;

typedef struct {
    int64_t at;
    double ms;
} Sample;
typedef struct {
    Sample *v;
    size_t n, cap;
} Samples;
enum { FINAL_TIME, END_TIME, SOLVE_TIME, AUDIT_TIME, METRICS };

typedef struct {
    Buffer units, rows, missing, conflicts, tails;
    Sha unit_hash, row_hash, word_hash;
    const char *error;
    bool enabled;
} Report;

#if KCBS_ENABLE_KEYS
typedef struct {
    void *handle;
    kcbs_evs_audit_fn audit;
    kcbs_keys_model *model;
    kcbs_keys_ctx *ctx;
    kcbs_keys_stats stats;
    kcbs_key_result last, recent[MAX_RECENT];
    size_t nrecent;
    kcbs_text_event text;
    char sha[65];
    uint8_t tails[3][16];
    Timing completed[8];
    unsigned history;
    uint32_t sequence;
} Keys;
#endif

struct Run {
    kcbs_config config;
    kcbs_ctx *ctx;
    kcbs_stats stats;
    Input *inputs;
    size_t ninputs;
    Stream *streams;
    uint64_t stream_serial, order, ended_serial;
    Source *sources;
    size_t nsources;
    Pending pending[MAX_NAMES];
    size_t npending;
    Timing *timing;
    size_t ntiming, timing_cap;
    Samples latency[METRICS];
    Sink out[OUTPUTS];
    const char *name, *socket_path, *model_path, *evs_path;
    const char *vector, *dir;
    bool realtime, overwrite, allow_tail, no_prev, no_gate;
    int error;
    int socket_fd, *clients;
    struct stat socket_info;
    size_t nclients;
    int64_t deadline, idle, confirmed, next_status, last_push, last_rx;
    int64_t retry, next_hello, last_warning;
    bool connecting;
    uint64_t drops, rejected_input, refused, output_drops;
    uint32_t sender, sequence;
    bool service_seen, matched, detected;
    uint32_t service_id;
    char *label_json;
    double snr;
    uint64_t nsnr;
    Frames frames;
    uint8_t present;
    uint64_t words[5], last_words[5];
    uint32_t last_counter;
    bool complete, have_group, has_unit;
    Report report;
#if KCBS_ENABLE_KEYS
    Keys keys;
#endif
#if KCBS_ENABLE_DEMOD
    bool is_receiver;
    KcbsDemod *demod;
    KcbsDemodStatus demod_status;
#endif
};

extern volatile sig_atomic_t stopping;
int parse(Run *, int, char **);
int process(Run *);
void cleanup(Run *);
void fail(Run *, int, const char *);
void library_error(Run *, int);
void summary(Run *);

bool endpoint(Endpoint *, const char *, bool);
int listener(const Endpoint *);
bool open_inputs(Run *);
void read_inputs(Run *);
void close_inputs(Run *);
void read_dump(Stream *, const uint8_t *, size_t);
void end_dump(Stream *);
void push(Run *, Input *, const Record *);
void end_source(Run *, uint32_t, uint32_t);
void track_source(Run *, uint64_t, uint32_t);
void drop(Run *, uint32_t);
void flush(Run *, bool);
void expire_sources(Run *, int64_t);

bool open_outputs(Run *);
void start_outputs(Run *);
void close_outputs(Run *, bool);
void output(Run *, int, const void *, size_t);
void wire(Run *, unsigned, uint32_t, int64_t, const void *, size_t);
void reconnect(Run *, int64_t);
void broadcast(Run *, const Buffer *);
void status(Run *);
void heartbeat(Run *);
void sample(Run *, unsigned, int64_t, double);

void report_init(Report *);
void collect(Report *, const kcbs_event *);
void result(Run *, Buffer *);
void free_report(Report *);
int verify(Run *);

#if KCBS_ENABLE_KEYS
void load_plugin(Run *);
void init_keys(Run *);
void close_keys(Run *);
void solve(Run *, Group *, Timing);
void text_events(Run *);
void key_status(Run *, Buffer *);
#endif
#if KCBS_ENABLE_DEMOD
int receiver_parse(Run *, int, char **);
void receiver_status_prefix(Run *, Buffer *, int64_t, int);
#endif
#endif
