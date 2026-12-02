"""Reconstruct corrections on both overlapping signed spectrum grids."""
import json
from pathlib import Path
import sys

import numpy as np
from scipy.signal import butter, sosfiltfilt

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import artist_runtime as artist
from prepare_artists import WORK, digest, write

refine = artist.refine
B = refine.baseline
OUT = WORK/"half-hop"
REG = "7860679b8c9832ccf7166213d13119e74bff9474f432086d4249e7c1dd635b75"
SCORE = "1e9813d338c50125c9dc452ff4cad4c910e1f1354925085248ad174961fb5041"
STRENGTHS = (.35,.65,1.)


def register():
    artist.checked(HERE/"protocol.md",REG)
    artist.checked(HERE/"score-protocol.md",SCORE)


def read(path):
    return json.loads(path.read_bytes())


def models():
    return B.load_model(),artist.model(),*artist.bass_models()


def original(words,coords,assets):
    base,regression,period,bass = assets
    projected = refine.predict_run(words,regression)
    broadband = np.empty((len(words),640),"<i2")
    for first in range(0,len(words),512):
        end = min(first+512,len(words))
        lo,hi = max(0,first-B.HALO_FRAMES),min(len(words),end+B.HALO_FRAMES)
        rendered = refine.render_block(words[lo:hi],coords[lo:hi],base,regression,projected[lo:hi])
        broadband[first:end] = rendered[first-lo:end-lo]
    f = artist.period.HZ[artist.period.infer(words,period)[0]]
    baseline = np.concatenate([y for _,y,_ in artist.bass.chunks(broadband.ravel(),f,artist.bass.predict(words,bass))])
    mode,fields = refine.frames(words)
    direct = np.column_stack((np.nan_to_num(mode),np.nan_to_num(fields),np.isfinite(fields)))
    return baseline,projected,direct


def analysis(wave,basis):
    z = B._analysis(wave.ravel())
    # Row one begins exactly at native word zero. Row two is 320 samples later.
    log = np.log1p(abs(z[1:,1:160]))
    return log,log@basis


def predictors(coarse,projected,direct):
    n = len(projected)
    ix = np.arange(n)
    last = np.minimum(ix+1,n-1)
    prev = np.maximum(ix-1,0)
    pair = coarse.reshape(n,2,-1)
    for parity in (0,1):
        cur = pair[:,parity]
        left = cur[prev]
        right = cur[last]
        prior = projected if parity==0 else .5*(projected+projected[last])
        slope = .5*(projected[last]-projected[prev]) if parity==0 else projected[last]-projected
        yield np.column_stack((cur,prior-cur,slope,.5*(right-left),.5*(left+right)-cur,
                               direct,.5*(direct[last]+direct[prev])-direct))


def regression_inputs(baseline,projected,direct,basis):
    log,coarse = analysis(baseline,basis)
    within = log-coarse@basis.T
    return log,coarse,within,list(predictors(coarse,projected,direct))


def corrections(baseline,projected,direct,weights):
    basis = weights["basis"]
    log,coarse,fine,features = regression_inputs(baseline,projected,direct,basis)
    outputs = {k:np.empty_like(log) for k in ("corrected","renderer")}
    freq = np.clip((50*np.arange(1,160)-450)/300,0,1)
    for p,x in enumerate(features):
        standardized = (x-weights["xmean"][p])/weights["xscale"][p]
        conditional = standardized@weights["coefficient"][p]+weights["ymean"][p]
        for label,adjust in (("corrected",conditional),("renderer",weights["ymean"][p][None,:])):
            local = (weights["gain"][p]-1)*fine[p::2]+weights["offset"][p]
            delta = adjust@basis.T+local
            delta -= .75*delta.mean(axis=1,keepdims=True)
            outputs[label][p::2] = np.clip(delta,-np.log(3),np.log(3))*freq
    outputs["shuffle"] = np.roll(outputs["corrected"],200,axis=0)
    return outputs


def project(baseline,delta,strength):
    if len(baseline)!=len(delta)//2:
        raise ValueError("Projection and signed input clocks disagree")
    result = np.empty_like(baseline)
    taper = butter(4,450,fs=32000,btype="highpass",output="sos")
    for first in range(0,len(baseline),512):
        end = min(first+512,len(baseline))
        lo,hi = max(0,first-20),min(len(baseline),end+20)
        wave = baseline[lo:hi].ravel().astype(float)
        z = B._analysis(wave)
        mag,unit = abs(z),B._phase(z)
        # The outer half windows are padded by the native run segmentation.
        mag[1:-1,1:160] = np.maximum(0,np.expm1(np.log1p(mag[1:-1,1:160])+
                                        strength*delta[2*lo:2*hi-1]))
        w2 = B.SCORE_WINDOW**2
        norm = np.zeros((len(z)+1)*B.STEP)
        norm[:-B.STEP] = np.tile(w2[:B.STEP],len(z))
        norm[B.STEP:] += np.tile(w2[B.STEP:],len(z))
        for _ in range(3):
            unit = B._phase(B._analysis(B._inverse(mag*unit,norm)))
        difference = B._inverse(mag*unit,norm)-wave
        corrected = wave+sosfiltfilt(taper,difference)
        pcm = np.clip(np.rint(corrected),-32768,32767).astype("<i2").reshape(-1,640)
        result[first:end] = pcm[first-lo:end-lo]
    return result
