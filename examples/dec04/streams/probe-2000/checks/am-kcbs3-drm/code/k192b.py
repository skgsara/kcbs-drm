import numpy as np, sys, soundfile as sf
sys.path.insert(0,'/home/user/kcbs-drm/examples/dec04/streams/probe-2000/checks/am-kcbs3-drm/code')
from k192 import read192
for d in sys.argv[1:]:
    g=read192(d+'/keyed.192')
    x,fs=sf.read(d+'/keyed.wav',dtype='float32')
    n=len(x)//640
    print(d.split('/')[-1],'wav slots',n,'192 slots',len(g))
    r=np.sqrt((x[:n*640].reshape(n,640)**2).mean(1)+1e-20)
    gg=g[:n]
    print(' rms dBFS good: median %.1f  p10 %.1f; bad: median %.1f, frac bad nonzero(>-90dB) %.3f'%(20*np.log10(np.median(r[gg])),20*np.log10(np.percentile(r[gg],10)),20*np.log10(np.median(r[~gg])+1e-12),(r[~gg]>10**(-90/20)).mean()))
    st=np.where(np.diff(np.r_[0,g.astype(int)])==1)[0]
    sp=np.diff(st)
    u,c=np.unique(sp,return_counts=True); o=np.argsort(-c)[:10]
    print(' spacing of good-run starts (slots):',list(zip(u[o],c[o])))
