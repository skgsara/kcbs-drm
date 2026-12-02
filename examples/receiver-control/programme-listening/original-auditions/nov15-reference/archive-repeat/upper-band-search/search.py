"""Search bounded 2 s upper-band RF panels over a complete reference-energy clock."""
from itertools import permutations
from pathlib import Path
import sys

import numpy as np
from scipy.stats import binomtest
import soundfile as sf

HERE=Path(__file__).resolve().parent
STUDY=HERE.parents[1]
sys.path.insert(0,str(STUDY/"high-band"))
import measure as high
REG="44590ed0846c21c6dd3f886a6bbfc9f2b2f5ed05c30695f3b2dda32bc8d89619"
SHIFTS=(0,-20,-5,5,20,311)
ORIGINS={"A":64551.35,"B":56563.75}
OUT=high.a.ARCHIVE/"upper-band-search"


def relative(values,is_rf):
    db=20*np.log10(np.maximum(values,.5)) if is_rf else 10*np.log10(np.maximum(values,1e-10))
    return db-db.mean(1,keepdims=True)


def panels(data,start=0,stop=1000):
    parts=[]
    for i in range(start//100,stop//100):
        m=(data["word"]//100==i)
        raw=data["levels"][m]
        x=relative(raw,True) if len(raw) else np.zeros((0,3))
        eligible=len(x)>=8 and (np.ptp(x,axis=0)>1e-8).sum()>=2
        parts.append(dict(pos=i,indices=data["word"][m]-100*i,x=x,raw=raw,classes=data["classes"][m],eligible=bool(eligible)))
    return parts


def pearson(x,y):
    a=x-x.mean(0)
    b=y-y.mean(0)
    den=np.sqrt((a*a).sum(0)*(b*b).sum(0))
    return np.divide((a*b).sum(0),den,out=np.zeros(3),where=den>1e-12)


def time_grid(logref,panel,count):
    x=panel["x"]-panel["x"].mean(0)
    total=np.zeros((count,3))
    square=np.zeros_like(total)
    cross=np.zeros_like(total)
    for idx,v in zip(panel["indices"],x,strict=True):
        y=logref[idx:idx+count]
        total+=y
        square+=y*y
        cross+=y*v
    den=np.sqrt(np.maximum(0,square-total**2/len(x))*(x*x).sum(0))
    return np.divide(cross,den,out=np.zeros_like(cross),where=den>1e-8).mean(1).astype("f4")


def slot_orders():
    rng=np.random.default_rng(32052026)
    identity=tuple(range(10))
    seen={identity}
    orders=[]
    while len(orders)<199:
        p=tuple(int(i) for i in rng.permutation(10))
        if p not in seen:
            seen.add(p)
            orders.append(p)
    return [identity,*orders]


def score_all(powers,parts,grid_origin,nominal):
    eligible=[p for p in parts if p["eligible"]]
    parity=[[p for p in eligible if p["pos"]%2==j] for j in (0,1)]
    if min(map(len,parity))<2:
        raise ValueError("Insufficient panels on the two native parities")
    n=len(powers)-999
    values={k:np.empty(n,"f4") for k in ("even","odd","mean","joint")}
    orders=slot_orders()
    maxima=np.full(len(orders),-np.inf)
    places=np.zeros(len(orders),int)
    block=40000
    for lo in range(0,n,block):
        hi=min(n,lo+block)
        span=hi-lo
        log=relative(powers[lo:hi+999].astype(float),False)
        curves={p["pos"]:time_grid(log,p,span+900) for p in eligible}
        for idx,order in enumerate(orders):
            halves=[]
            for group in parity:
                score=np.zeros(span,"f4")
                for p in group:
                    position=p["pos"]
                    j=order[position]*100
                    score+=curves[position][j:j+span]
                halves.append(score/len(group))
            joint=np.minimum(*halves)
            rank=int(joint.argmax())
            if joint[rank]>maxima[idx]:
                maxima[idx]=joint[rank]
                places[idx]=lo+rank
            if idx==0:
                for k,val in (("even",halves[0]),("odd",halves[1]),("joint",joint),
                      ("mean",(halves[0]*len(parity[0])+halves[1]*len(parity[1]))/len(eligible))):
                    values[k][lo:hi]=val
    def at(idx):
        return dict(sample_word=idx,seconds=grid_origin+.02*idx,**{k:float(v[idx]) for k,v in values.items()})
    winners={k:at(int(v.argmax())) for k,v in values.items()}
    fixed={}
    for name,t in nominal.items():
        i=round((t-grid_origin)/.02)
        fixed[name]=dict(**at(i),strictly_better={k:int((v>v[i]+1e-6).sum()) for k,v in values.items()})
    # Preserve independent suggestions and separated alternatives on the real native clock.
    top=[]
    avail=np.ones(n,bool)
    for _ in range(min(10,n//250)):
        i=int(np.where(avail,values["joint"],-np.inf).argmax())
        if not avail[i]:
            break
        top.append(at(i))
        avail[max(0,i-249):min(n,i+250)]=False
    exceed=int(np.count_nonzero(maxima[1:]>=maxima[0]-1e-7))
    ci=binomtest(exceed,199).proportion_ci(.95,method="exact")
    target={}
    for k in ("even","odd","joint"):
        t=winners[k]["seconds"]
        label=min(nominal,key=lambda a:abs(t-nominal[a]))
        target[k]=dict(label=label,delta_seconds=t-nominal[label])
    shifts=[x["delta_seconds"] for x in target.values()]
    return dict(placements=n,winners=winners,nominal=fixed,top_joint_5s=top,
            shuffled_joint_maxima=maxima[1:].tolist(),shuffled_winner_words=places[1:].tolist(),
            shuffled_at_least_as_high=exceed,family_p=(exceed+1)/200,exceedance_ci95=[ci.low,ci.high],
            winning_clock_offsets=target,equivalent_winning_clocks=bool(max(abs(v) for v in shifts)<=.5 and max(shifts)-min(shifts)<=.25))


def fixed_details(powers,parts,origin,order_null=False):
    details=[]
    local=[]
    for p in parts:
        n=len(p["x"])
        r=powers[origin+100*p["pos"]+p["indices"]].astype(float)
        y=relative(r,False) if n else r
        v=pearson(p["x"],y) if p["eligible"] else None
        details.append(dict(index=p["pos"],words=n,eligible=p["eligible"],bands=None if v is None else v.tolist(),
                       words_above_any_floor=int((r>1e-10).any(1).sum()),distinct_rf=len(np.unique(p["raw"],axis=0))))
        if v is not None:
            local.append((p,y))
    if not local:
        return dict(panels=details,even=None,odd=None)
    def averages(scores):
        return [float(np.mean([v for (p,_),v in zip(local,scores,strict=True) if p["pos"]%2==i])) for i in (0,1)]
    even,odd=averages([pearson(p["x"],y).mean() for p,y in local])
    words=np.concatenate([p["indices"]+100*p["pos"] for p,y in local])
    raw=np.concatenate([p["raw"] for p,y in local])
    cls=np.concatenate([p["classes"] for p,y in local])
    report=dict(panels=details,even=even,odd=odd,spearman=high.compare(raw,powers[origin+words],cls,words,False))
    if order_null:
        null=[]
        rng=np.random.default_rng(32051115)
        for _ in range(499):
            sc=[]
            for p,y in local:
                ids=np.arange(len(y))
                for c in np.unique(p["classes"]):
                    subset=np.flatnonzero(p["classes"]==c)
                    ids[subset]=rng.permutation(subset)
                sc.append(pearson(p["x"][ids],y).mean())
            null.append(min(averages(sc)))
        report["shuffled_triplet_p"]=(1+sum(v>=min(even,odd)-1e-9 for v in null))/500
        report["shuffled_joint_quantiles"]=np.quantile(null,[0,.5,.95,1]).tolist()
    return report


def check_direct(scan,fixed):
    for k,r in fixed.items():
        for name in ("even","odd"):
            if abs(r[name]-scan["nominal"][k][name])>2e-5:
                raise ValueError("Direct single-site Pearson differs from sliding calculation")


def stock():
    data,seal=high.source("s05")
    src=high.a.ROOT/seal["studio_wave"]["path"]
    assert high.a.digest(src)==seal["studio_wave"]["sha256"]
    y,fs=sf.read(src)
    words=np.arange(len(y)//(fs//50))
    powers=high.energy(y,fs,words,0)
    parts=panels(data)
    scan=score_all(powers,parts,0,{"stock":0.})
    fixed=fixed_details(powers,parts,0,True)
    check_direct(scan,{"stock":fixed})
    passed=(min(fixed["even"],fixed["odd"])>=.20 and
            all(scan["winners"][k]["seconds"]<=.5 for k in ("even","odd","joint")))
    high.a.record(HERE/"control.json",dict(protocol=REG,code=high.a.digest(Path(__file__)),
        stock=seal["studio_wave"]["sha256"],source=seal["queries"]["s05"]["sha256"],scan=scan,fixed=fixed,passed=passed))


if __name__=="__main__":
    assert high.a.digest(HERE/"protocol.md")==REG
    stock()
