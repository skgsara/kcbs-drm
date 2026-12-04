import sys, glob, os, numpy as np, soundfile as sf
from scipy.signal import resample_poly
sys.path.insert(0,os.path.dirname(__file__))
from common import *
sys.path.insert(0,os.path.dirname(__file__)); from k192 import read192
out={}
for rx in ['jl1edu','edo']:
    files=sorted(glob.glob(f'{P}/amwav/{rx}-6100-*Z.wav'))
    segs=[]
    for f in files:
        name=os.path.basename(f)[:-4]
        t0,r=am_t0(name)
        x,fs=sf.read(f,dtype='float32'); assert fs==12000
        # rate check from receipt
        (s1,n1),(s2,n2)=r['first_timestamp_sample_and_unix_ns'],r['last_timestamp_sample_and_unix_ns']
        ratedev=((n2-n1)/1e9-(s2-s1)/48000)
        y=resample_poly(x.astype(np.float64),2,3).astype(np.float32)
        y-=y.mean()
        kf,F=feats(y,t0)
        print(rx,name,'t0',utc(t0),'dur %.2f'%(len(x)/12000),'clock dev over file %.2f ms'%(ratedev*1e3),'jumps',r.get('timestamp_jumps_over_one_sample'),'err',r.get('error','-'),'frames',kf,len(F),flush=True)
        segs.append((kf,F,name))
    # assemble global timeline
    k0=min(s[0] for s in segs); k1=max(s[0]+len(s[1]) for s in segs)
    A=np.zeros((k1-k0,FB.shape[0]),np.float16); M=np.zeros(k1-k0,np.uint8); src=np.full(k1-k0,-1,np.int8)
    for i,(kf,F,name) in enumerate(segs):
        ov=M[kf-k0:kf-k0+len(F)].sum()
        if ov: print(' overlap frames',name,ov)
        A[kf-k0:kf-k0+len(F)]=F; M[kf-k0:kf-k0+len(F)]=1; src[kf-k0:kf-k0+len(F)]=i
    np.savez(f'{W}/feat/am_{rx}.npz',k0=k0,F=A,M=M,src=src,names=np.array([s[2] for s in segs]))
for d in ['jl1edu-6140-20261204T220059Z','edo-6140-20261204T220757Z']:
    kd=f'{P}/keyed/{d}'
    t0,r=drm_t0(kd)
    g=read192(kd+'/keyed.192')
    x,fs=sf.read(kd+'/keyed.wav',dtype='float32'); assert fs==32000
    y=resample_poly(x.astype(np.float64),1,4).astype(np.float32)
    kf,F=feats(y,t0)
    # frame k covers [G0+.02k,+.02); slot i covers [t0+.02i,...). offset of frame start rel to slot grid:
    frac=(G0+kf*HOP-t0)/0.02
    i0=int(np.floor(frac+1e-9)); fo=frac-i0
    # frame j overlaps slots i0+j and (if fo>0) i0+j+1
    n=len(F); idx=i0+np.arange(n)
    good=np.zeros(n,bool)
    v=(idx>=0)&(idx<len(g)); good[v]=g[idx[v]]
    if fo>1e-3:
        v2=(idx+1<len(g)); good&=np.r_[g[idx[v2]+1],np.zeros(n-v2.sum(),bool)] if v2.all() is False else g[np.clip(idx+1,0,len(g)-1)]
    print(d,'t0',utc(t0),'end',utc(t0+len(x)/32000),'first_counter',r['first_counter'],'frames',kf,n,'slot frac offset %.3f'%fo,'good frames',good.sum(),flush=True)
    np.savez(f'{W}/feat/drm_{d.split("-")[0]}.npz',k0=kf,F=F.astype(np.float16),M=good.astype(np.uint8),t0=t0)
