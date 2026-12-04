# Energy profile (dB, 1 s bins) of each path around the step, on each path's own clock shifted to stream time
import numpy as np, os, sys
from datetime import datetime, timezone
D=os.path.dirname(os.path.abspath(__file__))+'/feat/'
E=datetime(2026,12,4,21,40,tzinfo=timezone.utc).timestamp(); H=0.005
def utc(t): return datetime.fromtimestamp(t, timezone.utc).strftime('%H:%M:%S')
def load(k):
    z=np.load(D+k+'.npz'); return int(z['n0']),z['le'].astype(np.float64),z['m'].astype(bool)
s_from=datetime.fromisoformat(sys.argv[1]).timestamp(); s_to=datetime.fromisoformat(sys.argv[2]).timestamp()
cache={}
paths=[('stream-kcbs3',0.0),('am-jl1edu-6100-20261204T221037Z',float(sys.argv[3])),('am-edo-6100-20261204T221216Z',float(sys.argv[3])),('drm-edo-6140-20261204T220757Z',float(sys.argv[4])),('drm-jl1edu-6140-20261204T222105Z',float(sys.argv[4]))]
B=1.0
print('stream time  ', '  '.join('%-10s'%p[0][:10] for p in paths), '(10log10 band energy per 1 s bin, path time = stream time - lag_before; DRM: valid frames only)')
rows=[]
t=s_from
while t<s_to:
    vals=[]
    for k,L in paths:
        n0,le,m=load(k) if k not in cache else cache[k]
        cache[k]=(n0,le,m)
        a=int(round((t-L-E)/H))-n0; b=a+int(round(B/H))
        if a<0 or b>len(le): vals.append('   --   '); continue
        mm=m[a:b]
        if mm.sum()<20: vals.append('   na   '); continue
        vals.append('%7.1f '%(10*np.mean(le[a:b][mm])))
    print(utc(t),'   ','   '.join(vals))
    t+=B
