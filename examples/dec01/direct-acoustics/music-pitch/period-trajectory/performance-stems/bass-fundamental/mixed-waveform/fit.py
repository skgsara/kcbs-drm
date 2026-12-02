"""Fit the studio harmonic ratios, then calibrate the signed overlay strength on held artists."""
from pathlib import Path
import numpy as np

import common as c
from common import s
import overlay as o

STRENGTHS = [0,.125,.25,.375,.5]


def run():
    c.register()
    inputs = s.read(c.HERE/"inputs.json")
    x,y,w = [],[],[]
    dev = []
    for r in inputs["records"]:
        if r["role"]=="hold":
            continue
        with np.load(s.checked(c.WORK/"inputs"/r["file"],r["sha256"])) as z:
            if r["role"]=="development":
                dev.append(r)
                continue
            xx = o.features(z["signed"],z["words"],z["hz"])[0]
            yy = o.targets(z["true_bass"],z["mix_reference"],z["hz"])
            x.append(xx)
            y.append(yy)
            w.append(np.ones(len(xx))/len(xx))
    X,Y,weight = np.vstack(x),np.vstack(y),np.concatenate(w)
    weight /= weight.sum()
    mean = weight@X
    sd = np.sqrt(weight@(X-mean)**2)
    sd = np.maximum(sd,1e-5)
    X = (X-mean)/sd
    centre = weight@Y
    G = X.T@(weight[:,None]*X)+.03*np.eye(X.shape[1])
    params=dict(coef=np.linalg.solve(G,X.T@(weight[:,None]*(Y-centre))),mean=mean,sd=sd,target_mean=centre)
    target = c.HERE/"weights.npz"
    np.savez_compressed(target,**params)
    rows = []
    for rec in dev:
        with np.load(s.checked(c.WORK/"inputs"/rec["file"],rec["sha256"])) as z:
            base,truth = z["signed"],z["stock"]
            delta = o.correction(base,z["words"],z["hz"],params)
            metrics = []
            for a in STRENGTHS:
                wave,clips = o.render(base,delta,a)
                errors = o.errors(wave,truth)
                metrics.append({k:float(errors[k][errors["mask"]].mean()) for k in ("full","low")}|{"clips":clips})
            rows.append(dict(artist=rec["artist"],metrics=metrics))
    panels = {}
    for i,a in enumerate(STRENGTHS):
        gains = {k:[r["metrics"][0][k]-r["metrics"][i][k] for r in rows] for k in ("low","full")}
        panels[str(a)] = {k:float(np.median(v)) for k,v in gains.items()}
    allowed = [a for a in STRENGTHS if panels[str(a)]["full"]>=-.05]
    selected = min(allowed,key=lambda a:(-panels[str(a)]["low"],a))
    effective = selected or .125
    s.save(c.HERE/"fit.json",dict(protocol=c.REG,inputs=s.digest(c.HERE/"inputs.json"),code=s.digest(Path(__file__)),runtime=s.digest(c.HERE/"overlay.py"),
          weights=s.digest(target),training_artists=len(x),training_words=len(X),calibration=rows,medians=panels,
          selected=selected,evaluated=effective,selected_nonzero=bool(selected)))


if __name__=="__main__":
    run()
