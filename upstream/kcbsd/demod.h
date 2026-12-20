/* SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef KCBS_DEMOD_H
#define KCBS_DEMOD_H

#include "kcbs.h"
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef struct KcbsDemod KcbsDemod;

typedef struct {
    uint32_t id;
    char label[256];
    bool is_audio;
    double bitrate_kbps;
} KcbsDemodService;

typedef struct {
    bool has_signal;
    bool drm_time_valid;
    int year;
    int month;
    int day;
    int hour;
    int min;
    int64_t drm_timestamp;
    bool has_local_offset;
    int offset_min;
    int status_io;
    int status_time;
    int status_frame;
    int status_fac;
    int status_sdc;
    double if_level_db;
    double snr_db;
    bool has_wmer;
    bool has_mer;
    bool has_doppler;
    bool has_delay;
    double wmer_db;
    double mer_db;
    double doppler_hz;
    double delay_min_ms;
    double delay_max_ms;
    double dc_offset_hz;
    double sample_offset_hz;
    int64_t sample_offset_ppm;
    int robustness;
    int bandwidth;
    double bandwidth_khz;
    int interleaver;
    int sdc_qam;
    int msc_qam;
    int protection_a;
    int protection_b;
    int audio_services;
    int data_services;
    size_t nservices;
    KcbsDemodService services[4];
} KcbsDemodStatus;

typedef struct {
    void (*on_msc)(void *ud, const kcbs_meta *meta, const uint8_t *bytes, size_t len);
    void (*on_sync_loss)(void *ud);
    void (*on_service)(void *ud, bool matched, uint32_t service_id, const char *label);
} KcbsDemodCallbacks;

const char *kcbs_demod_version(void);
KcbsDemod *kcbs_demod_open(const KcbsDemodCallbacks *cb, void *ud);
int kcbs_demod_push_iq(KcbsDemod *d, const int16_t *iq_pairs, size_t n_pairs, int64_t rx_time_us);
void kcbs_demod_flush(KcbsDemod *d);
void kcbs_demod_get_status(const KcbsDemod *d, KcbsDemodStatus *out);
void kcbs_demod_close(KcbsDemod *d);

#ifdef __cplusplus
}
#endif

#endif
