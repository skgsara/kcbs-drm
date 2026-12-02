"""Fit the source-disjoint class model and select duration handling on two old montages."""
from itertools import product
from pathlib import Path

import numpy as np
import sklearn
from sklearn.ensemble import HistGradientBoostingClassifier
from threadpoolctl import threadpool_limits

import study as s
import router
import classifier
import classifier_fit as old
import evaluate_control as measures
from estimate_kcbs_speech import observed


def prepare():
    rows = []
    arts = sorted([r for r in s.read(s.FIELD/"music-artist-diversity/stock/stock.json")["sources"] if r["role"]=="training"],
                  key=lambda r:(r["genre"],r["artist_id"]))
    per_genre = {}
    for r in arts:
        name = f"{r['track_id']:06d}"
        path = s.checked(s.FIELD/"music-artist-diversity/stock"/(name+".npz"),r["track_sha256"])
        with np.load(path,allow_pickle=False) as z:
            x = classifier.features(z["words"])[::10].astype("f4")
        fold = per_genre.get(r["genre"],0)
        per_genre[r["genre"]] = fold+1
        rows.append((dict(source=name,identity=r["artist_id"],class_music=True,pin=r["track_sha256"],fold=fold%4),x))
    donors = s.FIELD/"speaker-diversity/donors"
    source = s.read(donors/"manifest.json")
    identities = sorted(source["familiar"]+source["fresh"])
    for i,name in enumerate(identities):
        item = s.read(donors/name/"manifest.json")
        pin = item["files"]["speech.192"]
        words = old.words(s.checked(donors/name/"speech.192",pin))
        rows.append((dict(source=name,identity=name,class_music=False,pin=pin,fold=i%4),
                     classifier.features(words)[::10].astype("f4")))
    assert len(rows)==128 and len(arts)==112 and len(set(identities))==16
    return rows


def train(rows):
    counts = {v:sum(r["class_music"]==v for r,x in rows) for v in (True,False)}
    total = sum(len(x) for _,x in rows)
    x = np.vstack([x for _,x in rows])
    y = np.concatenate([np.full(len(x),r["class_music"]) for r,x in rows])
    w = np.concatenate([np.full(len(x),.5*total/counts[r["class_music"]]/len(x)) for r,x in rows])
    clf = HistGradientBoostingClassifier(loss="log_loss",learning_rate=.08,max_iter=80,max_leaf_nodes=15,
             min_samples_leaf=25,l2_regularization=4,early_stopping=False,random_state=2026120327)
    clf.fit(x,y,sample_weight=w)
    trees = [stage[0].nodes for stage in clf._predictors]
    result = dict(base=np.asarray(clf._baseline_prediction).ravel()[0],nodes=np.concatenate(trees),
                  starts=np.r_[0,np.cumsum([len(t) for t in trees])])
    sample = x[::13]
    np.testing.assert_allclose(router.probabilities(sample,result),clf.predict_proba(sample)[:,1],rtol=1e-12,atol=1e-12)
    return result


def dev_inputs(model):
    out = []
    for part in ("controls","source-trained/controls"):
        folder = s.FIELD/"programme-selection"/part
        coords,words = observed(folder/"a/rx/direct-slots.npz")
        ok = (coords>=90000000)&(coords<90000000+10000)
        scenes = s.read(folder/"generation.json")["segments"]
        assert np.array_equal(coords[ok],np.arange(90000000,90000000+scenes[-1]["end_word"]))
        out.append((part,router.probabilities(classifier.features(words[ok]).astype("f4"),model),scenes))
    return out


def choose(items):
    candidates = []
    for t,c,lock in product((.60,.70,.80),(8,16,24),(25,75)):
        missing = extras = 0
        delays = []
        counted = np.zeros((2,2),dtype=int)
        for _,p,scenes in items:
            selected = router.weight(router.states(p,t,c,lock))>=.5
            trans = measures.transitions(selected,scenes)
            missing += len(trans["boundaries"])-trans["captured"]
            extras += len(trans["extra_changes"])
            delays += [abs(b["signed_delay_seconds"]) for b in trans["boundaries"] if b["signed_delay_seconds"] is not None]
            for seg in scenes:
                k = int(seg["kind"]=="music")
                subset = selected[seg["start_word"]+25:seg["end_word"]-25]
                counted[k] += [int((subset==bool(k)).sum()),len(subset)]
        acc = counted[:,0]/counted[:,1]
        rank = [missing,extras,-float(acc.min()),float(sum(delays)),t,c,lock]
        candidates.append(dict(threshold=t,confirm=c,lock=lock,missing=missing,extra=extras,
                         interior_speech=float(acc[0]),interior_music=float(acc[1]),rank=rank))
    return min(candidates,key=lambda v:v["rank"]),candidates


def run():
    s.register()
    rows = prepare()
    folds = []
    for i in range(4):
        model = train([(r,x) for r,x in rows if r["fold"]!=i])
        for row,x in rows:
            if row["fold"]==i:
                correct = (router.probabilities(x,model)>=.5)==row["class_music"]
                folds.append(dict(**row,scored=len(x),accuracy=float(correct.mean())))
        print("Held-out fold",i,flush=True)
    model = train(rows)
    best,candidates = choose(dev_inputs(model))
    path = s.HERE/"model.npz"
    np.savez_compressed(path,**model)
    mean = {label:float(np.mean([r["accuracy"] for r in folds if r["class_music"]==choice]))
            for label,choice in (("music",True),("speech",False))}
    report = dict(protocol=s.REG,evaluation=s.EVAL,model=s.digest(path),classifier_features=s.digest(Path(classifier.__file__)),
                  router=s.digest(Path(router.__file__)),trainer=s.digest(Path(__file__)),sklearn=sklearn.__version__,
                  folds=folds,by_class=mean,source_balanced_accuracy=float(np.mean(list(mean.values()))),
                  candidates=candidates,chosen=best,feature_lookahead_words=40,center_smoothing_words=2)
    s.write(s.HERE/"fit.json",report)
    print("Frozen",report["model"],best,mean,flush=True)


if __name__=="__main__":
    with threadpool_limits(limits=1):
        run()
