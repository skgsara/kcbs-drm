/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "kcbs_keys_internal.h"

typedef struct kcbs_cp_range {
    uint16_t lo;
    uint16_t hi;
} kcbs_cp_range;

/* Exact 27 allowed BMP ranges from L2-FORMAT.md section 7.4. */
static const kcbs_cp_range k_allowed_ranges[27] = {
    {0x0009u, 0x000Au},
    {0x000Du, 0x000Du},
    {0x0020u, 0x007Eu},
    {0x00A1u, 0x00ACu},
    {0x00AEu, 0x00FFu},
    {0x1100u, 0x11FFu},
    {0x2010u, 0x2027u},
    {0x2030u, 0x205Eu},
    {0x2100u, 0x2189u},
    {0x2460u, 0x26FFu},
    {0x3001u, 0x303Fu},
    {0x3041u, 0x3096u},
    {0x3099u, 0x30FFu},
    {0x3131u, 0x318Eu},
    {0x3200u, 0x321Eu},
    {0x3220u, 0x33FFu},
    {0x3400u, 0x4DBFu},
    {0x4E00u, 0x9FFFu},
    {0xAC00u, 0xD7A3u},
    {0xF900u, 0xFA6Du},
    {0xFA70u, 0xFAD9u},
    {0xFF01u, 0xFF5Eu},
    {0xFF61u, 0xFFBEu},
    {0xFFC2u, 0xFFC7u},
    {0xFFCAu, 0xFFCFu},
    {0xFFD2u, 0xFFD7u},
    {0xFFDAu, 0xFFDCu}
};

/* Exact 17 alphanumeric BMP ranges from L2-FORMAT.md section 7.4. */
static const kcbs_cp_range k_alnum_ranges[17] = {
    {0x0030u, 0x0039u},
    {0x0041u, 0x005Au},
    {0x0061u, 0x007Au},
    {0x1100u, 0x115Eu},
    {0x1161u, 0x11FFu},
    {0x3041u, 0x3096u},
    {0x30A1u, 0x30FAu},
    {0x3131u, 0x318Eu},
    {0x3400u, 0x4DBFu},
    {0x4E00u, 0x9FFFu},
    {0xAC00u, 0xBBBAu},
    {0xBBBCu, 0xD7A3u},
    {0xF900u, 0xFA6Du},
    {0xFA70u, 0xFAD9u},
    {0xFF10u, 0xFF19u},
    {0xFF21u, 0xFF3Au},
    {0xFF41u, 0xFF5Au}
};

static int in_cp_ranges(uint16_t cp, const kcbs_cp_range *ranges, size_t n)
{
    size_t i;

    for (i = 0u; i < n; i++) {
        if (cp < ranges[i].lo) {
            return 0;
        }
        if (cp <= ranges[i].hi) {
            return 1;
        }
    }
    return 0;
}

static int is_fill_block(const uint8_t *blk)
{
    size_t i;

    for (i = 0u; i < KCBS_TEXT_BLOCK_BYTES; i++) {
        if (blk[i] != 0xBBu) {
            return 0;
        }
    }
    return 1;
}

static int all_known_bytes(const uint8_t *known, size_t len)
{
    size_t i;

    for (i = 0u; i < len; i++) {
        if (known[i] == 0u) {
            return 0;
        }
    }
    return 1;
}

static int all_zero_bytes(const uint8_t *p, size_t len)
{
    size_t i;

    for (i = 0u; i < len; i++) {
        if (p[i] != 0u) {
            return 0;
        }
    }
    return 1;
}

static int decode_utf16le_record(const uint8_t *body,
                                 uint16_t body_len,
                                 int charset_gate,
                                 uint8_t utf8_out[KCBS_TEXT_MAX_UTF8_BYTES + 1u],
                                 uint16_t *utf8_len_out)
{
    size_t i = 0u;
    uint16_t out_len = 0u;
    int has_alnum = 0;

    if (charset_gate && body_len < 2u) {
        return 0;
    }

    while (i < (size_t)body_len) {
        uint16_t w1 = kcbs_read_le16(body + i);
        i += 2u;

        if (w1 >= 0xDC00u && w1 <= 0xDFFFu) {
            return 0;
        }
        if (w1 >= 0xD800u && w1 <= 0xDBFFu) {
            uint16_t w2;
            uint32_t cp;

            if (i >= (size_t)body_len) {
                return 0;
            }
            w2 = kcbs_read_le16(body + i);
            i += 2u;
            if (w2 < 0xDC00u || w2 > 0xDFFFu) {
                return 0;
            }
            if (charset_gate) {
                return 0;
            }
            cp = UINT32_C(0x10000)
                + ((((uint32_t)w1 - UINT32_C(0xD800)) << 10)
                   | ((uint32_t)w2 - UINT32_C(0xDC00)));
            utf8_out[out_len++] = (uint8_t)(0xF0u | (cp >> 18));
            utf8_out[out_len++] = (uint8_t)(0x80u | ((cp >> 12) & 0x3Fu));
            utf8_out[out_len++] = (uint8_t)(0x80u | ((cp >> 6) & 0x3Fu));
            utf8_out[out_len++] = (uint8_t)(0x80u | (cp & 0x3Fu));
        } else {
            if (charset_gate) {
                if (!in_cp_ranges(w1, k_allowed_ranges, 27u)) {
                    return 0;
                }
                if (w1 != 0xBBBBu && in_cp_ranges(w1, k_alnum_ranges, 17u)) {
                    has_alnum = 1;
                }
            }
            if (w1 <= 0x007Fu) {
                utf8_out[out_len++] = (uint8_t)w1;
            } else if (w1 <= 0x07FFu) {
                utf8_out[out_len++] = (uint8_t)(0xC0u | (w1 >> 6));
                utf8_out[out_len++] = (uint8_t)(0x80u | (w1 & 0x3Fu));
            } else {
                utf8_out[out_len++] = (uint8_t)(0xE0u | (w1 >> 12));
                utf8_out[out_len++] = (uint8_t)(0x80u | ((w1 >> 6) & 0x3Fu));
                utf8_out[out_len++] = (uint8_t)(0x80u | (w1 & 0x3Fu));
            }
        }
    }

    if (charset_gate && !has_alnum) {
        return 0;
    }

    utf8_out[out_len] = 0u;
    *utf8_len_out = out_len;
    return 1;
}

static void fill_text_event(kcbs_text_event *ev,
                            uint32_t offset,
                            uint32_t start_counter,
                            uint8_t start_phase,
                            uint8_t block_count,
                            uint8_t b0,
                            uint8_t b1,
                            uint16_t body_length,
                            uint16_t utf8_bytes,
                            int charset_gate,
                            const uint8_t utf8[KCBS_TEXT_MAX_UTF8_BYTES + 1u])
{
    uint8_t toggle = (uint8_t)((b0 >> 7) & 1u);
    uint8_t final_bit = (uint8_t)((b0 >> 5) & 1u);
    uint8_t seq = (uint8_t)((b1 >> 4) & 0x0Fu);

    memset(ev, 0, sizeof(*ev));
    ev->struct_size = (uint32_t)sizeof(*ev);
    ev->offset = offset;
    ev->size = (uint32_t)block_count * KCBS_TEXT_BLOCK_BYTES;
    ev->start_counter = start_counter;
    ev->start_phase = start_phase;
    ev->block_count = block_count;
    ev->header0 = b0;
    ev->header1 = b1;
    ev->flags = (uint8_t)((toggle ? KCBS_TEXT_FLAG_ITEM_TOGGLE : 0u)
                          | (final_bit ? KCBS_TEXT_FLAG_FINAL : 0u)
                          | (charset_gate ? KCBS_TEXT_FLAG_CHARSET_GATED : 0u));
    ev->sequence = seq;
    ev->body_length = body_length;
    ev->utf8_bytes = utf8_bytes;
    memcpy(ev->text, utf8, (size_t)utf8_bytes + 1u);
}

int kcbs_text_parse_buffer(const uint8_t *buf, const uint8_t *known,
                           size_t len, uint32_t flags,
                           kcbs_text_event *events_out, size_t max_events,
                           size_t *total_found)
{
    size_t offset = 0u;
    size_t count = 0u;
    int charset_gate;

    if (len > 0u && buf == NULL) {
        return KCBS_E_ARG;
    }
    if ((flags & ~KCBS_TEXT_NO_CHARSET_GATE) != 0u) {
        return KCBS_E_ARG;
    }
    if (max_events > 0u && events_out == NULL) {
        return KCBS_E_ARG;
    }

    charset_gate = ((flags & KCBS_TEXT_NO_CHARSET_GATE) == 0u);

    while (offset + KCBS_TEXT_BLOCK_BYTES <= len) {
        uint8_t b0;
        uint8_t b1;
        uint16_t L;
        int final_bit;
        size_t base_size;
        size_t rec_size;
        uint16_t exp_crc;
        uint16_t got_crc;
        uint8_t utf8[KCBS_TEXT_MAX_UTF8_BYTES + 1u];
        uint16_t utf8_len = 0u;

        if (known != NULL && !all_known_bytes(known + offset, KCBS_TEXT_BLOCK_BYTES)) {
            offset += KCBS_TEXT_BLOCK_BYTES;
            continue;
        }

        b0 = buf[offset];
        b1 = buf[offset + 1u];
        L = (uint16_t)(((uint16_t)(b0 & 0x07u) << 4) | (uint16_t)(b1 & 0x0Fu));
        if ((L & 1u) != 0u) {
            offset += KCBS_TEXT_BLOCK_BYTES;
            continue;
        }

        final_bit = (b0 >> 5) & 1u;
        base_size = (((size_t)L + 4u + 15u) / 16u) * 16u;
        rec_size = final_bit ? base_size : (base_size + KCBS_TEXT_BLOCK_BYTES);
        if (offset + rec_size > len) {
            offset += KCBS_TEXT_BLOCK_BYTES;
            continue;
        }
        if (known != NULL && !all_known_bytes(known + offset, rec_size)) {
            offset += KCBS_TEXT_BLOCK_BYTES;
            continue;
        }
        if (!all_zero_bytes(buf + offset + (size_t)L + 4u, base_size - ((size_t)L + 4u))) {
            offset += KCBS_TEXT_BLOCK_BYTES;
            continue;
        }

        exp_crc = kcbs_crc16(buf + offset, 2u + (size_t)L);
        got_crc = (uint16_t)(((uint16_t)buf[offset + 2u + (size_t)L] << 8)
                             | (uint16_t)buf[offset + 3u + (size_t)L]);
        if (exp_crc != got_crc) {
            offset += KCBS_TEXT_BLOCK_BYTES;
            continue;
        }

        if (!final_bit) {
            if (!is_fill_block(buf + offset + base_size)) {
                offset += KCBS_TEXT_BLOCK_BYTES;
                continue;
            }
        } else {
            if (offset + base_size + KCBS_TEXT_BLOCK_BYTES <= len) {
                if (known == NULL || all_known_bytes(known + offset + base_size, KCBS_TEXT_BLOCK_BYTES)) {
                    if (is_fill_block(buf + offset + base_size)) {
                        offset += KCBS_TEXT_BLOCK_BYTES;
                        continue;
                    }
                }
            }
        }

        if (!decode_utf16le_record(buf + offset + 2u, L, charset_gate, utf8, &utf8_len)) {
            offset += KCBS_TEXT_BLOCK_BYTES;
            continue;
        }

        if (events_out != NULL && count < max_events) {
            fill_text_event(&events_out[count],
                            (uint32_t)offset,
                            0u,
                            0u,
                            (uint8_t)(rec_size / KCBS_TEXT_BLOCK_BYTES),
                            b0,
                            b1,
                            L,
                            utf8_len,
                            charset_gate,
                            utf8);
        }
        count++;
        offset += rec_size;
    }

    if (total_found != NULL) {
        *total_found = count;
    }
    return KCBS_OK;
}

void kcbs_keys_text_fifo_init(kcbs_keys_text_fifo *fifo)
{
    memset(fifo, 0, sizeof(*fifo));
}

void kcbs_keys_text_fifo_clear(kcbs_keys_text_fifo *fifo)
{
    fifo->head = 0u;
    fifo->count = 0u;
}

void kcbs_keys_text_fifo_push(kcbs_keys_text_fifo *fifo,
                              uint32_t counter,
                              uint8_t phase,
                              const uint8_t block[KCBS_TEXT_BLOCK_BYTES])
{
    if (fifo->count < KCBS_KEYS_TEXT_FIFO_CAP) {
        uint32_t idx = (fifo->head + fifo->count) % KCBS_KEYS_TEXT_FIFO_CAP;
        fifo->blocks[idx].counter = counter;
        fifo->blocks[idx].phase = phase;
        memcpy(fifo->blocks[idx].bytes, block, KCBS_TEXT_BLOCK_BYTES);
        fifo->count++;
    }
}

static void fifo_pop(kcbs_keys_text_fifo *fifo, uint32_t n)
{
    if (n >= fifo->count) {
        fifo->head = 0u;
        fifo->count = 0u;
    } else {
        fifo->head = (fifo->head + n) % KCBS_KEYS_TEXT_FIFO_CAP;
        fifo->count -= n;
    }
}

void kcbs_keys_text_fifo_drain(kcbs_keys_text_fifo *fifo,
                               int at_eof,
                               int no_charset_gate,
                               kcbs_text_event *ring,
                               uint32_t ring_cap,
                               uint32_t *ring_head,
                               uint32_t *ring_count,
                               uint64_t *emitted_out,
                               uint64_t *dropped_out)
{
    int charset_gate = !no_charset_gate;

    while (fifo->count > 0u) {
        const kcbs_keys_text_block *blk0 = &fifo->blocks[fifo->head];
        uint8_t b0 = blk0->bytes[0];
        uint8_t b1 = blk0->bytes[1];
        uint16_t L = (uint16_t)(((uint16_t)(b0 & 0x07u) << 4) | (uint16_t)(b1 & 0x0Fu));
        int final_bit = (b0 >> 5) & 1u;
        uint32_t base_blocks;
        uint32_t req_blocks;
        uint32_t base_size;
        uint8_t flat[KCBS_KEYS_TEXT_FIFO_CAP * KCBS_TEXT_BLOCK_BYTES];
        uint32_t copy_blocks;
        uint32_t bi;
        uint16_t exp_crc;
        uint16_t got_crc;
        uint8_t utf8[KCBS_TEXT_MAX_UTF8_BYTES + 1u];
        uint16_t utf8_len = 0u;
        kcbs_text_event ev;

        if ((L & 1u) != 0u) {
            fifo_pop(fifo, 1u);
            continue;
        }

        base_blocks = (uint32_t)(((uint32_t)L + 4u + 15u) / 16u);
        req_blocks = final_bit ? base_blocks : (base_blocks + 1u);

        if (fifo->count < req_blocks) {
            if (at_eof) {
                fifo_pop(fifo, 1u);
                continue;
            }
            break;
        }

        copy_blocks = req_blocks;
        if (final_bit && fifo->count >= base_blocks + 1u) {
            copy_blocks = base_blocks + 1u;
        }
        for (bi = 0u; bi < copy_blocks; bi++) {
            uint32_t idx = (fifo->head + bi) % KCBS_KEYS_TEXT_FIFO_CAP;
            memcpy(flat + (size_t)bi * KCBS_TEXT_BLOCK_BYTES,
                   fifo->blocks[idx].bytes,
                   KCBS_TEXT_BLOCK_BYTES);
        }

        base_size = base_blocks * KCBS_TEXT_BLOCK_BYTES;
        if (!all_zero_bytes(flat + (size_t)L + 4u, (size_t)(base_size - ((uint32_t)L + 4u)))) {
            fifo_pop(fifo, 1u);
            continue;
        }

        exp_crc = kcbs_crc16(flat, 2u + (size_t)L);
        got_crc = (uint16_t)(((uint16_t)flat[2u + (size_t)L] << 8)
                             | (uint16_t)flat[3u + (size_t)L]);
        if (exp_crc != got_crc) {
            fifo_pop(fifo, 1u);
            continue;
        }

        if (!final_bit) {
            if (!is_fill_block(flat + base_size)) {
                fifo_pop(fifo, 1u);
                continue;
            }
        } else {
            if (fifo->count >= base_blocks + 1u) {
                if (is_fill_block(flat + base_size)) {
                    fifo_pop(fifo, 1u);
                    continue;
                }
            } else if (!at_eof) {
                break;
            }
        }

        if (!decode_utf16le_record(flat + 2u, L, charset_gate, utf8, &utf8_len)) {
            fifo_pop(fifo, 1u);
            continue;
        }

        fill_text_event(&ev,
                        0u,
                        blk0->counter,
                        blk0->phase,
                        (uint8_t)req_blocks,
                        b0,
                        b1,
                        L,
                        utf8_len,
                        charset_gate,
                        utf8);

        if (*ring_count < ring_cap) {
            uint32_t tail = (*ring_head + *ring_count) % ring_cap;
            ring[tail] = ev;
            (*ring_count)++;
            (*emitted_out)++;
        } else {
            (*dropped_out)++;
        }

        fifo_pop(fifo, req_blocks);
    }
}
