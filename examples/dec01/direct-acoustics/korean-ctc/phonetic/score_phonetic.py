"""Compare frozen, independently inferred Hangul posterior series at the registered clock."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
METRICS = ("onset", "vowel", "coda", "composite")
TRIALS = 1999


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def residuals(x):
    rms, odds = x[:, :2].T
    change = np.diff(rms, prepend=rms[0])
    design = np.column_stack((np.ones(len(x)), rms, change, change**2, odds))
    data = x[:, 2:]
    residual = data - design @ np.linalg.lstsq(design, data, rcond=None)[0]
    families = np.split(residual, (19, 40), axis=1)
    return [v / np.linalg.norm(v) for v in families]


def scores(target, reference):
    paired = np.array([np.sum(x*y) for x,y in zip(target, reference, strict=True)])
    return np.r_[paired, paired.mean()]


def describe(real, null):
    ranked = (1 + np.sum(null >= real[None], axis=0)) / (len(null)+1)
    return {k: dict(p=float(p), q95=float(np.quantile(v, .95)), max=float(v.max()), draws=len(v))
            for k,p,v in zip(METRICS, ranked, null.T, strict=True)}


def augment(rows):
    return np.column_stack((rows, rows.mean(axis=1)))


def compare(a, b, wrong):
    if not len(a)==len(b) or not all(len(w)==len(b) for w in wrong):
        raise ValueError("all waveforms must have equal duration")
    aa, bb = residuals(a), residuals(b)
    real = scores(aa, bb)
    wrong_scores = np.array([scores(aa, residuals(w)) for w in wrong])
    time_gram = np.stack([x @ y.T for x,y in zip(aa,bb)])
    t = np.arange(len(b))
    def time_score(perms):
        # Each time bin of target is dotted with exactly one reference bin per draw.
        return augment(time_gram[:, t[None, :], perms].sum(axis=2).T)
    shifts = np.arange(10,len(b)-9)
    circular = time_score((t[None,:] + shifts[:,None]) % len(b))
    half = time_score(((t + len(t)//2) % len(t))[None,:])[0]

    rng = np.random.Generator(np.random.PCG64(20261202))
    cls=[]
    for x,y in zip(aa,bb):
        ids = np.arange(x.shape[1])
        permutations = rng.permuted(np.tile(ids, (TRIALS, 1)), axis=1)
        cls.append((x.T @ y)[ids[None,:], permutations].sum(axis=1))
    class_null = augment(np.column_stack(cls))

    strata = sum(coef*np.digitize(b[:,i], np.quantile(b[:,i],(1/3,2/3)))
                 for i,coef in enumerate((1,3)))
    perms = np.tile(t,(TRIALS,1))
    for k in np.unique(strata):
        idx = t[strata==k]
        perms[:,idx] = rng.permuted(np.tile(idx,(TRIALS,1)),axis=1)
    energy_null = time_score(perms)
    controls = {"shift": describe(real,circular), "class_labels": describe(real,class_null),
                "activity_matched_time": describe(real,energy_null)}
    return dict(bins=len(a), aligned=dict(zip(METRICS,map(float,real))),
                wrong=[dict(zip(METRICS,map(float,row))) for row in wrong_scores],
                half_shift=dict(zip(METRICS,map(float,half))),controls=controls,
                joint_stratum_sizes=[int(np.sum(strata==k)) for k in np.unique(strata)])


def passes(result, metric, alpha):
    value = result["aligned"][metric]
    return bool(value > 0 and all(value > w[metric] for w in result["wrong"])
                and all(c[metric]["p"] <= alpha for c in result["controls"].values()))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--posteriors",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True,help="new JSON path")
    args=parser.parse_args()
    seal_path=args.posteriors/"posterior-seal.json"
    seal=json.loads(seal_path.read_bytes())
    if (seal["protocol_sha256"] != digest(HERE/"protocol.md")
            or seal["predictor_sha256"] != digest(HERE/"predict.py")
            or seal["arrays_sha256"] != digest(args.posteriors/"posteriors.npz")):
        raise ValueError("registration, predictor or posterior arrays changed")
    with np.load(args.posteriors/"posteriors.npz", allow_pickle=False) as stored:
        data={key:stored[key] for key in stored.files}
    authored={}
    assay=True
    for kind,other in (("kss","fleurs"),("fleurs","kss")):
        wrong=[data[f"{other}-{i}-clean"] for i in range(4)]
        authored[kind]={}
        for arm in ("stock","waveform"):
            runs=[compare(data[f"{kind}-{i}-{arm}"], data[f"{kind}-{i}-clean"],wrong) for i in range(4)]
            count=sum(r["aligned"]["composite"] > max([0, *[w["composite"] for w in r["wrong"]],
                         *[c["composite"]["q95"] for c in r["controls"].values()]]) for r in runs)
            authored[kind][arm]=dict(passes_control_checks=int(count),passages=runs)
            if arm=="stock":
                assay &= count>=3
    radio={}
    for a,d,other in ((57,19,(95,)),(95,19,(57,)),(6,6,(57,95))):
        key=f"{a}-{a+d}"
        radio[key]=compare(data[f"drm-{a}-{d}"],data[f"am-{a}-{d}"],
                           [data[f"am-{w}-{d}"] for w in other])
    composite=assay and all(passes(radio[k],"composite",.05) for k in ("57-76","95-114"))
    category={m:composite and all(passes(radio[k],m,.05/3) for k in ("57-76","95-114"))
              for m in METRICS[:-1]}
    result=dict(protocol_sha256=seal["protocol_sha256"],model_sha256=seal["model_sha256"],
                predictor_sha256=seal["predictor_sha256"],scorer_sha256=digest(Path(__file__)),
                posterior_seal_sha256=digest(seal_path),assay_valid=bool(assay),authored=authored,radio=radio,
                composite_passed=bool(composite),category_passed=category)
    with args.out.open("x") as f:
        json.dump(result,f,indent=2,allow_nan=False)
        f.write("\n")
    print("calibration",assay,"composite",composite,"categories",category)
    for k,r in radio.items():
        print(k,r["aligned"],"wrong",r["wrong"],"controls",[[kind,c["composite"]["p"]] for kind,c in r["controls"].items()])


if __name__=="__main__":
    with threadpool_limits(limits=1):
        main()
