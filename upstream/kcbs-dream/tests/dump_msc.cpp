/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "demod.h"

#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>

namespace {

struct DumpCtx {
    FILE *msc_out;
    FILE *log_out;
    size_t records;
    size_t sync_losses;
    bool matched;
    uint32_t service_id;
};

void write_le32(uint8_t out[4], uint32_t v)
{
    out[0] = (uint8_t)(v & 0xffU);
    out[1] = (uint8_t)((v >> 8U) & 0xffU);
    out[2] = (uint8_t)((v >> 16U) & 0xffU);
    out[3] = (uint8_t)((v >> 24U) & 0xffU);
}

int16_t decode_le16(const uint8_t *p)
{
    uint16_t u = (uint16_t)p[0] | ((uint16_t)p[1] << 8U);
    return (int16_t)((int)(u ^ 32768U) - 32768);
}

void on_msc_cb(void *ud, const kcbs_meta *meta, const uint8_t *bytes, size_t len)
{
    DumpCtx *ctx = static_cast<DumpCtx *>(ud);
    uint8_t hdr[4];
    write_le32(hdr, (uint32_t)len);
    if (std::fwrite(hdr, 1, 4, ctx->msc_out) != 4 ||
        std::fwrite(bytes, 1, len, ctx->msc_out) != len) {
        std::fprintf(stderr, "dump_msc: write error\n");
        std::exit(4);
    }
    ctx->records++;
    if (ctx->log_out) {
        std::fprintf(ctx->log_out,
                     "{\"event\":\"msc\",\"index\":%zu,\"seq\":%u,\"len\":%zu,"
                     "\"rx_time_us\":%lld,\"snr_cdb\":%d,\"robustness\":%u,\"flags\":%u}\n",
                     ctx->records - 1U, (unsigned)meta->seq, len,
                     (long long)meta->rx_time_us, (int)meta->snr_cdb,
                     (unsigned)meta->robustness, (unsigned)meta->flags);
    }
}

void on_sync_loss_cb(void *ud)
{
    DumpCtx *ctx = static_cast<DumpCtx *>(ud);
    ctx->sync_losses++;
    if (ctx->log_out) {
        std::fprintf(ctx->log_out, "{\"event\":\"sync_loss\",\"count\":%zu}\n",
                     ctx->sync_losses);
    }
}

void on_service_cb(void *ud, bool matched, uint32_t service_id, const char *label)
{
    DumpCtx *ctx = static_cast<DumpCtx *>(ud);
    ctx->matched = matched;
    ctx->service_id = service_id;
    if (ctx->log_out) {
        std::fprintf(ctx->log_out,
                     "{\"event\":\"service\",\"matched\":%s,\"service_id\":\"%06X\",\"label\":\"",
                     matched ? "true" : "false", (unsigned)service_id);
        if (label) {
            for (const char *p = label; *p; ++p) {
                if (*p == '"' || *p == '\\') {
                    std::fputc('\\', ctx->log_out);
                    std::fputc(*p, ctx->log_out);
                } else if ((unsigned char)*p >= 0x20U) {
                    std::fputc(*p, ctx->log_out);
                }
            }
        }
        std::fprintf(ctx->log_out, "\"}\n");
    }
}

} // namespace

int main(int argc, char **argv)
{
    if (argc < 3 || argc > 4) {
        std::fprintf(stderr, "Usage: %s <iq_48khz_cs16.raw> <out.msc.bin> [<out.log.jsonl>]\n", argv[0]);
        return 2;
    }
    FILE *fi = std::fopen(argv[1], "rb");
    if (!fi) {
        std::fprintf(stderr, "dump_msc: cannot open %s\n", argv[1]);
        return 3;
    }
    FILE *fo = std::fopen(argv[2], "wb");
    if (!fo) {
        std::fclose(fi);
        std::fprintf(stderr, "dump_msc: cannot open %s\n", argv[2]);
        return 4;
    }
    FILE *fl = NULL;
    if (argc == 4) {
        fl = std::fopen(argv[3], "w");
        if (!fl) {
            std::fclose(fi);
            std::fclose(fo);
            std::fprintf(stderr, "dump_msc: cannot open %s\n", argv[3]);
            return 4;
        }
    }

    DumpCtx ctx;
    ctx.msc_out = fo;
    ctx.log_out = fl;
    ctx.records = 0;
    ctx.sync_losses = 0;
    ctx.matched = false;
    ctx.service_id = 0;

    KcbsDemodCallbacks cb;
    cb.on_msc = on_msc_cb;
    cb.on_sync_loss = on_sync_loss_cb;
    cb.on_service = on_service_cb;

    KcbsDemod *d = kcbs_demod_open(&cb, &ctx);
    if (!d) {
        std::fprintf(stderr, "dump_msc: kcbs_demod_open failed\n");
        if (fl) std::fclose(fl);
        std::fclose(fo);
        std::fclose(fi);
        return 5;
    }

    const size_t chunk_pairs = 4800U; /* 100 ms chunks */
    std::vector<uint8_t> raw(chunk_pairs * 4U);
    std::vector<int16_t> pairs(chunk_pairs * 2U);
    int64_t rx_us = 1773690583000000LL;
    size_t total_pairs = 0;

    while (true) {
        size_t got = std::fread(raw.data(), 4U, chunk_pairs, fi);
        if (got == 0U) break;
        for (size_t i = 0; i < got * 2U; ++i) {
            pairs[i] = decode_le16(raw.data() + i * 2U);
        }
        if (kcbs_demod_push_iq(d, pairs.data(), got, rx_us) != 0) {
            std::fprintf(stderr, "dump_msc: kcbs_demod_push_iq failed\n");
            kcbs_demod_close(d);
            if (fl) std::fclose(fl);
            std::fclose(fo);
            std::fclose(fi);
            return 5;
        }
        total_pairs += got;
        rx_us += (int64_t)((got * 1000000ULL) / 48000ULL);
    }

    kcbs_demod_flush(d);

    KcbsDemodStatus st;
    kcbs_demod_get_status(d, &st);
    if (fl) {
        std::fprintf(fl,
                     "{\"event\":\"final_status\",\"has_signal\":%s,\"snr_db\":%.2f,"
                     "\"robustness\":%d,\"bandwidth_khz\":%.1f,\"interleaver\":%d,"
                     "\"msc_qam\":%d,\"nservices\":%zu}\n",
                     st.has_signal ? "true" : "false", st.snr_db, st.robustness,
                     st.bandwidth_khz, st.interleaver, st.msc_qam, st.nservices);
    }
    std::fprintf(stderr,
                 "dump_msc: pairs=%zu records=%zu sync_losses=%zu matched=%s sid=%06X\n",
                 total_pairs, ctx.records, ctx.sync_losses,
                 ctx.matched ? "true" : "false", (unsigned)ctx.service_id);

    kcbs_demod_close(d);
    if (fl) std::fclose(fl);
    std::fclose(fo);
    std::fclose(fi);
    return 0;
}
