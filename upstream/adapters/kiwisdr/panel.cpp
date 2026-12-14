// SPDX-License-Identifier: GPL-2.0-or-later
// Simulated service row for check.py. Input is decimal, one row per line.
#include "notice.hpp"
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

int main()
{
    std::string line;
    while (std::getline(std::cin, line)) {
        std::istringstream fields(line);
        kiwi_notice::Service s = {};
        if (!(fields >> s.data >> s.id >> s.short_id >> s.stream_id
                     >> s.part_a >> s.part_b))
            return 2;
        std::vector<uint8_t> bytes;
        unsigned octet;
        while (fields >> octet) {
            if (octet > 255) return 2;
            bytes.push_back(static_cast<uint8_t>(octet));
        }
        if (!fields.eof()) return 2;
        s.type5 = bytes.empty() ? nullptr : bytes.data();
        s.size = bytes.size();
        const char *message = kiwi_notice::notice(s);
        std::cout << std::hex << std::uppercase << s.id << " "
                  << (message ? message : "-") << '\n';
    }
    return std::cin.bad() || !std::cout;
}
