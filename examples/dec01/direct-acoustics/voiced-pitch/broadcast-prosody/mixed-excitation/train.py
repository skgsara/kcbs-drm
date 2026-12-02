"""Select a signed mixed-excitation treatment on eight source-excluded studio recordings."""
from pathlib import Path

import numpy as np

from mix import HERE, OUT, PIN, ROOT, checked, observed, pcm, read, render, save, sha, target
from voiced_score import estoi

STRENGTH=(.25,.5,1.)


def fit(groups):
    x=np.vstack([d["features"] for d in groups])
    y=np.vstack([d["target"] for d in groups])
    mass=np.concatenate([np.full(len(d["ix"]),1/(len(groups)*len(d["ix"]))) for d in groups])
    mean=mass@x
    sd=np.sqrt(mass@((x-mean)**2))
    sd[sd<1e-6]=1
    z=np.clip((x-mean)/sd,-8,8)
    center=mass@z
    z-=center
    mu=mass@y
    system=z.T@(mass[:,None]*z)
    system.flat[::len(system)+1]+=.03
    coef=np.linalg.solve(system,z.T@(mass[:,None]*(y-mu)))
    return dict(mean=mean,sd=sd,center=center,coef=coef,target=mu)


def predict(x,m):
    return np.clip((np.clip((x-m["mean"])/m["sd"],-8,8)-m["center"])@m["coef"]+m["target"],0,1)


def main():
    checked(HERE/"protocol.md",PIN)
    studio=HERE.parent/"envelope-diagnostic/estimator/studio.json"
    rows=read(studio)["sources"]
    OUT.mkdir(exist_ok=True,parents=True)
    groups=[]
    for name,row in sorted(rows.items()):
        wave={k:pcm(checked(ROOT/row[k]["path"],row[k]["sha256"])) for k in ("carrier","contextual_input","stock")}
        ix,hz,x=observed(checked(ROOT/row["direct"]["path"],row["direct"]["sha256"]),row["first"],wave["carrier"])
        assert len(ix)==row["harmonic_words"]
        groups.append(dict(name=name,**wave,ix=ix,hz=hz,features=x,target=target(wave["stock"],ix,hz)))
    scores={}
    for fold in range(4):
        m=fit([d for j,d in enumerate(groups) if j%4!=fold])
        for j,d in enumerate(groups):
            if j%4!=fold:
                continue
            fraction=predict(d["features"],m)
            score=estoi(d["stock"],d["carrier"])
            entry=dict(words=len(fraction),stock_target_mean=d["target"].mean(0).tolist(),
                       field_mae=np.abs(d["target"]-fraction).mean(0).tolist(),
                       constant_mae=np.abs(d["target"]-m["target"]).mean(0).tolist(),
                       baseline_estoi=score, strengths={})
            for val in STRENGTH:
                y,health=render(d["carrier"],d["contextual_input"],d["ix"],d["hz"],val*fraction)
                e=estoi(d["stock"],y)
                entry["strengths"][str(val)]=dict(estoi=e,delta=e-score,**health)
            scores[d["name"]]=entry
            print(d["name"],[round(entry["strengths"][str(k)]["delta"],5) for k in STRENGTH],flush=True)
    ranking={}
    for k in STRENGTH:
        deltas=np.array([r["strengths"][str(k)]["delta"] for r in scores.values()])
        ranking[str(k)]=dict(median=float(np.median(deltas)),mean=float(deltas.mean()),improved=int((deltas>0).sum()))
    selected=max(STRENGTH,key=lambda k:(ranking[str(k)]["median"],ranking[str(k)]["mean"],-k))
    model=HERE/"weights.npz"
    np.savez_compressed(model,**fit(groups))
    save(HERE/"training.json",dict(protocol=PIN,source=sha(studio),implementation=sha(HERE/"mix.py"),
                 trainer=sha(Path(__file__)),weights=sha(model),strength=selected,ranking=ranking,sources=scores))


if __name__=="__main__":
    main()
