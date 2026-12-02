"""Fixed phase-preserving low-band correction for a signed graph-free station receiver."""
from pathlib import Path
import sys

import numpy as np
from scipy.ndimage import uniform_filter1d

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from freeze_transfer import ROOT, checked, digest, rawhash, read
from estimate import WINDOW, frames, observation, powers, waveform
from evs_direct_acoustics import scaled_innovation_energy
from evs_direct_fec import generic_fec_class
from evs_direct_gain_bounds import joint_gain_bounds
from evs_direct_gsc_envelope import gsc_envelope
from evs_generic_pitch import generic_pitch_pairs
from evs_voiced_pitch_bounds import voiced_pitch_bounds


def observed(a):
    return np.column_stack((np.nan_to_num(a), np.isfinite(a)))


def design(base, direct_path, first_word):
    if base.dtype != np.int16 or base.ndim != 1 or len(base) % 640:
        raise ValueError("Expected full signed 32 kHz station timeline")
    words, masks, _ = observation(direct_path,first_word,len(base)//640)
    if masks[:,1::3].any():
        raise ValueError("Unsupported octet marked visible")
    hop = np.arange(len(words)*2+1)
    word = np.minimum(hop//2,len(words)-1)
    phase = hop%2
    sub = 2*phase+1
    power = powers(base)
    total = power.sum(axis=1)
    floor = max(float(total.max())*1e-12,1e-20)
    level = 10*np.log10(np.maximum(total,floor))
    shape = np.maximum(-50,10*np.log10(np.maximum(power,floor*1e-6) / np.maximum(total[:,None],floor)))
    features = [shape, shape-uniform_filter1d(shape,21,axis=0,mode="nearest")]
    features += [(level-uniform_filter1d(level,n,mode="nearest"))[:,None] for n in (5,21,101)]
    windows = frames(base)
    correlation = np.zeros((len(hop),4))
    for i in range(0,len(hop),256):
        signed = windows[i:i+256].astype(float)*WINDOW
        energy = np.maximum(np.sum(signed**2,axis=1),1.)
        for c,lag in enumerate((32,64,128,256)):
            correlation[i:i+len(signed),c] = np.sum(signed[:,lag:]*signed[:,:-lag],axis=1)/energy
    features.append(correlation)
    mode = words[:,0] & 0xfc
    families = (0x50,0x58,0x60,0x68,0x74,0x98,0xf8,0xfc)
    features.append(((mode[word,None]==families) & masks[word,0,None]).astype(float))
    fec = generic_fec_class(words,masks)
    features.append((fec[word,None] == np.arange(4)).astype(float))
    _, energy = scaled_innovation_energy(words,masks)
    lower,upper,_ = voiced_pitch_bounds(words,masks)
    low = lower[word,sub].copy()
    high = upper[word,sub].copy()
    generic = generic_pitch_pairs(words,masks)[:,:,1]
    use = np.isfinite(generic[word]).all(axis=1)
    low[use] = np.min(generic[word[use]],axis=1)
    high[use] = np.max(generic[word[use]],axis=1)
    gains = joint_gain_bounds(words,masks)
    gsc, absolute = gsc_envelope(words,masks)
    features.append(observed(np.column_stack((energy[word],low,high-low,gains.pitch_mean[word,sub],
                    gains.correction_mean[word,sub], gsc[word,:8],absolute[word,8:12]))))
    active = (masks.any(axis=1) & base.reshape(-1,640).any(axis=1))[word]
    return np.column_stack(features).astype(np.float32), active, power


def fit(features, panels, rotate):
    xrows, yrows, weights = [], [], []
    for positions,residual in panels:
        if not len(positions):
            raise ValueError("Empty training panel")
        xrows.append(features[positions])
        yrows.append(np.roll(residual,len(residual)//2,axis=0) if rotate else residual)
        weights.append(np.full(len(positions),1./(len(positions)*len(panels))))
    x = np.concatenate(xrows).astype(float)
    y, w = np.concatenate(yrows), np.concatenate(weights)
    mean = w @ x
    scale = np.sqrt(w @ (x-mean)**2)
    keep = scale > 1e-4
    z = np.clip((x[:,keep]-mean[keep])/scale[keep],-5,5)
    centre = w @ z
    z -= centre
    offset = w @ y
    gram = z.T @ (w[:,None]*z)
    gram.flat[::len(gram)+1] += .10
    coef = np.linalg.solve(gram,z.T @ (w[:,None]*(y-offset)))
    return dict(columns=np.flatnonzero(keep), mean=mean[keep], scale=scale[keep],
                centre=centre, offset=offset, coef=coef)


def schedule(x, active, state, arm):
    selected = state["shuffled" if arm == "shuffled" else "received"]
    if arm not in ("received","shuffled","static"):
        raise ValueError("Unknown correction arm")
    predicted = np.broadcast_to(selected["offset"],(len(x),15)).copy()
    if arm != "static":
        z = np.clip((x[:,selected["columns"]]-selected["mean"])/selected["scale"],-5,5)
        predicted += (z-selected["centre"]) @ selected["coef"]
    return .5*np.clip(predicted,-12,12)*active[:,None]


def restore(path):
    with np.load(path,allow_pickle=False) as z:
        return {arm:{k.removeprefix(arm+"_"):z[k] for k in z if k.startswith(arm+"_")}
                for arm in ("received","shuffled")}


def render(base, direct_path, first_word, state, arm):
    x, active, _ = design(base,direct_path,first_word)
    return waveform(base,schedule(x,active,state,arm),active)
