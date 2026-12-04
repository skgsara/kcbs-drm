# PTS continuity inside/across TS segments and decoded sample counts vs EXTINF
import csv, json, os, subprocess, sys
import numpy as np
from datetime import datetime, timezone
S='/home/user/kcbs-drm/work/streams/probe-2000/streams'
OUT=os.path.dirname(os.path.abspath(__file__))
def pt(s): return datetime.fromisoformat(s).timestamp()
def utc(t): return datetime.fromtimestamp(t, timezone.utc).strftime('%H:%M:%S.%f')[:-3]
T0=pt(sys.argv[2]) if len(sys.argv)>2 else pt('2026-12-04T21:50:00+00:00')
T1=pt(sys.argv[3]) if len(sys.argv)>3 else pt('2026-12-04T22:41:00+00:00')
n=sys.argv[1]
rows=[r for r in csv.DictReader(open(f'{S}/{n}/segments.csv')) if T0<=pt(r['program_date_time'])<=T1]
rows.sort(key=lambda r:int(r['seq']))
recs=[]
for r in rows:
    f=f"{S}/{n}/index{r['seq']}.ts"
    p=subprocess.run(['ffprobe','-v','error','-select_streams','a:0','-show_entries','packet=pts,duration:frame=pts,nb_samples,sample_rate','-show_packets','-show_frames','-of','json',f],capture_output=True,text=True)
    j=json.loads(p.stdout)
    pf=j.get('packets_and_frames',[])
    pk=[(int(x['pts']),int(x.get('duration',0))) for x in pf if x['type']=='packet']
    fr=[(int(x['pts']) if 'pts' in x else None,int(x['nb_samples']),int(x.get('sample_rate',0))) for x in pf if x['type']=='frame']
    pts=np.array([a for a,_ in pk]); dur=np.array([b for _,b in pk])
    dp=np.diff(pts)
    rec=dict(seq=int(r['seq']),pdt=pt(r['program_date_time']),ext=float(r['extinf_s']),rcv=pt(r['received_utc']),
             npk=len(pk),first_pts=int(pts[0]),end_pts=int(pts[-1]+dur[-1]),
             inner_irregular=int((dp!=dur[:-1]).sum()),inner_dp_set=sorted(set(dp.tolist())),
             nframes=len(fr),samples=int(sum(x[1] for x in fr)),srs=sorted(set(x[2] for x in fr)),
             frame_pts_irregular=int((np.diff([x[0] for x in fr if x[0] is not None])!=1920).sum()) if len(fr)>1 else 0,
             stderr=p.stderr.strip()[:200])
    recs.append(rec)
# across-file continuity
print(f'== {n}: {len(recs)} segments PDT {utc(recs[0]["pdt"])} .. {utc(recs[-1]["pdt"])}')
WR=2**33
bad=0
pts_minus_pdt=[]
for a,b in zip(recs[:-1],recs[1:]):
    gap=(b['first_pts']-a['end_pts'])%WR
    if gap>WR//2: gap-=WR
    a['gap_to_next_ticks']=gap
    if gap!=0:
        bad+=1; print('  PTS gap',a['seq'],'->',b['seq'],'PDT',utc(b['pdt']),gap,'ticks =',round(gap/90000,4),'s')
for r in recs:
    pts_minus_pdt.append(r['first_pts']/90000.0 - r['pdt'])
pm=np.array(pts_minus_pdt); pm=pm-pm[0]
# unwrap 2^33 wrap
pm=np.where(pm<-WR/90000/2,pm+WR/90000,pm)
print('  across-file PTS gaps !=0:',bad)
print('  inner irregular packets total:',sum(r['inner_irregular'] for r in recs),' frame pts irregular:',sum(r['frame_pts_irregular'] for r in recs))
smp=np.array([r['samples'] for r in recs]); ext=np.array([r['ext'] for r in recs]); npk=np.array([r['npk'] for r in recs])
dur_pk=np.array([(r['end_pts']-r['first_pts'])/90000 for r in recs])
print('  decoded samples - EXTINF*48000: unique', dict(zip(*[x.tolist() for x in np.unique(smp-np.round(ext*48000).astype(int),return_counts=True)])))
print('  packet span - EXTINF (ms): unique', dict(zip(*[x.tolist() for x in np.unique(np.round((dur_pk-ext)*1e3,3),return_counts=True)])))
print('  sample rates', sorted(set(s for r in recs for s in r['srs'])), ' frames/packets mismatch:', int(sum(r['nframes']!=r['npk'] for r in recs)))
print('  (PTS - PDT) relative to first: min %.4f max %.4f s'%(pm.min(),pm.max()))
jumps=np.where(np.abs(np.diff(pm))>0.002)[0]
for i in jumps: print('   PTS-PDT change at',recs[i+1]['seq'],utc(recs[i+1]['pdt']),round(float(pm[i+1]-pm[i]),4))
errs=[r for r in recs if r['stderr']]
print('  ffprobe stderr in',len(errs),'files', [ (e['seq'],e['stderr'][:80]) for e in errs[:5]])
json.dump(recs,open(f'{OUT}/t3c_pts_{n}.json','w'))
