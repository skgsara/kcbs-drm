# Upper envelope of PDT - receive (earliest fetch) in windows; look for steps 21:55-22:40
import csv, json, os
import numpy as np
from datetime import datetime, timezone
S='/home/user/kcbs-drm/work/streams/probe-2000/streams'
def pt(s): return datetime.fromisoformat(s).timestamp()
def utc(t): return datetime.fromtimestamp(t, timezone.utc).strftime('%H:%M:%S')
day=pt('2026-12-04T00:00:00+00:00')
res={}
for n in ['kcbs','kcbs3','pyfm']:
    rows=list(csv.DictReader(open(f'{S}/{n}/segments.csv')))
    pdt=np.array([pt(r['program_date_time']) for r in rows]); ext=np.array([float(r['extinf_s']) for r in rows]); rcv=np.array([pt(r['received_utc']) for r in rows])
    off=pdt-rcv
    drc=np.diff(rcv)
    print(n,'rcv interval quantiles',np.round(np.quantile(drc,[0,.05,.25,.5,.75,.95,1]),3))
    W=50  # segments (~5 min)
    sel=np.where(pdt>=pt('2026-12-04T21:40:00+00:00'))[0]
    out=[]
    for k in range(sel[0],len(pdt)-W+1,10):
        w=slice(k,k+W); o=off[w]
        out.append((utc(pdt[k]),utc(pdt[k+W-1]),round(float(o.max()),3),round(float(np.quantile(o,.9)),3),round(float(np.median(o)),3)))
    res[n]=out
    print(n,'window(PDT utc) max p90 median of PDT-rcv')
    for x in out: print('  ',x)
json.dump(res,open(os.path.dirname(os.path.abspath(__file__))+'/t3b_rcv.json','w'),indent=1)
