/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "sdc_parser.hpp"
#include <cstring>

namespace {

uint32_t read_bits(const uint8_t *bits, size_t pos, size_t width)
{
    uint32_t v = 0;
    for (size_t i = 0; i < width; ++i) {
        v = (v << 1) | (uint32_t)(bits[pos + i] & 1u);
    }
    return v;
}

} // namespace

void kcbs_parse_raw_sdc_bits(const uint8_t *bits, size_t nbits, bool hierarchical,
                             KcbsRawSdcBlock *out)
{
    std::memset(&out->type0, 0, sizeof out->type0);
    out->afs_index = 0;
    for (size_t i = 0; i < 4; ++i) {
        out->type5[i] = KcbsRawSdcType5();
        out->type5[i].valid = false;
    }
    if (!bits || nbits < 20) return;

    const size_t data_field_bytes = (nbits - 20) / 8;
    const size_t data_end = 4 + data_field_bytes * 8;
    if (data_end > nbits - 16) return;

    out->afs_index = (uint8_t)read_bits(bits, 0, 4);
    size_t pos = 4;

    while (pos + 12 <= data_end) {
        const uint32_t len_body = read_bits(bits, pos, 7);
        const uint32_t version_flag = read_bits(bits, pos + 7, 1);
        const uint32_t entity_type = read_bits(bits, pos + 8, 4);
        if (len_body == 0) break;

        const uint64_t body_bits = 4ULL + (uint64_t)len_body * 8ULL;
        const uint64_t next_pos = (uint64_t)pos + 12ULL + body_bits;
        if (next_pos > (uint64_t)data_end) break;

        const size_t p0 = pos + 12;
        if (version_flag == 0) {
            if (entity_type == 0) {
                const uint32_t prot_a = read_bits(bits, p0, 2);
                const uint32_t prot_b = read_bits(bits, p0 + 2, 2);
                const size_t nstreams = (size_t)(len_body / 3);
                if (nstreams <= 4) {
                    out->type0.valid = true;
                    out->type0.protection_a = (uint8_t)prot_a;
                    out->type0.protection_b = (uint8_t)prot_b;
                    for (size_t s = 0; s < 4; ++s) {
                        out->type0.stream_valid[s] = false;
                        out->type0.stream_len_a[s] = 0;
                        out->type0.stream_len_b[s] = 0;
                    }
                    for (size_t s = 0; s < nstreams; ++s) {
                        const size_t sp = p0 + 4 + s * 24;
                        if (hierarchical && s == 0) {
                            out->type0.stream_valid[s] = true;
                            out->type0.stream_len_a[s] = 0;
                            out->type0.stream_len_b[s] = read_bits(bits, sp + 12, 12);
                        } else {
                            out->type0.stream_valid[s] = true;
                            out->type0.stream_len_a[s] = read_bits(bits, sp, 12);
                            out->type0.stream_len_b[s] = read_bits(bits, sp + 12, 12);
                        }
                    }
                }
            } else if (entity_type == 5) {
                const uint32_t short_id = read_bits(bits, p0, 2);
                const uint32_t stream_id = read_bits(bits, p0 + 2, 2);
                if (len_body >= 1) {
                    const uint32_t packet_mode = read_bits(bits, p0 + 4, 1);
                    KcbsRawSdcType5 entry;
                    entry.valid = true;
                    entry.short_id = (uint8_t)short_id;
                    entry.stream_id = (uint8_t)stream_id;
                    entry.packet_mode = (uint8_t)packet_mode;
                    entry.data_unit_indicator = 0;
                    entry.packet_id = 0;
                    entry.enhancement_flag = 0;
                    entry.app_domain = 0;
                    entry.packet_len = 0;
                    if (packet_mode == 1) {
                        if (len_body < 2) {
                            pos = (size_t)next_pos;
                            continue;
                        }
                        entry.data_unit_indicator = (uint8_t)read_bits(bits, p0 + 5, 1);
                        entry.packet_id = (uint8_t)read_bits(bits, p0 + 6, 2);
                        entry.enhancement_flag = (uint8_t)read_bits(bits, p0 + 8, 1);
                        entry.app_domain = (uint8_t)read_bits(bits, p0 + 9, 3);
                        entry.packet_len = read_bits(bits, p0 + 12, 8);
                        const size_t app_bytes = (size_t)len_body - 2;
                        entry.app_data.resize(app_bytes);
                        for (size_t b = 0; b < app_bytes; ++b) {
                            entry.app_data[b] = (uint8_t)read_bits(bits, p0 + 20 + b * 8, 8);
                        }
                    }
                    out->type5[short_id] = entry;
                }
            }
        }
        pos = (size_t)next_pos;
    }
}
