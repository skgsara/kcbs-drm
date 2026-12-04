import numpy as np, os, sys
from scipy.ndimage import uniform_filter1d
from scipy.fft import rfft, irfft, next_fast_len
sys.path.insert(0,os.path.dirname(__file__))
from common import *
class Src:
    def __init__(s,path,hp=51,reverse=False):
        z=np.load(path)
        s.k0=int(z['k0']); F=z['F'].astype(np.float32); M=z['M'].astype(np.float32)
        s.phi=float(z['phi']) if 'phi' in z else 0.0
        s.raw=F
        if hp:
            num=uniform_filter1d(F*M[:,None],hp,axis=0,mode='constant')
            den=uniform_filter1d(M,hp,mode='constant')
            F=F-num/np.maximum(den,1e-6)[:,None]
        F[M==0]=0
        if reverse: F=F[::-1].copy(); M=M[::-1].copy()
        s.F=F; s.M=M; s.n=len(M)
    def get(s,g0,n):
        """global frame indices [g0,g0+n) -> F,M zero padded"""
        Fo=np.zeros((n,s.F.shape[1]),np.float32); Mo=np.zeros(n,np.float32)
        a=max(g0,s.k0); b=min(g0+n,s.k0+s.n)
        if b>a:
            Fo[a-g0:b-g0]=s.F[a-s.k0:b-s.k0]; Mo[a-g0:b-g0]=s.M[a-s.k0:b-s.k0]
        return Fo,Mo
def mncc(R,wr,S,ws,minfrac=0.5):
    nr=len(wr); ns=len(ws); K=ns-nr+1
    nfft=next_fast_len(ns+nr)
    X=lambda a: rfft(a,nfft,axis=0)
    cc=lambda A,B: irfft(np.conj(A)*B,nfft,axis=0)[:K]
    Wr=X(wr); Ws=X(ws)
    n=cc(Wr,Ws)
    Rw=R*wr[:,None]; Sw=S*ws[:,None]
    XRw=X(Rw); XSw=X(Sw)
    A=cc(XRw,Ws[:,None]); C=cc(X(Rw*R),Ws[:,None])
    B=cc(Wr[:,None],XSw); D=cc(Wr[:,None],X(Sw*S))
    E=cc(XRw,XSw)
    nn=np.maximum(n,1.0)[:,None]
    num=E-A*B/nn
    vr=np.maximum(C-A*A/nn,0); vs=np.maximum(D-B*B/nn,0)
    den=np.sqrt(vr*vs)
    ok=den>1e-9*np.maximum(1,np.median(den))
    r=np.where(ok,num/np.where(ok,den,1),0).mean(1)
    valid=n>=minfrac*wr.sum()-0.5
    r[~valid]=np.nan
    return r,n
def peakinfo(r,excl=100):
    """best index, best value, parabolic offset, runner-up outside +-excl frames, robust z"""
    rr=np.where(np.isnan(r),-np.inf,r)
    k=int(np.argmax(rr)); b=rr[k]
    d=0.0
    if 0<k<len(r)-1 and np.isfinite(rr[k-1]) and np.isfinite(rr[k+1]):
        den=rr[k-1]-2*b+rr[k+1]
        if den<0: d=0.5*(rr[k-1]-rr[k+1])/den
    m=rr.copy(); m[max(0,k-excl):k+excl+1]=-np.inf
    r2=np.max(m) if np.isfinite(np.max(m)) else np.nan
    f=r[np.isfinite(r)]
    med=np.median(f); mad=1.4826*np.median(np.abs(f-med))
    return k,b,d,r2,(b-med)/mad if mad>0 else np.nan
def search(ref,tgt,wins,maxlag=15000,minref=0.0,refmin_valid=0.0):
    """wins: list of global start frame indices in ref grid (960 long).
    returns list of dicts. L = tgt time - ref time"""
    out=[]
    NW=960
    for g in wins:
        R,wr=ref.get(g,NW)
        if wr.mean()<refmin_valid: continue
        gt=g-maxlag
        S,ws=tgt.get(gt,NW+2*maxlag)
        r,n=mncc(R,wr,S,ws)
        if np.all(np.isnan(r)): continue
        k,b,d,r2,z=peakinfo(r)
        L=tgt.phi-ref.phi+HOP*(k+d-maxlag)
        tref=G0+ref.phi+HOP*g
        out.append({k_:float(v_) for k_,v_ in dict(t=tref,L=L,Lint=tgt.phi-ref.phi+HOP*(k-maxlag),ncc=b,r2=r2,z=z,valid=wr.mean()).items()})
    return out
