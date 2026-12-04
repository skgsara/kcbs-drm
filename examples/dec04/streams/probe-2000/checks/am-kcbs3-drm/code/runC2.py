import sys, os, json, glob, collections, numpy as np, soundfile as sf
from scipy.signal import butter, sosfiltfilt
sys.path.insert(0,os.path.dirname(__file__))
from common import *
d=json.load(open(f'{W}/out/C_feat.json'))
nul=np.array([x['ncc'] for x in d['null']]); thr=nul.max()
sig=[x for x in d['fwd'] if x['ncc']>thr]
def amfiles(rx):
    L=[]
    for p in sorted(glob.glob(f'{P}/amwav/{rx}-6100-*Z.wav')):
        name=os.path.basename(p)[:-4]; t0,_=am_t0(name); n=sf.info(p).frames
        L.append((t0,t0+n/12000,p))
    return L
A=amfiles('jl1edu'); B=amfiles('edo')
sos=butter(4,[200,3500],btype='band',fs=12000,output='sos')
rows=[]
for x in sig:
    T=x['t']; L0=x['L']
    a=[f for f in A if f[0]<=T and T+19.2<=f[1]]; b=[f for f in B if f[0]<=T+L0-1.0 and T+L0+20.2<=f[1]]
    if not a or not b: continue
    pa=a[0][2]; pb=b[0][2]
    ia=int(round((T-a[0][0])*12000)); sb=int(round((T+L0-1.0-b[0][0])*12000))
    xa=sf.read(pa,dtype='float32',start=ia,frames=int(19.2*12000))[0].astype(np.float64)
    xb=sf.read(pb,dtype='float32',start=sb,frames=int(21.2*12000))[0].astype(np.float64)
    xa=sosfiltfilt(sos,xa); xb=sosfiltfilt(sos,xb)
    ta=a[0][0]+ia/12000; tb=b[0][0]+sb/12000
    na=len(xa); nb=len(xb); nfft=1<<int(np.ceil(np.log2(na+nb)))
    c=np.fft.irfft(np.conj(np.fft.rfft(xa,nfft))*np.fft.rfft(xb,nfft),nfft)[:nb-na+1]
    cs=np.r_[0,np.cumsum(xb**2)]; e=np.sqrt((cs[na:]-cs[:-na])*(xa**2).sum())
    r=c/e; k=int(np.argmax(r)); dd=0.0
    if 0<k<len(r)-1:
        den=r[k-1]-2*r[k]+r[k+1]; dd=0.5*(r[k-1]-r[k+1])/den if den<0 else 0
    Lw=(tb+(k+dd)/12000)-ta
    rows.append(dict(t=T,Lfeat=L0,Lwave=float(Lw),rwave=float(r[k]),fa=os.path.basename(pa),fb=os.path.basename(pb)))
json.dump(rows,open(f'{W}/out/C_wave.json','w'))
g=collections.defaultdict(list)
for r_ in rows: g[(r_['fa'],r_['fb'])].append(r_)
print('waveform refinement (L = edo time - jl1edu time), per file pair:')
for k_,v in g.items():
    Lw=np.array([y['Lwave'] for y in v]); rw=np.array([y['rwave'] for y in v]); ok=rw>0.3
    s=lambda f: f(Lw[ok]) if ok.any() else np.nan
    print(f' {k_[0]} vs {k_[1]}: {utc(v[0]["t"])}-{utc(v[-1]["t"]+19.2)} n={len(v)} n(r>0.3)={ok.sum()} median L={s(np.median)*1e3:+.2f} ms IQR [{s(lambda z:np.percentile(z,25))*1e3:+.2f},{s(lambda z:np.percentile(z,75))*1e3:+.2f}] min/max {s(np.min)*1e3:+.2f}/{s(np.max)*1e3:+.2f} ms; median r {np.median(rw):.2f}')
late=[y for y in rows if y['t']>=G0+2*3600+10*60 and y['rwave']>0.3]
Lw=np.array([y['Lwave'] for y in late])
print('22:00-22:30 windows r>0.3: n=%d median %.2f ms, mean %.2f ms, sd %.2f ms'%(len(Lw),np.median(Lw)*1e3,Lw.mean()*1e3,Lw.std()*1e3))
