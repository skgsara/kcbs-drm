/* SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef KCBS_FORMATS_H
#define KCBS_FORMATS_H
#include "util.h"
#include "kcbs.h"
#include "kcbx.h"

typedef struct {
    uint64_t skipped_unknown, dropped_crc, dropped_datagrams, dropped_layout;
    uint64_t truncated_bytes, streams, streams_stopped;
} ReaderStats;
typedef struct {
    Buffer bytes;
    size_t target;
} Reader;
typedef void (*Delivery)(void *, const kcbx_header *, const uint8_t *);
uint32_t crc32(const void *, size_t);
void pack(Buffer *, unsigned, uint32_t, uint32_t, int64_t, const void *, size_t);
const char *feed(Reader *, ReaderStats *, bool, const uint8_t *, size_t, Delivery, void *);
void finish(Reader *, ReaderStats *);

typedef struct {
    uint32_t counter, flags;
    uint8_t words[60][33], states[60];
    uint64_t masks[60];
} Group;
typedef struct {
    bool started;
    uint32_t counter;
} Frames;
void frames(Frames *, const Group *, Buffer *, Buffer *);
void group_payload(const Group *, uint8_t [KCBX_GROUP_PAYLOAD_BYTES]);
#define MIME_HEADER "#!EVS_MC1.0\n\0\0\0\1"
#endif
