# SDC time entities (transmitter clock, minute resolution) vs counter rule, via Dream SDC block index ~ record/3
import json, glob, os
import numpy as np
from datetime import datetime, timezone, timedelta
P='/home/user/kcbs-drm/work/streams/probe-2000/keyed'
C_REF=44000000; T_REF=1795934381.232
def utc(t): return datetime.fromtimestamp(t, timezone.utc).strftime('%H:%M:%S')
for d in sorted(glob.glob(P+'/*/report.json')):
    name=os.path.basename(os.path.dirname(d))
    rx=os.path.dirname(d)+'/rx/'
    s=json.load(open(rx+'signalling.json'))
    ents={e['raw_hex']:e for e in s['sdc_entities'] if e.get('type')==8}
    occ=s.get('time_entity_occurrences',[])
    prov=json.load(open(rx+'transport/provenance.json'))
    K=set()
    for k,v in prov.items():
        c,ph,_=map(int,k.split(','))
        for _,rec in v: K.add(3*c+ph-rec)
    if len(K)!=1 or not occ: print(name,'K',K,'occ',len(occ)); continue
    K=K.pop()
    nrec=os.path.getsize(rx+'rf/msc.bin')//732
    nsdc=sum(s['blocks']['SDC'].values()) if isinstance(s['blocks']['SDC'],dict) else None
    diffs=[]
    for o in occ:
        e=ents.get(o['raw_hex']); 
        if not e: continue
        m=datetime.strptime(e['signalled_utc_minute'],'%Y-%m-%dT%H:%MZ').replace(tzinfo=timezone.utc).timestamp()
        b=o['sdc_block_index']
        tick=3*b+K; c=tick//3
        trule=T_REF+(c-C_REF)*1.2
        diffs.append(trule-(m-9*3600))
    diffs=np.array(diffs)
    print(name,'nrec',nrec,'SDC blocks',s['blocks']['SDC'],'n_time',len(diffs),'rule - (signalled minute - 9h): min %.1f max %.1f s'%(diffs.min(),diffs.max()), 'step between markers', sorted(set(np.round(np.diff(diffs),1).tolist())))
