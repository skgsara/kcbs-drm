"""Transfer the independently estimated time zero to full-half silent-run boundaries."""
import json
from pathlib import Path
import numpy as np
from scipy.signal import correlate

from evaluate import HERE, digest

PIN = "3fa95cb860a091763f9ea503d3d5eff6d24c40be2744c530af49daebf2ef8c1c"
CLOCK = 109.17
TYPES = ("exact_zero_runs_s","within_four_counts_runs_s","minus_60_dbfs_runs_s")


def as_runs(values):
    return np.asarray(values,dtype=float).reshape(-1,2)


def occupancy(runs, length):
    t = (np.arange(round(length*50))+.5)/50
    flat = runs.ravel()
    return (np.searchsorted(flat,t,side="right")%2).astype(float)


def edge_count(q, t, offsets, start, stop):
    total_matches = np.zeros(len(offsets),int)
    target_count = np.zeros(len(offsets),int)
    query_count = 0
    for side in range(2):
        target = t[:,side]
        query = q[(q[:,side]>start)&(q[:,side]<stop),side]
        query_count += len(query)
        lo = np.searchsorted(target,start+offsets,side="right")
        hi = np.searchsorted(target,stop+offsets,side="left")
        target_count += hi-lo
        if not len(query) or not len(target):
            continue
        pos = query[:,None]+offsets
        nxt = np.searchsorted(target,pos)
        p = np.clip(nxt-1,0,len(target)-1)
        n = np.clip(nxt,0,len(target)-1)
        vp = (p>=lo)&(p<hi)
        vn = (n>=lo)&(n<hi)
        dp = np.where(vp,abs(pos-target[p]),np.inf)
        dn = np.where(vn,abs(pos-target[n]),np.inf)
        nearest = np.where(dp<=dn,p,n)
        nearest[np.minimum(dp,dn)>.100000001] = -1
        nearest.sort(axis=0)
        total_matches += np.sum((nearest>=0) & (np.diff(nearest,axis=0,prepend=-2)!=0),axis=0)
    den = query_count+target_count
    f1 = np.divide(2.*total_matches,den,out=np.zeros(len(offsets)),where=den>0)
    return total_matches,query_count,target_count,f1


def measure(query, article_length, target, target_length, start, stop):
    offsets=np.r_[CLOCK, np.arange(-start, target_length-stop+.000001,.02)]
    valid = (start+offsets>=0)&(stop+offsets<=target_length+.000001)
    wrong = valid&(abs(offsets-CLOCK)>1)
    m,n,k,f1=edge_count(query,target,offsets,start,stop)
    a = occupancy(query,article_length)[50*start:50*stop]
    b = occupancy(target,target_length)
    frames = len(a)
    count = np.convolve(b, np.ones(frames),mode="valid")
    cross = correlate(b,a,mode="valid",method="fft")
    divisor = np.sqrt(count*(frames-count)*a.sum()*(frames-a.sum()))
    phi = np.divide(frames*cross-count*a.sum(),divisor,out=np.zeros(len(cross)),where=divisor>0)
    def item(i):
        ix = min(max(0,round((start+offsets[i])*50)),len(phi)-1)
        return dict(offset_s=round(float(offsets[i]),5),query_edges=int(n),target_edges=int(k[i]),
                    matched_edges=int(m[i]),f1=float(f1[i]),occupancy_mcc=float(phi[ix]))
    j = int(np.argmax(np.where(wrong,f1,-1)))
    true = item(0) if valid[0] else None
    rival = item(j)
    return dict(fixed=true, best_wrong=rival,qualifies=bool(true and m[0]>=3 and f1[0]>=.50 and f1[0]-f1[j]>=.10))


def main():
    assert digest(HERE/"transition-protocol.md")==PIN
    data=json.loads((HERE/"results.json").read_bytes())
    rows={}
    for name,source in data["sources"].items():
        duration = source["samples_at_44100"]/44100
        for key,row in data["targets"].items():
            if "identical_to" in row:
                continue
            panel={}
            for kind in TYPES:
                if not source[kind]:
                    panel[kind] = None
                    continue
                q = as_runs(source[kind])
                t = as_runs(row[kind])
                panel[kind] = [measure(q,duration,t,row["seconds"],a,b) for a,b in ((0,38),(42,78))]
            rows[name+"/"+key]=panel
    result=dict(protocol=PIN,blind_search=digest(HERE/"results.json"),code=digest(Path(__file__)),
                frozen_source_offset_s=CLOCK,rows=rows)
    (HERE/"edge-results.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
