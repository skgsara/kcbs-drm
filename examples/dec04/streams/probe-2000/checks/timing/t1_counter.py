import json, glob, os, csv, sys
import numpy as np
P='/home/user/kcbs-drm/work/streams/probe-2000'
C_REF=44000000; T_REF=1795934381.232
from datetime import datetime, timezone
def utc(t): return datetime.fromtimestamp(t, timezone.utc).strftime('%H:%M:%S.%f')[:-3]
rows=[]
for d in sorted(glob.glob(P+'/keyed/*/report.json')):
    name=os.path.basename(os.path.dirname(d))
    rep=json.load(open(d))
    fc=rep['first_counter']
    t0=T_REF+(fc-C_REF)*1.2
    rj=P+'/iq/'+name+'.wav.json'
    r=json.load(open(rj))
    sr=r['sample_rate_hz']
    fs,fns=r['first_timestamp_sample_and_unix_ns']
    ls,lns=r['last_timestamp_sample_and_unix_ns']
    start=fns/1e9-fs/sr
    # rate check: last-first timestamps vs samples
    span_ts=(lns-fns)/1e9; span_s=(ls-fs)/sr
    started=datetime.fromisoformat(r['started_utc']).timestamp()
    # wav length
    import soundfile as sf
    info=sf.info(os.path.dirname(d)+'/keyed.wav')
    rows.append((name,fc,t0,start,t0-start,span_ts-span_s,r.get('timestamp_jumps_over_one_sample'),r.get('max_abs_timestamp_jump_ns'),r.get('timestamped_packets'),r.get('packets'),r.get('sample_seconds'),r.get('error'),started-start,info.frames/info.samplerate,rep['timeline_seconds']))
print('name first_counter t0_utc iqstart_utc t0-start(s) (counter mod: (t0-start)) drift_ts-samples(ms) jumps maxjump_ns tsp/pk sample_s err started-start wav_s timeline_s')
for x in rows:
    print(x[0],x[1],utc(x[2]),utc(x[3]),'%.4f'%x[4],'%.3fms'%(x[5]*1e3),x[6],x[7],'%s/%s'%(x[8],x[9]),x[10],x[11],'%.3f'%x[12],'%.2f'%x[13],x[14])
d=np.array([x[4] for x in rows])
print('t0-start: min %.4f max %.4f mean %.4f std %.4f'%(d.min(),d.max(),d.mean(),d.std()))
