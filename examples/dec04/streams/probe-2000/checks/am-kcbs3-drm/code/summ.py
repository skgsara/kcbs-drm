import sys, os, json, numpy as np, datetime as dt
sys.path.insert(0,os.path.dirname(__file__))
from common import *
def hms(s): h,m,x=s.split(':'); return dt.datetime(2026,12,4,int(h),int(m),0,tzinfo=dt.timezone.utc).timestamp()+float(x)
A=json.load(open(f'{W}/out/A_kcbs3.json'))
segs=[('22:05:13','22:16:19'),('22:17:04','22:23:45'),('22:23:45','22:28:19')]
print('CLAIM A per segment (19.2 s windows fully inside segment, ncc>null max)')
for rx,d in A.items():
    thr=max(x['ncc'] for x in d['null'])
    for a,b in segs:
        ta,tb=hms(a),hms(b)
        w=[x for x in d['fwd'] if x['t']>=ta and x['t']+19.2<=tb]
        m=[x for x in w if x['ncc']>thr]
        L=np.array([x['L'] for x in m]); t=np.array([x['t'] for x in m]); nc=np.array([x['ncc'] for x in m])
        sl=np.polyfit(t-t.mean(),L,1)[0]*60e3 if len(L)>2 else np.nan
        print(f' {rx:6s} {a}-{b}: windows {len(w)} matched {len(m)}  L median {np.median(L):+.3f} min {L.min():+.3f} max {L.max():+.3f}  slope {sl:+.2f} ms/min  ncc {nc.min():.2f}-{nc.max():.2f}')
B=json.load(open(f'{W}/out/B_min20.json'))
print('CLAIM B clusters (AM - DRM), windows above reversed-null max')
for k,d in B.items():
    if '__am_' not in k: continue
    thr=max(x['ncc'] for x in d['null'])
    m=[x for x in d['fwd'] if x['ncc']>thr]
    L=np.array([x['L'] for x in m])
    print(f' {k}: windows {len(d["fwd"])}, above null max {len(m)}, null max {thr:.3f}; best-lag list:',' '.join(f'{v:+.3f}' for v in L))
    for c in (118.69,120.39,120.95,120.98):
        s=np.abs(L-c)<0.015
        print(f'    near {c:+.2f} (+-15 ms): {s.sum()}', (f'median {np.median(L[s]):+.3f}' if s.any() else ''))
    print('    within +-0.25 s of +120.39:',int((np.abs(L-120.39)<0.25).sum()), ' within +-1 s:',int((np.abs(L-120.39)<1.0).sum()))
C=json.load(open(f'{W}/out/C_wave.json'))
late=[r for r in C if r['t']>=hms('22:00:00') and r['rwave']>0.3]
print('AM-AM 22:00-22:30 waveform: n',len(late),'L ms',[round(r['Lwave']*1e3,2) for r in late])
Cf=json.load(open(f'{W}/out/C_feat.json'))
thr=max(x['ncc'] for x in Cf['null'])
lf=[x for x in Cf['fwd'] if x['t']>=hms('22:00:00') and x['ncc']>thr]
Lf=np.array([x['L'] for x in lf])
print('AM-AM 22:00-22:30 feature-level: windows',len([x for x in Cf['fwd'] if x['t']>=hms('22:00:00')]),'above null max',len(lf),'median L %.4f s, min %.4f max %.4f'%(np.median(Lf),Lf.min(),Lf.max()), 'null max %.3f'%thr)
allf=[x for x in Cf['fwd'] if x['ncc']>thr]; Lall=np.array([x['L'] for x in allf])
print('AM-AM whole session feature: matched',len(allf),'of',len(Cf['fwd']),' |L|<0.02:',int((np.abs(Lall)<0.02).sum()),' L~0.945:',int((np.abs(Lall-0.945)<0.02).sum()))
