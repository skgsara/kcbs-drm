"""Generate the three registered speech estimates from one November 28 IQ file."""
import argparse
from contextlib import ExitStack
import json
from pathlib import Path
import sys
import wave

import numpy as np
from threadpoolctl import threadpool_limits


HERE = Path(__file__).resolve().parent
AC = HERE.parents[1]
ROOT = AC.parents[2]
sys.path[:0] = [str(ROOT/"scripts"), str(AC/"intelligibility-training")]
from estimate_kcbs_speech import MODEL, MODEL_SHA, digest, observed
from receive_drm_iq import native_pass, assemble, kcbs_identity, offline_dream, save_packet_projection
from receiver import Corrector, DIRECT, carrier_from_iq, feature_matrix, fusion, physical_features, spectral

PROTOCOL = "70ade9eb30f5212098fb16c7817367275286f005847ed6f60541dc3bd3c0758f"
IQ = "31cbb43ae9d6e196d32fb1a2ead8f5a82d8fbec1e0480540eba31b1133ffd6ff"
PROJECTION = "a137bf937225c6ccb82d09fa8f7afd2426a6f0cb779ac54a14726b861e30e22e"
DURATION = ROOT/"work/dec02-spectrum/speech-donor-duration/out/weights-0.npz"
ADAPTER = ROOT/"work/dec02-spectrum/waveform-speech-objective/out/weights-0.npz"
DURATION_SHA = "7d24c0f31d472ef10fad8c52e81b39995f85aa5295bb64ccfe4c13e3221419aa"
ADAPTER_SHA = "b008629668dedb41be96b9aa565f49101c4c87780e57f335e9682193c9327980"
BASELINE_WAV = "a2b9c9ce2897b4c1642f667f8b53aa23c3238f9447f9b4ab04f05178a2d19106"
ARMS = ("baseline","mse","waveform")


def spectra(words, core, continued, adapter):
    known = np.broadcast_to(DIRECT, words.shape)
    design = spectral.acoustic_features(words,known)[:,core["band_keep"]]
    ridge = np.clip(design@core["band_coef"].T+core["band_intercept"],core["band_low"],core["band_high"])
    x = feature_matrix(ridge,physical_features(words,known))
    x = np.clip((x-continued["mean"])/continued["scale"],-6,6)
    correction = Corrector(x.shape[1],seed=0)
    correction.weights = [continued[f"candidate_{k}"] for k in range(4)]
    base = correction.forward(x,ridge)[0]
    index = np.arange(len(base))
    nearby = np.column_stack([base[np.clip(index+shift,0,len(base)-1)] for shift in (-2,0,2)])
    features = np.zeros((len(words),129),dtype=np.float32)
    features[:,:96] = np.clip((nearby-adapter["mean"])/adapter["scale"],-6,6)
    features[index,96+(words[:,0]>>3)] = 1
    features[:,128] = 1
    result = dict(baseline=base)
    for name in ("mse","waveform"):
        bands = base.copy()
        bands[:,:19] = np.clip(base[:,:19]+np.tanh(features@adapter[name]),0,20)
        result[name] = bands
    return result


def receive(iq, out, dream):
    for path, pin in ((HERE/"protocol.md",PROTOCOL),(iq,IQ),(MODEL,MODEL_SHA),
                      (DURATION,DURATION_SHA),(ADAPTER,ADAPTER_SHA)):
        if digest(path)!=pin:
            raise ValueError("Unexpected study input "+str(path))
    dream = offline_dream(dream)
    out.mkdir(parents=True,exist_ok=False)
    native = out/"native"
    native.mkdir()
    _, counts = native_pass(iq,native,dream,"wiener",1)
    if not kcbs_identity(counts["services"]): raise ValueError("KCBS service identity missing")
    counts.update(assemble([native/"rf/msc.bin"],native))
    projection = native/"transport/direct-slots.npz"
    save_packet_projection(native/"transport/packets.npz",projection)
    if digest(projection)!=PROJECTION: raise ValueError("Primary reception differs")
    coords, words = observed(projection)
    np.testing.assert_array_equal(coords,2634849060+np.arange(14840))
    stats = {name:dict(saturated_samples=0,rail_samples=0) for name in ARMS}
    with ExitStack() as stack:
        core, continued, adapter = (stack.enter_context(np.load(p,allow_pickle=False)) for p in (MODEL,DURATION,ADAPTER))
        gain = float(json.loads(str(core["metadata"]))["gain"])
        writers = {}
        for name in ARMS:
            file = stack.enter_context((out/(name+".wav")).open("xb"))
            w = stack.enter_context(wave.open(file,"wb"))
            w.setparams((1,2,32000,0,"NONE","not compressed"))
            writers[name] = w
        for start in range(0,len(words),6000):
            stop = min(len(words),start+6000)
            left,right = max(start-50,0), min(len(words),stop+50)
            context = words[left:right]
            bands = spectra(context,core,continued,adapter)
            carrier,eligible = carrier_from_iq(context,core)
            keep = slice((start-left)*640,(stop-left)*640)
            for name,values in bands.items():
                raw = fusion.synthesize(values,carrier,eligible,0)[0]["normalized"][keep]*gain
                if not np.isfinite(raw).all(): raise ValueError("Nonfinite speech estimate")
                rounded = np.rint(raw)
                pcm = np.clip(rounded,-32767,32767).astype("<i2")
                stats[name]["saturated_samples"] += int(np.sum(np.abs(rounded)>32767))
                stats[name]["rail_samples"] += int(np.sum((pcm==32767)|(pcm==-32767)))
                writers[name].writeframesraw(pcm.tobytes())
            print("Rendered through received slot",stop,flush=True)
    for name in ARMS:
        p = out/(name+".wav")
        with wave.open(str(p)) as w:
            if (w.getnframes(),w.getsampwidth(),w.getframerate(),w.getnchannels())!=(len(words)*640,2,32000,1):
                raise ValueError("Incomplete PCM result")
        stats[name].update(file=p.name,sha256=digest(p),additional_saturations_vs_baseline=
                           stats[name]["saturated_samples"]-stats["baseline"]["saturated_samples"])
    if stats["baseline"]["sha256"]!=BASELINE_WAV or stats["baseline"]["saturated_samples"]!=1297:
        raise ValueError("Donor-duration PCM reproduction failed")
    report=dict(protocol_sha256=PROTOCOL,receiver_sha256=digest(Path(__file__)),source_iq=iq.name,
                source_iq_sha256=IQ,source_iq_bytes=iq.stat().st_size,dream_sha256=digest(dream),reception=counts,
                projection_sha256=PROJECTION,production_model_sha256=MODEL_SHA,baseline_weights_sha256=DURATION_SHA,
                adapter_weights_sha256=ADAPTER_SHA,first_slot=int(coords[0]),last_slot=int(coords[-1]),slots=len(coords),
                seconds=len(coords)/50,samples=len(coords)*640,gain=gain,arms=stats)
    (out/"frozen.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("iq",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--dream",type=Path,default=ROOT/"work/dream-clear-control/dream")
    a=p.parse_args()
    with threadpool_limits(limits=1):
        receive(a.iq.resolve(),a.output.resolve(),a.dream)
