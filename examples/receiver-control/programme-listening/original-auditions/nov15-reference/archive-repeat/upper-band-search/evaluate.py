"""Score the sealed whole-archive powers against the 20-second native RF query."""
from pathlib import Path
import numpy as np

from search import HERE, OUT, REG, ORIGINS, SHIFTS, check_direct, fixed_details, high, panels, score_all


def main():
    assert high.a.digest(HERE/"protocol.md")==REG
    seal=high.a.json.loads((HERE/"energy-seal.json").read_text())
    assert seal["protocol"]==REG and seal["control_sha256"]==high.a.digest(HERE/"control.json")
    source=OUT/"upper-powers.npy"
    assert high.a.digest(source)==seal["energy_sha256"]
    ref=np.load(source,mmap_mode="r")
    native,qseal=high.source("original")
    p=panels(native)
    more=panels(native,1000,1500)
    check=high.a.json.loads((HERE/"control.json").read_text())
    assert check["code"]==high.a.digest(HERE/"search.py") and check["passed"]
    grid=seal["first_sample"]/seal["source_rate"]
    candidate,extra={},{}
    for k,t in ORIGINS.items():
        candidate[k],extra[k]={},{}
        for d in SHIFTS:
            index=round((t+d-grid)/.02)
            if abs(t+d-grid-.02*index)>1e-6:
                raise ValueError("Candidate does not lie on the frozen word clock")
            candidate[k][str(d)]=fixed_details(ref,p,index,d==0)
            extra[k][str(d)]=fixed_details(ref,more,index,False)
    scan=score_all(ref,p,grid,ORIGINS)
    check_direct(scan,{k:r["0"] for k,r in candidate.items()})
    gates={}
    for k,scores in candidate.items():
        ordered=scores["0"]
        margins={j:ordered[j]-max(v[j] for d,v in scores.items() if d!="0") for j in ("even","odd")}
        gates[k]=dict(parity_margin=margins,
              passes=bool(min(ordered["even"],ordered["odd"])>=.20 and min(margins.values())>=.05 and ordered["shuffled_triplet_p"]<=.01))
    support=HERE.parents[1]/"fingerprint"
    s=high.a.json.loads((support/"queries.json").read_text())
    assert high.a.digest(support/"queries.npz")==s["arrays"]
    with np.load(support/"queries.npz") as z:
        valid=z["received"]
    coverage={}
    for group in (p,more):
        for item in group:
            i=item["pos"]
            coverage[str(i)]=dict(start_seconds=i*2,received_native_words=int(valid[i*100:(i+1)*100].sum()),
                     high_band_words=len(item["indices"]),eligible=item["eligible"])
    decision=dict(stock=check["passed"],independent_winner_clocks=scan["equivalent_winning_clocks"],
             true_chronology_beats_shuffled_maxima=scan["family_p"]<=.01,
             at_least_one_nominal_clock_passes=any(r["passes"] for r in gates.values()))
    high.a.record(HERE/"results.json",dict(protocol=REG,reference_energy_sha256=seal["energy_sha256"],
        reference_sha256=seal["source"],code=high.a.digest(Path(__file__)),search_code=check["code"],
        native_projection_sha256=qseal["projection"],sealed_rf=qseal["queries"]["original"]["sha256"],
        control_sha256=seal["control_sha256"],grid_origin_seconds=grid,coverage=coverage,
        whole_day_all_three_floored=int((ref<=1e-10).all(1).sum()),
        whole_day_above_floor_by_band=(ref>1e-10).sum(axis=0).tolist(),whole_day_words=len(ref),
        candidates=candidate,exploratory_20_30=extra,whole_day=scan,nominal_gates=gates,
        gates=decision,confirms_targeted_20s=all(decision.values())))


if __name__=="__main__":
    main()
