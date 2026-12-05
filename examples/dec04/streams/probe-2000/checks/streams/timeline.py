import numpy as np, datetime as dt, csv
T0=dt.datetime(2026,12,4,19,55,tzinfo=dt.timezone.utc).timestamp()
NM=165  # 19:55..22:40
out={}
for s in ['kcbs','kcbs3','pyfm']:
    d=np.load(f'feat_{s}.npz'); ms=d['ms']; pk=d['pk']; t0=float(d['t0'])
    ts=t0+np.arange(len(ms))  # second start times (UTC)
    mi=np.floor((ts-T0)/60).astype(int)
    lev=np.full(NM,np.nan); fsil=np.full(NM,np.nan); nsec=np.zeros(NM,int); mx=np.full(NM,np.nan); mn=np.full(NM,np.nan)
    sdb=10*np.log10(ms+1e-20)
    for m in range(NM):
        k=mi==m
        if k.sum()==0: continue
        nsec[m]=k.sum(); lev[m]=10*np.log10(ms[k].mean()+1e-20)
        fsil[m]=np.mean(sdb[k]<-60); mx[m]=sdb[k].max(); mn[m]=sdb[k].min()
    out[s]=(lev,fsil,nsec,mn,mx)
    print(s,'per-second dBFS: min %.1f median %.1f max %.1f; seconds < -60 dBFS: %d of %d; digital zero seconds: %d'%(sdb.min(),np.median(sdb),sdb.max(),np.sum(sdb<-60),len(sdb),np.sum(ms==0)))
with open('timeline_1min.csv','w') as f:
    w=csv.writer(f); w.writerow(['utc_minute']+[f'{s}_{c}' for s in out for c in ['dBFS','frac_sec_below_-60','nsec','min_sec_dB','max_sec_dB']])
    for m in range(NM):
        hhmm=dt.datetime.utcfromtimestamp(T0+60*m).strftime('%H:%M')
        row=[hhmm]
        for s in out:
            lev,fsil,nsec,mn,mx=out[s]
            row+=[('%.1f'%lev[m]) if nsec[m] else '',('%.2f'%fsil[m]) if nsec[m] else '',nsec[m],('%.1f'%mn[m]) if nsec[m] else '',('%.1f'%mx[m]) if nsec[m] else '']
        w.writerow(row)
print('minute   kcbs(dB,sil)   kcbs3(dB,sil)   pyfm(dB,sil)')
for m in range(NM):
    hhmm=dt.datetime.utcfromtimestamp(T0+60*m).strftime('%H:%M')
    line=hhmm
    for s in out:
        lev,fsil,nsec,mn,mx=out[s]
        line+= '   %6.1f %4.2f %3d'%(lev[m],fsil[m],nsec[m]) if nsec[m] else '      --         '
    print(line)
