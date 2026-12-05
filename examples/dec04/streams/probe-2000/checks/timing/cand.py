# r at a few candidate lags in short windows of ref time (masked NCC, +-15 ms around each candidate)
import numpy as np, sys, json, os
from datetime import datetime, timezone
D=os.path.dirname(os.path.abspath(__file__))+'/feat/'
E=datetime(2026,12,4,21,40,tzinfo=timezone.utc).timestamp(); H=0.005
def utc(t): return datetime.fromtimestamp(t, timezone.utc).strftime('%H:%M:%S')
def load(k):
    z=np.load(D+k+'.npz'); return int(z['n0']),z['le'].astype(np.float64),z['m'].astype(bool)
def r_at(x,mx,y,my,nx,ny,a,b,lag):
    sh=int(round(lag/H))
    ia=np.arange(a,b); jb=ia+nx-ny+sh
    ok=(jb>=0)&(jb<len(y)); ia=ia[ok]; jb=jb[ok]
    m=mx[ia]&my[jb]
    if m.sum()<50: return np.nan,int(m.sum())
    xa=x[ia][m]; yb=y[jb][m]
    return float(np.corrcoef(xa,yb)[0,1]),int(m.sum())
xk,yk=sys.argv[1],sys.argv[2]; t_from=datetime.fromisoformat(sys.argv[3]).timestamp(); t_to=datetime.fromisoformat(sys.argv[4]).timestamp()
W=float(sys.argv[5]); S=float(sys.argv[6]); cands=[float(c) for c in sys.argv[7].split(',')]
nx,x,mx=load(xk); ny,y,my=load(yk)
print(xk,'vs',yk,'W',W,'candidates',cands)
rows=[]
t=t_from
while t+W<=t_to+1e-9:
    a=int(round((t-E)/H))-nx; b=a+int(round(W/H))
    a=max(a,0); b=min(b,len(x))
    if b-a>0:
        out=[]
        for c in cands:
            best=(-9,0,c)
            FW=float(sys.argv[8]) if len(sys.argv)>8 else 0.015
            for d in np.arange(-FW,FW+1e-4,H):
                r,n=r_at(x,mx,y,my,nx,ny,a,b,c+d)
                if np.isfinite(r) and r>best[0]: best=(r,n,c+d)
            out.append(best)
        rs=[o[0] for o in out]; k=int(np.argmax(rs))
        rows.append((utc(t),utc(t+W),out[0][1],[round(o[0],3) for o in out],cands[k]))
        print('  ',utc(t),'-',utc(t+W),'n=%5d'%out[0][1],' '.join('%6.3f'%o[0] for o in out),' best',cands[k], ' fine',[round(o[2],3) for o in out])
    t+=S
os.makedirs(os.path.dirname(os.path.abspath(__file__))+'/cand',exist_ok=True)
json.dump(dict(x=xk,y=yk,cands=cands,W=W,rows=rows),open(os.path.dirname(os.path.abspath(__file__))+f'/cand/{xk}__{yk}__{sys.argv[3][11:19]}.json','w'),indent=1)
