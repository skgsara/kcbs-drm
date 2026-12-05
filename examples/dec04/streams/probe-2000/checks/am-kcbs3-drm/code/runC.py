import sys, os, json, glob, numpy as np, soundfile as sf
from scipy.signal import butter, sosfiltfilt
sys.path.insert(0,os.path.dirname(__file__))
from xc import *
from runA import tiles
ref=Src(f'{W}/feat/am_jl1edu.npz'); tgt=Src(f'{W}/feat/am_edo.npz'); tgtR=Src(f'{W}/feat/am_edo.npz',reverse=True)
wins=tiles(ref)
f=search(ref,tgt,wins); n=search(ref,tgtR,wins)
json.dump(dict(fwd=f,null=n),open(f'{W}/out/C_feat.json','w'))
nul=np.array([x['ncc'] for x in n]); thr=nul.max()
sig=[x for x in f if x['ncc']>thr]
print('feature blind: windows',len(f),'null max %.3f'%thr,'above null max',len(sig))
Ls=np.array([x['L'] for x in sig]); print(' L of matched windows: median %.4f min %.4f max %.4f'%(np.median(Ls),Ls.min(),Ls.max()))
outl=[(utc(x['t']),round(x['L'],3),round(x['ncc'],3)) for x in sig if abs(x['L']-np.median(Ls))>0.1]
print(' matched windows with |L-median|>0.1:',outl)
print(' unmatched windows:',[(utc(x['t']),round(x['L'],2),round(x['ncc'],3)) for x in f if x['ncc']<=thr][:40])
# waveform-level refinement at 12 kHz
def amfiles(rx):
    L=[]
    for p in sorted(glob.glob(f'{P}/amwav/{rx}-6100-*Z.wav')):
        name=os.path.basename(p)[:-4]; t0,_=am_t0(name); n=sf.info(p).frames
        L.append((t0,t0+n/12000,p))
    return L
A=amfiles('jl1edu'); B=amfiles('edo')
sos=butter(4,[200,3500],btype='band',fs=12000,output='sos')
cache={}
def load(p):
    if p not in cache:
        cache.clear(); x,_=sf.read(p,dtype='float32'); cache[p]=sosfiltfilt(sos,x.astype(np.float64))
    return cache[p]
rows=[]
for x in sig:
    T=x['t']; L0=x['L']
    a=[f for f in A if f[0]<=T and T+19.2<=f[1]]; b=[f for f in B if f[0]<=T+L0-1.0 and T+L0+20.2<=f[1]]
    if not a or not b: continue
    pa=a[0][2]; pb=b[0][2]
    xa=sf.read(pa,dtype='float32',start=int(round((T-a[0][0])*12000)),frames=int(19.2*12000))[0].astype(np.float64)
    sb=int(round((T+L0-1.0-b[0][0])*12000))
    xb=sf.read(pb,dtype='float32',start=sb,frames=int(21.2*12000))[0].astype(np.float64)
    # bandpass with padding effects: filter the window copies (edges small vs 19.2 s)
    xa=sosfiltfilt(sos,xa); xb=sosfiltfilt(sos,xb)
    ia=int(round((T-a[0][0])*12000)); ta=a[0][0]+ia/12000; tb=b[0][0]+sb/12000
    na=len(xa); nb=len(xb); nfft=1<<int(np.ceil(np.log2(na+nb)))
    c=np.fft.irfft(np.conj(np.fft.rfft(xa,nfft))*np.fft.rfft(xb,nfft),nfft)[:nb-na+1]
    e=np.sqrt(np.convolve(xb**2,np.ones(na),'valid'))*np.sqrt((xa**2).sum())
    r=c/e; k=int(np.argmax(r)); d=0.0
    if 0<k<len(r)-1:
        den=r[k-1]-2*r[k]+r[k+1]; d=0.5*(r[k-1]-r[k+1])/den if den<0 else 0
    Lw=(tb+(k+d)/12000)-ta
    rows.append(dict(t=T,Lfeat=L0,Lwave=float(Lw),rwave=float(r[k]),fa=os.path.basename(pa),fb=os.path.basename(pb)))
json.dump(rows,open(f'{W}/out/C_wave.json','w'))
import collections
g=collections.defaultdict(list)
for r_ in rows: g[(r_['fa'],r_['fb'])].append(r_)
print('waveform refinement (L = edo time - jl1edu time), per file pair:')
for k_,v in g.items():
    Lw=np.array([y['Lwave'] for y in v]); rw=np.array([y['rwave'] for y in v])
    good=rw>0.3
    print(f' {k_[0]} vs {k_[1]}: n={len(v)} n(r>0.3)={good.sum()} median L={np.median(Lw[good]) if good.any() else np.nan:+.4f} s  IQR=[{np.percentile(Lw[good],25) if good.any() else np.nan:+.4f},{np.percentile(Lw[good],75) if good.any() else np.nan:+.4f}] min/max {Lw[good].min() if good.any() else np.nan:+.4f}/{Lw[good].max() if good.any() else np.nan:+.4f} median r {np.median(rw):.2f}')
