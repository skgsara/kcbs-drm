# Masked normalised cross-correlation of feature tracks; blind global search then windowed tracking.
import numpy as np, sys, json, os
from scipy.signal import fftconvolve
from datetime import datetime, timezone
D=os.path.dirname(os.path.abspath(__file__))+'/feat/'
E=datetime(2026,12,4,21,40,tzinfo=timezone.utc).timestamp(); H=0.005
def utc(t): return datetime.fromtimestamp(t, timezone.utc).strftime('%H:%M:%S')
def load(k):
    z=np.load(D+k+'.npz'); return int(z['n0']),z['le'].astype(np.float64),z['m'].astype(bool)
def ncc(x,mx,y,my):
    """r[k] for k = j - i (y index minus x index), full range. x,y local arrays."""
    def corr(a,b): return fftconvolve(b,a[::-1],mode='full')  # index (len(a)-1)+k
    xm=x*mx; ym=y*my; mxf=mx.astype(float); myf=my.astype(float)
    N=corr(mxf,myf); Sx=corr(xm,myf); Sy=corr(mxf,ym); Sxx=corr(xm*x,myf); Syy=corr(mxf,ym*y); Sxy=corr(xm,ym)
    with np.errstate(invalid='ignore',divide='ignore'):
        num=Sxy-Sx*Sy/N; den=np.sqrt(np.maximum(Sxx-Sx**2/N,0)*np.maximum(Syy-Sy**2/N,0))
        r=num/den
    r[N<200]=np.nan
    k=np.arange(-(len(x)-1),len(y))
    return k,r,N
def pair(xk,yk,lag_lo,lag_hi,win=120.0,step=30.0,track=8.0,minN=1500):
    nx,x,mx=load(xk); ny,y,my=load(yk)
    # blind: whole overlap, lags in [lag_lo,lag_hi]
    k,r,N=ncc(x,mx,y,my); lag=(k+ny-nx)*H
    sel=(lag>=lag_lo)&(lag<=lag_hi)&np.isfinite(r)&(N>=minN)
    i=np.argmax(np.where(sel,r,-9)); L0=lag[i]
    # second-best peak outside +-2 s
    s2=sel&(np.abs(lag-L0)>2); j=np.argmax(np.where(s2,r,-9))
    out=dict(x=xk,y=yk,blind_range=(lag_lo,lag_hi),blind_best=(round(float(L0),3),round(float(r[i]),4),int(N[i])),
             blind_second=(round(float(lag[j]),3),round(float(r[j]),4)) if s2.any() else None, track=[])
    # tracking windows over x time
    t_start=E+nx*H; t_end=E+(nx+len(x))*H
    t=t_start
    while t+win<=t_end+1e-9:
        a=int(round((t-t_start)/H)); b=a+int(round(win/H))
        xs=x[a:b]; ms=mx[a:b]
        if ms.sum()>=minN:
            # y segment covering lags L0+-track
            ya=a+nx-ny+int(round((L0-track)/H)); yb=b+nx-ny+int(round((L0+track)/H))
            ya_c=max(ya,0); yb_c=min(yb,len(y))
            if yb_c-ya_c>(b-a):
                k2,r2,N2=ncc(xs,ms,y[ya_c:yb_c],my[ya_c:yb_c])
                lag2=(k2+ya_c+ny-(a+nx))*H
                s=(np.abs(lag2-L0)<=track)&np.isfinite(r2)&(N2>=0.8*ms.sum())
                if s.any():
                    i2=np.argmax(np.where(s,r2,-9))
                    # parabolic refinement
                    fr=0.0
                    if 0<i2<len(r2)-1 and np.isfinite(r2[i2-1]) and np.isfinite(r2[i2+1]):
                        den=r2[i2-1]-2*r2[i2]+r2[i2+1]
                        if den<0: fr=0.5*(r2[i2-1]-r2[i2+1])/den
                    s3=s&(np.abs(lag2-lag2[i2])>0.1); i3=np.argmax(np.where(s3,r2,-9))
                    out['track'].append((utc(t),utc(t+win),round(float(lag2[i2]+fr*H),3),round(float(r2[i2]),3),round(float(r2[i3]),3),round(float(lag2[i3]),2),int(ms.sum())))
        t+=step
    return out
if __name__=='__main__':
    xk,yk=sys.argv[1],sys.argv[2]; lo,hi=float(sys.argv[3]),float(sys.argv[4])
    win=float(sys.argv[5]) if len(sys.argv)>5 else 120.0
    o=pair(xk,yk,lo,hi,win=win)
    print(json.dumps({k:v for k,v in o.items() if k!='track'}))
    print('  window(x time)       lag   r    r_2nd(>0.1s away) lag_2nd  nvalid')
    for tr in o['track']: print('  ',tr)
    os.makedirs(os.path.dirname(os.path.abspath(__file__))+'/xc',exist_ok=True)
    json.dump(o,open(os.path.dirname(os.path.abspath(__file__))+f'/xc/{xk}__{yk}.json','w'),indent=1)
