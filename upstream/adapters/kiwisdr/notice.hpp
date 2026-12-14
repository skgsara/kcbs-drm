// SPDX-License-Identifier: GPL-2.0-or-later
#ifndef KIWI_DATA_NOTICE_HPP
#define KIWI_DATA_NOTICE_HPP

#include "kcbs.h"

namespace kiwi_notice {

// One current, validated signalling snapshot for the panel's service row.
// type5 includes the two entity header bytes. The stream comes from type 0.
struct Service {
    bool data;
    uint32_t id;
    unsigned short_id;
    unsigned stream_id;
    int part_a, part_b;
    const uint8_t *type5;
    size_t size;
};

// The caller owns the label and identifier. Replace the optional notice
// on every panel update, including a retune or loss of signalling.
inline const char *notice(const Service &row)
{
    const uint8_t *p = row.type5;
    if (!row.data || row.id > 0xffffff || !p || row.size < 6 ||
        row.size != 2u + (p[0] >> 1) || (p[1] >> 4) != 5 ||
        ((p[1] >> 2) & 3u) != row.short_id || (p[1] & 3u) != row.stream_id ||
        row.part_a < 0 || row.part_b < 0 || row.part_a > 728 || row.part_b > 728)
        return nullptr;

    kcbs_sdc_info info = {};
    info.struct_size = sizeof info;
    info.service_id = row.id;
    info.short_id = static_cast<uint8_t>(row.short_id);
    info.packet_mode = p[2] >> 7;
    info.data_unit_indicator = (p[2] >> 6) & 1;
    info.packet_id = (p[2] >> 4) & 3;
    info.app_domain = p[2] & 7;  // bit 3 is the enhancement flag
    info.packet_len = p[3];
    info.stream_len_a = row.part_a;
    info.stream_len_b = row.part_b;
    info.app_data = p + 4;       // retain all bits, including the first five
    info.app_data_len = row.size - 4;
    return kcbs_is_kcbs2(&info) ? "KCBS-2 data service (no audio)" : nullptr;
}

} // namespace kiwi_notice
#endif
