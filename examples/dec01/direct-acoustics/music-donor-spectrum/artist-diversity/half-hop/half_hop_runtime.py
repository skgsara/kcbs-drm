"""Render the measured 10 ms music correction on bounded native-word blocks."""
from functools import partial
from pathlib import Path
import sys
from tempfile import TemporaryFile

import numpy as np
from scipy.signal import butter, sosfiltfilt
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import artist_runtime as artist

REFINE = artist.refine
BASE = REFINE.baseline
WEIGHTS_SHA = "704ad41d9ccd80068ddbc6d55f0481d67d5fff0ac21ecc5a25e9518490575b40"
FREQUENCY_WEIGHT = np.clip((50*np.arange(1,160)-450)/300,0,1)
HIGHPASS = butter(4,450,fs=32000,btype="highpass",output="sos")
BLOCK = 512


def load_models():
    path = artist.checked(HERE/"weights.npz",WEIGHTS_SHA)
    with np.load(path,allow_pickle=False) as z:
        weights = dict(z)
    for array in weights.values():
        array.setflags(write=False)
    return (BASE.load_model(),artist.model(),*artist.bass_models(),weights)


def adjustment(wave,prior,direct,model):
    """Return the learned log-magnitude adjustment on the two overlapping grids."""
    basis = model["basis"]
    level = np.log1p(abs(BASE._analysis(wave.ravel())[1:,1:160]))
    coarse = level@basis
    fine = level-coarse@basis.T
    n = len(wave)
    ids = np.arange(n)
    left,right = np.maximum(ids-1,0),np.minimum(ids+1,n-1)
    around = .5*(direct[right]+direct[left])-direct
    delta = np.empty_like(level)
    for parity in (0,1):
        current = coarse[parity::2]
        before,after = current[left],current[right]
        estimate = prior if parity==0 else .5*(prior+prior[right])
        slope = .5*(prior[right]-prior[left]) if parity==0 else prior[right]-prior
        x = np.column_stack((current,estimate-current,slope,.5*(after-before),.5*(before+after)-current,direct,around))
        z = (x-model["xmean"][parity])/model["xscale"][parity]
        smooth = z@model["coefficient"][parity]+model["ymean"][parity]
        detail = (model["gain"][parity]-1)*fine[parity::2]+model["offset"][parity]
        change = smooth@basis.T+detail
        change -= .75*change.mean(axis=1,keepdims=True)
        delta[parity::2] = np.clip(change,-np.log(3),np.log(3))*FREQUENCY_WEIGHT
    return delta


def project_block(wave,adjust,strength):
    """Project magnitudes through three consistent STFT phase estimates."""
    x = wave.ravel().astype(float)
    spectrum = BASE._analysis(x)
    mag,phase = abs(spectrum),BASE._phase(spectrum)
    mag[1:-1,1:160] = np.maximum(0,np.expm1(np.log1p(mag[1:-1,1:160])+strength*adjust[:-1]))
    w2 = BASE.SCORE_WINDOW**2
    norm = np.zeros((len(spectrum)+1)*BASE.STEP)
    norm[:-BASE.STEP] = np.tile(w2[:BASE.STEP],len(spectrum))
    norm[BASE.STEP:] += np.tile(w2[BASE.STEP:],len(spectrum))
    for _ in range(3):
        phase = BASE._phase(BASE._analysis(BASE._inverse(mag*phase,norm)))
    difference = BASE._inverse(mag*phase,norm)-x
    value = x+sosfiltfilt(HIGHPASS,difference)
    return np.clip(np.rint(value),-32768,32767).astype("<i2").reshape(-1,BASE.HOP)


def correct_signed(words,signed,prior,weights):
    """Preserve the global word clock and supply only the context each block uses."""
    n = len(words)
    for first in range(0,n,BLOCK):
        end = min(n,first+BLOCK)
        lo,hi = max(0,first-BASE.HALO_FRAMES),min(n,end+BASE.HALO_FRAMES)
        # The projection uses its own 20-word phase margin. Each adjustment
        # also needs a neighboring word and a half-shifted analysis window.
        a,b = max(0,lo-2),min(n,hi+2)
        history = max(0,a-15)
        modes,fields = REFINE.frames(words[history:b])
        modes,fields = modes[a-history:],fields[a-history:]
        direct = np.column_stack((np.nan_to_num(modes),np.nan_to_num(fields),np.isfinite(fields)))
        delta = adjustment(signed[a:b],prior[a:b],direct,weights)
        local = project_block(signed[lo:hi],delta[2*(lo-a):2*(hi-a)],float(weights["strength"]))
        yield local[first-lo:end-lo].copy()


def synthesize(words,coords,models, *, stable_phase=False):
    """Render a contiguous native run. Signed intermediates spill to temporary files."""
    words,coords = np.asarray(words),np.asarray(coords)
    if (words.ndim!=2 or words.shape[1]!=33 or words.dtype!=np.uint8 or coords.dtype!=np.int64 or
        coords.shape!=(len(words),) or np.any(coords<0) or np.any(np.diff(coords)!=1)):
        raise ValueError("Expected direct uint8 words and a contiguous native int64 clock")
    if np.any(words[:,~REFINE.VISIBLE]):
        raise ValueError("Expected only the 22 received octets in their native positions")
    if not len(words):
        return
    base,regression,period,bass,weights = models
    n = len(words)
    with threadpool_limits(limits=1), TemporaryFile() as first, TemporaryFile() as second:
        # Keep the established 26-coefficient and bass estimates over the full
        # run, while bounding the substantially larger spectral workspaces.
        prior = REFINE.predict_run(words,regression)
        broadband = np.memmap(first,"<i2","w+",shape=(n,BASE.HOP))
        for begin in range(0,n,BLOCK):
            end = min(n,begin+BLOCK)
            lo,hi = max(0,begin-BASE.HALO_FRAMES),min(n,end+BASE.HALO_FRAMES)
            pcm = REFINE.render_block(words[lo:hi],coords[lo:hi],base,regression,prior[lo:hi])
            broadband[begin:end] = pcm[begin-lo:end-lo]
        signed = np.memmap(second,"<i2","w+",shape=(n,BASE.HOP))
        hz = artist.period.HZ[artist.period.infer(words,period)[0]]
        targets = artist.bass.predict(words,bass)
        for start,chunk,_ in artist.bass.chunks(broadband.ravel(),hz,targets,stable_phase=stable_phase):
            signed[start:start+len(chunk)] = chunk
        del broadband,targets,hz
        yield from correct_signed(words,signed,prior,weights)
        del signed


def render_received(native,folder, *, stable_phase=False):
    """Render the selected KCBS native projection to ordinary signed WAV files."""
    import json
    from direct_kcbs_text import kcbs_identity
    from estimate_kcbs_music import render

    report = json.loads((native/"report.json").read_bytes())
    evidence = report.get("diversity",{}).get("direct_slots") or report.get("direct_slots")
    if not evidence or not kcbs_identity(report.get("services",[])):
        return dict(status="no_kcbs_projection",received_slots=0,estimated_samples=0,silence_samples=0,files=[])
    renderer = partial(synthesize, stable_phase=True) if stable_phase else synthesize
    info = render(native/evidence["file"],folder,load_models(),renderer,BASE.MODEL_SHA256,
                  refinement_sha256=artist.ARTIST_SHA)
    info.update(bass_model_sha256=artist.BASS_SHA,period_model_sha256=artist.PERIOD_SHA,half_hop_model_sha256=WEIGHTS_SHA)
    if stable_phase:
        info["bass_phase_policy"] = "broadband_anchored_quadrature_120ms"
    return info
