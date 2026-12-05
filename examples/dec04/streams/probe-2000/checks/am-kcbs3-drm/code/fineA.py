import sys, os, json, numpy as np
sys.path.insert(0,os.path.dirname(__file__))
from xc import *
# fine-time local search: windows NWf frames, step ST frames, lags in [Llo,Lhi]
stream=sys.argv[1]; t_a=float(sys.argv[2]); t_b=float(sys.argv[3]); Llo=float(sys.argv[4]); Lhi=float(sys.argv[5])
NWf=int(sys.argv[6]) if len(sys.argv)>6 else 240; ST=int(sys.argv[7]) if len(sys.argv)>7 else 60
tgt=Src(f'{W}/feat/stream_{stream}.npz')
cands=[float(x) for x in sys.argv[8].split(',')] if len(sys.argv)>8 else []
out={}
for rx in ['jl1edu','edo']:
    ref=Src(f'{W}/feat/am_{rx}.npz')
    ga=int((t_a-G0)/HOP); gb=int((t_b-G0)/HOP)
    klo=int(np.floor(Llo/HOP)); khi=int(np.ceil(Lhi/HOP))
    rows=[]
    # also broadband log energy (raw, not high-passed) for silence check
    for g in range(ga,gb,ST):
        R,wr=ref.get(g,NWf)
        if wr.mean()<0.9: continue
        S,ws=tgt.get(g+klo,NWf+khi-klo)
        r,n=mncc(R,wr,S,ws)
        k,b,d,r2,z=peakinfo(r,excl=25)
        L=HOP*(klo+k+d)
        cv=[float(r[int(round(c/HOP))-klo]) for c in cands]
        # raw loudness: mean over bands of raw logE
        ia=g-ref.k0; ea=float(ref.raw[ia:ia+NWf].mean()) if ia>=0 else np.nan
        ib=g+int(round(56.0/HOP))-tgt.k0; eb=float(tgt.raw[ib:ib+NWf].mean())
        rows.append(dict(t=G0+HOP*g,L=float(L),ncc=float(b),r2=float(r2),c=cv,eAM=ea,eS=eb))
    out[rx]=rows
json.dump(out,open(f'{W}/out/fineA_{int(t_a)}_{NWf}.json','w'))
for rx,rows in out.items():
    print('==',rx,'cands',cands)
    for x in rows:
        print(f"{utc(x['t'])} L={x['L']:+8.3f} ncc={x['ncc']:.3f} r2={x['r2']:.3f} cand=[{' '.join('%.2f'%c for c in x['c'])}] logE AM {x['eAM']:.2f} stream@56 {x['eS']:.2f}")
