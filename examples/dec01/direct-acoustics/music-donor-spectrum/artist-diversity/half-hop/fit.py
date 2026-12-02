"""Fit per-grid Wiener and conditional spectral corrections on independent stock recordings."""
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

import halfhop as h


def inputs(row):
    name = row["name"]
    with np.load(h.artist.checked(h.OUT/"training"/(name+".npz"),row["prepared"]),allow_pickle=False) as z:
        signed,prior,direct = z["baseline"],z["prior"],z["direct"]
    with np.load(h.artist.checked(h.WORK/"stock"/(name+".npz"),row["source"]),allow_pickle=False) as z:
        truth = z["stock"]
    if signed.shape!=truth.shape or signed.dtype!=np.int16 or len(signed)!=row["words"]:
        raise ValueError("Training clocks differ")
    return signed,prior,direct,truth


def statistics(row,basis):
    signed,prior,direct,truth = inputs(row)
    _,coarse,fine,xs = h.regression_inputs(signed,prior,direct,basis)
    target,true_coarse = h.analysis(truth,basis)
    true_fine = target-true_coarse@basis.T
    data = np.pad(truth.ravel().astype(float),(0,320))
    frames = np.lib.stride_tricks.sliding_window_view(data,640)[::320]
    active = np.mean(frames**2,axis=1)>(32768*.001)**2
    moments = []
    for parity,x in enumerate(xs):
        ix = np.arange(0,len(signed)-1,2)
        keep = ix[active[2*ix+parity]]
        if len(keep)<2:
            raise ValueError("Insufficient active training words")
        coords = 2*keep+parity
        x = x[keep].astype(float)
        y = (true_coarse-coarse)[coords]
        a,b = fine[coords],true_fine[coords]
        moments.append(dict(xx=x.T@x/len(x),xy=x.T@y/len(x),mx=x.mean(0),my=y.mean(0),
                    a=a.mean(0),b=b.mean(0),aa=(a*a).mean(0),ab=(a*b).mean(0),words=len(x)))
    return moments


def fit(rows,basis):
    weights = dict(basis=basis)
    for p in (0,1):
        keys = set(rows[0][p])-{"words"}
        s = {k:np.mean([row[p][k] for row in rows],axis=0) for k in keys}
        cov = s["xx"]-np.outer(s["mx"],s["mx"])
        cross = s["xy"]-np.outer(s["mx"],s["my"])
        scale = np.sqrt(np.maximum(.01,np.diag(cov)))
        gram = cov/(scale[:,None]*scale[None,:])+np.eye(len(scale))*.03
        coef = np.linalg.solve(gram,cross/scale[:,None])
        gain = np.clip((s["ab"]-s["a"]*s["b"])/np.maximum(1e-8,s["aa"]-s["a"]**2),0,1)
        values = dict(xmean=s["mx"],xscale=scale,coefficient=coef,ymean=s["my"],gain=gain,offset=s["b"]-gain*s["a"])
        for k,v in values.items():
            weights.setdefault(k,[]).append(v)
    return {k:np.asarray(v) for k,v in weights.items()}


def error(y,truth):
    x = y.astype(float)
    target = truth.astype(float)
    take = np.mean(target**2,axis=1)>(32768*.001)**2
    def log(z):
        return 20*np.log10(1+abs(np.fft.rfft(z[take]*h.B.SCORE_WINDOW,axis=1)[:,1:160]))
    return float(np.sqrt(np.mean((log(x)-log(target))**2,axis=1)).mean())


def run():
    h.register()
    roster = h.read(h.OUT/"training/sources.json")
    assert roster["protocol"]==h.REG and roster["runtime"]==h.digest(Path(h.__file__))
    rows = roster["sources"]
    basis = h.artist.model()["basis"]
    all_stats = []
    for row in rows:
        all_stats.append(statistics(row,basis))
        if len(all_stats)%16==0:
            print("Measured paired signed grids",len(all_stats),flush=True)
    learned = fit([s for s,row in zip(all_stats,rows,strict=True) if not row["development"]],basis)
    dev = {}
    for row in (r for r in rows if r["development"]):
        signed,prior,direct,truth = inputs(row)
        delta = h.corrections(signed,prior,direct,learned)["corrected"]
        dev[row["name"]] = {"baseline":error(signed,truth)}
        for strength in h.STRENGTHS:
            dev[row["name"]][str(strength)] = error(h.project(signed,delta,strength),truth)
    medians = {s:float(np.median([v[str(s)]-v["baseline"] for v in dev.values()])) for s in h.STRENGTHS}
    chosen = min(h.STRENGTHS,key=medians.get)
    final = fit(all_stats,basis)
    final["strength"] = np.asarray(chosen)
    dest = h.HERE/"weights.npz"
    np.savez_compressed(dest,**final)
    h.write(h.HERE/"fit.json",dict(protocol=h.REG,score_protocol=h.SCORE,stock_manifest=h.digest(h.WORK/"stock/stock.json"),
            preparation=h.digest(h.OUT/"training/sources.json"),code=h.digest(Path(__file__)),
            renderer=h.digest(Path(h.__file__)),weights=h.digest(dest),train_sources=len(rows),development=dev,
            paired_median_delta_db=medians,strength=chosen,rows_per_grid=[sum(row[p]["words"] for row in all_stats) for p in (0,1)],
            final_training_artists=[r["artist"] for r in rows],
            fit_gain_median=[float(np.median(final["gain"][p])) for p in (0,1)]))
    print("Sealed",h.digest(dest),chosen,medians,flush=True)


if __name__=="__main__":
    with threadpool_limits(limits=1):
        run()
