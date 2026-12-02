// Research-only sidecar for the pinned Dream channel estimator. Include only
// from ChannelEstimation.cpp. No receiver-object layout or feedback changes.
#ifndef KCBS_SYMBOL_ANCHOR_H
#define KCBS_SYMBOL_ANCHOR_H

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <deque>
#include <map>
#include <stdexcept>
#include <utility>
#include <vector>

namespace {
struct KcbsRawSymbol {
    long long ordinal;
    int id;
    std::vector<_COMPLEX> raw;
};

struct KcbsLinearEstimate {
    KcbsRawSymbol source;
    std::vector<_COMPLEX> pilots;
};

class KcbsSymbolAnchor {
    CTimeLinear linear;
    CComplexVector pilots;
    std::deque<KcbsRawSymbol> rawHistory;
    std::deque<KcbsLinearEstimate> linearHistory;
    long long next = 0;
    int epoch = 0, primaryLength = 0, linearLength = 0;
    int carriers = 0, pilotCount = 0, spacing = 0, frameSymbols = 0, newestId = 0;
    FILE* log = nullptr;

    void fail(const char* detail) {
        if (log) {
            std::fprintf(log, "FAIL %d %lld %s\n", epoch, next, detail);
            std::fflush(log);
        }
        throw std::runtime_error(detail);
    }

public:
    ~KcbsSymbolAnchor() { if (log) std::fclose(log); }

    void reset(CParameter& p, int primaryHistory) {
        if (!log && std::getenv("KCBS_ANCHOR_LOG")) {
            log = std::fopen(std::getenv("KCBS_ANCHOR_LOG"), "a");
            if (!log) fail("cannot open requested KCBS anchor log");
        }
        rawHistory.clear();
        linearHistory.clear();
        primaryLength = primaryHistory;
        linearLength = linear.Init(p);
        frameSymbols = p.CellMappingTable.iNumSymPerFrame;
        carriers = p.CellMappingTable.iNumCarrier;
        pilotCount = p.CellMappingTable.iNumIntpFreqPil;
        spacing = p.CellMappingTable.iScatPilFreqInt;
        pilots.Init(pilotCount);
        ++epoch;
        if (primaryLength < linearLength || linearLength < 1 || spacing < 1 || frameSymbols < 1 ||
                (pilotCount - 1)*spacing != carriers - 1)
            fail("unsupported KCBS anchor geometry");
        if (log) {
            std::fprintf(log, "RESET %d %lld %d %d %d %d\n", epoch, next,
                         primaryLength, linearLength, carriers, pilotCount);
            std::fflush(log);
        }
    }

    void step(CVectorEx<_COMPLEX>* input, CVector<int>& map,
              CVector<_COMPLEX>& symbols, _REAL snr, int dc) {
        KcbsRawSymbol observation;
        observation.ordinal = next++;
        newestId = input->GetExData().iSymbolID;
        observation.id = newestId;
        observation.raw.assign(&(*input)[0], &(*input)[0]+carriers);
        rawHistory.push_back(std::move(observation));
        // This is the same input vector and iCurTimeCorr that Wiener read.
        linear.Estimate(input, pilots, map, symbols, snr);
        if (dc != 0) pilots[dc] = (CReal) 0.0;
        if (static_cast<int>(rawHistory.size()) < linearLength) return;
        KcbsLinearEstimate frame;
        frame.source = std::move(rawHistory.front());
        rawHistory.pop_front();
        frame.pilots.assign(&pilots[0], &pilots[0]+pilotCount);
        linearHistory.push_back(std::move(frame));
    }

    void take(CVector<_COMPLEX>& primaryRaw, const CComplexVector& primaryH,
              bool freqIsWiener, bool primaryTimeIsLinear,
              const CMatrix<_COMPLEX>& coeff, const CVector<int>& offset,
              int taps, CComplexVector& output) {
        if (static_cast<int>(linearHistory.size()) != primaryLength-linearLength+1)
            fail("unaligned KCBS history length");
        const KcbsLinearEstimate& frame = linearHistory.front();
        if (frame.source.ordinal != next-primaryLength)
            fail("unaligned KCBS source ordinal");
        const int expectedId = (newestId-(primaryLength-1)%frameSymbols+frameSymbols)%frameSymbols;
        if (frame.source.id != expectedId)
            fail("unannounced OFDM symbol phase discontinuity at KCBS anchor");
        for (int i=0; i<carriers; ++i)
            if (std::memcmp(&frame.source.raw[i], &primaryRaw[i], sizeof(_COMPLEX)) != 0)
                fail("different raw OFDM carrier at KCBS anchor");
        // Only the time-domain pilot estimator varies. Use the exact same
        // current frequency FIR, including primary timing/SNR feedback.
        if (!freqIsWiener) {
            if (log) {
                std::fprintf(log, "SKIP %d %lld unsupported-frequency-method\n", epoch, frame.source.ordinal);
                std::fflush(log);
            }
            linearHistory.pop_front();
            return;
        }
        output.Init(carriers);
        for (int k=0; k<carriers; ++k) {
            const int start = offset[k];
            if (start < 0 || taps < 1 || start + taps > pilotCount)
                fail("KCBS frequency pilot FIR outside source grid");
            output[k] = _COMPLEX((_REAL)0.0, (_REAL)0.0);
            for (int tap=0; tap<taps; ++tap)
                output[k] += coeff[k][tap] * frame.pilots[start+tap];
        }
        if (primaryTimeIsLinear) {
            for (int i=0; i<carriers; ++i)
                if (std::memcmp(&output[i], &primaryH[i], sizeof(_COMPLEX)) != 0)
                    fail("KCBS shadow differs from native linear-time Wiener-frequency response");
        }
        if (log) {
            std::fprintf(log, "PAIR %d %lld %d %d %d\n", epoch, frame.source.ordinal,
                         frame.source.id, carriers, static_cast<int>(primaryTimeIsLinear));
            std::fflush(log);
        }
        linearHistory.pop_front();
    }
};

KcbsSymbolAnchor& kcbsSymbolAnchor(const CChannelEstimation* owner) {
    static thread_local std::map<const CChannelEstimation*, KcbsSymbolAnchor> anchors;
    return anchors[owner];
}
}
#endif
