"""Source-excluded calibration of fifteen bounded low-band residual gains."""
from itertools import product
import sys

import numpy as np
from scipy.io import wavfile

from estimate import HERE, OUT, PIN, ROOT, checked, design, levels, powers, read, save, sha, waveform
from voiced_score import estoi

CONFIG = tuple(product(("linear","nonlinear"), (.5, 1.), (1., .5)))


def matrix(x, state):
    z = np.clip((x[:,state["columns"]]-state["mean"])/state["scale"], -8., 8.)
    if state["basis"].size:
        z = np.column_stack((z, np.tanh(z @ state["basis"] + state["bias"])))
    return z


def fit(data, nonlinear):
    x = np.concatenate([d["x"][d["active"]] for d in data])
    y = np.concatenate([d["residual"][d["active"]] for d in data])
    w = np.concatenate([np.full(d["active"].sum(), 1./(len(data)*d["active"].sum())) for d in data])
    mean = w @ x
    scale = np.sqrt(w @ (x-mean)**2)
    columns = np.flatnonzero(scale > 1e-4)
    rng = np.random.default_rng(26891)
    n = len(columns)
    state = dict(columns=columns, mean=mean[columns], scale=scale[columns],
                 basis=rng.normal(0., 1./np.sqrt(n), (n, 128 if nonlinear else 0)),
                 bias=rng.normal(0., .7, 128 if nonlinear else 0))
    z = matrix(x,state)
    mu = w @ z
    z -= mu
    m = w @ y
    gram = z.T @ (w[:, None]*z)
    gram.flat[::len(gram)+1] += .03
    coef = np.linalg.solve(gram,z.T @ (w[:,None]*(y-m)))
    return dict(**state, coef=coef, offset=m-mu@coef)


def predict(x, model):
    return np.clip(matrix(x, model) @ model["coef"] + model["offset"], -18., 18.)


def schedule(predicted, active, pitch, strength, pitched_strength):
    return predicted * (active*strength*np.where(pitch, pitched_strength, 1.))[:,None]


def get_data():
    meta = read(HERE/"studio.json")
    data = []
    for name, row in sorted(meta["sources"].items()):
        paths = {k:checked(ROOT/row[k]["path"],row[k]["sha256"]) for k in ("carrier", "stock", "direct")}
        x, active, pitch, energy, carrier = design(paths["carrier"], paths["direct"], row["first"])
        fs, stock = wavfile.read(paths["stock"], mmap=True)
        if fs != 32000 or stock.shape != carrier.shape:
            raise ValueError("Studio target alignment")
        y = np.clip(levels(powers(stock))-levels(energy),-18.,18.)
        data.append(dict(name=name, x=x, active=active, pitch=pitch, carrier=carrier, stock=stock,
                         residual=y, base=estoi(stock,carrier)))
    assert len(data)==8
    return data


def key(config):
    return "/".join(map(str,config))


def main():
    checked(HERE/"protocol.md",PIN)
    groups = get_data()
    scores = {key(c):{} for c in CONFIG}
    for fold in range(4):
        train = [d for i,d in enumerate(groups) if i%4!=fold]
        test = [d for i,d in enumerate(groups) if i%4==fold]
        for mode in ("linear","nonlinear"):
            model = fit(train,mode=="nonlinear")
            for d in test:
                pred = predict(d["x"], model)
                for config in CONFIG:
                    if config[0] != mode:
                        continue
                    gains = schedule(pred,d["active"],d["pitch"],*config[1:])
                    val, health = waveform(d["carrier"], gains, d["active"])
                    measured = estoi(d["stock"], val)
                    report = {}
                    for segment, idx in (("all",d["active"]),("outside_harmonic",d["active"]&~d["pitch"])):
                        report[segment] = dict(hops=int(idx.sum()), prior_mae_db=float(abs(d["residual"][idx]).mean()),
                            gain_mae_db=float(abs(d["residual"][idx]-gains[idx]).mean()))
                    scores[key(config)][d["name"]] = dict(baseline=d["base"],estoi=measured,
                                    gain=measured-d["base"],error=report,levels=health)
        print("Finished excluded fold",fold,flush=True)
    rank = {}
    for config in CONFIG:
        values = [s["gain"] for s in scores[key(config)].values()]
        rank[key(config)] = dict(median=float(np.median(values)),mean=float(np.mean(values)),improved=int(sum(z>0 for z in values)))
    chosen=max(CONFIG,key=lambda c:(rank[key(c)]["median"],rank[key(c)]["mean"]))
    final = fit(groups,chosen[0]=="nonlinear")
    weights = HERE/"weights.npz"
    np.savez_compressed(weights, **final)
    save(HERE/"training.json",dict(protocol=PIN,source=sha(HERE/"studio.json"),extractor=sha(HERE/"estimate.py"),
        trainer=sha(HERE/"train.py"),config=chosen,weights=sha(weights),ranking=rank,folds=scores))
    print("Selected",chosen,rank[key(chosen)],flush=True)


if __name__ == "__main__":
    main()
