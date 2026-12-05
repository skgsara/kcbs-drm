import csv, sys, os, datetime as dt
P='/home/user/kcbs-drm/work/streams/probe-2000/streams/'
def load(name):
    rows=[]
    with open(P+name+'/segments.csv') as f:
        for r in csv.DictReader(f):
            pdt=dt.datetime.strptime(r['program_date_time'],'%Y-%m-%dT%H:%M:%S.%f%z').timestamp()
            rcv=dt.datetime.fromisoformat(r['received_utc']).timestamp()
            rows.append((int(r['seq']),pdt,float(r['extinf_s']),rcv,os.path.exists(P+name+'/index%s.ts'%r['seq'])))
    rows.sort()
    return rows
def runs(rows):
    out=[];cur=[rows[0]]
    for r in rows[1:]:
        if r[0]==cur[-1][0]+1: cur.append(r)
        else: out.append(cur);cur=[r]
    out.append(cur);return out
if __name__=='__main__':
    for name in sys.argv[1:]:
        rows=load(name)
        dup=len(rows)-len(set(r[0] for r in rows))
        print(name,'n',len(rows),'dups',dup,'missing files',sum(not r[4] for r in rows))
        for ru in runs(rows):
            # PDT continuity inside run: pdt[i+1]-pdt[i]-extinf[i]
            d=[ru[i+1][1]-ru[i][1]-ru[i][2] for i in range(len(ru)-1)]
            mx=max([abs(x) for x in d]) if d else 0
            lag=[r[1]-r[3] for r in ru]
            f=lambda t: dt.datetime.utcfromtimestamp(t).strftime('%H:%M:%S.%f')[:-3]
            print(' run seq %d-%d n=%d pdtUTC %s..%s  max|pdt step-extinf|=%.3f  pdt-rcv min/med/max %.2f/%.2f/%.2f'%(ru[0][0],ru[-1][0],len(ru),f(ru[0][1]),f(ru[-1][1]+ru[-1][2]),mx,min(lag),sorted(lag)[len(lag)//2],max(lag)))
            big=[(ru[i][0],round(x,3)) for i,x in enumerate(d) if abs(x)>0.01]
            if big: print('   pdt anomalies:',big[:20])
