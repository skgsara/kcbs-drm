import numpy as np, json, datetime as dt, os
W='/home/user/kcbs-drm/examples/dec04/streams/probe-2000/checks/am-kcbs3-drm'
P='/home/user/kcbs-drm/work/streams/probe-2000'
G0=dt.datetime(2026,12,4,19,50,0,tzinfo=dt.timezone.utc).timestamp()
HOP=0.02; FS=8000; NWIN=160; NFFT=256
C_REF=44000000; T_REF=1795934381.232
def utc(t):
    return dt.datetime.fromtimestamp(t,dt.timezone.utc).strftime('%H:%M:%S.%f')[:-4]
def mel(f): return 2595*np.log10(1+f/700.)
def imel(m): return 700*(10**(m/2595.)-1)
def melfb(nb=20,fmin=150.,fmax=3800.):
    f=np.fft.rfftfreq(NFFT,1/FS)
    edges=imel(np.linspace(mel(fmin),mel(fmax),nb+2))
    fb=np.zeros((nb,len(f)))
    for b in range(nb):
        lo,c,hi=edges[b],edges[b+1],edges[b+2]
        fb[b]=np.clip(np.minimum((f-lo)/(c-lo),(hi-f)/(hi-c)),0,None)
    return fb
FB=melfb()
HANN=np.hanning(NWIN+2)[1:-1]
def feats(x,ts0,chunk=200000,phi=0.0):
    """x: float audio at 8 kHz, sample 0 at UTC ts0. Frame k covers [G0+phi+0.02k, +0.02).
    returns k_first, logE [n,nb] float32"""
    kf=int(np.ceil((ts0-G0-phi)/HOP-1e-9))
    off=int(round((G0+phi+kf*HOP-ts0)*FS))
    if off>=NWIN: kf+=1; off-=NWIN
    n=(len(x)-off)//NWIN
    out=np.empty((n,FB.shape[0]),np.float32)
    for a in range(0,n,chunk):
        b=min(n,a+chunk)
        fr=x[off+a*NWIN:off+b*NWIN].reshape(b-a,NWIN)*HANN
        Pw=np.abs(np.fft.rfft(fr,NFFT,axis=1))**2
        out[a:b]=np.log10(Pw@FB.T+1e-9)
    return kf,out
def am_t0(rx_start):
    r=json.load(open(f'{P}/iq/{rx_start}.wav.json'))
    s,ns=r['first_timestamp_sample_and_unix_ns']
    return ns/1e9 - s/r['sample_rate_hz'], r
def drm_t0(keyed_dir):
    r=json.load(open(keyed_dir+'/report.json'))
    return T_REF+(r['first_counter']-C_REF)*1.2, r
