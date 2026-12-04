# Blind stream-vs-stream lag search on log band energies, 19.2 s windows, lag [-600,+600] s,
# with time-reversed A-window null. L = t_B - t_A (PDT-based UTC).
import numpy as np, sys, datetime as dt, csv
HOP=0.05; N=384; D=12000; FLOOR=1e-6
STEP=384
MODE=sys.argv[3] if len(sys.argv)>3 else 'log'
def load(s):
    d=np.load(f'feat_{s}.npz'); X=np.log10(d['E'].astype(np.float64)+FLOOR)*10
    if MODE in ('delta','shape','dshape'):
        fl=np.median(X.mean(1))-40.0          # clip floor 40 dB below median frame level
        X=np.maximum(X,fl)
    if MODE in ('shape','dshape'):
        X=X-X.mean(1,keepdims=True)
    if MODE in ('delta','dshape'):
        Y=np.zeros_like(X); Y[1:-1]=X[2:]-X[:-2]; X=Y
    return X, float(d['t0'])
def run(a,b):
    XA,t0A=load(a); XB,t0B=load(b)
    nB=len(XB)
    cs=np.vstack([np.zeros((1,XB.shape[1])),np.cumsum(XB,0)]); cs2=np.vstack([np.zeros((1,XB.shape[1])),np.cumsum(XB**2,0)])
    off=int(round((t0A-t0B)/HOP))
    rows=[]
    for w in range((len(XA)-N)//STEP+1):
        a0=w*STEP; W=XA[a0:a0+N]; Wc=W-W.mean(0); sA=np.sqrt((Wc**2).sum())
        tA=t0A+HOP+HOP*a0
        rec=dict(win=w,tA=tA,utcA=dt.datetime.utcfromtimestamp(tA).strftime('%H:%M:%S.%f')[:-4],
                 sdA=float(Wc.std()),levA=float(W.mean()))
        jlo=max(0,a0+off-D); jhi=min(nB-N,a0+off+D)
        if sA<1e-9 or jhi<jlo: rows.append(rec); continue
        seg=XB[jlo:jhi+N]; M=jhi-jlo+1
        nf=1<<int(np.ceil(np.log2(len(seg)+N)))
        FS=np.fft.rfft(seg,nf,axis=0)
        j=np.arange(jlo,jhi+1)
        S1=cs[j+N]-cs[j]; S2=cs2[j+N]-cs2[j]
        varB=(S2-S1**2/N).sum(1); den=np.sqrt(np.maximum(varB,1e-12))*sA
        Lag=t0B-t0A+HOP*(j-a0)
        for tag,Wx in (('',Wc),('null_',Wc[::-1])):
            num=np.fft.irfft((FS*np.conj(np.fft.rfft(Wx,nf,axis=0))).sum(1),nf)[:M]
            r=num/den
            k=int(np.argmax(r)); rs=np.sort(r)
            rec[tag+'r']=float(r[k]); rec[tag+'L']=float(Lag[k])
            rec[tag+'med']=float(np.median(r)); rec[tag+'mad']=float(np.median(abs(r-np.median(r)))*1.4826)
            # second-best peak outside +-2 s of best
            far=np.abs(Lag-Lag[k])>2.0
            rec[tag+'r2']=float(r[far].max()) if far.any() else np.nan
            if tag=='':
                k0=int(np.argmin(abs(Lag))); rec['r_at_L0']=float(r[k0]); rec['L0']=float(Lag[k0])
        rec['Lmin']=float(Lag[0]); rec['Lmax']=float(Lag[-1])
        rows.append(rec)
    keys=['win','utcA','tA','levA','sdA','r','L','r2','med','mad','null_r','null_L','null_r2','r_at_L0','L0','Lmin','Lmax']
    with open(f'xc_{a}_vs_{b}'+('' if MODE=='log' else '_'+MODE)+('' if N==384 and STEP==384 else f'_N{N}_S{STEP}')+'.csv','w') as f:
        wr=csv.writer(f); wr.writerow(keys)
        for r in rows: wr.writerow([('%.4f'%r[k] if isinstance(r.get(k),float) else r.get(k,'')) for k in keys])
    return rows
if __name__=='__main__':
    if len(sys.argv)>4: N=int(sys.argv[4]); STEP=int(sys.argv[5])
    run(sys.argv[1],sys.argv[2])
