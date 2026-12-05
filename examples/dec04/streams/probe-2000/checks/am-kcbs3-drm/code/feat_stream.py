import sys, os, subprocess, numpy as np
from scipy.signal import resample_poly
sys.path.insert(0,os.path.dirname(__file__))
from common import *
from segs import load, runs
name=sys.argv[1]
rows=load(name)
out=[]
for ru in runs(rows):
    files=[f'{P}/streams/{name}/index{r[0]}.ts' for r in ru]
    t0=ru[0][1]
    span=ru[-1][1]+ru[-1][2]-ru[0][1]
    cat=subprocess.Popen(['cat']+files,stdout=subprocess.PIPE)
    ff=subprocess.Popen(['ffmpeg','-v','error','-f','mpegts','-i','pipe:0','-vn','-ac','1','-f','s16le','pipe:1'],stdin=cat.stdout,stdout=subprocess.PIPE)
    cat.stdout.close()
    raw=ff.stdout.read(); ff.wait()
    x=np.frombuffer(raw,np.int16); del raw
    print(name,'run',ru[0][0],ru[-1][0],'n',len(ru),'PDT0',utc(t0),'decoded s %.3f'%(len(x)/48000),'pdt span s %.3f'%span,flush=True)
    # chunked resample 48k->8k with overlap
    CH=48000*600; PAD=48000*6
    ys=[]
    for a in range(0,len(x),CH):
        lo=max(0,a-PAD); hi=min(len(x),a+CH+PAD)
        y=resample_poly(x[lo:hi].astype(np.float64)/32768.,1,6)
        s=(a-lo)//6; e=s+(min(len(x),a+CH)-a)//6
        ys.append(y[s:e].astype(np.float32))
    y=np.concatenate(ys); del x, ys
    kf,F=feats(y,t0)
    # also a coarse RMS per frame to detect silence
    out.append((kf,F))
    print(' frames',kf,len(F),'y len s %.3f'%(len(y)/8000),flush=True)
k0=min(o[0] for o in out); k1=max(o[0]+len(o[1]) for o in out)
A=np.zeros((k1-k0,FB.shape[0]),np.float16); M=np.zeros(k1-k0,np.uint8)
for kf,F in out: A[kf-k0:kf-k0+len(F)]=F; M[kf-k0:kf-k0+len(F)]=1
np.savez(f'{W}/feat/stream_{name}.npz',k0=k0,F=A,M=M)
