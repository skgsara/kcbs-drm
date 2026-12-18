/* SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef KCBS_DREAM_SHIM_DRMRECEIVER_H
#define KCBS_DREAM_SHIM_DRMRECEIVER_H

#include "Parameter.h"

class CDRMReceiver {
public:
    void *kcbs_owner;
    ERecMode GetReceiverMode() const { return RM_DRM; }
    void InitsForWaveMode();
    void InitsForSpectrumOccup();
    void InitsForMSC();
    void InitsForMSCDemux();
    void InitsForNoDecBitsSDC();
    void InitsForAudParam();
    void InitsForDataParam();
    void InitsForInterlDepth();
    void InitsForMSCCodSche();
    void InitsForSDCCodSche();
};

#endif
