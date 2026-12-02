"""Compute matched treatment contrasts across sources, readings and broadcast panels."""
from itertools import product
from pathlib import Path
import numpy as np
from model import ARMS, HERE, sha
from train import read, save


def differences(gains, exact=False):
    delta=np.array(gains)
    summary=dict(pairs=len(delta),positive=int((delta>0).sum()),negative=int((delta<0).sum()),
                 mean=float(delta.mean()),median=float(np.median(delta)))
    if exact:
        signs=np.array(list(product((-1,1),repeat=len(delta))))
        summary["one_sided_source_sign_flip"]=float(((signs*delta).sum(axis=1)>=delta.sum()-1e-12).mean())
    return summary


def main():
    dev=read(HERE/"development.json")["source_excluded"]
    results=read(HERE/"results.json")
    controls=[k for k in ("baseline",*ARMS) if k!="received"]
    studio={k:differences([d["arms"][k]["pcm_rmse_db"]-d["arms"]["received"]["pcm_rmse_db"] for d in dev.values()],True) for k in controls}
    cohorts={}
    for name,cohort in results["cohorts"].items():
        items=cohort["estoi"].values()
        cohorts[name]={k:differences([i["received"]-i[k] for i in items]) for k in controls}
    radio={}
    for name,rows in results["broadcast"].items():
        panels=list(rows)
        def delta(row,control):
            return row["arms"]["received"]["estoi"]-row["arms"][control]["estoi"]
        radio[name]={k:dict(primary_mean=np.mean([delta(rows[key],k) for key in panels[:2]]),
                            ancillary_duration_weighted=np.average([delta(rows[key],k) for key in panels[2:]],weights=[rows[key]["seconds"] for key in panels[2:]])) for k in controls}
    save(HERE/"contrasts.json",dict(development_sha256=sha(HERE/"development.json"),results_sha256=sha(HERE/"results.json"),
         calculation_sha256=sha(Path(__file__)),development_pcm_rmse_reductions_db=studio,held_paired_estoi=cohorts,
         broadcast_estoi=radio))


if __name__=="__main__":
    main()
