import sys, os, json, numpy as np
sys.path.insert(0,os.path.dirname(__file__))
from common import *
res=json.load(open(sys.argv[1])); tmin=float(sys.argv[2]) if len(sys.argv)>2 else 0
for rx,d in res.items():
    nul=np.array([x['ncc'] for x in d['null']]); nz=np.array([x['z'] for x in d['null']])
    thr=nul.max(); thr99=np.percentile(nul,99)
    print(f'== {rx}: windows {len(d["fwd"])}; null peak NCC: median {np.median(nul):.3f} p99 {thr99:.3f} max {thr:.3f}; null z max {np.nanmax(nz):.1f}')
    f=d['fwd']
    sig=[x for x in f if x['ncc']>thr]
    print(f' fwd windows above null max: {len(sig)}')
    for x in f:
        if x['t']<tmin: continue
        flag='*' if x['ncc']>thr else (' +' if x['ncc']>thr99 else '')
        print(f"  {utc(x['t'])}  L={x['L']:+9.3f}  ncc={x['ncc']:.3f}  r2={x['r2']:.3f}  z={x['z']:5.1f} {flag}")
