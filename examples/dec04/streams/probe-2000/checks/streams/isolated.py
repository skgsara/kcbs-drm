import numpy as np, datetime as dt, sys, importlib.util
sys.argv=['x','kcbs3','pyfm','delta']
spec=importlib.util.spec_from_file_location('xc','xcorr.py'); xc=importlib.util.module_from_spec(spec); spec.loader.exec_module(xc)
XA,t0A=xc.load('kcbs3'); XB,t0B=xc.load('pyfm')
dA=np.load('feat_kcbs3.npz'); dB=np.load('feat_pyfm.npz')
LA=10*np.log10(dA['E'].sum(1)+1e-6); LB=10*np.log10(dB['E'].sum(1)+1e-6)
H=0.05; N=96; ST=12
def utc(s): return dt.datetime(2026,12,4,*map(int,s.split(':')),tzinfo=dt.timezone.utc).timestamp()
off=int(round((t0A-t0B)/H))
for lo,hi,Lc in [('21:43:25','21:44:05',108.41),('22:02:05','22:02:35',333.86),('22:02:05','22:02:35',-497.94)]:
    print('=== kcbs3',lo,hi,'around L',Lc)
    a=int((utc(lo)-t0A-H)/H)
    while t0A+H+H*a<utc(hi):
        W=XA[a:a+N]; Wc=W-W.mean(0); sA=np.sqrt((Wc**2).sum()); out=[]
        # full blind range for this short window too, report best and best within +-1 s of Lc
        best=(-1,0); loc=(-1,0)
        for d in range(-12000,12001):
            j=a+off+d
            if j<0 or j+N>len(XB): continue
            S=XB[j:j+N]; Sc=S-S.mean(0); r=(Wc*Sc).sum()/(sA*np.sqrt((Sc**2).sum())+1e-12); L=t0B-t0A+H*(j-a)
            if r>best[0]: best=(r,L)
            if abs(L-Lc)<1 and r>loc[0]: loc=(r,L)
        print('%s lev %6.1f  blind best r %.3f L %8.2f | near Lc r %.3f L %8.2f'%(dt.datetime.utcfromtimestamp(t0A+H+H*a).strftime('%H:%M:%S.%f')[:-4],LA[a:a+N].mean(),best[0],best[1],loc[0],loc[1]))
        a+=ST*4
