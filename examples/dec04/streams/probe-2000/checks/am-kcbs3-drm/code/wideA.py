import sys, os, json, numpy as np
sys.path.insert(0,os.path.dirname(__file__))
from xc import *
stream=sys.argv[1]; Llo=float(sys.argv[2]); Lhi=float(sys.argv[3]); NWf=int(sys.argv[4])
starts=[float(x) for x in sys.argv[5].split(',')]  # UTC seconds since G0? give as HH:MM:SS
tgt=Src(f'{W}/feat/stream_{stream}.npz'); tgtR=Src(f'{W}/feat/stream_{stream}.npz',reverse=True)
klo=int(np.floor(Llo/HOP)); khi=int(np.ceil(Lhi/HOP))
for rx in ['jl1edu','edo']:
    ref=Src(f'{W}/feat/am_{rx}.npz')
    for s in starts:
        g=int(round(s/HOP))
        R,wr=ref.get(g,NWf)
        if wr.mean()<0.9: print(rx,utc(G0+HOP*g),'AM coverage',wr.mean()); continue
        out=[]
        for T in (tgt,tgtR):
            S,ws=T.get(g+klo,NWf+khi-klo)
            r,n=mncc(R,wr,S,ws)
            k,b,d,r2,z=peakinfo(r,excl=50)
            # top 3 distinct peaks
            rr=np.where(np.isnan(r),-9,r).copy(); tops=[]
            for _ in range(3):
                kk=int(np.argmax(rr)); tops.append((round(HOP*(klo+kk),2),round(float(rr[kk]),3))); rr[max(0,kk-50):kk+51]=-9
            out.append((tops,round(float(z),1)))
        print(f"{rx} {utc(G0+HOP*g)} win {NWf*HOP:.1f}s  fwd top3 {out[0][0]} z={out[0][1]} | null top {out[1][0][0]}")
