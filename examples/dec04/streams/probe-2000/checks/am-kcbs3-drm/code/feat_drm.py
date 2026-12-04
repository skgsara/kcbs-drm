import sys, glob, os, numpy as np, soundfile as sf
from scipy.signal import resample_poly
sys.path.insert(0,os.path.dirname(__file__))
from common import *
from k192 import read192
for d in ['jl1edu-6140-20261204T220059Z','edo-6140-20261204T220757Z']:
    kd=f'{P}/keyed/{d}'
    t0,r=drm_t0(kd)
    g=read192(kd+'/keyed.192')
    x,fs=sf.read(kd+'/keyed.wav',dtype='float32'); assert fs==32000
    y=resample_poly(x.astype(np.float64),1,4).astype(np.float32)
    phi=(t0-G0)%HOP
    if phi>HOP-1e-6: phi=0.0
    kf,F=feats(y,t0,phi=phi)
    i0=int(round((G0+phi+kf*HOP-t0)/0.02))   # slot index of frame 0
    n=len(F); idx=i0+np.arange(n)
    good=np.zeros(n,bool); v=(idx>=0)&(idx<len(g)); good[v]=g[idx[v]]
    print(d,'t0',utc(t0),'end',utc(t0+len(x)/32000),'first_counter',r['first_counter'],'phi %.4f'%phi,'frames',kf,n,'slot of frame0',i0,'good frames',good.sum(),'of',g.sum(),flush=True)
    np.savez(f'{W}/feat/drm_{d.split("-")[0]}.npz',k0=kf,F=F.astype(np.float16),M=good.astype(np.uint8),t0=t0,phi=phi)
