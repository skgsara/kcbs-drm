# Local refinement (after blind search): 4.8 s windows of kcbs3, step 0.6 s, lag +-12 s vs pyfm, delta features.
import numpy as np, datetime as dt, sys
sys.argv=['x','kcbs3','pyfm','delta']
import importlib.util
spec=importlib.util.spec_from_file_location('xc','xcorr.py'); xc=importlib.util.module_from_spec(spec); spec.loader.exec_module(xc)
XA,t0A=xc.load('kcbs3'); XB,t0B=xc.load('pyfm')
dA=np.load('feat_kcbs3.npz'); dB=np.load('feat_pyfm.npz')
LA=10*np.log10(dA['E'].sum(1)+1e-6); LB=10*np.log10(dB['E'].sum(1)+1e-6)
H=0.05; N=96; ST=12; D=240
cands=[-0.19,1.86,-3.99,-3.09,1.06,1.11]
def utc(s): return dt.datetime(2026,12,4,*map(int,s.split(':')),tzinfo=dt.timezone.utc).timestamp()
for lo,hi in [('20:02:30','20:09:10'),('21:02:30','21:03:30'),('22:02:30','22:03:30')]:
    print('=== region',lo,hi,' cols: kcbs3 time, kcbs3 dB, pyfm dB(same PDT), best L, r, r at candidate lags',cands)
    a=int((utc(lo)-t0A-H)/H)
    while t0A+H+H*a<utc(hi):
        W=XA[a:a+N]; Wc=W-W.mean(0); sA=np.sqrt((Wc**2).sum())
        off=int(round((t0A-t0B)/H)); best=(-9,0); rc={}
        rs=[]
        for d in range(-D,D+1):
            j=a+off+d; S=XB[j:j+N]; Sc=S-S.mean(0)
            r=(Wc*Sc).sum()/(sA*np.sqrt((Sc**2).sum())+1e-12)
            L=t0B-t0A+H*(j-a); rs.append((L,r))
        rs=np.array(rs); k=np.argmax(rs[:,1])
        cr=[rs[np.argmin(abs(rs[:,0]-c)),1] for c in cands]
        tA=t0A+H+H*a; jb=a+off
        print('%s %6.1f %6.1f  L=%6.2f r=%.3f  |'%(dt.datetime.utcfromtimestamp(tA).strftime('%H:%M:%S.%f')[:-4],LA[a:a+N].mean(),LB[jb:jb+N].mean(),rs[k,0],rs[k,1]),' '.join('%6.3f'%c for c in cr))
        a+=ST
