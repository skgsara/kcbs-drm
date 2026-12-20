/* SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef KCBS_DREAM_SDC_PARSER_HPP
#define KCBS_DREAM_SDC_PARSER_HPP

#include <cstddef>
#include <cstdint>
#include <vector>

struct KcbsRawSdcType0 {
    bool valid;
    uint8_t protection_a;
    uint8_t protection_b;
    bool stream_valid[4];
    uint32_t stream_len_a[4];
    uint32_t stream_len_b[4];
};

struct KcbsRawSdcType5 {
    bool valid;
    uint8_t short_id;
    uint8_t stream_id;
    uint8_t packet_mode;
    uint8_t data_unit_indicator;
    uint8_t packet_id;
    uint8_t enhancement_flag;
    uint8_t app_domain;
    uint32_t packet_len;
    std::vector<uint8_t> app_data;
};

struct KcbsRawSdcBlock {
    uint8_t afs_index;
    KcbsRawSdcType0 type0;
    KcbsRawSdcType5 type5[4];
};

void kcbs_parse_raw_sdc_bits(const uint8_t *bits, size_t nbits, bool hierarchical,
                             KcbsRawSdcBlock *out);

#endif
