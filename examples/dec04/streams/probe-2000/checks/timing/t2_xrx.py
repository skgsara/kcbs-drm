# Cross-receiver DRM comparison: jl1edu vs edo keyed renders overlapping in UTC
import json, glob, os, hashlib
import numpy as np, soundfile as sf
from collections import defaultdict
P='/home/user/kcbs-drm/work/streams/probe-2000/keyed'
C_REF=44000000; T_REF=1795934381.232
OUT=os.path.dirname(os.path.abspath(__file__))
def load(name):
    d=P+'/'+name+'/'
    rep=json.load(open(d+'report.json')); fc=rep['first_counter']
    w=np.fromfile(d+'keyed.192','<u2')
    good=[]; h=[]; i=0
    while i<len(w):
        s=w[i]; L=int(w[i+1]); pl=w[i+2:i+2+L]
        good.append(s==0x6b21 and L>0)
        h.append(int.from_bytes(hashlib.blake2b(pl.tobytes(),digest_size=8).digest(),'little') if L>0 else 0)
        i+=2+L
    good=np.array(good); h=np.array(h,dtype=np.uint64)
    base=(fc-C_REF)*60   # absolute slot index of slot 0 (60 slots per 1.2 s counter)
    return dict(name=name,fc=fc,good=good,h=h,base=base,n=len(good),wav=d+'keyed.wav')
names=sorted(os.path.basename(os.path.dirname(p)) for p in glob.glob(P+'/*/report.json'))
R={n:load(n) for n in names}
jl=[n for n in names if n.startswith('jl1edu')]; ed=[n for n in names if n.startswith('edo')]
res=[]
for a in jl:
    for b in ed:
        A=R[a]; B=R[b]
        lo=max(A['base'],B['base']); hi=min(A['base']+A['n'],B['base']+B['n'])
        if hi-lo<=0: continue
        # BLIND: histogram of offsets between identical good payloads (all offsets)
        idxB=defaultdict(list)
        for j in np.where(B['good'])[0]: idxB[B['h'][j]].append(B['base']+j)
        hist=defaultdict(int)
        for i in np.where(A['good'])[0]:
            lst=idxB.get(A['h'][i])
            if lst and len(lst)<50:
                for jb in lst: hist[jb-(A['base']+i)]+=1
        top=sorted(hist.items(),key=lambda x:-x[1])[:5]
        # offset scan +-3000 slots (60 s) on co-good slots
        scan=[]
        for k in range(-3000,3001):
            # B slot index at absolute s+k for A slot at absolute s
            sA=np.arange(A['n'])+A['base']; jB=sA+k-B['base']
            m=(jB>=0)&(jB<B['n'])
            ia=np.where(m)[0]; jb=jB[m]
            cg=A['good'][ia]&B['good'][jb]
            ncg=int(cg.sum())
            if ncg==0: scan.append((k,0,0)); continue
            eq=int((A['h'][ia][cg]==B['h'][jb][cg]).sum())
            scan.append((k,ncg,eq))
        scan=np.array(scan)
        frac=np.where(scan[:,1]>0,scan[:,2]/np.maximum(scan[:,1],1),0)
        best=scan[np.argmax(scan[:,2])]
        z=scan[scan[:,0]==0][0]
        # sample-level compare at offset 0 on co-good slots
        ia=np.arange(max(0,lo-A['base']),hi-A['base']); jb=ia+A['base']-B['base']
        cg=A['good'][ia]&B['good'][jb]
        xa,_=sf.read(A['wav'],dtype='int16'); xb,_=sf.read(B['wav'],dtype='int16')
        samp={}
        for ds in (-2,-1,0,1,2):
            tot=0; same=0; maxd=0
            for i,j in zip(ia[cg],jb[cg]):
                sa=xa[i*640:(i+1)*640]; s0=j*640+ds; sb=xb[max(0,s0):s0+640]
                if len(sb)<640 or s0<0: continue
                dd=np.abs(sa.astype(np.int32)-sb.astype(np.int32)); tot+=640; same+=int((dd==0).sum()); maxd=max(maxd,int(dd.max()))
            samp[ds]=(tot,round(same/max(tot,1),4),maxd)
        # payload-identical but sample-different slots at 0
        pay_eq=(A['h'][ia]==B['h'][jb])&cg
        nz_eq=0; nz_eq_exact=0
        for i,j in zip(ia[pay_eq],jb[pay_eq]):
            nz_eq+=1; nz_eq_exact+=int(np.array_equal(xa[i*640:(i+1)*640],xb[j*640:(j+1)*640]))
        # loud check: rms of co-good audio
        r=dict(pair=(a,b),overlap_slots=int(hi-lo),cogood_at0=int(z[1]),payload_equal_at0=int(z[2]),
               blind_top_offsets_slots=[(int(k),int(v)) for k,v in top],
               scan_best=(int(best[0]),int(best[1]),int(best[2])),
               scan_second=sorted([(int(s[2]),int(s[0])) for s in scan if s[0]!=best[0]],reverse=True)[:2],
               samples_by_shift=samp, payload_eq_slots_sample_exact=(nz_eq_exact,nz_eq))
        print(json.dumps(r)); res.append(r)
json.dump(res,open(OUT+'/t2_xrx.json','w'),indent=1)
