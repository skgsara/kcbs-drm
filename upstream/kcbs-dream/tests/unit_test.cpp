/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "kcbs.h"
#include "sdc_parser.hpp"

#include <cctype>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iostream>
#include <map>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace {

std::string read_file(const std::string &path)
{
    std::ifstream f(path.c_str(), std::ios::binary);
    if (!f) throw std::runtime_error("cannot open " + path);
    std::ostringstream ss;
    ss << f.rdbuf();
    return ss.str();
}

struct JsonVal {
    enum Kind { J_NULL, J_BOOL, J_NUM, J_STR, J_ARR, J_OBJ };
    Kind kind;
    bool b;
    long long num;
    std::string str;
    std::vector<JsonVal> arr;
    std::map<std::string, JsonVal> obj;
    JsonVal() : kind(J_NULL), b(false), num(0) {}
};

class JsonParser {
public:
    explicit JsonParser(const std::string &src) : s_(src), p_(0) {}

    JsonVal parse()
    {
        skip_ws();
        JsonVal v = parse_val();
        skip_ws();
        if (p_ != s_.size()) throw std::runtime_error("trailing JSON bytes");
        return v;
    }

private:
    void skip_ws()
    {
        while (p_ < s_.size() && std::isspace((unsigned char)s_[p_])) ++p_;
    }

    char peek() const
    {
        if (p_ >= s_.size()) throw std::runtime_error("unexpected EOF in JSON");
        return s_[p_];
    }

    std::string parse_str()
    {
        if (peek() != '"') throw std::runtime_error("expected '\"'");
        ++p_;
        std::string out;
        while (p_ < s_.size()) {
            char c = s_[p_++];
            if (c == '"') return out;
            if (c == '\\') {
                if (p_ >= s_.size()) throw std::runtime_error("bad escape");
                char e = s_[p_++];
                if (e == '"' || e == '\\' || e == '/') out.push_back(e);
                else if (e == 'b') out.push_back('\b');
                else if (e == 'f') out.push_back('\f');
                else if (e == 'n') out.push_back('\n');
                else if (e == 'r') out.push_back('\r');
                else if (e == 't') out.push_back('\t');
                else throw std::runtime_error("unsupported escape");
            } else {
                out.push_back(c);
            }
        }
        throw std::runtime_error("unterminated string");
    }

    JsonVal parse_val()
    {
        skip_ws();
        char c = peek();
        JsonVal v;
        if (c == '{') {
            v.kind = JsonVal::J_OBJ;
            ++p_;
            skip_ws();
            if (peek() == '}') {
                ++p_;
                return v;
            }
            while (true) {
                skip_ws();
                std::string k = parse_str();
                skip_ws();
                if (peek() != ':') throw std::runtime_error("expected ':'");
                ++p_;
                v.obj[k] = parse_val();
                skip_ws();
                if (peek() == ',') {
                    ++p_;
                    continue;
                }
                if (peek() == '}') {
                    ++p_;
                    return v;
                }
                throw std::runtime_error("expected ',' or '}'");
            }
        }
        if (c == '[') {
            v.kind = JsonVal::J_ARR;
            ++p_;
            skip_ws();
            if (peek() == ']') {
                ++p_;
                return v;
            }
            while (true) {
                v.arr.push_back(parse_val());
                skip_ws();
                if (peek() == ',') {
                    ++p_;
                    continue;
                }
                if (peek() == ']') {
                    ++p_;
                    return v;
                }
                throw std::runtime_error("expected ',' or ']'");
            }
        }
        if (c == '"') {
            v.kind = JsonVal::J_STR;
            v.str = parse_str();
            return v;
        }
        if (s_.compare(p_, 4, "true") == 0) {
            v.kind = JsonVal::J_BOOL;
            v.b = true;
            p_ += 4;
            return v;
        }
        if (s_.compare(p_, 5, "false") == 0) {
            v.kind = JsonVal::J_BOOL;
            v.b = false;
            p_ += 5;
            return v;
        }
        if (s_.compare(p_, 4, "null") == 0) {
            v.kind = JsonVal::J_NULL;
            p_ += 4;
            return v;
        }
        size_t start = p_;
        if (c == '-') ++p_;
        while (p_ < s_.size() && std::isdigit((unsigned char)s_[p_])) ++p_;
        if (p_ == start) throw std::runtime_error("bad JSON value");
        v.kind = JsonVal::J_NUM;
        v.num = std::strtoll(s_.substr(start, p_ - start).c_str(), NULL, 10);
        return v;
    }

    const std::string &s_;
    size_t p_;
};

std::vector<uint8_t> decode_hex(const std::string &hex)
{
    if (hex.size() % 2 != 0) throw std::runtime_error("odd hex length");
    std::vector<uint8_t> out(hex.size() / 2);
    for (size_t i = 0; i < out.size(); ++i) {
        char buf[3] = {hex[2 * i], hex[2 * i + 1], '\0'};
        char *end = NULL;
        unsigned long val = std::strtoul(buf, &end, 16);
        if (end != buf + 2) throw std::runtime_error("bad hex byte");
        out[i] = (uint8_t)val;
    }
    return out;
}

void push_bits(std::vector<uint8_t> &bits, uint32_t value, size_t width)
{
    for (size_t i = 0; i < width; ++i) {
        size_t shift = width - 1U - i;
        bits.push_back((uint8_t)((value >> shift) & 1U));
    }
}

void append_entity_type0(std::vector<uint8_t> &bits,
                         uint8_t version_flag,
                         uint8_t prot_a,
                         uint8_t prot_b,
                         const std::vector<std::pair<uint32_t, uint32_t> > &streams)
{
    uint32_t len_body = (uint32_t)(streams.size() * 3U);
    push_bits(bits, len_body, 7);
    push_bits(bits, version_flag & 1U, 1);
    push_bits(bits, 0U, 4);
    push_bits(bits, prot_a & 3U, 2);
    push_bits(bits, prot_b & 3U, 2);
    for (size_t i = 0; i < streams.size(); ++i) {
        push_bits(bits, streams[i].first & 0xfffU, 12);
        push_bits(bits, streams[i].second & 0xfffU, 12);
    }
}

void append_entity_type5(std::vector<uint8_t> &bits,
                         uint8_t version_flag,
                         uint8_t short_id,
                         uint8_t stream_id,
                         uint8_t packet_mode,
                         uint8_t data_unit_ind,
                         uint8_t packet_id,
                         uint8_t enhancement_flag,
                         uint8_t app_domain,
                         uint32_t packet_len,
                         const std::vector<uint8_t> &app_data)
{
    if (packet_mode == 0) {
        push_bits(bits, 1U, 7);
        push_bits(bits, version_flag & 1U, 1);
        push_bits(bits, 5U, 4);
        push_bits(bits, short_id & 3U, 2);
        push_bits(bits, stream_id & 3U, 2);
        push_bits(bits, 0U, 1);
        push_bits(bits, 0U, 7);
        return;
    }
    uint32_t len_body = (uint32_t)(2U + app_data.size());
    push_bits(bits, len_body, 7);
    push_bits(bits, version_flag & 1U, 1);
    push_bits(bits, 5U, 4);
    push_bits(bits, short_id & 3U, 2);
    push_bits(bits, stream_id & 3U, 2);
    push_bits(bits, 1U, 1);
    push_bits(bits, data_unit_ind & 1U, 1);
    push_bits(bits, packet_id & 3U, 2);
    push_bits(bits, enhancement_flag & 1U, 1);
    push_bits(bits, app_domain & 7U, 3);
    push_bits(bits, packet_len & 0xffU, 8);
    for (size_t i = 0; i < app_data.size(); ++i) {
        push_bits(bits, app_data[i], 8);
    }
}

void finish_sdc_bits(std::vector<uint8_t> &bits)
{
    while ((bits.size() - 4U) % 8U != 0U) {
        bits.push_back(0U);
    }
    for (int i = 0; i < 16; ++i) bits.push_back(0U);
}

#define CHECK(cond) do { \
    if (!(cond)) { \
        std::fprintf(stderr, "FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond); \
        std::exit(1); \
    } \
} while (0)

void test_detect_vectors(const std::string &vectors_dir)
{
    JsonVal idx = JsonParser(read_file(vectors_dir + "/detect/INDEX.json")).parse();
    const std::vector<JsonVal> &entries = idx.obj["vectors"].arr;
    CHECK(entries.size() == 14U);

    bool saw_d02 = false;
    bool saw_d12 = false;

    for (size_t i = 0; i < entries.size(); ++i) {
        const std::string id = entries[i].obj.at("id").str;
        JsonVal vec = JsonParser(read_file(vectors_dir + "/detect/" + id + ".json")).parse();
        const JsonVal &inp = vec.obj.at("input");
        bool expected = vec.obj.at("expected").obj.at("kcbs2").b;

        uint32_t service_id = (uint32_t)inp.obj.at("service_id").num;
        uint8_t short_id = (uint8_t)inp.obj.at("short_id").num;
        uint8_t packet_mode = (uint8_t)inp.obj.at("packet_mode").num;
        uint8_t dui = (uint8_t)inp.obj.at("data_unit_indicator").num;
        uint8_t packet_id = (uint8_t)inp.obj.at("packet_id").num;
        uint8_t app_domain = (uint8_t)inp.obj.at("app_domain").num;
        uint32_t packet_len = (uint32_t)inp.obj.at("packet_len").num;
        uint32_t sla = (uint32_t)inp.obj.at("stream_len_a").num;
        uint32_t slb = (uint32_t)inp.obj.at("stream_len_b").num;
        std::vector<uint8_t> app_data = decode_hex(inp.obj.at("app_data").str);

        std::vector<uint8_t> bits;
        push_bits(bits, 0U, 4);
        std::vector<std::pair<uint32_t, uint32_t> > streams;
        streams.push_back(std::make_pair(sla, slb));
        append_entity_type0(bits, 0U, 0U, 1U, streams);
        append_entity_type5(bits, 0U, short_id, 0U, packet_mode, dui, packet_id,
                            0U, app_domain, packet_len, app_data);
        finish_sdc_bits(bits);

        KcbsRawSdcBlock blk;
        kcbs_parse_raw_sdc_bits(bits.data(), bits.size(), false, &blk);
        CHECK(blk.type0.valid);
        CHECK(blk.type0.stream_valid[0]);
        CHECK(blk.type0.stream_len_a[0] == sla);
        CHECK(blk.type0.stream_len_b[0] == slb);
        CHECK(blk.type5[short_id].valid);

        kcbs_sdc_info info;
        std::memset(&info, 0, sizeof info);
        info.struct_size = sizeof info;
        info.service_id = service_id;
        info.short_id = blk.type5[short_id].short_id;
        info.packet_mode = blk.type5[short_id].packet_mode;
        info.data_unit_indicator = blk.type5[short_id].data_unit_indicator;
        info.packet_id = blk.type5[short_id].packet_id;
        info.app_domain = blk.type5[short_id].app_domain;
        info.packet_len = blk.type5[short_id].packet_len;
        info.stream_len_a = blk.type0.stream_len_a[blk.type5[short_id].stream_id];
        info.stream_len_b = blk.type0.stream_len_b[blk.type5[short_id].stream_id];
        info.app_data = blk.type5[short_id].app_data.empty()
                            ? NULL : blk.type5[short_id].app_data.data();
        info.app_data_len = blk.type5[short_id].app_data.size();

        int got = kcbs_is_kcbs2(&info);
        CHECK(got == (expected ? 1 : 0));

        if (id == "D12-other-service-id") {
            CHECK(service_id == 0x123456U && got == 1);
            saw_d12 = true;
        }
        if (id == "D02-domain-0") {
            CHECK(service_id == 0xA00002U && app_domain == 0U && got == 0);
            saw_d02 = true;
        }
    }
    CHECK(saw_d02 && saw_d12);
    std::printf("PASS detect D01..D14 via raw SDC parser (14/14, D12=1, D02=0)\n");
}

void test_sdc_parser_edges()
{
    KcbsRawSdcBlock blk;

    /* 1. Null / short blocks */
    kcbs_parse_raw_sdc_bits(NULL, 100U, false, &blk);
    CHECK(!blk.type0.valid);
    uint8_t tiny[19] = {0};
    kcbs_parse_raw_sdc_bits(tiny, sizeof tiny, false, &blk);
    CHECK(!blk.type0.valid);

    /* 2. enhancement_flag = 1 stripped from app_domain, version_flag = 1 skipped,
     *    multi-service multiplex (service 1 matches on stream 2), len_body = 0 terminator */
    std::vector<uint8_t> bits;
    push_bits(bits, 3U, 4); /* afs_index = 3 */

    /* version_flag = 1 type0 should be ignored */
    std::vector<std::pair<uint32_t, uint32_t> > bogus_streams;
    bogus_streams.push_back(std::make_pair(123U, 456U));
    append_entity_type0(bits, 1U, 0U, 0U, bogus_streams);

    /* version_flag = 1 type5 should be ignored */
    std::vector<uint8_t> app_good(2, 0U);
    append_entity_type5(bits, 1U, 0U, 0U, 1U, 1U, 0U, 0U, 1U, 179U, app_good);

    /* real version_flag = 0 type0 with 3 streams (stream 2 has 728 bytes) */
    std::vector<std::pair<uint32_t, uint32_t> > multi_streams;
    multi_streams.push_back(std::make_pair(111U, 222U));
    multi_streams.push_back(std::make_pair(0U, 500U));
    multi_streams.push_back(std::make_pair(100U, 628U));
    append_entity_type0(bits, 0U, 1U, 2U, multi_streams);

    /* stream 1: other data service */
    std::vector<uint8_t> app_other(2, 0x11U);
    append_entity_type5(bits, 0U, 0U, 1U, 1U, 1U, 0U, 0U, 1U, 179U, app_other);

    /* short_id 1 -> stream 2 with enhancement_flag = 1, app_domain = 1 */
    append_entity_type5(bits, 0U, 1U, 2U, 1U, 1U, 0U, 1U, 1U, 179U, app_good);

    /* len_body == 0 terminator, then garbage entity that must be ignored */
    push_bits(bits, 0U, 7);
    push_bits(bits, 0U, 1);
    push_bits(bits, 5U, 4);
    append_entity_type5(bits, 0U, 2U, 0U, 1U, 1U, 0U, 0U, 1U, 179U, app_good);
    finish_sdc_bits(bits);

    kcbs_parse_raw_sdc_bits(bits.data(), bits.size(), false, &blk);
    CHECK(blk.afs_index == 3U);
    CHECK(blk.type0.valid);
    CHECK(blk.type0.protection_a == 1U && blk.type0.protection_b == 2U);
    CHECK(blk.type0.stream_valid[0] && blk.type0.stream_len_a[0] == 111U);
    CHECK(blk.type0.stream_valid[2] && blk.type0.stream_len_a[2] == 100U && blk.type0.stream_len_b[2] == 628U);
    CHECK(blk.type5[0].valid && blk.type5[0].app_data[0] == 0x11U);
    CHECK(blk.type5[1].valid);
    CHECK(blk.type5[1].enhancement_flag == 1U);
    CHECK(blk.type5[1].app_domain == 1U);
    CHECK(blk.type5[1].stream_id == 2U);
    CHECK(!blk.type5[2].valid);

    kcbs_sdc_info info;
    std::memset(&info, 0, sizeof info);
    info.struct_size = sizeof info;
    info.service_id = 0xA00002U;
    info.short_id = blk.type5[1].short_id;
    info.packet_mode = blk.type5[1].packet_mode;
    info.data_unit_indicator = blk.type5[1].data_unit_indicator;
    info.packet_id = blk.type5[1].packet_id;
    info.app_domain = blk.type5[1].app_domain;
    info.packet_len = blk.type5[1].packet_len;
    info.stream_len_a = blk.type0.stream_len_a[blk.type5[1].stream_id];
    info.stream_len_b = blk.type0.stream_len_b[blk.type5[1].stream_id];
    info.app_data = blk.type5[1].app_data.data();
    info.app_data_len = blk.type5[1].app_data.size();
    CHECK(kcbs_is_kcbs2(&info) == 1);

    /* 3. Hierarchical stream 0 forces stream_len_a[0] = 0 */
    kcbs_parse_raw_sdc_bits(bits.data(), bits.size(), true, &blk);
    CHECK(blk.type0.valid);
    CHECK(blk.type0.stream_len_a[0] == 0U);
    CHECK(blk.type0.stream_len_b[0] == 222U);

    /* 4. Overflow len_body truncates cleanly */
    std::vector<uint8_t> ov;
    push_bits(ov, 0U, 4);
    push_bits(ov, 60U, 7); /* len_body exceeds remaining bits */
    push_bits(ov, 0U, 1);
    push_bits(ov, 5U, 4);
    push_bits(ov, 0U, 16);
    finish_sdc_bits(ov);
    kcbs_parse_raw_sdc_bits(ov.data(), ov.size(), false, &blk);
    CHECK(!blk.type0.valid && !blk.type5[0].valid);

    std::printf("PASS sdc_parser edge cases\n");
}

void test_seq_flags_and_sync_loss(const std::string &vectors_dir)
{
    JsonVal s01 = JsonParser(read_file(vectors_dir + "/l1/S01-rule-b-intact-group.json")).parse();
    std::vector<uint8_t> raw = decode_hex(s01.obj.at("sources").arr[0].obj.at("hex").str);
    std::vector<std::vector<uint8_t> > recs;
    for (size_t off = 0; off < raw.size();) {
        CHECK(off + 4U <= raw.size());
        size_t rlen = (size_t)raw[off] | ((size_t)raw[off + 1U] << 8) |
                      ((size_t)raw[off + 2U] << 16) | ((size_t)raw[off + 3U] << 24);
        off += 4U;
        CHECK(rlen == 728U && off + rlen <= raw.size());
        recs.push_back(std::vector<uint8_t>(raw.begin() + (std::ptrdiff_t)off,
                                            raw.begin() + (std::ptrdiff_t)(off + rlen)));
        off += rlen;
    }
    CHECK(recs.size() == 3U);
    const uint32_t src_id = kcbs_source_id((const uint8_t *)"kcbs-receiver", 13);

    auto run_case = [&](uint32_t flags, bool end_before_third, kcbs_stats *out_stats) {
        kcbs_config cfg;
        kcbs_config_default(&cfg);
        cfg.finality = KCBS_FINAL_AT_FLUSH;
        cfg.max_held_groups = 0U;
        kcbs_ctx *ctx = NULL;
        CHECK(kcbs_open(&cfg, &ctx) == KCBS_OK);

        for (uint32_t i = 0; i < 3U; ++i) {
            if (i == 2U && end_before_third) {
                CHECK(kcbs_end_source(ctx, src_id) == KCBS_OK);
            }
            kcbs_meta m;
            std::memset(&m, 0, sizeof m);
            m.source_id = src_id;
            m.seq = i;
            m.rx_time_us = 1773690583000000LL + (int64_t)i * 400000LL;
            m.freq_hz = 0;
            m.snr_cdb = 2000;
            m.robustness = 1;
            m.flags = flags;
            CHECK(kcbs_push_msc(ctx, &m, recs[i].data(), recs[i].size()) == KCBS_OK);
        }
        CHECK(kcbs_flush(ctx) == KCBS_OK);
        kcbs_event ev;
        std::memset(&ev, 0, sizeof ev);
        ev.struct_size = sizeof ev;
        int prc;
        while ((prc = kcbs_poll(ctx, &ev)) > 0) {}
        CHECK(prc == KCBS_OK);
        std::memset(out_stats, 0, sizeof *out_stats);
        out_stats->struct_size = sizeof *out_stats;
        CHECK(kcbs_get_stats(ctx, out_stats) == KCBS_OK);
        kcbs_close(ctx);
    };

    kcbs_stats st_ok, st_flag2, st_loss;
    run_case(0U, false, &st_ok);
    CHECK(st_ok.records_read == 3U);
    CHECK(st_ok.records_assigned == 3U);
    CHECK(st_ok.baseline_groups == 1U);
    CHECK(st_ok.complete_groups == 1U);
    CHECK(st_ok.units == 3U);

    run_case(KCBS_META_SEQ_NOT_FRAME_ACCURATE, false, &st_flag2);
    CHECK(st_flag2.records_read == 3U);
    CHECK(st_flag2.records_assigned == 1U);
    CHECK(st_flag2.baseline_groups == 0U);
    CHECK(st_flag2.complete_groups == 0U);
    CHECK(st_flag2.units == 1U);

    run_case(0U, true, &st_loss);
    CHECK(st_loss.records_read == 3U);
    CHECK(st_loss.records_assigned == 1U);
    CHECK(st_loss.baseline_groups == 0U);
    CHECK(st_loss.complete_groups == 0U);
    CHECK(st_loss.units == 1U);

    std::printf("PASS flags=0 rule-B vs bit-2 disable vs sync-loss window break\n");
}

} // namespace

int main(int argc, char **argv)
{
    if (argc < 2) {
        std::fprintf(stderr, "Usage: %s <upstream/vectors>\n", argv[0]);
        return 2;
    }
    const std::string vectors_dir = argv[1];
    test_detect_vectors(vectors_dir);
    test_sdc_parser_edges();
    test_seq_flags_and_sync_loss(vectors_dir);
    return 0;
}
