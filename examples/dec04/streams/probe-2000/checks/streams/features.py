# Decode one HLS stream (all segments concatenated in seq order) to 12 kHz mono and compute
# log band energies (50 ms hop, 100 ms Hann) + per-second RMS. Keeps only feature arrays.
import csv, sys, subprocess, threading, datetime as dt, numpy as np, json
P='/home/user/kcbs-drm/work/streams/probe-2000/streams'
name=sys.argv[1]
FS=12000; HOP=600; WIN=1200; NB=20
rows=list(csv.DictReader(open(f'{P}/{name}/segments.csv')))
rows.sort(key=lambda r:int(r['seq']))
seq=np.array([int(r['seq']) for r in rows])
assert np.all(np.diff(seq)==1)
pdt=np.array([dt.datetime.fromisoformat(r['program_date_time']).timestamp() for r in rows])
ext=np.array([float(r['extinf_s']) for r in rows])
files=[f'{P}/{name}/index{s}.ts' for s in seq]
cmd=['ffmpeg','-hide_banner','-loglevel','error','-f','mpegts','-i','pipe:0','-vn',
     '-af','pan=mono|c0=0.5*c0+0.5*c1,aresample=12000:resampler=soxr','-f','f32le','pipe:1']
p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE)
def writer():
    for f in files:
        with open(f,'rb') as fh: p.stdin.write(fh.read())
    p.stdin.close()
th=threading.Thread(target=writer); th.start()
# band edges
edges=np.geomspace(150,5500,NB+1)
freqs=np.fft.rfftfreq(WIN,1/FS)
B=np.zeros((NB,len(freqs)),np.float32)
for b in range(NB):
    B[b]=(freqs>=edges[b])&(freqs<edges[b+1])
win=np.hanning(WIN).astype(np.float32)
feats=[]; sec_ms=[]; peak=[]
buf=np.zeros(0,np.float32); total=0
CH=FS*30
carry_sec=np.zeros(0,np.float32)
while True:
    raw=p.stdout.read(CH*4)
    if not raw: break
    x=np.frombuffer(raw,np.float32)
    total+=len(x)
    # per-second mean square
    cs=np.concatenate([carry_sec,x]); n=len(cs)//FS
    if n: 
        seg=cs[:n*FS].reshape(n,FS).astype(np.float64)
        sec_ms.append((seg**2).mean(1)); peak.append(np.abs(seg).max(1))
    carry_sec=cs[n*FS:]
    buf=np.concatenate([buf,x])
    nf=(len(buf)-WIN)//HOP+1
    if nf>0:
        idx=np.arange(nf)[:,None]*HOP+np.arange(WIN)[None,:]
        fr=buf[idx]*win
        S=np.abs(np.fft.rfft(fr,axis=1))**2
        E=S@B.T
        feats.append(E.astype(np.float32))
        buf=buf[nf*HOP:]
p.wait(); th.join()
E=np.concatenate(feats)
ms=np.concatenate(sec_ms); pk=np.concatenate(peak)
# frame k center time: PDT0 + (k*HOP + WIN/2)/FS
np.savez_compressed(f'feat_{name}.npz',E=E,ms=ms,pk=pk,t0=pdt[0],hop=HOP/FS,win=WIN/FS,edges=edges,
                    total=total,seq=seq,pdt=pdt,ext=ext)
info=dict(name=name,nseg=len(seq),total_samples=total,decoded_s=total/FS,sum_extinf=float(ext.sum()),
          pdt_span=float(pdt[-1]+ext[-1]-pdt[0]),nframes=len(E))
print(json.dumps(info))
