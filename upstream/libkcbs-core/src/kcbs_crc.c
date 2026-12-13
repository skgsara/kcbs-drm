/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "kcbs_internal.h"

#include <string.h>

uint16_t kcbs_crc16(const uint8_t *data, size_t len)
{
    uint16_t crc = 0xFFFFu;
    size_t i;

    if (!data && len > 0u) {
        return 0u;
    }

    for (i = 0u; i < len; ++i) {
        int b;
        crc = (uint16_t)(crc ^ ((uint16_t)data[i] << 8));
        for (b = 0; b < 8; ++b) {
            if ((crc & 0x8000u) != 0u) {
                crc = (uint16_t)((crc << 1) ^ 0x1021u);
            } else {
                crc = (uint16_t)(crc << 1);
            }
        }
    }
    return (uint16_t)(crc ^ 0xFFFFu);
}

uint32_t kcbs_source_id(const uint8_t *name, size_t len)
{
    uint32_t h = UINT32_C(0x811C9DC5);
    size_t i;

    if (!name && len > 0u) {
        return 1u;
    }

    for (i = 0u; i < len; ++i) {
        h ^= (uint32_t)name[i];
        h *= UINT32_C(0x01000193);
    }
    return (h == 0u) ? 1u : h;
}

uint64_t kcbs_fnv1a_64(const uint8_t *data, size_t len)
{
    uint64_t h = UINT64_C(0xcbf29ce484222325);
    size_t i;

    for (i = 0u; i < len; ++i) {
        h ^= (uint64_t)data[i];
        h *= UINT64_C(0x100000001b3);
    }
    return h;
}

uint16_t kcbs_read_be16(const uint8_t *p)
{
    return (uint16_t)(((uint16_t)p[0] << 8) | (uint16_t)p[1]);
}

uint32_t kcbs_read_be32(const uint8_t *p)
{
    return ((uint32_t)p[0] << 24) |
           ((uint32_t)p[1] << 16) |
           ((uint32_t)p[2] << 8) |
           (uint32_t)p[3];
}

int kcbs_is_kcbs2(const kcbs_sdc_info *info)
{
    uint64_t total_len;

    if (!info) {
        return 0;
    }
    if (info->struct_size < sizeof(kcbs_sdc_info)) {
        return 0;
    }
    if (info->reserved0[0] != 0u || info->reserved0[1] != 0u || info->reserved0[2] != 0u) {
        return 0;
    }
    if (info->packet_mode != 1u ||
        info->data_unit_indicator != 1u ||
        info->packet_len != KCBS_BODY_BYTES) {
        return 0;
    }
    if (info->packet_id != 0u || info->app_domain != 1u) {
        return 0;
    }
    if (!info->app_data || info->app_data_len < 2u ||
        info->app_data[0] != 0u || info->app_data[1] != 0u) {
        return 0;
    }
    total_len = (uint64_t)info->stream_len_a + (uint64_t)info->stream_len_b;
    if (total_len != KCBS_RECORD_BYTES) {
        return 0;
    }
    return 1;
}

const char *kcbs_strerror(int code)
{
    switch (code) {
    case KCBS_OK:
        return "ok";
    case KCBS_EVENT:
        return "event";
    case KCBS_E_ARG:
        return "invalid argument";
    case KCBS_E_UNSUPPORTED:
        return "unsupported";
    case KCBS_E_NOMEM:
        return "out of memory";
    case KCBS_E_LIMIT:
        return "limit reached";
    case KCBS_E_STATE:
        return "invalid state";
    default:
        return "unknown";
    }
}

const char *kcbs_version(void)
{
    return "libkcbs-core 1.0.0";
}

void kcbs_extract_words(const kcbs_group *g, const uint8_t valid[3],
                        uint8_t *words_out, uint8_t *states_out,
                        uint64_t *masks_out)
{
    static const uint16_t r_off[4] = {7u, 40u, 73u, 106u};
    uint32_t p;

    for (p = 0u; p < 3u; ++p) {
        uint32_t w_base = 20u * p;

        if (!valid[p]) {
            uint32_t i;
            memset(words_out + (size_t)w_base * KCBS_WORD_BYTES, 0,
                   20u * KCBS_WORD_BYTES);
            for (i = 0u; i < 20u; ++i) {
                states_out[w_base + i] = KCBS_WORD_LOST;
                masks_out[w_base + i] = 0u;
            }
            continue;
        }

        {
            uint32_t c;
            uint8_t ok = g->p[p].ok_mask;

            for (c = 0u; c < 5u; ++c) {
                uint32_t r;
                for (r = 0u; r < 4u; ++r) {
                    uint32_t w = w_base + 4u * c + r;
                    uint8_t *wptr = words_out + (size_t)w * KCBS_WORD_BYTES;
                    uint16_t b = (uint16_t)(131u * c + r_off[r]);
                    uint16_t mode_off = (r == 0u) ? (uint16_t)(2u + c) : (uint16_t)(b - 1u);
                    uint64_t mask = 0u;
                    uint16_t j;

                    {
                        uint16_t pkt = (uint16_t)(mode_off / KCBS_BODY_BYTES);
                        uint16_t off = (uint16_t)(mode_off % KCBS_BODY_BYTES);
                        if ((ok & (1u << pkt)) != 0u) {
                            wptr[0] = g->p[p].bodies[pkt][off];
                            mask |= UINT64_C(1);
                        } else {
                            wptr[0] = 0u;
                        }
                    }

                    for (j = 0u; j < 32u; ++j) {
                        uint16_t uoff = (uint16_t)(b + j);
                        uint16_t pkt = (uint16_t)(uoff / KCBS_BODY_BYTES);
                        uint16_t off = (uint16_t)(uoff % KCBS_BODY_BYTES);
                        if ((ok & (1u << pkt)) != 0u) {
                            wptr[1u + j] = g->p[p].bodies[pkt][off];
                            mask |= (UINT64_C(1) << (j + 1u));
                        } else {
                            wptr[1u + j] = 0u;
                        }
                    }

                    masks_out[w] = mask;
                    if (mask == 0u) {
                        states_out[w] = KCBS_WORD_LOST;
                    } else if (mask == UINT64_C(0x1FFFFFFFF)) {
                        states_out[w] = KCBS_WORD_MASKED_UNKNOWN;
                    } else {
                        states_out[w] = KCBS_WORD_PARTIAL;
                    }
                }
            }
        }
    }
}
