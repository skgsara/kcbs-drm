# Per-packet IQ timestamps: residual vs nominal sample clock, jumps, drift
import json, glob, os
import numpy as np
from datetime import datetime, timezone
P='/home/user/kcbs-drm/work/streams/probe-2000'
def utc(t): return datetime.fromtimestamp(t, timezone.utc).strftime('%H:%M:%S.%f')[:-3]
res=[]
for j in sorted(glob.glob(P+'/iq/*.wav.json')):
    r=json.load(open(j)); name=os.path.basename(j)[:-9]
    if not r.get('first_timestamp_sample_and_unix_ns'): 
        res.append(dict(name=name,note='no timestamps',error=r.get('error'))); continue
    sr=r['sample_rate_hz']
    a=np.genfromtxt(P+'/iq/'+r['packet_timing_file'],delimiter=',',skip_header=1,dtype=np.float64,filling_values=np.nan)
    if a.ndim==1: a=a[None,:]
    off=a[:,0]; ns=a[:,2]
    ok=~np.isnan(ns)
    # use integer arithmetic for ns
    raw=np.genfromtxt(P+'/iq/'+r['packet_timing_file'],delimiter=',',skip_header=1,dtype=np.int64,filling_values=-1)
    if raw.ndim==1: raw=raw[None,:]
    o=raw[ok,0]; t=raw[ok,2]
    fs,fns=r['first_timestamp_sample_and_unix_ns']
    resid_ns=(t-fns)-np.round((o-fs)*1e9/sr).astype(np.int64)
    d=np.diff(resid_ns)
    big=np.where(np.abs(d)>1e9/sr)[0]
    # linear drift fit (ppm)
    if len(o)>10:
        p=np.polyfit((o-fs)/sr,resid_ns/1e3,1); ppm=p[0]
    else: ppm=float('nan')
    # gaps in sample offsets (contiguity of the file)
    so=raw[:,0]; sp=raw[:,1]
    contig=bool(np.all(so[1:]==so[:-1]+sp[:-1]))
    res.append(dict(name=name,packets=len(raw),ts=int(ok.sum()),untimestamped_idx=np.where(~ok)[0].tolist()[:12],
        resid_us_min=round(resid_ns.min()/1e3,2),resid_us_max=round(resid_ns.max()/1e3,2),resid_us_end=round(resid_ns[-1]/1e3,2),
        drift_us_per_s=round(ppm,4), n_step_gt_1sample=int(len(big)),
        steps=[(utc(t[i+1]/1e9),round(d[i]/1e3,2)) for i in big[:8]],
        receipt_jumps=r.get('timestamp_jumps_over_one_sample'),receipt_max_jump_ns=r.get('max_abs_timestamp_jump_ns'),
        offsets_contiguous=contig, start_utc=utc(fns/1e9-fs/sr),error=r.get('error')))
for x in res: print(json.dumps(x))
json.dump(res,open(os.path.dirname(os.path.abspath(__file__))+'/t1c_iqtiming.json','w'),indent=1)
