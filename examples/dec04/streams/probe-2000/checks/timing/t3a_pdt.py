# Stream playlists: PDT increments vs EXTINF, seq gaps, receive-PDT offset
import csv, json, os
import numpy as np
from datetime import datetime, timezone
S='/home/user/kcbs-drm/work/streams/probe-2000/streams'
def pt(s): return datetime.fromisoformat(s).timestamp()
def utc(t): return datetime.fromtimestamp(t, timezone.utc).strftime('%H:%M:%S.%f')[:-3]
out={}
for n in ['kcbs','kcbs3','pyfm']:
    rows=list(csv.DictReader(open(f'{S}/{n}/segments.csv')))
    seq=np.array([int(r['seq']) for r in rows]); pdt=np.array([pt(r['program_date_time']) for r in rows])
    ext=np.array([float(r['extinf_s']) for r in rows]); rcv=np.array([pt(r['received_utc']) for r in rows])
    o=np.argsort(seq); seq,pdt,ext,rcv=seq[o],pdt[o],ext[o],rcv[o]
    dseq=np.diff(seq); dp=np.diff(pdt); resid=dp-ext[:-1]*dseq
    # cumulative: PDT - (PDT0 + cumsum EXTINF)
    cum=pdt-(pdt[0]+np.concatenate([[0],np.cumsum(ext[:-1])]))
    off=pdt-rcv
    print(f'== {n}: {len(seq)} segs seq {seq[0]}..{seq[-1]} gaps(dseq!=1)={int((dseq!=1).sum())} dup={int((dseq==0).sum())}')
    print(f'  PDT {utc(pdt[0])}..{utc(pdt[-1])} ; dPDT-EXTINF: min {resid.min()*1e3:.1f} ms max {resid.max()*1e3:.1f} ms; |.|>20ms: {int((np.abs(resid)>0.02).sum())}; cum drift end {cum[-1]*1e3:.1f} ms')
    big=np.where(np.abs(resid)>0.005)[0]
    for i in big[:20]: print('   resid', seq[i],'->',seq[i+1], utc(pdt[i+1]), f'{resid[i]*1e3:.2f} ms')
    ext_vals,ext_cnt=np.unique(np.round(ext,6),return_counts=True); print('  EXTINF values',dict(zip(ext_vals.tolist(),ext_cnt.tolist())))
    # PDT - receive: rolling
    print(f'  PDT-receive: first {off[0]:.3f} median {np.median(off):.3f} last {off[-1]:.3f}')
    # minimum envelope of offset per 2-min bin (receive delays only add) -> lower envelope = PDT - earliest possible receive
    tb=np.floor((pdt-pdt[0])/120).astype(int)
    env=[(utc(pdt[tb==b][0]), round(float(off[tb==b].min()),3), round(float(np.median(off[tb==b])),3)) for b in np.unique(tb)]
    out[n]=dict(env=env)
    for e in env: print('   bin',e)
json.dump(out,open(os.path.dirname(os.path.abspath(__file__))+'/t3a_pdt.json','w'),indent=1)
