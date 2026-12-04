import sys, os, json, numpy as np
sys.path.insert(0,os.path.dirname(__file__))
from xc import *
minfrac=float(sys.argv[1]) if len(sys.argv)>1 else 0.2
res={}
for drx in ['jl1edu','edo']:
    ref=Src(f'{W}/feat/drm_{drx}.npz')
    wins=[ref.k0+i for i in range(0,ref.n-960+1,960)]
    for arx in ['jl1edu','edo']:
        tgt=Src(f'{W}/feat/am_{arx}.npz'); tgtR=Src(f'{W}/feat/am_{arx}.npz',reverse=True)
        f=search(ref,tgt,wins,refmin_valid=minfrac); n=search(ref,tgtR,wins,refmin_valid=minfrac)
        res[f'drm_{drx}__am_{arx}']=dict(fwd=f,null=n)
        print(drx,arx,len(f),flush=True)
    # DRM-vs-DRM control (other receiver's DRM)
    o='edo' if drx=='jl1edu' else 'jl1edu'
    tgt=Src(f'{W}/feat/drm_{o}.npz'); tgtR=Src(f'{W}/feat/drm_{o}.npz',reverse=True)
    f=search(ref,tgt,wins,refmin_valid=minfrac); n=search(ref,tgtR,wins,refmin_valid=minfrac)
    res[f'drm_{drx}__drm_{o}']=dict(fwd=f,null=n)
json.dump(res,open(f'{W}/out/B_min{int(minfrac*100)}.json','w'))
for key,d in res.items():
    nul=np.array([x['ncc'] for x in d['null']]) 
    print(f'== {key}: windows {len(d["fwd"])}  null peak NCC median {np.median(nul) if len(nul) else np.nan:.3f} max {nul.max() if len(nul) else np.nan:.3f}')
    for x,y in zip(d['fwd'],d['null']):
        flag='*' if len(nul) and x['ncc']>nul.max() else ''
        print(f"  DRM {utc(x['t'])} good {x['valid']*100:4.0f}%  L={x['L']:+9.3f} ncc={x['ncc']:.3f} r2={x['r2']:.3f} z={x['z']:5.1f} {flag} | null L={y['L']:+8.2f} ncc={y['ncc']:.3f}")
