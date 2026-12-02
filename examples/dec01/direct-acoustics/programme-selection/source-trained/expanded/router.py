"""Route dedicated signed estimates using source-trained probabilities and confirmed transitions."""
import numpy as np
from scipy.special import expit

import study
import classifier


def probabilities(x,model):
    score = np.full(len(x),float(model["base"]))
    nodes = model["nodes"]
    for lo,hi in zip(model["starts"][:-1],model["starts"][1:],strict=True):
        tree = nodes[lo:hi]
        index = np.zeros(len(x),dtype=int)
        while True:
            branch = tree[index]
            live = np.flatnonzero(~branch["is_leaf"].astype(bool))
            if not len(live):
                break
            v = branch[live]
            left = x[live,v["feature_idx"]]<=v["num_threshold"]
            index[live] = np.where(left,v["left"],v["right"])
        score += tree[index]["value"]
    return expit(score)


def states(p,threshold,confirm,lock):
    if not len(p):
        return np.empty(0,bool)
    smoothed = float(p[0])
    status = smoothed>=.5
    evidence = 0
    blocked = -1
    value = np.empty(len(p),bool)
    decay = 2**(-1/6)
    for i,prob in enumerate(p):
        smoothed = decay*smoothed+(1-decay)*prob
        opposite = smoothed<=1-threshold if status else smoothed>=threshold
        evidence = evidence+1 if opposite and i>=blocked else 0
        if evidence>=confirm:
            status = not status
            evidence = 0
            blocked = i+lock
        value[i] = status
    return value


def weight(hard):
    if not len(hard):
        return np.empty(0)
    return np.convolve(np.pad(hard.astype(float),2,mode="edge"),np.ones(5)/5,mode="valid")


def audio(speech,music,centers):
    assert speech.shape==music.shape==(len(centers),640)
    out = np.empty_like(speech)
    times = (np.arange(len(centers))+.5)*640
    for i in range(0,len(centers),512):
        j = min(len(centers),i+512)
        a = np.interp(np.arange(i*640,j*640)+.5,times,centers)
        result = (1-a)*speech[i:j].ravel()+a*music[i:j].ravel()
        out[i:j] = np.clip(np.rint(result),-32768,32767).astype("<i2").reshape(-1,640)
    return out
