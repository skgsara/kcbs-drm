// SPDX-License-Identifier: GPL-2.0-or-later
#ifndef DREAM_EXPORT_DATA_HPP
#define DREAM_EXPORT_DATA_HPP

#include <cstdint>
#include <string>
#include <vector>

namespace dream_export {
using Bytes = std::vector<std::uint8_t>;

// Read indexed bits without moving Dream's bit cursor.
template<class Bits>
Bytes octets(const Bits& bits, int start, int count)
{
    if (start < 0 || count <= 0 || std::int64_t(start) + 8LL * count > bits.Size())
        return {};
    Bytes out(count);
    for (auto& byte : out)
        for (unsigned n = 0; n < 8; ++n)
            byte = (byte << 1) | (bits[start++] & 1);
    return out;
}

// At the type 5 dispatch, offset points to the entity header.
// Keep the original bytes including the reserved bits above the DAB type.
template<class Bits>
Bytes type5(const Bits& bits, int offset, int end)
{
    if (offset < 0 || end < offset || std::int64_t(end) > bits.Size() || end - offset < 32)
        return {};
    const Bytes head = octets(bits, offset, 2);
    const int length = (head[0] >> 1) + 2;
    if (length < 4 || (head[1] >> 4) != 5 || length > (end - offset) / 8)
        return {};
    return octets(bits, offset, length);
}

struct Options {
    std::string source, path;
    // 1 consumed, 0 unrelated, -1 usage error. Keep this out of saved settings.
    int parse(int argc, char** argv, int& index);
};

struct Frame {
    std::uint32_t seq = 0;
    std::int64_t rx_us = 0;
    std::uint32_t freq_hz = 0;
    std::int16_t snr_cdb = -32768;
    std::uint8_t robustness = 255;
    bool from_file = false;
    bool counts_losses = false;
};

class Writer {
public:
    Writer(const Options& options, const std::string& version);
    Writer(const Writer&) = delete;
    Writer& operator=(const Writer&) = delete;
    ~Writer();

    // False reports an export error only. Always continue the normal decoder.
    template<class Decoder, class Params, class Bits>
    bool observe(Decoder& decoder, const Params& p, const Bytes& entity,
                 const Bits& bits, const Frame& frame)
    {
        if (option.path.empty())
            return true;
        if (decoder.GetAppType() != Decoder::AT_NOT_SUP)
            return end();
        const unsigned index = p.GetCurSelDataService();
        if (index >= p.Service.size() || index > 3)
            return reject();
        const auto& service = p.Service[index];
        if (!service.IsActive() || service.eAudDataFlag != service.SF_DATA)
            return end();
        const auto& data = service.DataParam;
        if (data.ePacketModInd != data.PM_PACKET_MODE)
            return end();
        if (entity.size() < 4 || (entity[0] >> 1) + 2u != entity.size() ||
            (entity[1] >> 4) != 5 || ((entity[1] >> 2) & 3u) != index ||
            (entity[1] & 3) != data.iStreamID || !(entity[2] & 128) ||
            ((entity[2] >> 6) & 1) != (data.eDataUnitInd == data.DU_DATA_UNITS) ||
            ((entity[2] >> 4) & 3) != data.iPacketID || entity[3] != data.iPacketLen)
            return reject();
        int a = 0, b = 0;
        p.GetStreamLen(data.iStreamID, a, b);
        if (a < 0 || a > 4095 || b < 0 || b > 4095 || a + b == 0 ||
            bits.Size() != 8 * (a + b))
            return reject();
        return send(service.iServiceID, service.strLabel, a, b, entity,
                    octets(bits, 0, a + b), frame);
    }

    bool end(unsigned reason = 0);
    bool close();

private:
    bool send(std::uint32_t, const std::string&, int, int, const Bytes&,
              const Bytes&, const Frame&);
    bool record(unsigned, const Bytes&, std::uint32_t = 0, std::int64_t = 0);
    bool reject() { end(2); return false; }

    Options option;
    std::string version;
    std::uint32_t id = 0;
    int fd = -1;
    bool failed = false;
    Bytes announced;
};
} // namespace dream_export
#endif
