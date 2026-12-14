/* SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef KCBS_UTIL_H
#define KCBS_UTIL_H
#include <stdbool.h>
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

void *resize(void *, size_t);
char *copy_n(const char *, size_t);
int64_t mono_us(void);
int64_t utc_us(void);
uint8_t *read_file(const char *, size_t *);
uint16_t le16(const uint8_t *);
uint32_t le32(const uint8_t *);
void put16(uint8_t *, uint16_t);
void put32(uint8_t *, uint32_t);
void put64(uint8_t *, uint64_t);
void hex(const uint8_t *, size_t, char *);
int nibble(int);

typedef struct {
    char *s;
    size_t n, capacity;
} Buffer;
void append(Buffer *, const void *, size_t);
void format(Buffer *, const char *, ...);
void quote(Buffer *, const void *, size_t);
void string(Buffer *, const char *);
void comma(Buffer *);
void release(Buffer *);
#define BOOL(x) ((x) ? "true" : "false")
#define COUNT(b,s,f) format(b, "\"" #f "\":%" PRIu64, (s)->f)

typedef struct Json {
    struct Json *child, *next;
    char *key, *value;
    size_t size;
    int type;
} Json;
Json *parse_json(const void *, size_t);
const Json *get(const Json *, const char *);
const char *str(const Json *);
void free_json(Json *);
bool equal(const Json *, const Json *);

typedef struct {
    uint32_t chain[8];
    uint64_t bytes;
    uint8_t block[64];
} Sha;
void sha_init(Sha *);
void sha_update(Sha *, const void *, size_t);
void sha_final(Sha *, char [65]);
void digest(const void *, size_t, char [65]);
#endif
