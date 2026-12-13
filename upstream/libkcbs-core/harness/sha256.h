/* SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef KCBS_HARNESS_SHA256_H
#define KCBS_HARNESS_SHA256_H

#include <stddef.h>
#include <stdint.h>

typedef struct kcbs_sha256_ctx {
    uint32_t state[8];
    uint64_t bitlen;
    uint8_t buf[64];
    size_t buf_len;
} kcbs_sha256_ctx;

void kcbs_sha256_init(kcbs_sha256_ctx *ctx);
void kcbs_sha256_update(kcbs_sha256_ctx *ctx, const uint8_t *data, size_t len);
void kcbs_sha256_final(kcbs_sha256_ctx *ctx, uint8_t out[32]);
void kcbs_sha256_hex(const uint8_t digest[32], char hex_out[65]);
void kcbs_sha256_bytes_hex(const uint8_t *data, size_t len, char hex_out[65]);

#endif /* KCBS_HARNESS_SHA256_H */
