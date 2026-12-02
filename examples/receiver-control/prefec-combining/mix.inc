    // Runs after primary tracking and SNR estimates, before demapping and FEC.
    // Only cells common to all possible MSC frame identities are eligible.
    static const bool kcbsMix = std::getenv("KCBS_PREFEC_MIX") &&
                                std::strcmp(std::getenv("KCBS_PREFEC_MIX"), "1") == 0;
    static FILE* kcbsMixLog = std::getenv("KCBS_PREFEC_LOG") ?
                              std::fopen(std::getenv("KCBS_PREFEC_LOG"), "w") : nullptr;
    if (veccAnchoredLinear.GetSize() == iNumCarrier && !bInterfConsid && TypeIntFreq == FWIENER) {
        int possible = 0, applied = 0, changed = 0;
        for (int k = 0; k < iNumCarrier; ++k) {
            bool unambiguous = true;
            for (int f = 0; f < NUM_FRAMES_IN_SUPERFRAME; ++f)
                unambiguous = unambiguous && _IsMSC(Parameters.CellMappingTable.matiMapTab[f*iNumSymPerFrame+iModSymNum][k]);
            if (!unambiguous) continue;
            ++possible;
            const _COMPLEX hw = veccChanEst[k], hl = veccAnchoredLinear[k];
            const _REAL sw = SqMag(hw), sl = SqMag(hl), den = sw+sl;
            if (!kcbsMix || !(sw > 0 && sl > 0) || !std::isfinite(den)) continue;
            const _COMPLEX point = matcHistory[0][k] * (Conj(hw)+Conj(hl)) / den;
            if (!std::isfinite(Real(point)) || !std::isfinite(Imag(point))) continue;
            if (point != (*pvecOutputData)[k].cSig) ++changed;
            (*pvecOutputData)[k].cSig = point;
#ifdef USE_MAX_LOG_MAP
            (*pvecOutputData)[k].rChan = den * (_REAL)0.5;
#else
            (*pvecOutputData)[k].rChan = sqrt(den * (_REAL)0.5);
#endif
            ++applied;
        }
        if (kcbsMixLog) {
            std::fprintf(kcbsMixLog, "%d %d %d %d\n",iModSymNum,possible,applied,changed);
            std::fflush(kcbsMixLog);
        }
    }
