import sys, os, json, numpy as np
sys.path.insert(0,os.path.dirname(__file__))
from xc import *
import datetime as dt
def hms(s): h,m,x=s.split(':'); return dt.datetime(2026,12,4,int(h),int(m),0,tzinfo=dt.timezone.utc).timestamp()+float(x)
refp,tgtp,ta,tb,NWf,ST,lags=sys.argv[1],sys.argv[2],hms(sys.argv[3]),hms(sys.argv[4]),int(sys.argv[5]),int(sys.argv[6]),[float(v) for v in sys.argv[7].split(',')]
minv=float(sys.argv[8]) if len(sys.argv)>8 else 0.0
ref=Src(f'{W}/feat/{refp}.npz'); tgt=Src(f'{W}/feat/{tgtp}.npz')
lo=min(lags)-1.0; hi=max(lags)+1.0
off=tgt.phi-ref.phi
klo=int(np.floor((lo-off)/HOP)); khi=int(np.ceil((hi-off)/HOP))
ga=int(np.ceil((ta-G0-ref.phi)/HOP)); gb=int((tb-G0-ref.phi)/HOP)
print(f'{refp} vs {tgtp}: win {NWf*HOP:.2f}s step {ST*HOP:.2f}s; NCC at lags {lags} (nearest grid) ; best in [{lo:.1f},{hi:.1f}]')
for g in range(ga,gb,ST):
    R,wr=ref.get(g,NWf)
    if wr.mean()<max(minv,1e-9): continue
    S,ws=tgt.get(g+klo,NWf+khi-klo)
    r,n=mncc(R,wr,S,ws)
    vals=[r[int(round((L-off)/HOP))-klo] for L in lags]
    k=int(np.nanargmax(np.where(np.isnan(r),-9,r)))
    print(f"{utc(G0+ref.phi+HOP*g)} valid {wr.mean()*100:3.0f}%  " + '  '.join(f'{L:.2f}:{v:+.2f}' for L,v in zip(lags,vals)) + f"   best {off+HOP*(klo+k):+.3f} ({r[k]:+.2f})")
