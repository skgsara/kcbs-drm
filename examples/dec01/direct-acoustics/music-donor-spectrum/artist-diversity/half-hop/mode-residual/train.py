"""Select the added TCX20 correction on eight development artists and refit on 112."""
from pathlib import Path

import numpy as np

from prepare import HERE, OUT, PROTOCOL, h
from residual import render, train_rows
from fit import error


def load(row):
    base = np.load(h.artist.checked(OUT/"training"/(row["name"]+".npy"), row["signed"]), mmap_mode="r")
    path = h.artist.checked(h.WORK/"stock"/(row["name"]+".npz"), row["source"])
    with np.load(path) as z:
        return base, z["words"], z["stock"]


def solve(rows):
    xx, xy, mx, my = [np.mean([row[i] for row in rows], axis=0) for i in range(4)]
    cov = xx - np.outer(mx, mx)
    scale = np.sqrt(np.maximum(.01, np.diag(cov)))
    gram = cov/(scale[:,None]*scale[None,:]) + .03*np.eye(len(scale))
    coeff = np.linalg.solve(gram, (xy-np.outer(mx,my))/scale[:,None])
    return dict(mean=mx, scale=scale, offset=my, coeff=coeff)


def main():
    h.artist.checked(HERE/"protocol.md", PROTOCOL)
    registry = h.read(OUT/"prepared.json")
    assert registry["protocol"] == PROTOCOL
    rows = registry["sources"]
    stats, count, dev = {}, {}, {}
    for row in rows:
        signed, words, stock = load(row)
        x, y = train_rows(signed, words, stock)
        n = len(x)
        if n:
            stats[row["name"]] = (x.T@x/n, x.T@y/n, x.mean(0), y.mean(0))
        count[row["name"]] = n
    learn = solve([stats[r["name"]] for r in rows if not r["development"] and r["name"] in stats])
    strengths = (.35, .7, 1.)
    for row in (r for r in rows if r["development"]):
        signed, words, stock = load(row)
        scores = {"baseline": error(signed,stock)}
        for strength in strengths:
            scores[str(strength)] = error(render(signed,words,learn,strength),stock)
        dev[row["name"]] = scores
    differences = {s:float(np.median([v[str(s)]-v["baseline"] for v in dev.values()])) for s in strengths}
    chosen = min(strengths, key=differences.get)
    model = solve(list(stats.values()))
    model["strength"] = np.asarray(chosen)
    np.savez_compressed(HERE/"weights.npz", **model)
    h.write(HERE/"fit.json",dict(protocol=PROTOCOL, prepared=h.digest(OUT/"prepared.json"),
            base_model=registry["model"], fit_code=h.digest(Path(__file__)), estimator=h.digest(HERE/"residual.py"),
            weights=h.digest(HERE/"weights.npz"), strength=chosen, final_artists=[r["artist"] for r in rows],
            eligible_hops_by_track=count, development=dev, median_signed_error_delta_db=differences))
    print("Sealed model", chosen, differences, flush=True)


if __name__=="__main__":
    main()
