/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "kcbs_keys_internal.h"

static const uint32_t k_crc32_nibble[16] = {
    UINT32_C(0x00000000), UINT32_C(0x1DB71064), UINT32_C(0x3B6E20C8), UINT32_C(0x26D930AC),
    UINT32_C(0x76DC4190), UINT32_C(0x6B6B51F4), UINT32_C(0x4DB26158), UINT32_C(0x5005713C),
    UINT32_C(0xEDB88320), UINT32_C(0xF00F9344), UINT32_C(0xD6D6A3E8), UINT32_C(0xCB61B38C),
    UINT32_C(0x9B64C2B0), UINT32_C(0x86D3D2D4), UINT32_C(0xA00AE278), UINT32_C(0xBDBDF21C)
};

uint32_t kcbs_keys_crc32_init(void)
{
    return UINT32_C(0xFFFFFFFF);
}

uint32_t kcbs_keys_crc32_update(uint32_t crc, const uint8_t *data, size_t len)
{
    size_t i;

    for (i = 0u; i < len; i++) {
        uint8_t b = data[i];
        crc = (crc >> 4) ^ k_crc32_nibble[(crc ^ b) & 0x0Fu];
        crc = (crc >> 4) ^ k_crc32_nibble[(crc ^ (uint32_t)(b >> 4)) & 0x0Fu];
    }
    return crc;
}

uint32_t kcbs_keys_crc32_final(uint32_t crc)
{
    return crc ^ UINT32_C(0xFFFFFFFF);
}

uint32_t kcbs_keys_crc32(const uint8_t *data, size_t len)
{
    uint32_t crc = kcbs_keys_crc32_init();

    if (len > 0u) {
        crc = kcbs_keys_crc32_update(crc, data, len);
    }
    return kcbs_keys_crc32_final(crc);
}

static const uint32_t k_sha256_k[64] = {
    UINT32_C(0x428a2f98), UINT32_C(0x71374491), UINT32_C(0xb5c0fbcf), UINT32_C(0xe9b5dba5),
    UINT32_C(0x3956c25b), UINT32_C(0x59f111f1), UINT32_C(0x923f82a4), UINT32_C(0xab1c5ed5),
    UINT32_C(0xd807aa98), UINT32_C(0x12835b01), UINT32_C(0x243185be), UINT32_C(0x550c7dc3),
    UINT32_C(0x72be5d74), UINT32_C(0x80deb1fe), UINT32_C(0x9bdc06a7), UINT32_C(0xc19bf174),
    UINT32_C(0xe49b69c1), UINT32_C(0xefbe4786), UINT32_C(0x0fc19dc6), UINT32_C(0x240ca1cc),
    UINT32_C(0x2de92c6f), UINT32_C(0x4a7484aa), UINT32_C(0x5cb0a9dc), UINT32_C(0x76f988da),
    UINT32_C(0x983e5152), UINT32_C(0xa831c66d), UINT32_C(0xb00327c8), UINT32_C(0xbf597fc7),
    UINT32_C(0xc6e00bf3), UINT32_C(0xd5a79147), UINT32_C(0x06ca6351), UINT32_C(0x14292967),
    UINT32_C(0x27b70a85), UINT32_C(0x2e1b2138), UINT32_C(0x4d2c6dfc), UINT32_C(0x53380d13),
    UINT32_C(0x650a7354), UINT32_C(0x766a0abb), UINT32_C(0x81c2c92e), UINT32_C(0x92722c85),
    UINT32_C(0xa2bfe8a1), UINT32_C(0xa81a664b), UINT32_C(0xc24b8b70), UINT32_C(0xc76c51a3),
    UINT32_C(0xd192e819), UINT32_C(0xd6990624), UINT32_C(0xf40e3585), UINT32_C(0x106aa070),
    UINT32_C(0x19a4c116), UINT32_C(0x1e376c08), UINT32_C(0x2748774c), UINT32_C(0x34b0bcb5),
    UINT32_C(0x391c0cb3), UINT32_C(0x4ed8aa4a), UINT32_C(0x5b9cca4f), UINT32_C(0x682e6ff3),
    UINT32_C(0x748f82ee), UINT32_C(0x78a5636f), UINT32_C(0x84c87814), UINT32_C(0x8cc70208),
    UINT32_C(0x90befffa), UINT32_C(0xa4506ceb), UINT32_C(0xbef9a3f7), UINT32_C(0xc67178f2)
};

static inline uint32_t sha256_rotr(uint32_t x, uint32_t n)
{
    return (x >> n) | (x << (32u - n));
}

static void sha256_transform(kcbs_keys_sha256_ctx *ctx, const uint8_t block[64])
{
    uint32_t w[64];
    uint32_t a, b, c, d, e, f, g, h;
    uint32_t i;

    for (i = 0u; i < 16u; i++) {
        size_t off = (size_t)i * 4u;
        w[i] = ((uint32_t)block[off] << 24)
            | ((uint32_t)block[off + 1u] << 16)
            | ((uint32_t)block[off + 2u] << 8)
            | (uint32_t)block[off + 3u];
    }
    for (i = 16u; i < 64u; i++) {
        uint32_t s0 = sha256_rotr(w[i - 15u], 7u)
            ^ sha256_rotr(w[i - 15u], 18u)
            ^ (w[i - 15u] >> 3);
        uint32_t s1 = sha256_rotr(w[i - 2u], 17u)
            ^ sha256_rotr(w[i - 2u], 19u)
            ^ (w[i - 2u] >> 10);
        w[i] = w[i - 16u] + s0 + w[i - 7u] + s1;
    }

    a = ctx->state[0];
    b = ctx->state[1];
    c = ctx->state[2];
    d = ctx->state[3];
    e = ctx->state[4];
    f = ctx->state[5];
    g = ctx->state[6];
    h = ctx->state[7];

    for (i = 0u; i < 64u; i++) {
        uint32_t S1 = sha256_rotr(e, 6u) ^ sha256_rotr(e, 11u) ^ sha256_rotr(e, 25u);
        uint32_t ch = (e & f) ^ ((~e) & g);
        uint32_t temp1 = h + S1 + ch + k_sha256_k[i] + w[i];
        uint32_t S0 = sha256_rotr(a, 2u) ^ sha256_rotr(a, 13u) ^ sha256_rotr(a, 22u);
        uint32_t maj = (a & b) ^ (a & c) ^ (b & c);
        uint32_t temp2 = S0 + maj;

        h = g;
        g = f;
        f = e;
        e = d + temp1;
        d = c;
        c = b;
        b = a;
        a = temp1 + temp2;
    }

    ctx->state[0] += a;
    ctx->state[1] += b;
    ctx->state[2] += c;
    ctx->state[3] += d;
    ctx->state[4] += e;
    ctx->state[5] += f;
    ctx->state[6] += g;
    ctx->state[7] += h;
}

void kcbs_keys_sha256_init(kcbs_keys_sha256_ctx *ctx)
{
    ctx->state[0] = UINT32_C(0x6a09e667);
    ctx->state[1] = UINT32_C(0xbb67ae85);
    ctx->state[2] = UINT32_C(0x3c6ef372);
    ctx->state[3] = UINT32_C(0xa54ff53a);
    ctx->state[4] = UINT32_C(0x510e527f);
    ctx->state[5] = UINT32_C(0x9b05688c);
    ctx->state[6] = UINT32_C(0x1f83d9ab);
    ctx->state[7] = UINT32_C(0x5be0cd19);
    ctx->bitlen = 0u;
    ctx->buf_len = 0u;
}

void kcbs_keys_sha256_update(kcbs_keys_sha256_ctx *ctx, const uint8_t *data, size_t len)
{
    size_t i = 0u;

    if (len == 0u) {
        return;
    }
    ctx->bitlen += (uint64_t)len * UINT64_C(8);

    if (ctx->buf_len > 0u) {
        size_t need = 64u - ctx->buf_len;
        size_t take = (len < need) ? len : need;
        memcpy(ctx->buf + ctx->buf_len, data, take);
        ctx->buf_len += take;
        i += take;
        if (ctx->buf_len == 64u) {
            sha256_transform(ctx, ctx->buf);
            ctx->buf_len = 0u;
        }
    }

    while (i + 64u <= len) {
        sha256_transform(ctx, data + i);
        i += 64u;
    }

    if (i < len) {
        size_t rem = len - i;
        memcpy(ctx->buf, data + i, rem);
        ctx->buf_len = rem;
    }
}

void kcbs_keys_sha256_final(kcbs_keys_sha256_ctx *ctx, uint8_t out[32])
{
    uint32_t i;

    ctx->buf[ctx->buf_len++] = 0x80u;
    if (ctx->buf_len > 56u) {
        while (ctx->buf_len < 64u) {
            ctx->buf[ctx->buf_len++] = 0x00u;
        }
        sha256_transform(ctx, ctx->buf);
        ctx->buf_len = 0u;
    }
    while (ctx->buf_len < 56u) {
        ctx->buf[ctx->buf_len++] = 0x00u;
    }

    for (i = 0u; i < 8u; i++) {
        ctx->buf[56u + i] = (uint8_t)((ctx->bitlen >> (56u - 8u * i)) & UINT64_C(0xFF));
    }
    sha256_transform(ctx, ctx->buf);

    for (i = 0u; i < 8u; i++) {
        size_t off = (size_t)i * 4u;
        out[off] = (uint8_t)(ctx->state[i] >> 24);
        out[off + 1u] = (uint8_t)(ctx->state[i] >> 16);
        out[off + 2u] = (uint8_t)(ctx->state[i] >> 8);
        out[off + 3u] = (uint8_t)(ctx->state[i]);
    }
}

void kcbs_keys_sha256(const uint8_t *data, size_t len, uint8_t out[32])
{
    kcbs_keys_sha256_ctx ctx;
    kcbs_keys_sha256_init(&ctx);
    kcbs_keys_sha256_update(&ctx, data, len);
    kcbs_keys_sha256_final(&ctx, out);
}
