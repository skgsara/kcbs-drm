"""Fit the frozen note compatibility and source-balanced transition matrix on isolated studio bass."""
from pathlib import Path

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from threadpoolctl import threadpool_limits

import notes
import study as s

EVENTS = "2ba793be9ba8099d7f08c1933f6821c5d6a863c63793ba863435091fd822a856"


def run():
    s.checked(s.HERE/"protocol.md",s.PROTO)
    s.checked(s.HERE/"events-protocol.md",EVENTS)
    stock = s.read(s.HERE/"studio.json")
    old = s.period.load_model(s.checked(s.ROOT/"models/kcbs-music-repeat-rate-v1.npz",s.PERIOD))
    k = len(notes.MIDI)
    trans = np.ones((k,k))+200*np.eye(k)
    counts = np.ones(k)
    inputs,labels,weights,recordings = [],[],[],[]
    for r in stock["sources"]:
        if r["part"]!="train":
            continue
        with np.load(s.checked(s.WORK/"studio-inputs"/r["file"],r["sha256"])) as z:
            words,hz = z["words"],z["bass"]
        x,_ = notes.design(words,old)
        midi = np.rint(69+12*np.log2(np.where(np.isfinite(hz),hz,440)/440)).astype(int)
        valid = np.isfinite(hz)&(midi>=notes.MIDI[0])&(midi<=notes.MIDI[-1])
        use = valid&((np.arange(len(hz))%2)==0)
        raw = midi-notes.MIDI[0]
        if not use.any():
            recordings.append(dict(id=r["id"],reliable=0,fit=0))
            continue
        ix = np.flatnonzero(valid[1:]&valid[:-1])
        if len(ix):
            np.add.at(trans,(raw[ix],raw[ix+1]),300./len(ix))
        np.add.at(counts,raw[valid],300./valid.sum())
        y = (midi[use,None]==notes.MIDI).ravel()
        w = np.where(y,.5/y.sum(),.5/(~y).sum())
        inputs.append(x[use].reshape(-1,x.shape[-1]))
        labels.append(y)
        weights.append(w)
        recordings.append(dict(id=r["id"],reliable=int(valid.sum()),fit=int(use.sum())))
    X,y,w = np.vstack(inputs),np.concatenate(labels),np.concatenate(weights)
    w *= len(w)/w.sum()
    trained = HistGradientBoostingClassifier(loss="log_loss",max_iter=80,learning_rate=.075,max_leaf_nodes=15,min_samples_leaf=30,
        l2_regularization=6,random_state=2026120344,early_stopping=False)
    trained.fit(X,y,sample_weight=w)
    trees = [p[0].nodes for p in trained._predictors]
    model = dict(nodes=np.concatenate(trees),starts=np.r_[0,np.cumsum([len(t) for t in trees])],base=float(trained._baseline_prediction[0,0]),
                 transition=np.log(trans/trans.sum(axis=1,keepdims=True)),log_prior=np.log(counts/counts.sum()))
    sample = X[::43]
    np.testing.assert_allclose(notes.tree_scores(sample.reshape(len(sample),1,-1),model)[:,0],
                               trained.decision_function(sample),rtol=1e-12,atol=1e-12)
    path = s.HERE/"model.npz"
    np.savez_compressed(path,**model)
    s.save(s.HERE/"fit.json",dict(protocol=s.PROTO,events=EVENTS,studio=s.digest(s.HERE/"studio.json"),model=s.digest(path),
           forecaster=s.digest(s.HERE/"notes.py"),fit=s.digest(Path(__file__)),previous_model=s.PERIOD,
           rows=len(y),feature_count=X.shape[1],source_words=int(y.sum()),recordings=recordings))


if __name__=="__main__":
    with threadpool_limits(limits=1):
        run()
