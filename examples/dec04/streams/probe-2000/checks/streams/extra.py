import csv, numpy as np, datetime as dt
P='/home/user/kcbs-drm/work/streams/probe-2000/streams'
H={}
for s in ['kcbs','kcbs3','pyfm']:
    rows=list(csv.DictReader(open(f'{P}/{s}/segments.csv'))); H[s]={r['sha256'] for r in rows}
    print(s,'unique sha',len(H[s]),'of',len(rows))
print('sha overlap kcbs3&pyfm',len(H['kcbs3']&H['pyfm']),' kcbs&kcbs3',len(H['kcbs']&H['kcbs3']),' kcbs&pyfm',len(H['kcbs']&H['pyfm']))
for s in ['kcbs3','pyfm']:
    d=np.load(f'feat_{s}.npz'); ms=d['ms']; t0=float(d['t0']); db=10*np.log10(ms+1e-20)
    sil=db<-50
    runs=[];i=0
    while i<len(sil):
        if sil[i]:
            j=i
            while j<len(sil) and sil[j]: j+=1
            runs.append((i,j-i)); i=j
        else: i+=1
    long=[(dt.datetime.utcfromtimestamp(t0+i).strftime('%H:%M:%S'),n) for i,n in runs if n>=3]
    print(s,'seconds < -50 dBFS:',sil.sum(),' runs>=3 s:',long)
d=np.load('feat_kcbs.npz'); E=d['E']; ed=d['edges']
# per-second averages of band energies (20 frames)
n=len(E)//20; Es=E[:n*20].reshape(n,20,-1).mean(1); Ld=10*np.log10(Es+1e-12)
print('kcbs per-second band level std over time (dB) per band:',' '.join('%.0f:%.2f'%(ed[b],Ld[:,b].std()) for b in range(Ld.shape[1])))
for s in ['kcbs3','pyfm']:
    E2=np.load(f'feat_{s}.npz')['E']; n=len(E2)//20; L2=10*np.log10(E2[:n*20].reshape(n,20,-1).mean(1)+1e-12)
    print(s,'per-second band level std (dB), median over bands: %.1f'%np.median(L2.std(0)))
