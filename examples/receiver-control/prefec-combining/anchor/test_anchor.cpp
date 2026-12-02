// Exercise history alignment, reset, displaced raw/phase controls and the
// native linear-time Wiener-frequency equivalence with real Dream classes.
#include "ChannelEstimation.h"
#include "KcbsSymbolAnchor.h"
#include <iostream>

int main() {
    CParameter parameters;
    parameters.InitCellMapTable(RM_ROBUSTNESS_MODE_B, SO_3);
    auto& cells = parameters.CellMappingTable;
    const int width=cells.iNumCarrier, n=cells.iNumIntpFreqPil, taps=3;
    CMatrix<_COMPLEX> filter(width,taps);
    CVector<int> offset(width);
    for (int k=0;k<width;++k) {
        offset[k]=std::min(n-taps,k/cells.iScatPilFreqInt);
        for (int j=0;j<taps;++j) filter[k][j]=_COMPLEX(.02*k+.25*j,-.004*k+.1*j);
    }
    int pairs=0,wrongRaw=0,wrongPhase=0,wrongResponse=0;
    KcbsSymbolAnchor& anchor=kcbsSymbolAnchor(nullptr);
    for (int trial=0;trial<6;++trial) {
        CTimeLinear native;
        const int lin=native.Init(parameters);
        const int len=trial==0 ? lin : 11;
        anchor.reset(parameters,len);
        std::deque<CVector<_COMPLEX> > history;
        std::deque<std::vector<_COMPLEX> > channels;
        for (int tick=0;tick<60;++tick) {
            CVectorEx<_COMPLEX> x; x.Init(width);
            int phase=(tick+11)%cells.iNumSymPerFrame;
            if (trial==3 && tick==len-1) phase=(phase+1)%cells.iNumSymPerFrame;
            x.GetExData().iSymbolID=phase;
            x.GetExData().iCurTimeCorr=tick%7==0 ? 1 : (tick%5==0 ? -1 : 0);
            for (int k=0;k<width;++k) x[k]=_COMPLEX(17.*trial+.3*tick-.17*k,2.*tick+.1*k);
            history.emplace_back(width);
            for (int k=0;k<width;++k) history.back()[k]=x[k];
            auto& map=cells.matiMapTab[phase];
            auto& known=cells.matcPilotCells[phase];
            CComplexVector p(n);
            native.Estimate(&x,p,map,known,10.);
            anchor.step(&x,map,known,10.,0);
            if (tick>=lin-1) {
                std::vector<_COMPLEX> h(width);
                for(int k=0;k<width;++k)
                    for(int j=0;j<taps;++j) h[k]+=filter[k][j]*p[offset[k]+j];
                channels.push_back(h);
            }
            if (tick<len-1) continue;
            CComplexVector oracle(width),output;
            for (int k=0;k<width;++k) oracle[k]=channels.front()[k];
            if (trial==2) history.front()[0]+=_COMPLEX(1.,0.);
            if (trial==4) oracle[0]+=_COMPLEX(1.,0.);
            try {
                anchor.take(history.front(),oracle,trial!=5,true,filter,offset,taps,output);
                if (trial==5) {if(output.GetSize()) return 2;}
                else if(trial>1 || output.GetSize()!=width) return 3;
                else ++pairs;
            } catch (const std::runtime_error& e) {
                std::string msg(e.what());
                if (trial==2 && msg.find("different raw")!=std::string::npos) ++wrongRaw;
                else if (trial==3 && msg.find("phase discontinuity")!=std::string::npos) ++wrongPhase;
                else if (trial==4 && msg.find("native linear-time")!=std::string::npos) ++wrongResponse;
                else throw;
                break;
            }
            history.pop_front(); channels.pop_front();
        }
    }
    if (pairs!=107 || wrongRaw!=1 || wrongPhase!=1 || wrongResponse!=1) return 4;
    std::cout << pairs << " exact pairs; displaced raw, phase, and FIR controls rejected; other frequency method skipped\n";
}
