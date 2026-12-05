# Counter-rule time vs IQ time via Dream record index (record ~ one 400 ms DRM frame)
import json, glob, os
import numpy as np
from datetime import datetime, timezone
P='/home/user/kcbs-drm/work/streams/probe-2000'
C_REF=44000000; T_REF=1795934381.232
def utc(t): return datetime.fromtimestamp(t, timezone.utc).strftime('%H:%M:%S.%f')[:-3]
out=[]
for d in sorted(glob.glob(P+'/keyed/*/report.json')):
    name=os.path.basename(os.path.dirname(d))
    rep=json.load(open(d)); fc=rep['first_counter']
    r=json.load(open(P+'/iq/'+name+'.wav.json'))
    sr=r['sample_rate_hz']; fs,fns=r['first_timestamp_sample_and_unix_ns']
    start=fns/1e9-fs/sr
    nrec=os.path.getsize(os.path.dirname(d)+'/rx/rf/msc.bin')//732
    prov=json.load(open(os.path.dirname(d)+'/rx/transport/provenance.json'))
    cp={}
    for k,v in prov.items():
        c,ph,pk=map(int,k.split(','))
        for path,rec in v:
            cp.setdefault((c,ph),set()).add(rec)
    keys=sorted(cp)
    c=np.array([k[0] for k in keys]); ph=np.array([k[1] for k in keys])
    rec=np.array([min(cp[k]) for k in keys]); nmulti=sum(len(cp[k])>1 for k in keys)
    trule=T_REF+(c-C_REF)*1.2+0.4*ph
    tiq=start+0.4*rec
    diff=trule-tiq
    # tick vs record: 3*c+ph - rec should be constant if no sync loss
    tick=3*c+ph; tr=tick-rec
    vals,cnts=np.unique(tr,return_counts=True)
    t0=T_REF+(fc-C_REF)*1.2
    # record index of first counter
    fr=[min(cp[k]) for k in keys if k[0]==fc]
    out.append(dict(name=name,nrec=nrec,expected_frames=r['sample_seconds']/0.4,first_counter=fc,first_rec=(min(fr) if fr else None),
        t0=utc(t0), t0_minus_start=round(t0-start,4),
        t0_minus_start_minus_0p4rec=(round(t0-start-0.4*min(fr),4) if fr else None),
        diff_median=round(float(np.median(diff)),4), diff_min=round(float(diff.min()),4), diff_max=round(float(diff.max()),4),
        tick_minus_rec=dict(zip(vals.tolist(),cnts.tolist())), multi_rec_keys=int(nmulti),
        first_utc=utc(trule.min()), last_utc=utc(trule.max())))
for o in out: print(json.dumps(o))
json.dump(out,open(os.path.dirname(os.path.abspath(__file__))+'/t1b_records.json','w'),indent=1)
