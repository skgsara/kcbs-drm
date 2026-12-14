// SPDX-License-Identifier: GPL-2.0-or-later
// Synthetic caller. No host objects or demodulator.
#include "export_data.hpp"
#include <cassert>
#include <climits>
#include <iostream>
#include <iterator>

using namespace dream_export;

struct Bits : Bytes {
    explicit Bits(const Bytes& bytes, int offset = 0) : Bytes(offset)
    {
        for (auto c : bytes)
            for (int k = 7; k >= 0; --k)
                push_back((c >> k) & 1);
    }
    int Size() const { return static_cast<int>(size()); }
};

struct Decoder {
    enum { AT_NOT_SUP, KNOWN };
    int type = AT_NOT_SUP;
    int GetAppType() { return type; }
};
struct ServiceInfo {
    bool IsActive() const { return true; }
    enum { SF_AUDIO, SF_DATA };
    int eAudDataFlag = SF_DATA;
    unsigned iServiceID = 0;
    std::string strLabel = "Test";
    struct {
        enum { PM_PACKET_MODE = 1, DU_DATA_UNITS = 1 };
        int ePacketModInd, iStreamID, eDataUnitInd, iPacketID, iPacketLen;
    } DataParam{};
};
struct Params {
    std::vector<ServiceInfo> Service = std::vector<ServiceInfo>(4);
    int index, a, b;
    int GetCurSelDataService() const { return index; }
    void GetStreamLen(int, int& x, int& y) const { x = a; y = b; }
};

int main(int argc, char** argv)
{
    if (argc < 6)
        return 2;
    Options opt;
    for (int i = 6; i < argc; ++i)
        if (opt.parse(argc, argv, i) != 1)
            return 2;
    Writer out(opt, "fixture-1");
    const std::string test = argv[1];
    Params p;
    p.a = std::stoi(argv[3]);
    p.b = std::stoi(argv[4]);
    Bytes raw;
    const std::string hex = argv[5];
    for (std::size_t i = 0; i < hex.size(); i += 2)
        raw.push_back(std::stoi(hex.substr(i, 2), nullptr, 16));
    Bits sdc(raw, 4);
    Bytes entity = type5(sdc, 4, sdc.Size());
    assert(entity.size() >= 4 && entity == raw);
    assert(type5(sdc, 4, sdc.Size() - 1).empty());
    assert(type5(sdc, -1, sdc.Size()).empty());
    assert(type5(Bits(Bytes(6)), 1, INT_MIN).empty());
    assert(octets(sdc, INT_MAX, INT_MAX).empty());
    p.index = (raw[1] >> 2) & 3;
    auto& s = p.Service[p.index];
    s.iServiceID = std::stoul(argv[2]);
    s.DataParam = {raw[2] >> 7, raw[1] & 3, (raw[2] >> 6) & 1,
                   (raw[2] >> 4) & 3, raw[3]};
    Decoder d;
    if (test == "known")
        d.type = Decoder::KNOWN;
    if (test == "audio")
        s.eAudDataFlag = ServiceInfo::SF_AUDIO;
    Bytes samples(std::istreambuf_iterator<char>(std::cin), {});
    const std::size_t width = p.a + p.b;
    assert(width > 0 && samples.size() % width == 0);
    Frame frame;
    frame.counts_losses = test != "uncertain";
    frame.from_file = true;
    for (std::size_t i = 0; i < samples.size(); i += width) {
        Bits bits(Bytes(samples.begin() + i, samples.begin() + i + width));
        const auto copy = bits;
        if (test == "gap" && i == width)
            frame.seq += 2;
        if (test == "restart" && i == width) {
            assert(out.end(1));
            frame.seq = 0;
        }
        if (test == "change" && i == width)
            s.strLabel = "Changed";
        if (test == "malformed" && i == width) {
            bits.pop_back();
            assert(!out.observe(d, p, entity, bits, frame));
            bits = copy;
        }
        if (test == "label") {
            s.strLabel = "\xed\xa0\x80";
            assert(!out.observe(d, p, entity, bits, frame));
            continue;
        }
        if (test == "uncertain") {
            frame.freq_hz = 3205000;
            frame.snr_cdb = -120;
            frame.rx_us = 1234567890123456LL;
            frame.robustness = 1;
        }
        if (!out.observe(d, p, entity, bits, frame))
            return 3;
        assert(bits == copy);
        ++frame.seq;
    }
    return out.close() ? 0 : 4;
}
