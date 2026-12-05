# Build band-energy features (20 ms window, 5 ms hop) on a common UTC grid for DRM, AM and stream audio.
import json, os, sys, subprocess, csv
import numpy as np, soundfile as sf
from scipy.signal import butter, sosfilt
from datetime import datetime, timezone
PR='/home/user/kcbs-drm/work/streams/probe-2000'
OUT=os.path.dirname(os.path.abspath(__file__))+'/feat'
os.makedirs(OUT,exist_ok=True)
C_REF=44000000; T_REF=1795934381.232
E=datetime(2026,12,4,21,40,tzinfo=timezone.utc).timestamp()   # grid epoch
H=0.005; WIN=0.020
def feat(x,fs,ts,valid=None):
    """x: float32 mono, sample0 at UTC ts. returns (n0, logE, mask) with grid index n0 (t=E+n*H is window centre)."""
    sos=butter(4,[300,3000],btype='band',fs=fs,output='sos')
    y=sosfilt(sos,x.astype(np.float64))
    c=np.concatenate([[0.0],np.cumsum(y*y)])
    vc=None
    if valid is not None: vc=np.concatenate([[0],np.cumsum(~valid)])
    t_first=ts+WIN/2; t_last=ts+len(x)/fs-WIN/2
    n0=int(np.ceil((t_first-E)/H)); n1=int(np.floor((t_last-E)/H))
    n=np.arange(n0,n1+1); tc=E+n*H
    a=np.round((tc-WIN/2-ts)*fs).astype(np.int64); b=a+int(round(WIN*fs))
    en=(c[b]-c[a])/(b-a)
    m=np.ones(len(n),bool)
    if vc is not None: m=(vc[b]-vc[a])==0
    m&=en>0
    le=np.log10(en+1e-12)
    return n0,le.astype(np.float32),m
def drm(name):
    d=f'{PR}/keyed/{name}/'
    fc=json.load(open(d+'report.json'))['first_counter']; t0=T_REF+(fc-C_REF)*1.2
    w=np.fromfile(d+'keyed.192','<u2'); good=[]; i=0
    while i<len(w):
        L=int(w[i+1]); good.append(w[i]==0x6b21 and L>0); i+=2+L
    good=np.array(good)
    x,fs=sf.read(d+'keyed.wav',dtype='float32')
    valid=np.repeat(good,int(0.02*fs))[:len(x)]
    if len(valid)<len(x): x=x[:len(valid)]
    return feat(x,fs,t0,valid)
def am(name):
    r=json.load(open(f'{PR}/iq/{name}.wav.json'))
    s,ns=r['first_timestamp_sample_and_unix_ns']; ts=ns/1e9-s/r['sample_rate_hz']
    x,fs=sf.read(f'{PR}/amwav/{name}.wav',dtype='float32')
    if x.ndim>1: x=x[:,0]
    return feat(x,fs,ts,None)
def stream(sname,t_from,t_to):
    rows=[r for r in csv.DictReader(open(f'{PR}/streams/{sname}/segments.csv'))]
    rows.sort(key=lambda r:int(r['seq']))
    pdt=lambda r: datetime.fromisoformat(r['program_date_time']).timestamp()
    sel=[r for r in rows if t_from<=pdt(r)<=t_to]
    data=b''.join(open(f"{PR}/streams/{sname}/index{r['seq']}.ts",'rb').read() for r in sel)
    p=subprocess.run(['ffmpeg','-v','error','-f','mpegts','-i','pipe:0','-ac','1','-ar','12000','-f','s16le','pipe:1'],input=data,capture_output=True)
    x=np.frombuffer(p.stdout,dtype='<i2').astype(np.float32)/32768
    exp=sum(float(r['extinf_s']) for r in sel)
    print(sname,'decoded',len(x)/12000,'s; EXTINF sum',round(exp,4),'stderr',p.stderr[:200])
    return feat(x,12000,pdt(sel[0]),None)
if __name__=='__main__':
    kind,name=sys.argv[1],sys.argv[2]
    if kind=='drm': n0,le,m=drm(name)
    elif kind=='am': n0,le,m=am(name)
    else:
        t_from=datetime.fromisoformat(sys.argv[3]).timestamp(); t_to=datetime.fromisoformat(sys.argv[4]).timestamp()
        n0,le,m=stream(name,t_from,t_to)
    np.savez_compressed(f'{OUT}/{kind}-{name}.npz',n0=n0,le=le,m=m)
    print(kind,name,'n0',n0,'len',len(le),'valid',int(m.sum()))
