// SPDX-License-Identifier: GPL-2.0-or-later
#include "export_data.hpp"
#include "kcbx.h"
#include <cerrno>
#include <fcntl.h>
#include <unistd.h>

namespace dream_export {
namespace {
bool safe(const std::string& value)
{
    if (value.empty() || value.size() > 255)
        return false;
    for (unsigned char c : value)
        if (c < 32 || c > 126 || c == '"' || c == '\\')
            return false;
    return true;
}

// Reject overlong encodings, surrogates and code points above U+10FFFF.
bool validLabel(const std::string& label)
{
    unsigned left = 0, low = 0x80, high = 0xbf;
    for (unsigned char c : label) {
        if (left) {
            if (c < low || c > high)
                return false;
            --left;
            low = 0x80;
            high = 0xbf;
        } else if (c >= 0x80) {
            if (c < 0xc2 || c > 0xf4)
                return false;
            left = c < 0xe0 ? 1 : c < 0xf0 ? 2 : 3;
            if (c == 0xe0) low = 0xa0;
            if (c == 0xed) high = 0x9f;
            if (c == 0xf0) low = 0x90;
            if (c == 0xf4) high = 0x8f;
        }
    }
    return left == 0;
}

void put(Bytes& out, std::uint64_t n, unsigned width)
{
    while (width--) {
        out.push_back(n & 255);
        n >>= 8;
    }
}
} // namespace

int Options::parse(int argc, char** argv, int& index)
{
    if (std::string(argv[index]) != "--export-unsupported")
        return 0;
    if (!path.empty() || argc - index < 3 || !safe(argv[index + 1]) ||
        !argv[index + 2][0] || argv[index + 2][0] == '-')
        return -1;
    source = argv[++index];
    path = argv[++index];
    return 1;
}

Writer::Writer(const Options& options, const std::string& version)
    : option(options), version(version), id(KCBX_FNV1A_OFFSET)
{
    for (unsigned char c : option.source)
        id = (id ^ c) * KCBX_FNV1A_PRIME;
    if (!id)
        id = 1;
}

Writer::~Writer() { close(); }

bool Writer::record(unsigned kind, const Bytes& payload, std::uint32_t seq, std::int64_t time)
{
    Bytes wire{'K', 'C', 'B', 'X', KCBX_VERSION, std::uint8_t(kind)};
    put(wire, KCBX_HEADER_BYTES, 2);
    put(wire, payload.size(), 4);
    put(wire, id, 4);
    put(wire, seq, 4);
    put(wire, time, 8);
    put(wire, 0, 4);
    wire.insert(wire.end(), payload.begin(), payload.end());
    std::uint32_t crc = 0xffffffffu;
    for (auto byte : wire) {
        crc ^= byte;
        for (unsigned i = 0; i < 8; ++i)
            crc = (crc >> 1) ^ ((crc & 1) ? KCBX_CRC32_POLY_REFLECTED : 0u);
    }
    for (unsigned i = 0; i < 4; ++i)
        wire[KCBX_OFF_CRC32 + i] = (~crc >> (8 * i)) & 255;
    for (std::size_t pos = 0; pos < wire.size();) {
        const auto n = write(fd, wire.data() + pos, wire.size() - pos);
        if (n < 0 && errno == EINTR)
            continue;
        if (n <= 0) {
            failed = true;
            return false;
        }
        pos += n;
    }
    return true;
}

bool Writer::send(std::uint32_t sid, const std::string& label, int a, int b,
                  const Bytes& entity, const Bytes& stream, const Frame& frame)
{
    if (failed)
        return false;
    if (sid > 0xffffff || label.size() > 127 || !validLabel(label) ||
        !safe(version) || !safe(option.source) ||
        (frame.robustness > 3 && frame.robustness != KCBX_ROBUSTNESS_UNKNOWN))
        return reject();
    Bytes service;
    put(service, sid, 4);
    put(service, (entity[1] >> 2) & 3, 1);
    put(service, 1, 1);
    put(service, (entity[2] >> 6) & 1, 1);
    put(service, (entity[2] >> 4) & 3, 1);
    put(service, entity[2] & 7, 1); // exclude the enhancement flag
    put(service, 0, 1);
    put(service, entity[3], 2);
    put(service, a, 4);
    put(service, b, 4);
    put(service, entity.size() - 4, 2);
    service.insert(service.end(), entity.begin() + 4, entity.end());
    service.insert(service.end(), label.begin(), label.end());
    if (service != announced) {
        if (!end())
            return false;
        if (fd < 0) {
            fd = open(option.path.c_str(), O_CREAT | O_WRONLY | O_EXCL | O_CLOEXEC, 0600);
            if (fd < 0) {
                failed = true;
                return false;
            }
        }
        const std::string hello = "{\"name\":\"" + option.source + "\",\"host\":\"Dream " +
            version + "\",\"freq_hz\":" + std::to_string(frame.freq_hz) + ",\"clock\":\"none\"}";
        if (!record(KCBX_KIND_HELLO, Bytes(hello.begin(), hello.end())) ||
            !record(KCBX_KIND_SERVICE, service))
            return false;
        announced.swap(service);
    }
    Bytes payload;
    put(payload, frame.freq_hz, 4);
    put(payload, frame.snr_cdb, 2);
    put(payload, frame.robustness, 1);
    put(payload, 0, 1);
    put(payload, (frame.from_file ? KCBX_FLAG_FROM_FILE : 0u) |
        (frame.counts_losses ? 0u : KCBX_FLAG_SEQ_NOT_FRAME_ACCURATE), 4);
    put(payload, 0, 4);
    payload.insert(payload.end(), stream.begin(), stream.end());
    return record(KCBX_KIND_MSC, payload, frame.seq, frame.rx_us);
}

bool Writer::end(unsigned reason)
{
    if (failed || reason > KCBX_END_ERROR)
        return false;
    if (announced.empty())
        return true;
    announced.clear();
    return record(KCBX_KIND_END, {std::uint8_t(reason), 0, 0, 0});
}

bool Writer::close()
{
    bool ok = end();
    if (fd >= 0 && ::close(fd) != 0)
        ok = false;
    fd = -1;
    return ok;
}
} // namespace dream_export
