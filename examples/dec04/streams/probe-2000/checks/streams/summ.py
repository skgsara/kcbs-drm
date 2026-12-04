import numpy as np, csv, sys
for f in sys.argv[1:]:
    R=list(csv.DictReader(open(f)))
    R=[r for r in R if r['r']!='']
    r=np.array([float(x['r']) for x in R]); n=np.array([float(x['null_r']) for x in R]); L=np.array([float(x['L']) for x in R])
    r2=np.array([float(x['r2']) for x in R]); r0=np.array([float(x['r_at_L0']) for x in R])
    print('==',f,'windows',len(R))
    print('  best r: pct 50/90/99/max %.3f %.3f %.3f %.3f'%tuple(np.percentile(r,[50,90,99,100])))
    print('  null r: pct 50/90/99/max %.3f %.3f %.3f %.3f'%tuple(np.percentile(n,[50,90,99,100])))
    print('  r at L~0: pct 50/90/max %.3f %.3f %.3f'%tuple(np.percentile(r0,[50,90,100])))
    thr=n.max()
    k=r>thr
    print('  windows with r > max null (%.3f): %d'%(thr,k.sum()))
    if k.sum():
        Lk=np.round(L[k],2); u,c=np.unique(np.round(L[k],1),return_counts=True)
        o=np.argsort(-c)[:15]; print('  lag histogram (0.1 s) of those:',list(zip(u[o],c[o])))
    # histogram of best lags overall, 10 s bins
    h,e=np.histogram(L,bins=np.arange(-600,601,30)); print('  all-window best-lag histogram 30 s bins: max bin count %d at %s'%(h.max(),e[np.argmax(h)]))
