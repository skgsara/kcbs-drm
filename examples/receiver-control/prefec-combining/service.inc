            // Audit the selected native service and row dimensions at exactly
            // the callback that writes the matching untouched service bytes.
            static FILE* kcbsServiceLog = std::getenv("KCBS_PREFEC_SERVICE") ?
                std::fopen(std::getenv("KCBS_PREFEC_SERVICE"), "w") : nullptr;
            if (kcbsServiceLog) {
                const int selected = Parameters.GetCurSelDataService();
                const CService& service = Parameters.Service[selected];
                std::fprintf(kcbsServiceLog, "%d %u %d %d %d %d %d %d\n", selected,
                    static_cast<unsigned>(service.iServiceID), service.DataParam.iStreamID,
                    service.DataParam.iPacketID, service.DataParam.ePacketModInd == CDataParam::PM_PACKET_MODE,
                    service.DataParam.iPacketLen, iNumDataPackets, pvecInputData->Size());
                std::fflush(kcbsServiceLog);
            }
