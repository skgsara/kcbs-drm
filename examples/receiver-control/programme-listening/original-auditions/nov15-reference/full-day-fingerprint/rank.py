"""Register coherent full-day clocks against complete chronology and circular-shift nulls."""
from itertools import combinations, permutations
from pathlib import Path

import numpy as np
from scipy.stats import binomtest

from queries import HERE, OUT, PROTOCOL, fp, read, save


def middle(rows):
    a,b,c,d = rows
    total = a+b+c+d
    central = total - np.minimum(np.minimum(a,b),np.minimum(c,d)) - np.maximum(np.maximum(a,b),np.maximum(c,d))
    return central,total


def rank(med,total,available=None):
    if available is None:
        index=np.flatnonzero(med==med.min())
    else:
        index=np.flatnonzero(available & (med==med[available].min()))
    return int(index[total[index].argmin()])


def assess(length, panels, curves, qs, ref, step):
    names=[r["key"] for r in panels]
    starts=[r["start"] for r in panels]
    shift=np.rint(np.array(starts)/step).astype(int)
    rows=[curves[k] for k in names]
    bits=32*len(qs[names[0]])
    assert all(len(qs[k])*32 == bits for k in names)
    n=min(len(r)-j for r,j in zip(rows,shift,strict=True))
    aligned=[r[j:j+n] for r,j in zip(rows,shift,strict=True)]
    def exact(i,j):
        observed=int(np.bitwise_count(ref[j:j+len(qs[names[i]])]^qs[names[i]]).sum())
        if observed != rows[i][j]:
            raise ValueError("Exact Hamming recheck failed")
        return observed
    def point(i,j):
        errors=exact(i,j)
        return dict(hop=int(j),media_seconds=float(j*step),differing_bits=errors,error=errors/bits,
                    implied_native_zero_seconds=float(j*step-starts[i]))
    radius5=int(np.ceil(5/step))
    globals_=[]
    for i,row in enumerate(rows):
        ix=int(row.argmin())
        keep=np.abs(np.arange(len(row))-ix)>=radius5
        possible=np.flatnonzero(keep)
        other=int(possible[row[keep].argmin()])
        b,r=point(i,ix),point(i,other)
        margin=(r["differing_bits"]-b["differing_bits"])/bits
        globals_.append(dict(key=names[i],placements=len(row),best=b,runner_up_5s=r,
                             ties=int((row==row[ix]).sum()),margin=margin,
                             individually_qualifies=b["error"]<.44 and margin>=.015))
    med,total=middle(aligned)
    occupied=np.ones(n,bool)
    best10=[]
    for _ in range(10):
        t=rank(med,total,occupied)
        occupied[max(0,t-radius5+1):min(n,t+radius5)]=False
        parts=[]
        for i,j in enumerate(shift):
            center=t+j
            lo,hi=max(0,center-int(.5/step)),min(len(rows[i]),center+int(.5/step)+1)
            near=int(lo+rows[i][lo:hi].argmin())
            parts.append(dict(key=names[i],fixed=point(i,center),local=point(i,near),
                              strictly_better_global=int((rows[i]<rows[i][center]).sum())))
        best10.append(dict(hop=t,media_native_zero_seconds=t*step,median_error=float(med[t])/(2*bits),
                           mean_error=float(total[t])/(4*bits),panels=parts))
    t=best10[0]["hop"]
    split={}
    for label,a,b,c,d in (("even",0,2,1,3),("odd",1,3,0,2)):
        pair=aligned[a]+aligned[b]
        ix=int(pair.argmin())
        for i in (a,b,c,d):
            exact(i,ix+shift[i])
        split[label]=dict(hop=ix,media_native_zero_seconds=ix*step,
                          discovery_error=float(pair[ix])/(2*bits),opposite_error=float(aligned[c][ix]+aligned[d][ix])/(2*bits),
                          errors={names[i]:int(aligned[i][ix]) for i in (a,b,c,d)},ties=int((pair==pair[ix]).sum()))
    seconds=abs(split["even"]["hop"]-split["odd"]["hop"])*step
    neighbours=[]
    for i,j in combinations(range(4),2):
        a,b=globals_[i],globals_[j]
        delta=abs(a["best"]["implied_native_zero_seconds"]-b["best"]["implied_native_zero_seconds"])
        agree=(a["individually_qualifies"] and b["individually_qualifies"] and delta<=.5)
        neighbours.append(dict(queries=[names[i],names[j]],difference_seconds=delta,qualifies=agree))
    perm=[]
    for assignment in permutations(range(4)):
        if assignment==(0,1,2,3):
            continue
        samples=[rows[i][j:j+n] for i,j in zip(assignment,shift,strict=True)]
        middle_,sum_=middle(samples)
        ix=rank(middle_,sum_)
        perm.append(dict(assignment=list(assignment),hop=ix,median_error=float(middle_[ix])/(2*bits),
                         mean_error=float(sum_[ix])/(4*bits)))
    observed=int(med[t])
    strict_median=sum(round(p["median_error"]*(2*bits))>observed for p in perm)
    correct_better=sum((round(p["median_error"]*(2*bits)),round(p["mean_error"]*(4*bits)))>
                       (observed,int(total[t])) for p in perm)
    doubled=[np.tile(r,2) for r in aligned]
    rng=np.random.default_rng(2026121500+length)
    counts=[]
    for _ in range(499):
        offsets=rng.integers(n,size=4)
        rolled=[r[j:j+n] for r,j in zip(doubled,offsets,strict=True)]
        counts.append(int(middle(rolled)[0].min()))
    better_equal=sum(v<=observed for v in counts)
    p=(1+better_equal)/500
    ci=binomtest(better_equal,499).proportion_ci(.95,method="exact")
    family=correct_better>=22 and p<=.01
    jointclose=all(abs(x["hop"]-t)*step<=.5 for x in split.values())
    pair_origin=False
    for i,j in combinations(range(4),2):
        a,b=globals_[i],globals_[j]
        origin=[x["best"]["implied_native_zero_seconds"] for x in (a,b)]
        if a["individually_qualifies"] and b["individually_qualifies"] and abs(origin[0]-origin[1])<=.5:
            clocks=[*origin,t*step,split["even"]["hop"]*step,split["odd"]["hop"]*step]
            pair_origin |= max(clocks)-min(clocks)<=.5
    return dict(seconds_per_query=length,bits_per_query=bits,common_clock_placements=int(n),
                top10_separated=best10,individual=globals_,global_pairs=neighbours,
                equal_median_at_best=int((med==observed).sum()),median_and_mean_ties_at_best=int(((med==observed)&(total==total[t])).sum()),
                split=split,split_difference_seconds=seconds,wrong_chronologies=perm,wrong_chronologies_strictly_beaten=correct_better,
                wrong_chronologies_strict_median_only=strict_median,
                null_median_numerators=counts,null_median_denominator=2*bits,surrogates_at_least_as_strong=better_equal,
                surrogate_p_value=p,surrogate_exceedance_rate_exact95=[ci.low,ci.high],
                passes_chronology_family=bool(family),weak_coherent_placement=bool(family and seconds<=.5),
                strong_fingerprint_confirmation=bool(family and pair_origin and jointclose),
                original_median_only_weak=bool(strict_median>=22 and p<=.01 and seconds<=.5),
                original_median_only_strong=bool(strict_median>=22 and p<=.01 and pair_origin and jointclose))


def main():
    fp.checked(HERE/"protocol.md",PROTOCOL)
    seal=read(HERE/"profile-seal.json")
    qseal=read(fp.checked(HERE/"queries.json",seal["query_seal"]))
    ref=np.load(fp.checked(OUT/"daily-codes.npy",seal["daily_codes"]),mmap_mode="r")
    with np.load(fp.checked(OUT/"profiles.npz",seal["profiles"])) as curves, np.load(fp.checked(HERE/"queries.npz",qseal["arrays"])) as qs:
        data,queries=dict(curves),dict(qs)
    for length in (40,20,30):
        result=assess(length,qseal["sets"][str(length)],data,queries,ref,qseal["clock"]["step_seconds"])
        result.update(protocol=PROTOCOL,chronology_amendment=fp.digest(HERE/"chronology-amendment.md"),
                      profiles=fp.digest(HERE/"profile-seal.json"),code=fp.digest(Path(__file__)))
        save(HERE/f"results-{length}s.json",result)
        print(length,result["top10_separated"][0]["media_native_zero_seconds"],result["surrogate_p_value"],
              result["split_difference_seconds"],result["strong_fingerprint_confirmation"],flush=True)


if __name__=="__main__":
    main()
