"""Apply the measured low-LSF equation to an estimated native endpoint pair."""
from functools import lru_cache
from pathlib import Path
import sys
import numpy as np
from scipy.io import wavfile
from scipy.linalg import solve_toeplitz
from scipy.signal import resample_poly
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import geometry as g

HERE=Path(__file__).resolve().parent
WORK=g.WORK/'synthesis'
PROTO='c11280159672c8f5135ebd2014d4e426d53f81c8cde96a7826103ac57cb4bef6'
ROSTER='e7802abf46de68bda57dfd3a181efb356b3da4b6c5d5c289df7211e477a6c957'
ARMS=('source','matched','flipped','displaced')
HANN=np.hamming(512)
TAPER=np.ones(640)
TAPER[:80]=.5-.5*np.cos(np.pi*np.arange(80)/79)
TAPER[-80:]=TAPER[:80][::-1]
HZ=np.fft.rfftfreq(2048,1/32000)
FADE=.5+.5*np.cos(np.pi*np.clip((HZ-3200)/1000,0,1))
EVAL=np.exp(-2j*np.pi*np.outer(HZ/12800,np.arange(17)))

def lpc_to_lsf(a):
    ext=np.r_[a,0.]
    angles=[]
    for poly in [ext+ext[::-1],ext-ext[::-1]]:
        roots=np.roots(poly)
        valid=roots.imag>1.e-7
        if np.count_nonzero(valid)!=8 or np.max(np.abs(np.abs(roots[valid])-1))>1.e-4:
            return None
        angles.extend(np.angle(roots[valid]))
    out=np.sort(angles)*6400/np.pi
    return out if len(out)==16 and np.min(np.diff(out))>0 else None

def lsf_to_lpc(f):
    angles=f*np.pi/6400
    polys=[]
    for i,side in enumerate((1.,-1.)):
        p=np.array([1.,side])
        for a in angles[i::2]:
            p=np.convolve(p,[1.,-2*np.cos(a),1.])
        polys.append(p)
    return .5*(polys[0]+polys[1])[:-1]

def endpoint(pre,i):
    stop=(i+1)*256
    if stop<512:
        return None
    window=HANN*pre[stop-512:stop]
    c=np.correlate(window,window,'full')[511:528]
    if c[0]<1.e-8:
        return None
    c[0]*=1+1.e-6
    a=np.r_[1.,solve_toeplitz(c[:-1],-c[1:],check_finite=False)]
    return lpc_to_lsf(a)

def ordered(v):
    y=np.sort(v)
    y=np.maximum.accumulate(y-70*np.arange(16))
    return np.clip(y,70.,6400.-16*70.)+70*np.arange(16)

def filtered(wav,i,earlier,current,P,p,mean,ar):
    pred=mean+ar*(earlier[:8]-mean)
    delta=p-P@(current[:8]-pred)
    target=current.copy()
    target[:8]+=.5*np.clip(delta,-125.,125.)
    original=lsf_to_lpc(current)
    fitted=lsf_to_lpc(ordered(target))
    magnitude=20*np.log10(np.maximum(abs(EVAL@original),1.e-8)/np.maximum(abs(EVAL@fitted),1.e-8))
    gain=10**(np.clip(magnitude,-3.,3.)*FADE/20.)
    start=i*640
    frame=np.zeros(2048)
    lo,hi=max(start-320,0),min(start+960,len(wav))
    frame[704+(lo-start):704+(hi-start)]=wav[lo:hi]
    correction=np.fft.irfft(np.fft.rfft(frame)*(gain-1))[704:1344]*TAPER
    base=wav[start:start+640]
    v=base.astype(float)+np.where(base==0,0.,correction)
    over=int(np.count_nonzero((np.abs(v)>32767)&(v!=base)))
    rounded=np.where(v==base,base,np.rint(np.clip(v,-32767,32767))).astype('<i2')
    return rounded,over

def run(words,mask,wav,books,params,ranks,geometry):
    if len(wav)!=640*len(words):
        raise ValueError('Signed wave differs from native word clock')
    pre=resample_poly(wav.astype('f8'),2,5)
    pre[1:] = pre[1:]-.68*pre[:-1]
    @lru_cache(None)
    def est(i):
        return endpoint(pre,i)
    items=[]; geometric=0
    for i,(word,m) in enumerate(zip(words,mask)):
        key=g.key(word,m)
        if key is None or key[0]!=1: continue
        if key not in geometry: geometry[key]=g.describe(key,books,ranks)
        r=geometry[key]
        if r['joint_signed_norm']<=1.e-6: continue
        geometric+=1
        if i<2 or est(i) is None or est(i-1) is None:continue
        items.append((i,r))
    waves={'source':wav,**{k:wav.copy() for k in ARMS[1:]}}
    clipped={k:0 for k in ARMS}
    for at,(i,r) in enumerate(items):
        sh=items[(at+len(items)//2)%len(items)][1]
        for arm,field,sign in [('matched',r,1),('flipped',r,-1),('displaced',sh,1)]:
            new,over=filtered(wav,i,est(i-1),est(i),field['projector'],sign*field['projection'],*params)
            waves[arm][i*640:(i+1)*640]=new
            clipped[arm]+=over
    return waves,[i for i,r in items],geometric,clipped
