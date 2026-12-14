// SPDX-License-Identifier: GPL-3.0-or-later
// See README.md for OnAir's section 7(b) attribution terms.
#pragma once

#include "kcbs.h"
#include "kcbx.h"

#include <cstdint>
#include <functional>
#include <optional>
#include <span>
#include <stdexcept>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

namespace onair_export {

using Bytes = std::vector<uint8_t>;
using View = std::span<const uint8_t>;

// Borrow the current FAC service and SDC for one call. The host's DAB helper
// assumes domain 0. Read the raw domain and application bytes instead.
inline bool identify(const auto& fac, const auto& sdc, int stream, kcbs_sdc_info& out) {
    if (!fac.data || fac.id > 0xffffff || fac.shortId < 0 || fac.shortId > 3 ||
        !sdc.mux.present || stream < 0 || stream >= sdc.mux.nStreams ||
        sdc.mux.nStreams > 4)
        return false;
    const auto& app = sdc.app[fac.shortId];
    const auto& parts = sdc.mux.stream[stream];
    if (!app.present || app.shortId != fac.shortId || app.streamId != stream ||
        app.packetId < 0 || app.packetId > 3 || app.domain < 0 || app.domain > 7 ||
        app.appData.size() > UINT16_MAX || parts.lenA < 0 || parts.lenB < 0 ||
        parts.lenA > 728 || parts.lenB > 728)
        return false;

    out = {};
    out.struct_size = sizeof out;
    out.service_id = fac.id;
    out.short_id = fac.shortId;
    out.packet_mode = app.packet;
    out.data_unit_indicator = app.dataUnit;
    out.packet_id = app.packetId;
    out.app_domain = app.domain;
    out.packet_len = app.packetLen;
    out.stream_len_a = parts.lenA;
    out.stream_len_b = parts.lenB;
    out.app_data = app.appData.data();
    out.app_data_len = app.appData.size();
    return kcbs_is_kcbs2(&out) == 1;
}

struct Frame {
    int stream;
    int len_a;
    View bytes;
    // OnAir telemetry counts reports. Leave frame_number empty for OnAir.
    std::optional<uint32_t> frame_number = {};
    int64_t rx_time_us = 0;
};

enum class Result { ordinary, notice, written, malformed, failed };

// One selected stream per tap. No file or socket is opened by the observer.
class Tap {
public:
    using Sink = std::function<bool(View)>;

    Tap() = default;  // Recognise only.
    Tap(std::string name, Sink sink, uint32_t freq_hz = 0)
        : sink_(std::move(sink)), freq_(freq_hz) {
        constexpr auto alphabet =
            "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.:/-";
        if (!sink_ || name.empty() || name.size() > 255 ||
            name.find_first_not_of(alphabet) != std::string::npos)
            throw std::invalid_argument("missing sink or invalid source name");
        id_ = kcbs_source_id(reinterpret_cast<const uint8_t*>(name.data()), name.size());
        std::string hello = "{\"name\":\"" + name +
            "\",\"host\":\"OnAir adapter 0.1\",\"freq_hz\":" + std::to_string(freq_) +
            ",\"clock\":\"none\"}";
        hello_.assign(hello.begin(), hello.end());
    }

    // Pass only the selected stream, with a current service snapshot and UTF-8
    // label (empty if unavailable). Always let the host continue normal dispatch.
    Result on_logical(const auto& fac, const auto& sdc, std::string_view label, Frame frame) noexcept try {
        kcbs_sdc_info info{};
        if (!identify(fac, sdc, frame.stream, info))
            return finish() ? Result::ordinary : Result::failed;
        if (!sink_) return Result::notice;
        if (failed_) return Result::failed;
        if (frame.bytes.size() != KCBS_RECORD_BYTES ||
            frame.len_a != static_cast<int>(info.stream_len_a) ||
            label.size() > 65535 || !valid_label(label)) {
            ++next_;  // Preserve a gap in callback order.
            return Result::malformed;
        }

        auto service = signalling(info, label);
        if (service != active_) {
            if (!finish() || !emit(KCBX_KIND_HELLO, hello_) ||
                !emit(KCBX_KIND_SERVICE, service))
                return Result::failed;
            active_ = std::move(service);
        }

        const uint32_t seq = frame.frame_number.value_or(next_);
        next_ = seq + 1;
        Bytes payload;
        put(payload, freq_, 4);
        put(payload, static_cast<uint16_t>(KCBX_SNR_UNKNOWN), 2);
        put(payload, KCBX_ROBUSTNESS_UNKNOWN, 1);
        put(payload, 0, 1);
        put(payload, frame.frame_number ? 0 : KCBX_FLAG_SEQ_NOT_FRAME_ACCURATE, 4);
        put(payload, 0, 4);
        payload.insert(payload.end(), frame.bytes.begin(), frame.bytes.end());
        return emit(KCBX_KIND_MSC, payload, seq, frame.rx_time_us)
            ? Result::written : Result::failed;
    } catch (...) {
        failed_ = true;
        return Result::failed;
    }

    bool finish(uint32_t reason = KCBX_END_NORMAL) noexcept try {
        if (failed_) return false;
        if (reason > KCBX_END_ERROR) return false;
        if (active_.empty()) return true;
        Bytes end;
        put(end, reason, 4);
        active_.clear();
        next_ = 0;
        return emit(KCBX_KIND_END, end);
    } catch (...) {
        failed_ = true;
        return false;
    }

private:
    static bool valid_label(std::string_view label) {
        // Decode UTF-8 scalars. Reject overlong forms and surrogates.
        for (size_t i = 0; i < label.size();) {
            const uint8_t first = label[i++];
            if (first < 0x80) continue;
            if (first < 0xc2 || first > 0xf4) return false;
            const unsigned extra = first < 0xe0 ? 1 : first < 0xf0 ? 2 : 3;
            uint32_t code = first & (0x3f >> extra);
            for (unsigned j = 0; j < extra; ++j) {
                if (i == label.size()) return false;
                const uint8_t byte = label[i++];
                if ((byte & 0xc0) != 0x80) return false;
                code = (code << 6) | (byte & 63);
            }
            if ((extra == 2 && code < 0x800) || (extra == 3 && code < 0x10000) ||
                (code >= 0xd800 && code <= 0xdfff) || code > 0x10ffff)
                return false;
        }
        return true;
    }

    static void put(Bytes& out, uint64_t value, unsigned width) {
        while (width--) {
            out.push_back(static_cast<uint8_t>(value));
            value >>= 8;
        }
    }

    static Bytes signalling(const kcbs_sdc_info& s, std::string_view label) {
        Bytes out;
        put(out, s.service_id, 4);
        out.insert(out.end(), {s.short_id, s.packet_mode, s.data_unit_indicator,
                               s.packet_id, s.app_domain, 0});
        put(out, s.packet_len, 2);
        put(out, s.stream_len_a, 4);
        put(out, s.stream_len_b, 4);
        put(out, s.app_data_len, 2);
        out.insert(out.end(), s.app_data, s.app_data + s.app_data_len);
        out.insert(out.end(), label.begin(), label.end());
        return out;
    }

    bool emit(uint8_t kind, const Bytes& payload, uint32_t seq = 0, int64_t time = 0) {
        Bytes out{'K', 'C', 'B', 'X', KCBX_VERSION, kind};
        put(out, KCBX_HEADER_BYTES, 2);
        put(out, payload.size(), 4);
        put(out, id_, 4);
        put(out, seq, 4);
        put(out, time, 8);
        put(out, 0, 4);
        out.insert(out.end(), payload.begin(), payload.end());
        uint32_t crc = UINT32_MAX;
        for (auto byte : out) {
            crc ^= byte;
            for (int bit = 0; bit < 8; ++bit)
                crc = (crc >> 1) ^ ((crc & 1) ? KCBX_CRC32_POLY_REFLECTED : 0);
        }
        crc = ~crc;
        for (int i = 0; i < 4; ++i)
            out[KCBX_OFF_CRC32 + i] = static_cast<uint8_t>(crc >> (8 * i));
        failed_ = !sink_(out);
        return !failed_;
    }

    Sink sink_;
    Bytes hello_, active_;
    uint32_t freq_ = 0, id_ = 0, next_ = 0;
    bool failed_ = false;
};

}  // namespace onair_export
