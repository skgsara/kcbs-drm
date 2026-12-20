/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "demod.h"
#include "kcbs.h"
#include "sdc_parser.hpp"
#include "DrmReceiver.h"

#include "GlobalDefinitions.h"
#include "Parameter.h"
#include "Version.h"
#include "creceivedata.h"
#include "InputResample.h"
#include "OFDM.h"
#include "MSCMultiplexer.h"
#include "FAC/FAC.h"
#include "SDC/SDC.h"
#include "sync/FreqSyncAcq.h"
#include "sync/TimeSync.h"
#include "sync/SyncUsingPil.h"
#include "chanest/ChannelEstimation.h"
#include "ofdmcellmapping/OFDMCellMapping.h"
#include "interleaver/SymbolInterleaver.h"
#include "mlc/MLC.h"
#include "sound/soundinterface.h"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <limits>
#include <string>
#include <vector>

#define NUM_FAC_FRA_U_ACQ_WITH 10
#define NUM_OFDMSYM_U_ACQ_WITHOUT 150
#define NUM_FAC_DEL_TRACK_SWITCH 2

namespace {

int rx_status_to_int(ETypeRxStatus st)
{
    switch (st) {
    case RX_OK: return 0;
    case CRC_ERROR: return 1;
    case DATA_ERROR: return 2;
    case NOT_PRESENT:
    default:
        return -1;
    }
}

int coding_scheme_to_qam(ECodScheme cs)
{
    switch (cs) {
    case CS_1_SM: return 0;
    case CS_2_SM: return 1;
    case CS_3_SM:
    case CS_3_HMSYM:
    case CS_3_HMMIX:
    default:
        return 2;
    }
}

int64_t civil_utc_seconds(int y, int m, int d, int hh, int mm)
{
    int64_t yr = y - (m <= 2);
    int64_t era = (yr >= 0 ? yr : yr - 399) / 400;
    uint64_t yoe = (uint64_t)(yr - era * 400);
    uint64_t doy = (153U * (uint64_t)(m + (m > 2 ? -3 : 9)) + 2U) / 5U + (uint64_t)(d - 1);
    uint64_t doe = yoe * 365ULL + yoe / 4ULL - yoe / 100ULL + doy;
    int64_t days = era * 146097LL + (int64_t)doe - 719468LL;
    return days * 86400LL + (int64_t)hh * 3600LL + (int64_t)mm * 60LL;
}

class MemorySoundIn final : public CSoundInInterface {
public:
    MemorySoundIn() : read_pos_(0), wanted_shorts_(0), last_rate_(0) {}

    bool Init(int iSampleRate, int iNewBufferSize, bool) override
    {
        const bool changed = (last_rate_ != iSampleRate);
        last_rate_ = iSampleRate;
        wanted_shorts_ = iNewBufferSize > 0 ? (size_t)iNewBufferSize : 0;
        return changed;
    }

    bool Read(CVector<short>& psData, CParameter&) override
    {
        const size_t need = psData.Size() > 0 ? (size_t)psData.Size() : 0;
        if (avail() < need) return true;
        if (need > 0) {
            std::memcpy(&psData[0], fifo_.data() + read_pos_, need * sizeof(short));
            read_pos_ += need;
            compact_if_needed();
        }
        return false;
    }

    void Close() override
    {
        fifo_.clear();
        read_pos_ = 0;
    }

    std::string GetVersion() override { return "MemorySoundIn"; }
    void Enumerate(std::vector<std::string>& n, std::vector<std::string>& d, std::string&) override
    {
        n.clear();
        d.clear();
    }
    std::string GetItemName() override { return "-"; }
    void SetItem(std::string) override {}
    CSoundInInterface* GetItem() override { return this; }

    void push_interleaved(const int16_t* pairs, size_t npairs)
    {
        if (npairs == 0) return;
        fifo_.insert(fifo_.end(), pairs, pairs + npairs * 2);
    }

    size_t avail() const { return fifo_.size() - read_pos_; }
    size_t wanted_shorts() const { return wanted_shorts_; }

private:
    void compact_if_needed()
    {
        if (read_pos_ >= 8192 && read_pos_ * 2 >= fifo_.size()) {
            fifo_.erase(fifo_.begin(), fifo_.begin() + (std::ptrdiff_t)read_pos_);
            read_pos_ = 0;
        }
    }

    std::vector<short> fifo_;
    size_t read_pos_;
    size_t wanted_shorts_;
    int last_rate_;
};

} // namespace

struct KcbsDemod {
    enum ERecState { RS_TRACKING, RS_ACQUISITION };

    CDRMReceiver receiver_bridge;
    KcbsDemodCallbacks cb;
    void* ud;
    MemorySoundIn sound_in;

    CParameter Parameters;
    CReceiveData ReceiveData;
    CInputResample InputResample;
    CFreqSyncAcq FreqSyncAcq;
    CTimeSync TimeSync;
    COFDMDemodulation OFDMDemodulation;
    CSyncUsingPil SyncUsingPil;
    CChannelEstimation ChannelEstimation;
    COFDMCellDemapping OFDMCellDemapping;
    CFACMLCDecoder FACMLCDecoder;
    CFACReceive FACReceive;
    CSDCMLCDecoder SDCMLCDecoder;
    CSDCReceive SDCReceive;
    CSymbDeinterleaver SymbDeinterleaver;
    CMSCMLCDecoder MSCMLCDecoder;
    CMSCDemultiplexer MSCDemultiplexer;

    CCyclicBuffer<_REAL> DemodDataBuf;
    CCyclicBuffer<_REAL> InpResBuf;
    CCyclicBuffer<_COMPLEX> FreqSyncAcqBuf;
    CCyclicBuffer<_COMPLEX> TimeSyncBuf;
    CCyclicBuffer<_COMPLEX> OFDMDemodBuf;
    CCyclicBuffer<_COMPLEX> SyncUsingPilBuf;
    CCyclicBuffer<CEquSig> ChanEstBuf;
    CCyclicBuffer<CEquSig> MSCCarDemapBuf;
    CCyclicBuffer<CEquSig> FACCarDemapBuf;
    CCyclicBuffer<CEquSig> SDCCarDemapBuf;
    CCyclicBuffer<CEquSig> DeintlBuf;
    CSingleBuffer<_BINARY> FACDecBuf;
    CSingleBuffer<_BINARY> SDCDecBuf;
    CSingleBuffer<_BINARY> MSCMLCDecBuf;
    std::vector<CSingleBuffer<_BINARY>> MSCDecBuf;

    ERecState receiver_state;
    int acqu_restart_cnt;
    int acqu_detect_cnt;
    int good_sign_cnt;
    int delayed_track_cnt;

    bool fac_seen;
    bool drm_time_seen;
    KcbsRawSdcType0 sdc_type0;
    KcbsRawSdcType5 sdc_type5[4];

    bool matched;
    int matched_short_id;
    int matched_stream_id;
    uint32_t matched_service_id;
    int matched_stream_len;
    int matched_prot_a;
    int matched_prot_b;
    std::string matched_label;

    bool source_open;
    bool fsync_was_ok;
    bool frame_seq_started;
    uint32_t frame_seq;
    int64_t current_rx_time_us;
    uint32_t kcbs_src_id;
    bool step_reinit_requested;

    KcbsDemod(const KcbsDemodCallbacks* callbacks, void* userdata)
        : cb(*callbacks),
          ud(userdata),
          MSCDecBuf(MAX_NUM_STREAMS),
          receiver_state(RS_ACQUISITION),
          acqu_restart_cnt(0),
          acqu_detect_cnt(0),
          good_sign_cnt(0),
          delayed_track_cnt(NUM_FAC_DEL_TRACK_SWITCH),
          fac_seen(false),
          drm_time_seen(false),
          matched(false),
          matched_short_id(-1),
          matched_stream_id(-1),
          matched_service_id(0),
          matched_stream_len(-1),
          matched_prot_a(-1),
          matched_prot_b(-1),
          source_open(false),
          fsync_was_ok(false),
          frame_seq_started(false),
          frame_seq(0),
          current_rx_time_us(0),
          step_reinit_requested(false)
    {
        static const uint8_t name[] = "kcbs-receiver";
        kcbs_src_id = kcbs_source_id(name, sizeof(name) - 1);
        std::memset(&sdc_type0, 0, sizeof sdc_type0);
        for (size_t i = 0; i < 4; ++i) sdc_type5[i].valid = false;

        receiver_bridge.kcbs_owner = this;
        Parameters.SetReceiver(&receiver_bridge);
        Parameters.eReceiverMode = RM_DRM;
        Parameters.SetNewAudSampleRate(48000);
        Parameters.SetNewSoundcardSigSampleRate(48000);
        Parameters.SetNewSigUpscaleRatio(1);
        Parameters.SetNewSigDownscaleRatio(1);
        Parameters.FetchNewSampleRate();
        Parameters.bMeasurePSDAlways = false;

        ReceiveData.SetSoundInterface(&sound_in);
        ReceiveData.SetFlippedSpectrum(false);
        ReceiveData.SetInChanSel(CS_IQ_POS_ZERO);
        InputResample.SetSyncInput(false);
        TimeSync.SetSyncInput(false);
        SyncUsingPil.SetSyncInput(false);

        ChannelEstimation.SetFreqInt(FWIENER);
        ChannelEstimation.SetTimeInt(TWIENER);
        ChannelEstimation.GetTimeSyncTrack()->SetTiSyncTracType(TSENERGY);
        ChannelEstimation.SetIntCons(false);
        FreqSyncAcq.SetRecFilter(false);
        FreqSyncAcq.SetSearchWindow(-1.0, -1.0);
        MSCMLCDecoder.SetNumIterations(1);
        SDCReceive.SetSDCType(CSDCReceive::SDC_DRM);

        set_in_start_mode();
    }

    ~KcbsDemod()
    {
        ReceiveData.SetSoundInterface(nullptr);
    }

    void InitsForWaveMode()
    {
        if (source_open) {
            end_active_source();
        }
        clear_signalling_cache(false);
        acqu_detect_cnt = 0;
        ReceiveData.SetInitFlag();
        InputResample.SetInitFlag();
        FreqSyncAcq.SetInitFlag();
        TimeSync.SetInitFlag();
        OFDMDemodulation.SetInitFlag();
        SyncUsingPil.SetInitFlag();
        ChannelEstimation.SetInitFlag();
        OFDMCellDemapping.SetInitFlag();
        SymbDeinterleaver.SetInitFlag();
        MSCMLCDecoder.SetInitFlag();
        SDCMLCDecoder.SetInitFlag();
        step_reinit_requested = true;
    }

    void InitsForSpectrumOccup()
    {
        if (source_open) {
            end_active_source();
        }
        clear_signalling_cache(false);
        FreqSyncAcq.SetInitFlag();
        OFDMDemodulation.SetInitFlag();
        SyncUsingPil.SetInitFlag();
        ChannelEstimation.SetInitFlag();
        OFDMCellDemapping.SetInitFlag();
        SymbDeinterleaver.SetInitFlag();
        MSCMLCDecoder.SetInitFlag();
        SDCMLCDecoder.SetInitFlag();
        step_reinit_requested = true;
    }

    void InitsForSDCCodSche()
    {
        SDCMLCDecoder.SetInitFlag();
    }

    void InitsForNoDecBitsSDC()
    {
        /* CSDCReceive consumes SDCDecBuf directly */
    }

    void InitsForInterlDepth()
    {
        if (source_open) {
            end_active_source();
        }
        SymbDeinterleaver.SetInitFlag();
    }

    void InitsForMSCCodSche()
    {
        if (source_open) {
            end_active_source();
        }
        MSCMLCDecoder.SetInitFlag();
        MSCDemultiplexer.SetInitFlag();
    }

    void InitsForMSC()
    {
        if (source_open && matched_stream_id >= 0 &&
            (Parameters.GetStreamLen(matched_stream_id) != matched_stream_len ||
             Parameters.MSCPrLe.iPartA != matched_prot_a ||
             Parameters.MSCPrLe.iPartB != matched_prot_b)) {
            end_active_source();
        }
        MSCMLCDecoder.SetInitFlag();
        InitsForMSCDemux();
    }

    void InitsForMSCDemux()
    {
        if (source_open && matched_stream_id >= 0 &&
            Parameters.GetStreamLen(matched_stream_id) != matched_stream_len) {
            end_active_source();
        }
        MSCDemultiplexer.SetInitFlag();
        InitsForAudParam();
        InitsForDataParam();
    }

    void InitsForAudParam()
    {
        for (size_t i = 0; i < MSCDecBuf.size(); ++i) {
            MSCDecBuf[i].Clear();
        }
        MSCDemultiplexer.SetInitFlag();
        const int a = Parameters.GetCurSelAudioService();
        const int sid = Parameters.GetAudioParam(a).iStreamID;
        Parameters.SetNumAudioDecoderBits(Parameters.GetStreamLen(sid) * SIZEOF__BYTE);
    }

    void InitsForDataParam()
    {
        MSCDemultiplexer.SetInitFlag();
        const int d = Parameters.GetCurSelDataService();
        const int sid = Parameters.GetDataParam(d).iStreamID;
        Parameters.SetNumDataDecoderBits(Parameters.GetStreamLen(sid) * SIZEOF__BYTE);
    }

    void end_active_source()
    {
        if (source_open) {
            source_open = false;
            frame_seq_started = false;
            frame_seq = 0;
            if (cb.on_sync_loss) cb.on_sync_loss(ud);
        }
    }

    void clear_signalling_cache(bool clear_fac)
    {
        if (clear_fac) fac_seen = false;
        drm_time_seen = false;
        std::memset(&sdc_type0, 0, sizeof sdc_type0);
        for (size_t i = 0; i < 4; ++i) {
            sdc_type5[i] = KcbsRawSdcType5();
            sdc_type5[i].valid = false;
        }
        if (matched) {
            matched = false;
            matched_short_id = -1;
            matched_stream_id = -1;
            matched_service_id = 0;
            matched_stream_len = -1;
            matched_prot_a = -1;
            matched_prot_b = -1;
            matched_label.clear();
            if (cb.on_service) cb.on_service(ud, false, 0, nullptr);
        }
    }

    void inits_for_all_modules()
    {
        Parameters.bMeasureDelay = false;
        Parameters.bMeasureDoppler = true;
        Parameters.bMeasureInterference = false;
        Parameters.bMeasurePSD = false;

        for (size_t i = 0; i < MSCDecBuf.size(); ++i) {
            MSCDecBuf[i].Clear();
        }
        ReceiveData.SetInitFlag();
        InputResample.SetInitFlag();
        FreqSyncAcq.SetInitFlag();
        TimeSync.SetInitFlag();
        OFDMDemodulation.SetInitFlag();
        SyncUsingPil.SetInitFlag();
        ChannelEstimation.SetInitFlag();
        OFDMCellDemapping.SetInitFlag();
        FACMLCDecoder.SetInitFlag();
        SDCMLCDecoder.SetInitFlag();
        SymbDeinterleaver.SetInitFlag();
        MSCMLCDecoder.SetInitFlag();
        MSCDemultiplexer.SetInitFlag();

        DemodDataBuf.Clear();
        InpResBuf.Clear();
        FreqSyncAcqBuf.Clear();
        TimeSyncBuf.Clear();
        OFDMDemodBuf.Clear();
        SyncUsingPilBuf.Clear();
        ChanEstBuf.Clear();
        MSCCarDemapBuf.Clear();
        FACCarDemapBuf.Clear();
        SDCCarDemapBuf.Clear();
        DeintlBuf.Clear();
        FACDecBuf.Clear();
        SDCDecBuf.Clear();
        MSCMLCDecBuf.Clear();

        Parameters.iFrameIDReceiv = NUM_FRAMES_IN_SUPERFRAME - 1;
    }

    void set_in_start_mode()
    {
        fsync_was_ok = false;
        end_active_source();
        clear_signalling_cache(true);

        Parameters.InitCellMapTable(RM_ROBUSTNESS_MODE_B, SO_3);
        Parameters.SetInterleaverDepth(CParameter::SI_LONG);
        Parameters.SetMSCCodingScheme(CS_3_SM);
        Parameters.SetSDCCodingScheme(CS_2_SM);
        Parameters.ResetServicesStreams();
        Parameters.ResetCurSelAudDatServ();
        Parameters.MSCPrLe.iPartA = 0;
        Parameters.MSCPrLe.iPartB = 1;
        Parameters.MSCPrLe.iHierarch = 0;
        Parameters.iNumAudioService = 0;
        Parameters.iNumDataService = 0;
        Parameters.iFrameIDReceiv = 0;
        Parameters.rResampleOffset = 0.0;
        Parameters.rFreqOffsetAcqui = 0.0;
        Parameters.rFreqOffsetTrack = 0.0;
        Parameters.iTimingOffsTrack = 0;

        inits_for_all_modules();

        FreqSyncAcq.StartAcquisition();
        TimeSync.StartAcquisition();
        ChannelEstimation.GetTimeSyncTrack()->StopTracking();
        ChannelEstimation.StartSaRaOffAcq();
        ChannelEstimation.GetTimeWiener()->StopTracking();
        SyncUsingPil.StartAcquisition();
        SyncUsingPil.StopTrackPil();

        Parameters.eAcquiState = AS_NO_SIGNAL;
        receiver_state = RS_ACQUISITION;
        acqu_restart_cnt = 0;
        acqu_detect_cnt = 0;
        good_sign_cnt = 0;
        delayed_track_cnt = NUM_FAC_DEL_TRACK_SWITCH;

        Parameters.ReceiveStatus.InterfaceI.SetStatus(NOT_PRESENT);
        Parameters.ReceiveStatus.InterfaceO.SetStatus(NOT_PRESENT);
        Parameters.ReceiveStatus.TSync.SetStatus(NOT_PRESENT);
        Parameters.ReceiveStatus.FSync.SetStatus(NOT_PRESENT);
        Parameters.ReceiveStatus.FAC.SetStatus(NOT_PRESENT);
        Parameters.ReceiveStatus.SDC.SetStatus(NOT_PRESENT);
        Parameters.ReceiveStatus.SLAudio.SetStatus(NOT_PRESENT);
        Parameters.ReceiveStatus.LLAudio.SetStatus(NOT_PRESENT);
    }

    void set_in_tracking_mode()
    {
        if (receiver_state == RS_ACQUISITION) {
            TimeSync.StopRMDetAcqu();
            ChannelEstimation.GetTimeWiener()->StartTracking();
            SyncUsingPil.StopAcquisition();
            SyncUsingPil.StartTrackPil();
            receiver_state = RS_TRACKING;
        }
    }

    void set_in_tracking_mode_delayed()
    {
        TimeSync.StopTimingAcqu();
        ChannelEstimation.GetTimeSyncTrack()->StartTracking();
    }

    void evaluate_kcbs_service()
    {
        if (!fac_seen || !sdc_type0.valid) {
            return;
        }
        bool found = false;
        int best_short = -1;
        int best_stream = -1;
        uint32_t best_sid = 0;
        std::string best_label;

        for (int sid = 0; sid < MAX_NUM_SERVICES; ++sid) {
            const CService& svc = Parameters.Service[sid];
            if (!svc.IsActive() || svc.eAudDataFlag != CService::SF_DATA) continue;
            const KcbsRawSdcType5& t5 = sdc_type5[sid];
            if (!t5.valid || t5.stream_id >= 4 || !sdc_type0.stream_valid[t5.stream_id]) continue;

            kcbs_sdc_info info;
            std::memset(&info, 0, sizeof info);
            info.struct_size = sizeof info;
            info.service_id = svc.iServiceID & 0xffffffU;
            info.short_id = (uint8_t)sid;
            info.packet_mode = t5.packet_mode;
            info.data_unit_indicator = t5.data_unit_indicator;
            info.packet_id = t5.packet_id;
            info.app_domain = t5.app_domain;
            info.packet_len = t5.packet_len;
            info.stream_len_a = sdc_type0.stream_len_a[t5.stream_id];
            info.stream_len_b = sdc_type0.stream_len_b[t5.stream_id];
            info.app_data = t5.app_data.empty() ? nullptr : t5.app_data.data();
            info.app_data_len = t5.app_data.size();

            if (kcbs_is_kcbs2(&info) == 1) {
                found = true;
                best_short = sid;
                best_stream = (int)t5.stream_id;
                best_sid = info.service_id;
                best_label = svc.strLabel;
                break;
            }
        }

        if (found) {
            const int new_len = Parameters.GetStreamLen(best_stream);
            const int new_pa = Parameters.MSCPrLe.iPartA;
            const int new_pb = Parameters.MSCPrLe.iPartB;
            if (matched && (matched_stream_id != best_stream || matched_service_id != best_sid ||
                            matched_stream_len != new_len || matched_prot_a != new_pa ||
                            matched_prot_b != new_pb)) {
                end_active_source();
            }
            if (Parameters.GetCurSelDataService() != best_short) {
                Parameters.SetCurSelDataService(best_short);
            }
            const bool notify = (!matched || matched_service_id != best_sid || matched_label != best_label);
            matched = true;
            matched_short_id = best_short;
            matched_stream_id = best_stream;
            matched_service_id = best_sid;
            matched_stream_len = new_len;
            matched_prot_a = new_pa;
            matched_prot_b = new_pb;
            matched_label = best_label;
            if (notify && cb.on_service) {
                cb.on_service(ud, true, matched_service_id, matched_label.c_str());
            }
        } else if (matched) {
            end_active_source();
            matched = false;
            matched_short_id = -1;
            matched_stream_id = -1;
            matched_service_id = 0;
            matched_stream_len = -1;
            matched_prot_a = -1;
            matched_prot_b = -1;
            matched_label.clear();
            if (cb.on_service) cb.on_service(ud, false, 0, nullptr);
        }
    }

    int16_t current_snr_cdb()
    {
        if (Parameters.eAcquiState != AS_WITH_SIGNAL) return INT16_MIN;
        double snr = Parameters.GetSNR();
        if (!std::isfinite(snr)) return INT16_MIN;
        long long cdb = std::llround(snr * 100.0);
        if (cdb < -32767LL) cdb = -32767LL;
        if (cdb > 32767LL) cdb = 32767LL;
        return (int16_t)cdb;
    }

    size_t need_shorts() const
    {
        const size_t sym_blk = Parameters.CellMappingTable.iSymbolBlockSize > 0
                                   ? (size_t)Parameters.CellMappingTable.iSymbolBlockSize
                                   : 1280U;
        return sym_blk * 2U;
    }

    void step_once()
    {
        const size_t need = need_shorts();
        if (sound_in.avail() < need) return;

        ReceiveData.ReadData(Parameters, DemodDataBuf);

        bool progress = true;
        int outer_guard = 0;
        while (progress && outer_guard++ < 64) {
            progress = false;
            step_reinit_requested = false;

            for (int it = 0; it < 64; ++it) {
                const int ib = DemodDataBuf.GetFillLevel();
                const int ob = InpResBuf.GetFillLevel();
                const bool ok = InputResample.ProcessData(Parameters, DemodDataBuf, InpResBuf);
                const bool ch = (DemodDataBuf.GetFillLevel() != ib || InpResBuf.GetFillLevel() != ob);
                if (ch) progress = true;
                if (!ok || !ch) break;
            }
            for (int it = 0; it < 64; ++it) {
                const int ib = InpResBuf.GetFillLevel();
                const int ob = FreqSyncAcqBuf.GetFillLevel();
                const bool ok = FreqSyncAcq.ProcessData(Parameters, InpResBuf, FreqSyncAcqBuf);
                const bool ch = (InpResBuf.GetFillLevel() != ib || FreqSyncAcqBuf.GetFillLevel() != ob);
                if (ch) progress = true;
                if (!ok || !ch) break;
            }
            for (int it = 0; it < 64; ++it) {
                const int ib = FreqSyncAcqBuf.GetFillLevel();
                const int ob = TimeSyncBuf.GetFillLevel();
                const bool ok = TimeSync.ProcessData(Parameters, FreqSyncAcqBuf, TimeSyncBuf);
                const bool ch = (FreqSyncAcqBuf.GetFillLevel() != ib || TimeSyncBuf.GetFillLevel() != ob);
                if (ch) progress = true;
                if (ok && Parameters.eAcquiState == AS_NO_SIGNAL) {
                    acqu_detect_cnt++;
                    if (acqu_detect_cnt > NUM_OFDMSYM_U_ACQ_WITHOUT) {
                        set_in_start_mode();
                        return;
                    }
                }
                if (!ok || !ch) break;
            }
            for (int it = 0; it < 64; ++it) {
                const int ib = TimeSyncBuf.GetFillLevel();
                const int ob = OFDMDemodBuf.GetFillLevel();
                const bool ok = OFDMDemodulation.ProcessData(Parameters, TimeSyncBuf, OFDMDemodBuf);
                const bool ch = (TimeSyncBuf.GetFillLevel() != ib || OFDMDemodBuf.GetFillLevel() != ob);
                if (ch) progress = true;
                if (!ok || !ch) break;
            }
            for (int it = 0; it < 64; ++it) {
                const int ib = OFDMDemodBuf.GetFillLevel();
                const int ob = SyncUsingPilBuf.GetFillLevel();
                const bool ok = SyncUsingPil.ProcessData(Parameters, OFDMDemodBuf, SyncUsingPilBuf);
                const bool ch = (OFDMDemodBuf.GetFillLevel() != ib || SyncUsingPilBuf.GetFillLevel() != ob);
                if (ch) progress = true;
                if (!ok || !ch) break;
            }

            const bool fsync_now_ok = (Parameters.ReceiveStatus.FSync.GetStatus() == RX_OK);
            if (fsync_was_ok && !fsync_now_ok) {
                if (source_open) {
                    end_active_source();
                }
                clear_signalling_cache(true);
            }
            fsync_was_ok = fsync_now_ok;

            for (int it = 0; it < 64; ++it) {
                const int ib = SyncUsingPilBuf.GetFillLevel();
                const int ob = ChanEstBuf.GetFillLevel();
                const bool ok = ChannelEstimation.ProcessData(Parameters, SyncUsingPilBuf, ChanEstBuf);
                const bool ch = (SyncUsingPilBuf.GetFillLevel() != ib || ChanEstBuf.GetFillLevel() != ob);
                if (ch) progress = true;
                if (!ok || !ch) break;
            }
            for (int it = 0; it < 64; ++it) {
                const int ib = ChanEstBuf.GetFillLevel();
                const int ob1 = MSCCarDemapBuf.GetFillLevel();
                const int ob2 = FACCarDemapBuf.GetFillLevel();
                const int ob3 = SDCCarDemapBuf.GetFillLevel();
                OFDMCellDemapping.ProcessData(Parameters, ChanEstBuf,
                                              MSCCarDemapBuf, FACCarDemapBuf, SDCCarDemapBuf);
                const bool ch = (ChanEstBuf.GetFillLevel() != ib ||
                                 MSCCarDemapBuf.GetFillLevel() != ob1 ||
                                 FACCarDemapBuf.GetFillLevel() != ob2 ||
                                 SDCCarDemapBuf.GetFillLevel() != ob3);
                if (ch) progress = true;
                if (!ch) break;
            }

            for (int it = 0; it < 64; ++it) {
                const int ib = FACCarDemapBuf.GetFillLevel();
                const int ob = FACDecBuf.GetFillLevel();
                const bool ok = FACMLCDecoder.ProcessData(Parameters, FACCarDemapBuf, FACDecBuf);
                const bool ch = (FACCarDemapBuf.GetFillLevel() != ib || FACDecBuf.GetFillLevel() != ob);
                if (ch) progress = true;
                if (ok) {
                    if (FACDecBuf.GetFillLevel() < NUM_FAC_BITS_PER_BLOCK) {
                        FACDecBuf.Clear();
                    } else {
                        CVectorEx<_BINARY>* fac_vec = FACDecBuf.Get(NUM_FAC_BITS_PER_BLOCK);
                        const int prev_fid = Parameters.iFrameIDReceiv;
                        const bool had_signal = (Parameters.eAcquiState == AS_WITH_SIGNAL);
                        const bool fac_ok = FACReceive.FACParam(fac_vec, Parameters);
                        FACDecBuf.Clear();
                        Parameters.ReceiveStatus.FAC.SetStatus(fac_ok ? RX_OK : CRC_ERROR);
                        if (!fac_ok) {
                            Parameters.iFrameIDReceiv++;
                            if (Parameters.iFrameIDReceiv >= NUM_FRAMES_IN_SUPERFRAME)
                                Parameters.iFrameIDReceiv = 0;
                            good_sign_cnt = 0;
                            acqu_restart_cnt++;
                            if (had_signal && acqu_restart_cnt > NUM_FAC_FRA_U_ACQ_WITH) {
                                set_in_start_mode();
                                return;
                            }
                        } else {
                            const int expected_fid = (prev_fid + 1) % NUM_FRAMES_IN_SUPERFRAME;
                            if (source_open && Parameters.iFrameIDReceiv != expected_fid) {
                                end_active_source();
                            }
                            fac_seen = true;
                            if (good_sign_cnt > 0) {
                                Parameters.eAcquiState = AS_WITH_SIGNAL;
                                if (delayed_track_cnt > 0) delayed_track_cnt--;
                                else set_in_tracking_mode_delayed();
                            } else {
                                acqu_restart_cnt = 0;
                                acqu_detect_cnt = 0;
                                set_in_tracking_mode();
                                good_sign_cnt++;
                            }
                            evaluate_kcbs_service();
                            if (step_reinit_requested) return;
                        }
                    }
                } else if (FACDecBuf.GetFillLevel() > 0) {
                    FACDecBuf.Clear();
                }
                if (!ok || !ch) break;
            }

            for (int it = 0; it < 64; ++it) {
                const int ib = SDCCarDemapBuf.GetFillLevel();
                const int ob = SDCDecBuf.GetFillLevel();
                const bool ok = SDCMLCDecoder.ProcessData(Parameters, SDCCarDemapBuf, SDCDecBuf);
                const bool ch = (SDCCarDemapBuf.GetFillLevel() != ib || SDCDecBuf.GetFillLevel() != ob);
                if (ch) progress = true;
                if (ok) {
                    const int sdc_bits = Parameters.iNumSDCBitsPerSFrame;
                    if (sdc_bits <= 0 || SDCDecBuf.GetFillLevel() < sdc_bits) {
                        SDCDecBuf.Clear();
                    } else {
                        CVectorEx<_BINARY>* sdc_vec = SDCDecBuf.Get(sdc_bits);
                        std::vector<uint8_t> raw_sdc((size_t)sdc_bits);
                        for (int i = 0; i < sdc_bits; ++i) {
                            raw_sdc[(size_t)i] = (uint8_t)((*sdc_vec)[i] & 1u);
                        }
                        SDCDecBuf.Clear();
                        const CSDCReceive::ERetStatus st = SDCReceive.SDCParam(sdc_vec, Parameters);
                        switch (st) {
                        case CSDCReceive::SR_OK:
                            Parameters.ReceiveStatus.SDC.SetStatus(RX_OK);
                            break;
                        case CSDCReceive::SR_BAD_CRC:
                            Parameters.ReceiveStatus.SDC.SetStatus(CRC_ERROR);
                            break;
                        case CSDCReceive::SR_BAD_DATA:
                            Parameters.ReceiveStatus.SDC.SetStatus(DATA_ERROR);
                            break;
                        }
                        if (st == CSDCReceive::SR_OK) {
                            const ECodScheme cs = Parameters.eMSCCodingScheme;
                            const bool hier = (cs == CS_3_HMSYM || cs == CS_3_HMMIX);
                            KcbsRawSdcBlock blk;
                            kcbs_parse_raw_sdc_bits(raw_sdc.data(), raw_sdc.size(), hier, &blk);
                            if (blk.type0.valid) sdc_type0 = blk.type0;
                            for (size_t s = 0; s < 4; ++s) {
                                if (blk.type5[s].valid) sdc_type5[s] = blk.type5[s];
                            }
                            if (Parameters.iYear >= 1970 && Parameters.iMonth >= 1 && Parameters.iMonth <= 12 &&
                                Parameters.iDay >= 1 && Parameters.iDay <= 31 &&
                                Parameters.iUTCHour >= 0 && Parameters.iUTCHour <= 23 &&
                                Parameters.iUTCMin >= 0 && Parameters.iUTCMin <= 59) {
                                drm_time_seen = true;
                            }
                            evaluate_kcbs_service();
                            if (step_reinit_requested) return;
                        }
                    }
                } else if (SDCDecBuf.GetFillLevel() > 0) {
                    SDCDecBuf.Clear();
                }
                if (!ok || !ch) break;
            }

            for (int it = 0; it < 64; ++it) {
                const int ib = MSCCarDemapBuf.GetFillLevel();
                const int ob = DeintlBuf.GetFillLevel();
                const bool ok = SymbDeinterleaver.ProcessData(Parameters, MSCCarDemapBuf, DeintlBuf);
                const bool ch = (MSCCarDemapBuf.GetFillLevel() != ib || DeintlBuf.GetFillLevel() != ob);
                if (ch) progress = true;
                if (!ok || !ch) break;
            }
            for (int it = 0; it < 64; ++it) {
                const int ib = DeintlBuf.GetFillLevel();
                const int ob = MSCMLCDecBuf.GetFillLevel();
                const bool ok = MSCMLCDecoder.ProcessData(Parameters, DeintlBuf, MSCMLCDecBuf);
                const bool ch = (DeintlBuf.GetFillLevel() != ib || MSCMLCDecBuf.GetFillLevel() != ob);
                if (ch) progress = true;
                if (!ok || !ch) break;
            }
            for (int it = 0; it < 64; ++it) {
                const int ib = MSCMLCDecBuf.GetFillLevel();
                int ob_before = 0;
                for (size_t s = 0; s < MSCDecBuf.size(); ++s) {
                    ob_before += MSCDecBuf[s].GetFillLevel();
                }
                const bool ok = MSCDemultiplexer.ProcessData(Parameters, MSCMLCDecBuf, MSCDecBuf);
                int ob_after = 0;
                for (size_t s = 0; s < MSCDecBuf.size(); ++s) {
                    ob_after += MSCDecBuf[s].GetFillLevel();
                }
                const bool ch = (MSCMLCDecBuf.GetFillLevel() != ib || ob_after != ob_before);
                if (ch) progress = true;
                if (ok) {
                    for (size_t s = 0; s < MSCDecBuf.size(); ++s) {
                        const int nbits = MSCDecBuf[s].GetFillLevel();
                        if (nbits <= 0) continue;
                        CVectorEx<_BINARY>* vec = MSCDecBuf[s].Get(nbits);
                        if (matched && (int)s == matched_stream_id && (nbits % 8) == 0 && cb.on_msc) {
                            const size_t nbytes = (size_t)nbits / 8U;
                            std::vector<uint8_t> bytes(nbytes);
                            for (size_t bi = 0; bi < nbytes; ++bi) {
                                uint8_t v = 0;
                                for (size_t k = 0; k < 8; ++k) {
                                    v = (uint8_t)((v << 1) | ((*vec)[(int)(bi * 8 + k)] & 1u));
                                }
                                bytes[bi] = v;
                            }
                            if (!frame_seq_started) {
                                frame_seq_started = true;
                                frame_seq = 0;
                            }
                            kcbs_meta meta;
                            std::memset(&meta, 0, sizeof meta);
                            meta.source_id = kcbs_src_id;
                            meta.seq = frame_seq;
                            meta.rx_time_us = current_rx_time_us;
                            meta.freq_hz = 0;
                            meta.snr_cdb = current_snr_cdb();
                            const ERobMode wm = Parameters.GetWaveMode();
                            meta.robustness = (wm >= RM_ROBUSTNESS_MODE_A && wm <= RM_ROBUSTNESS_MODE_D)
                                                  ? (uint8_t)wm : 255U;
                            meta.flags = 0;
                            source_open = true;
                            cb.on_msc(ud, &meta, bytes.data(), nbytes);
                        }
                        MSCDecBuf[s].Clear();
                    }
                    if (frame_seq_started) {
                        frame_seq++;
                    }
                } else {
                    for (size_t s = 0; s < MSCDecBuf.size(); ++s) {
                        if (MSCDecBuf[s].GetFillLevel() > 0) MSCDecBuf[s].Clear();
                    }
                }
                if (!ok || !ch) break;
            }
        }
    }

    int push_iq(const int16_t* pairs, size_t npairs, int64_t rx_time_us)
    {
        current_rx_time_us = rx_time_us;
        sound_in.push_interleaved(pairs, npairs);
        while (sound_in.avail() >= need_shorts()) {
            step_once();
        }
        return 0;
    }

    void flush()
    {
        const size_t need = need_shorts();
        if (sound_in.avail() > 0 && sound_in.avail() < need) {
            const size_t rem = need - sound_in.avail();
            const size_t pad_pairs = (rem + 1U) / 2U;
            std::vector<int16_t> zeros(pad_pairs * 2U, 0);
            push_iq(zeros.data(), pad_pairs, current_rx_time_us);
        }
    }

    void get_status(KcbsDemodStatus* out) const
    {
        std::memset(out, 0, sizeof *out);
        CParameter& p = const_cast<CParameter&>(Parameters);

        out->has_signal = (p.GetAcquiState() == AS_WITH_SIGNAL);
        out->status_io = rx_status_to_int(p.ReceiveStatus.InterfaceI.GetStatus());
        out->status_time = rx_status_to_int(p.ReceiveStatus.TSync.GetStatus());
        out->status_frame = rx_status_to_int(p.ReceiveStatus.FSync.GetStatus());
        out->status_fac = rx_status_to_int(p.ReceiveStatus.FAC.GetStatus());
        out->status_sdc = rx_status_to_int(p.ReceiveStatus.SDC.GetStatus());

        const double if_lvl = p.GetIFSignalLevel();
        out->if_level_db = std::isfinite(if_lvl) ? if_lvl : 0.0;

        if (!out->has_signal) {
            out->snr_db = 0.0;
            out->robustness = -1;
            out->bandwidth = -1;
            out->interleaver = -1;
            out->sdc_qam = -1;
            out->msc_qam = -1;
            return;
        }

        const double snr = p.GetSNR();
        out->snr_db = std::isfinite(snr) ? snr : 0.0;

        if (std::isfinite(p.rWMERMSC) && p.rWMERMSC > 0.0) {
            out->has_wmer = true;
            out->wmer_db = p.rWMERMSC;
        }
        if (std::isfinite(p.rMER) && p.rMER > 0.0) {
            out->has_mer = true;
            out->mer_db = p.rMER;
        }
        if (std::isfinite(p.rRdop)) {
            out->has_doppler = true;
            out->doppler_hz = p.rRdop;
        }
        if (std::isfinite(p.rMinDelay) && std::isfinite(p.rMaxDelay) && p.rMaxDelay >= p.rMinDelay) {
            out->has_delay = true;
            out->delay_min_ms = p.rMinDelay;
            out->delay_max_ms = p.rMaxDelay;
        }

        const double dc = p.GetDCFrequency();
        const double sr = (double)p.GetSigSampleRate();
        const double so = p.rResampleOffset;
        out->dc_offset_hz = std::isfinite(dc) ? dc : 0.0;
        out->sample_offset_hz = std::isfinite(so) ? so : 0.0;
        out->sample_offset_ppm = (std::isfinite(so) && sr > 0.0)
                                     ? (int64_t)std::llround(so / sr * 1e6) : 0;

        out->robustness = (int)p.GetWaveMode();
        out->bandwidth = (int)p.GetSpectrumOccup();
        out->bandwidth_khz = p.GetNominalBandwidth() / 1000.0;
        out->interleaver = (p.GetInterleaverDepth() == CParameter::SI_SHORT) ? 0 : 1;
        out->sdc_qam = coding_scheme_to_qam(p.eSDCCodingScheme);
        out->msc_qam = coding_scheme_to_qam(p.eMSCCodingScheme);
        out->protection_a = p.MSCPrLe.iPartA;
        out->protection_b = p.MSCPrLe.iPartB;
        out->audio_services = (int)p.iNumAudioService;
        out->data_services = (int)p.iNumDataService;

        if (drm_time_seen && p.iYear >= 1970 && p.iMonth >= 1 && p.iMonth <= 12 &&
            p.iDay >= 1 && p.iDay <= 31 && p.iUTCHour >= 0 && p.iUTCHour <= 23 &&
            p.iUTCMin >= 0 && p.iUTCMin <= 59) {
            out->drm_time_valid = true;
            out->year = p.iYear;
            out->month = p.iMonth;
            out->day = p.iDay;
            out->hour = p.iUTCHour;
            out->min = p.iUTCMin;
            out->drm_timestamp = civil_utc_seconds(p.iYear, p.iMonth, p.iDay, p.iUTCHour, p.iUTCMin);
            out->has_local_offset = p.bValidUTCOffsetAndSense;
            out->offset_min = p.bValidUTCOffsetAndSense
                                  ? (p.iUTCSense ? -1 : 1) * p.iUTCOff * 30
                                  : 0;
        }

        for (int s = 0; s < MAX_NUM_SERVICES && out->nservices < 4; ++s) {
            const CService& svc = p.Service[s];
            if (!svc.IsActive()) continue;
            KcbsDemodService& dst = out->services[out->nservices++];
            dst.id = svc.iServiceID & 0xffffffU;
            const size_t n = std::min(svc.strLabel.size(), sizeof(dst.label) - 1);
            std::memcpy(dst.label, svc.strLabel.data(), n);
            dst.label[n] = '\0';
            dst.is_audio = (svc.eAudDataFlag == CService::SF_AUDIO);
            const double kbps = p.GetBitRateKbps(s, false);
            dst.bitrate_kbps = std::isfinite(kbps) ? kbps : 0.0;
        }
    }
};

void CDRMReceiver::InitsForWaveMode() { static_cast<KcbsDemod*>(kcbs_owner)->InitsForWaveMode(); }
void CDRMReceiver::InitsForSpectrumOccup() { static_cast<KcbsDemod*>(kcbs_owner)->InitsForSpectrumOccup(); }
void CDRMReceiver::InitsForMSC() { static_cast<KcbsDemod*>(kcbs_owner)->InitsForMSC(); }
void CDRMReceiver::InitsForMSCDemux() { static_cast<KcbsDemod*>(kcbs_owner)->InitsForMSCDemux(); }
void CDRMReceiver::InitsForNoDecBitsSDC() { static_cast<KcbsDemod*>(kcbs_owner)->InitsForNoDecBitsSDC(); }
void CDRMReceiver::InitsForAudParam() { static_cast<KcbsDemod*>(kcbs_owner)->InitsForAudParam(); }
void CDRMReceiver::InitsForDataParam() { static_cast<KcbsDemod*>(kcbs_owner)->InitsForDataParam(); }
void CDRMReceiver::InitsForInterlDepth() { static_cast<KcbsDemod*>(kcbs_owner)->InitsForInterlDepth(); }
void CDRMReceiver::InitsForMSCCodSche() { static_cast<KcbsDemod*>(kcbs_owner)->InitsForMSCCodSche(); }
void CDRMReceiver::InitsForSDCCodSche() { static_cast<KcbsDemod*>(kcbs_owner)->InitsForSDCCodSche(); }

extern "C" {

const char* kcbs_demod_version(void)
{
    static char ver[64];
    std::snprintf(ver, sizeof ver, "Dream %d.%d.%d%s",
                  dream_version_major, dream_version_minor,
                  dream_version_patch, dream_version_build);
    return ver;
}

KcbsDemod* kcbs_demod_open(const KcbsDemodCallbacks* cb, void* ud)
{
    if (!cb) return nullptr;
    try {
        return new KcbsDemod(cb, ud);
    } catch (...) {
        return nullptr;
    }
}

int kcbs_demod_push_iq(KcbsDemod* d, const int16_t* iq_pairs, size_t n_pairs, int64_t rx_time_us)
{
    if (!d) return -1;
    try {
        return d->push_iq(iq_pairs, n_pairs, rx_time_us);
    } catch (...) {
        return -1;
    }
}

void kcbs_demod_flush(KcbsDemod* d)
{
    if (!d) return;
    try {
        d->flush();
    } catch (...) {
    }
}

void kcbs_demod_get_status(const KcbsDemod* d, KcbsDemodStatus* out)
{
    if (!out) return;
    if (!d) {
        std::memset(out, 0, sizeof *out);
        out->status_io = -1;
        out->status_time = -1;
        out->status_frame = -1;
        out->status_fac = -1;
        out->status_sdc = -1;
        return;
    }
    d->get_status(out);
}

void kcbs_demod_close(KcbsDemod* d)
{
    delete d;
}

} // extern "C"
