import csv, sys, datetime as dt, numpy as np
P='/home/user/kcbs-drm/work/streams/probe-2000/streams'
def parse(t):
    return dt.datetime.fromisoformat(t).timestamp()
D={}
for s in ['kcbs','kcbs3','pyfm']:
    rows=list(csv.DictReader(open(f'{P}/{s}/segments.csv')))
    seq=np.array([int(r['seq']) for r in rows]); pdt=np.array([parse(r['program_date_time']) for r in rows])
    ext=np.array([float(r['extinf_s']) for r in rows]); rcv=np.array([parse(r['received_utc']) for r in rows])
    byt=np.array([int(r['bytes']) for r in rows])
    o=np.argsort(seq); seq,pdt,ext,rcv,byt=seq[o],pdt[o],ext[o],rcv[o],byt[o]
    D[s]=(seq,pdt,ext,rcv)
    ds=np.diff(seq); print(s,len(seq),'seq range',seq[0],seq[-1],'dup',np.sum(ds==0),'gaps',np.sum(ds>1), 'gap sizes', ds[ds>1][:20])
    print('  PDT utc first',dt.datetime.utcfromtimestamp(pdt[0]),'last',dt.datetime.utcfromtimestamp(pdt[-1]+ext[-1]))
    # pdt continuity: pdt[i+1]-pdt[i]-ext[i] where seq consecutive
    m=ds==1; res=(np.diff(pdt)-ext[:-1])[m]
    print('  pdt step resid (ms): min %.1f max %.1f mean %.2f n>|5ms| %d'%(res.min()*1e3,res.max()*1e3,res.mean()*1e3,np.sum(abs(res)>0.005)))
    # pdt vs seq linear
    lead=pdt-rcv
    print('  PDT-received: min %.2f median %.2f max %.2f'%(lead.min(),np.median(lead),lead.max()))
    # cumulative drift: pdt - (pdt0 + cumsum ext)
    cum=pdt[0]+np.concatenate([[0],np.cumsum(ext[:-1])])
    print('  pdt minus cumulative extinf: first/last %.3f %.3f'%( (pdt-cum)[0],(pdt-cum)[-1]))
    print('  bytes min/median/max',byt.min(),np.median(byt),byt.max())
# kcbs3 vs pyfm same seq
a,b=D['kcbs3'],D['pyfm']
common,ia,ib=np.intersect1d(a[0],b[0],return_indices=True)
d=a[1][ia]-b[1][ib]
print('kcbs3-pyfm common seq',len(common),'PDT diff (ms) min %.2f median %.2f max %.2f'%(d.min()*1e3,np.median(d)*1e3,d.max()*1e3))
print('extinf equal frac',np.mean(a[2][ia]==b[2][ib]))
print('received diff kcbs3-pyfm median %.2f'%np.median(a[3][ia]-b[3][ib]))
# kcbs vs kcbs3 seq offset and pdt relation
k=D['kcbs']; print('kcbs seq - kcbs3 seq at first:',k[0][0]-a[0][0])
# map kcbs pdt to kcbs3 seq numbering: seq*~6 s?
for s in D:
    seq,pdt=D[s][0],D[s][1]
    p=np.polyfit(seq-seq[0],pdt,1); print(s,'pdt per seq %.6f'%p[0],'pdt(seq=0) extrap', p[1]-p[0]*seq[0])
