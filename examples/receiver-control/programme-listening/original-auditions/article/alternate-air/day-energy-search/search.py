"""Blindly search the entire independently recorded station day from sparse received radio fields."""
from itertools import permutations
from pathlib import Path
import json
import sys

import numpy as np
from scipy.fft import rfft,irfft,next_fast_len

from cache import HERE,ROOT,WORK,digest
sys.path.insert(0,str(HERE.parents[1]/"native-clock"))
from measure import NATIVE,article,extract

PROTOCOL="6bfc990b12b2637666f69380d9d48fd3ef9040bb12ad7a72a749222a43f04658"
PROSPECTIVE=((0,15),(15,30),(0,30),(30,50),(50,70),(70,90),(90,110),(110,130),(130,149.16),(149.16,169.16),(187.16,196.80))
CALIBRATION=((169.16,179.16),(179.16,187.16))
ORIGIN=31376.54
MODES=(20,22)
CHUNK=32768
SPEAKERS=("s05","s10","s15")
CLEAN=WORK/"broadband-korean/replay/out"

def dump(path,data):
    path.write_text(json.dumps(data,indent=2,allow_nan=False)+"\n")

def direct(e,c,ref,idx,origin):
    if len(idx)<3:
        return None
    a=e[idx].copy()
    b=ref[idx+origin].astype(float).copy()
    for code in MODES:
        m=c[idx]==code
        if m.any():
            a[m]-=a[m].mean()
            b[m]-=b[m].mean()
    den=np.linalg.norm(a)*np.linalg.norm(b)
    return float(a@b/den) if den>1e-9 else None

class Panel:
    def __init__(self,e,c,start,end):
        self.start,self.end=start,end
        a,b=round(start*50),round(end*50)
        self.e,self.c=e[a:b],c[a:b]
        self.n=len(self.e)
        ids=np.arange(self.n)
        self.nblock=self.n//50
        received=self.c>=0
        self.idx=[]
        self.kernel=[]
        self.stats=[]
        for j in range(2):
            use=received&(ids//50<self.nblock)&(ids//50%2==j)&(ids%50>=5)&(ids%50<45)
            idx=np.flatnonzero(use)
            self.idx.append(idx)
            centered=np.zeros(self.n)
            masks=[]
            ns=[]
            for code in MODES:
                m=use&(self.c==code)
                if m.any():
                    centered[m]=self.e[m]-self.e[m].mean()
                masks.append(m.astype(float))
                ns.append(int(m.sum()))
            occupied=len(np.unique(idx//50))
            xvar=float(centered@centered)
            self.stats.append(dict(words=len(idx),occupied=occupied,by_mode=ns,variance=xvar))
            self.kernel.append(np.stack([centered,*masks, np.sum(masks,axis=0)]))
        self.eligible=all(v["words"]>=45 and v["occupied"]>=4 and v["variance"]>1e-6 for v in self.stats)
        self.summary=dict(start=start,end=end,received_energy=int(received.sum()),total_words=self.n,
                          modes={str(code):int(np.sum(self.c==code)) for code in MODES},splits=self.stats,eligible=self.eligible)

    def prepare(self,nfft,day_length):
        self.fft=[rfft(k[:,::-1],nfft,axis=1) for k in self.kernel]
        self.curves=[np.empty(day_length-self.n+1,"f4") for _ in self.idx]

    def scan_chunk(self,lo,spec,square,nfft):
        count=min(CHUNK,len(self.curves[0])-lo)
        if count<=0:
            return
        for j,k in enumerate(self.fft):
            out=irfft(np.vstack((k[:3]*spec,k[3]*square)),nfft,axis=1)[:,self.n-1:self.n-1+count]
            yvar=out[3].copy()
            for y,n in zip(out[1:3],self.stats[j]["by_mode"],strict=True):
                if n>0:
                    yvar-=y*y/n
            xvar=self.stats[j]["variance"]
            self.curves[j][lo:lo+count]=np.divide(out[0],np.sqrt(np.maximum(xvar*yvar,0)),
                out=np.full(count,-1.),where=yvar>1e-4)

def scan(panels,ref):
    maximum=max(p.n for p in panels)
    size=next_fast_len(CHUNK+maximum-1)
    for p in panels:
        p.prepare(size,len(ref))
    for lo in range(0,len(ref),CHUNK):
        block=ref[lo:lo+CHUNK+maximum-1].astype(float)
        block-=float(np.mean(block))
        spec=rfft(block,size);square=rfft(block*block,size)
        for p in panels:
            p.scan_chunk(lo,spec,square,size)

def select(curve):
    work=curve.copy()
    peaks=[]
    for _ in range(32):
        ix=int(work.argmax());peaks.append(ix)
        work[max(0,ix-100):ix+101]=-np.inf
    return peaks

def permutations_for(n,seed):
    if n<=7:
        return np.array(list(permutations(range(n))),dtype=np.int16)
    rng=np.random.default_rng(seed)
    return np.vstack([np.arange(n),*[rng.permutation(n) for _ in range(4999)]]).astype(np.int16)

def permutation_scores(panel,ref,peaks):
    ids=panel.idx[1]
    blocks=np.arange(1,panel.nblock,2)
    shuffled=permutations_for(len(blocks),32052026+round(50*panel.start))
    identity=np.arange(len(blocks))
    x=panel.e.copy()
    for code in MODES:
        m=ids[panel.c[ids]==code]
        if len(m):
            x[m]-=x[m].mean()
    sxx=x[ids]@x[ids]
    null=np.full(len(shuffled),-np.inf)
    for loc in peaks:
        terms=np.zeros((4,len(blocks),len(blocks)))
        for i,b in enumerate(blocks):
            keep=ids[ids//50==b]
            yy=ref[loc+50*blocks[None,:]+keep[:,None]%50].astype(float)
            terms[0,i]=x[keep]@yy
            terms[1,i]=np.sum(yy*yy,axis=0)
            for k,code in enumerate(MODES):
                terms[2+k,i]=yy[panel.c[keep]==code].sum(0)
        xy,y2,y0,y1=terms[:,identity,shuffled].sum(axis=2)
        var=y2.copy()
        for sums,num in zip((y0,y1),panel.stats[1]["by_mode"],strict=True):
            if num>0:var-=sums*sums/num
        perm_scores=np.divide(xy,np.sqrt(np.maximum(var,0)*sxx),out=np.zeros_like(xy),where=var>1e-6)
        null=np.maximum(null,perm_scores)
    return null

def score_panel(p,ref,speakers):
    d,h=p.curves
    primary=select(d)
    held=select(h)
    null=permutation_scores(p,ref,primary)
    speaker_scores={k:direct(p.e,p.c,x,p.idx[1],0) for k,x in speakers.items()}
    infos=[]
    for n,loc in enumerate(primary,1):
        v,w=float(d[loc]),float(h[loc])
        near=min(range(32),key=lambda j:abs(held[j]-loc))
        displacements={str(t):float(h[loc+50*t]) for t in (-10,-5,-2,2,5,10) if 0<=loc+50*t<len(h)}
        hours={str(t):float(h[loc+180000*t]) for t in range(-23,24) if t and 0<=loc+180000*t<len(h)}
        controls=[*displacements.values(),*hours.values(),*speaker_scores.values()]
        pval=float(np.mean(null>=w-1e-6))
        adj=min(1.,len(PROSPECTIVE)*pval)
        ok=min(v,w)>=.35 and abs(loc-held[near])<=6 and w>=max(controls)+.05 and adj<=.05
        infos.append(dict(discovery_rank=n,archive_s=loc/50,native_origin_s=loc/50-p.start,
            discovery=v,held=w,held_rank_at_independent_peak=near+1,nearest_held_delta=(held[near]-loc)/50,
            controls_max=max(controls),permutation_p=pval,adjusted_p=adj,passes=bool(ok)))
    strongest=max(infos,key=lambda r:r["held"])
    loc=round(strongest["archive_s"]*50)
    for idx in (loc,primary[0],held[0]):
        for j,curve in enumerate((d,h)):
            np.testing.assert_allclose(curve[idx],direct(p.e,p.c,ref,p.idx[j],idx),atol=2e-6)
    known=round((ORIGIN+p.start)*50)
    allidx=np.flatnonzero(p.c>=0)
    baseline=dict(archive_s=known/50,all_observed_r=direct(p.e,p.c,ref,allidx,known),
        discovery=float(d[known]),held=float(h[known]),
        discovery_grid_rank=int((d>d[known]+1e-7).sum()+1),held_grid_rank=int((h>h[known]+1e-7).sum()+1),
        nearest_discovery_s=min(abs(t-known) for t in primary)/50,nearest_held_s=min(abs(t-known) for t in held)/50)
    return dict(**p.summary,placements=len(d),trained=infos,held_strongest=strongest,
                held_peaks=[dict(archive_s=i/50,score=float(h[i])) for i in held],known_origin=baseline,
                speaker_controls=speaker_scores,permutation_draws=len(null),permutation_q99=float(np.quantile(null,.99)))

def main(path):
    assert digest(HERE/"protocol.md")==PROTOCOL and digest(NATIVE)=="be3f975d9cf0da7f3c5c5f501e109992fa5ba4d595c6fd786856a3e0b142e29a"
    cache=json.loads((HERE/"cache.json").read_bytes())
    assert digest(path)==cache["cache_sha256"]
    ref=np.load(path,mmap_mode="r")
    e,c=extract()
    panels=[Panel(e,c,*s) for s in (*CALIBRATION,*PROSPECTIVE)]
    active=[p for p in panels if p.eligible]
    sourcepaths={k:CLEAN/k/"source.wav" for k in SPEAKERS}
    speakers={k:np.tile(article(path)[:600],3) for k,path in sourcepaths.items()}
    previous=json.loads((HERE.parent/"results.json").read_bytes())
    for p,old in zip(panels[:2],previous["panels"][-2:],strict=True):
        real=direct(p.e,p.c,ref,np.flatnonzero(p.c>=0),round((ORIGIN+p.start)*50))
        assert abs(real-old["score"]["r"])<.01,(real,old["score"]["r"])
    scan(active,ref)
    output=[]
    for p in panels:
        row=score_panel(p,ref,speakers) if p.eligible else p.summary
        output.append(row)
        if p.eligible:
            b=row["held_strongest"]
            print(p.start,p.end,round(b["archive_s"],2),round(b["discovery"],3),round(b["held"],3),b["adjusted_p"],row["known_origin"],flush=True)
    out=dict(protocol=PROTOCOL,script=digest(Path(__file__)),projection=digest(NATIVE),cache=digest(HERE/"cache.json"),
             speaker_controls={k:digest(v) for k,v in sourcepaths.items()},native_words=len(c),observed=int((c>=0).sum()),
             calibration=output[:2],prospective=output[2:])
    dump(HERE/"discovery.json",out)

if __name__=="__main__":
    main(Path(sys.argv[1]))
