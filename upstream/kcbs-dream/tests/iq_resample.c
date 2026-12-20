/* SPDX-License-Identifier: GPL-2.0-or-later */
#include <errno.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#ifndef M_PI
#define M_PI 3.14159265358979323846
#endif

static uint16_t get_le16(const uint8_t *p)
{
    return (uint16_t)p[0] | ((uint16_t)p[1] << 8);
}

static uint32_t get_le32(const uint8_t *p)
{
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) |
           ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

static double bessel_i0(double x)
{
    double sum = 1.0;
    double term = 1.0;
    double half_x = 0.5 * x;
    int k;
    for (k = 1; k <= 32; ++k) {
        double y = half_x / (double)k;
        term *= y * y;
        sum += term;
        if (term < 1e-16 * sum) break;
    }
    return sum;
}

static void build_polyphase_taps(double coeff[4][16])
{
    const double beta = 8.0;
    const double denom = bessel_i0(beta);
    const double fc_norm = 5400.0 / 12000.0; /* cutoff relative to 12 kHz input rate */
    const double half_w = 8.0;               /* 16 taps per phase in input sample units */
    int p, j;

    for (p = 0; p < 4; ++p) {
        double sum = 0.0;
        for (j = 0; j < 16; ++j) {
            int r = j - 7; /* -7 .. +8 */
            double d = (double)r - (double)p / 4.0;
            double u = d / half_w;
            double w = 0.0;
            double s;
            if (fabs(u) <= 1.0) {
                double root = sqrt(fmax(0.0, 1.0 - u * u));
                w = bessel_i0(beta * root) / denom;
            }
            if (fabs(d) < 1e-12) {
                s = 2.0 * fc_norm;
            } else {
                double arg = 2.0 * M_PI * fc_norm * d;
                s = sin(arg) / (M_PI * d);
            }
            coeff[p][j] = s * w;
            sum += coeff[p][j];
        }
        for (j = 0; j < 16; ++j) {
            coeff[p][j] /= sum;
        }
    }
}

typedef struct {
    uint16_t format;
    uint16_t channels;
    uint32_t sample_rate;
    uint16_t bits_per_sample;
    uint16_t block_align;
    long data_offset;
    uint32_t data_bytes;
} WavInfo;

static int parse_wav(FILE *f, WavInfo *info)
{
    uint8_t riff[12];
    int got_fmt = 0;
    int got_data = 0;
    memset(info, 0, sizeof *info);

    if (fread(riff, 1, 12, f) != 12) return -1;
    if (memcmp(riff, "RIFF", 4) != 0 || memcmp(riff + 8, "WAVE", 4) != 0) return -1;

    while (!got_data) {
        uint8_t hdr[8];
        uint32_t sz;
        long skip;
        if (fread(hdr, 1, 8, f) != 8) break;
        sz = get_le32(hdr + 4);
        skip = (long)sz + (long)(sz & 1U);
        if (memcmp(hdr, "fmt ", 4) == 0) {
            uint8_t fmt[16];
            if (sz < 16 || fread(fmt, 1, 16, f) != 16) return -1;
            info->format = get_le16(fmt);
            info->channels = get_le16(fmt + 2);
            info->sample_rate = get_le32(fmt + 4);
            info->block_align = get_le16(fmt + 12);
            info->bits_per_sample = get_le16(fmt + 14);
            got_fmt = 1;
            if (skip > 16 && fseek(f, skip - 16, SEEK_CUR) != 0) return -1;
        } else if (memcmp(hdr, "data", 4) == 0) {
            info->data_offset = ftell(f);
            info->data_bytes = sz;
            got_data = 1;
            break;
        } else {
            if (fseek(f, skip, SEEK_CUR) != 0) return -1;
        }
    }
    if (!got_fmt || !got_data) return -1;
    if (info->format != 1 || info->channels != 2 || info->sample_rate != 12000 ||
        info->bits_per_sample != 16 || info->block_align != 4) {
        return -1;
    }
    return 0;
}

static int16_t clamp_i16(double x)
{
    long v = lrint(x);
    if (v < -32768L) v = -32768L;
    if (v > 32767L) v = 32767L;
    return (int16_t)v;
}

int main(int argc, char **argv)
{
    int argi = 1;
    double seconds = -1.0;
    int info_only = 0;
    const char *in_path = NULL;
    const char *out_path = NULL;
    FILE *fi = NULL;
    FILE *fo = NULL;
    WavInfo info;
    size_t n_in_total, n_in;
    int16_t *in_iq = NULL;
    uint8_t *raw_in = NULL;
    uint8_t *raw_out = NULL;
    double coeff[4][16];
    size_t k, clipped = 0;

    while (argi < argc) {
        if (strcmp(argv[argi], "--seconds") == 0) {
            if (argi + 1 >= argc) return 2;
            seconds = atof(argv[argi + 1]);
            argi += 2;
        } else if (strcmp(argv[argi], "--info-only") == 0) {
            info_only = 1;
            argi += 1;
        } else {
            break;
        }
    }
    if (argi >= argc) {
        fprintf(stderr, "Usage: %s [--seconds N] [--info-only] <in.wav> [<out.raw>]\n", argv[0]);
        return 2;
    }
    in_path = argv[argi++];
    if (!info_only) {
        if (argi >= argc) {
            fprintf(stderr, "Missing output path\n");
            return 2;
        }
        out_path = argv[argi++];
    }

    fi = fopen(in_path, "rb");
    if (!fi) {
        fprintf(stderr, "cannot open %s: %s\n", in_path, strerror(errno));
        return 3;
    }
    if (parse_wav(fi, &info) != 0) {
        fprintf(stderr, "unsupported WAV header in %s\n", in_path);
        fclose(fi);
        return 3;
    }
    n_in_total = info.data_bytes / 4U;
    n_in = n_in_total;
    if (seconds > 0.0) {
        size_t cap = (size_t)llround(seconds * (double)info.sample_rate);
        if (cap < n_in) n_in = cap;
    }

    fprintf(stderr,
            "wav=%s rate=%u ch=%u bits=%u data_bytes=%u total_pairs=%zu used_pairs=%zu dur=%.3fs out_pairs=%zu\n",
            in_path, info.sample_rate, info.channels, info.bits_per_sample, info.data_bytes,
            n_in_total, n_in, (double)n_in / (double)info.sample_rate, n_in * 4U);

    if (info_only) {
        fclose(fi);
        return 0;
    }

    raw_in = malloc(n_in * 4U);
    in_iq = malloc(n_in * 2U * sizeof(int16_t));
    raw_out = malloc(n_in * 16U);
    if (!raw_in || !in_iq || !raw_out) {
        fprintf(stderr, "out of memory\n");
        fclose(fi);
        free(raw_in);
        free(in_iq);
        free(raw_out);
        return 3;
    }
    if (fseek(fi, info.data_offset, SEEK_SET) != 0 ||
        fread(raw_in, 4U, n_in, fi) != n_in) {
        fprintf(stderr, "short read on %s\n", in_path);
        fclose(fi);
        free(raw_in);
        free(in_iq);
        free(raw_out);
        return 3;
    }
    fclose(fi);

    for (k = 0; k < n_in * 2U; ++k) {
        uint16_t u = get_le16(raw_in + k * 2U);
        in_iq[k] = (int16_t)((int)(u ^ 32768U) - 32768);
    }
    free(raw_in);
    raw_in = NULL;

    build_polyphase_taps(coeff);

    for (k = 0; k < n_in; ++k) {
        int p;
        for (p = 0; p < 4; ++p) {
            double acc_i = 0.0;
            double acc_q = 0.0;
            int j;
            for (j = 0; j < 16; ++j) {
                long idx = (long)k + (long)(j - 7);
                if (idx >= 0 && (size_t)idx < n_in) {
                    acc_i += coeff[p][j] * (double)in_iq[(size_t)idx * 2U];
                    acc_q += coeff[p][j] * (double)in_iq[(size_t)idx * 2U + 1U];
                }
            }
            if (acc_i < -32768.0 || acc_i > 32767.0) clipped++;
            if (acc_q < -32768.0 || acc_q > 32767.0) clipped++;
            {
                int16_t si = clamp_i16(acc_i);
                int16_t sq = clamp_i16(acc_q);
                size_t out_idx = (k * 4U + (size_t)p) * 4U;
                uint16_t ui = (uint16_t)si;
                uint16_t uq = (uint16_t)sq;
                raw_out[out_idx + 0U] = (uint8_t)(ui & 0xffU);
                raw_out[out_idx + 1U] = (uint8_t)(ui >> 8U);
                raw_out[out_idx + 2U] = (uint8_t)(uq & 0xffU);
                raw_out[out_idx + 3U] = (uint8_t)(uq >> 8U);
            }
        }
    }

    fo = fopen(out_path, "wb");
    if (!fo || fwrite(raw_out, 16U, n_in, fo) != n_in) {
        fprintf(stderr, "write error on %s\n", out_path);
        if (fo) fclose(fo);
        free(in_iq);
        free(raw_out);
        return 4;
    }
    fclose(fo);
    fprintf(stderr, "wrote=%s pairs=%zu clipped=%zu\n", out_path, n_in * 4U, clipped);
    free(in_iq);
    free(raw_out);
    return 0;
}
