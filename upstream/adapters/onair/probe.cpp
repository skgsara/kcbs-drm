// SPDX-License-Identifier: GPL-3.0-or-later
// Simulated snapshots for onair.hpp. No host headers or demodulator.
#include "onair.hpp"

#include <array>
#include <cassert>
#include <iostream>

using namespace onair_export;

struct Service {
    int shortId = 0;
    bool data = true;
    uint32_t id = 0xA00002;
};
struct Signalling {
    struct App {
        Bytes appData{0, 0};
        int domain = 1, packetLen = 179, streamId = 1, packetId = 0, shortId = 0;
        bool present = true, packet = true, dataUnit = true;
    };
    std::array<App, 4> app;
    struct {
        struct Split { int lenA = 0, lenB = 728; };
        std::array<Split, 4> stream;
        int nStreams = 2;
        bool present = true;
    } mux;
};

static void detect() {
    Service fac;
    Signalling sd;
    size_t n;
    auto& parts = sd.mux.stream[1];
    std::cin >> fac.id >> fac.shortId;
    auto& a = sd.app.at(fac.shortId);
    a.shortId = fac.shortId;
    std::cin >> a.packet >> a.dataUnit >> a.packetId >> a.domain >> a.packetLen
             >> parts.lenA >> parts.lenB >> n;
    a.appData.resize(n);
    for (auto& byte : a.appData) {
        int value;
        std::cin >> value;
        byte = static_cast<uint8_t>(value);
    }
    assert(std::cin);
    // A missing output sink must still allow recognition.
    const Frame empty{1, parts.lenA, {}};
    const auto result = Tap{}.on_logical(fac, sd, "", empty);
    assert(result == Result::notice || result == Result::ordinary);
    std::cout << (result == Result::notice);
}

int main(int argc, char** argv) {
    assert(argc == 2);
    const std::string_view mode(argv[1]);
    if (mode == "detect") {
        detect();
        return 0;
    }
    std::array<uint8_t, 3 * KCBS_RECORD_BYTES> raw;
    std::cin.read(reinterpret_cast<char*>(raw.data()), raw.size());
    assert(std::cin);
    const auto original = raw;
    Service fac;
    Signalling sd;
    auto send = [](View bytes) {
        return bool(std::cout.write(reinterpret_cast<const char*>(bytes.data()), bytes.size()));
    };
    Tap tap("onair:fixture", send, 3205000);
    auto frame = [&](unsigned pos) {
        return Frame{1, 0, View(raw).subspan(pos * KCBS_RECORD_BYTES, KCBS_RECORD_BYTES)};
    };
    const char* label = mode == "callbacks" ? "시험" : "Test";
    auto push = [&](Frame f) { return tap.on_logical(fac, sd, label, f); };

    if (mode == "ordinary") {
        assert(Tap{}.on_logical(fac, sd, "Test", frame(0)) == Result::notice);
        auto reject = [&]() { assert(push(frame(0)) == Result::ordinary); };
        fac.data = false;
        reject();
        fac.data = true;
        auto& a = sd.app[0];
        a.domain = 0;
        reject();
        a.domain = 257;  // Truncating to a byte would match.
        reject();
        a.domain = 1;
        a.appData[0] = 0x80;  // A masked user application number would match.
        reject();
        a.appData[0] = 0;
        a.streamId = 0;
        reject();
        a.streamId = 1;
        sd.mux.present = false;
        reject();
        sd.mux.present = true;
        sd.mux.nStreams = 5;
        reject();
        sd.mux.nStreams = 2;
        a.present = false;
        reject();
        a.present = true;
        fac.shortId = -1;
        reject();
        fac.shortId = 0;
        assert(push({-1, 0, {}}) == Result::ordinary);
        assert(push({1, 0, {}}) == Result::malformed);
        assert(push({1, 5, frame(0).bytes}) == Result::malformed);
        for (const auto* bad : {"\xc0\x80", "\xe0\x80\x80", "\xed\xa0\x80",
                                "\xf4\x90\x80\x80", "\xf0\x9f", "\x80"})
            assert(tap.on_logical(fac, sd, bad, frame(0)) == Result::malformed);
    } else if (mode == "failure") {
        int calls = 0;
        Tap broken("test", [&](View) { return ++calls != 3; });
        assert(broken.on_logical(fac, sd, "", frame(0)) == Result::failed);
        assert(broken.on_logical(fac, sd, "", frame(1)) == Result::failed);
        assert(!broken.finish() && calls == 3);
        Tap throws("test", [](View) -> bool { throw std::runtime_error("write"); });
        assert(throws.on_logical(fac, sd, "", frame(0)) == Result::failed);
        try {
            Tap large(std::string(256, 'a'), send);
            assert(false);
        } catch (const std::invalid_argument&) {}
        try {
            Tap bad("bad\"name", send);
            assert(false);
        } catch (const std::invalid_argument&) {}
    } else if (mode == "indexed") {
        // A synthetic fixture with known frame positions, unlike telemetry.
        for (unsigned i = 0; i < 3; ++i) {
            Frame f = frame(i);
            f.frame_number = i;
            f.rx_time_us = 123456789 + 400000 * i;
            assert(push(f) == Result::written);
        }
    } else if (mode == "callbacks") {
        sd.mux.stream[1] = {100, 628};
        sd.app[0].appData.push_back(255);
        for (unsigned i = 0; i < 3; ++i) {
            Frame f = frame(i);
            f.len_a = 100;
            assert(push(f) == Result::written);
        }
    } else if (mode == "gap") {
        assert(push(frame(0)) == Result::written);
        assert(push({1, 0, frame(1).bytes.first(727)}) == Result::malformed);
        assert(push(frame(2)) == Result::written);
    } else if (mode == "restart") {
        assert(push(frame(0)) == Result::written);
        assert(tap.finish(KCBX_END_DISCONNECT));
        assert(push(frame(1)) == Result::written);
        fac.id = 0x123456;
        assert(push(frame(2)) == Result::written);
        sd.app[0].domain = 0;
        assert(push(frame(0)) == Result::ordinary);
    } else {
        return 2;
    }
    assert(tap.finish());
    assert(raw == original);
}
