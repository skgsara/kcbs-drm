"""Render the unchanged specialist stages from each received fixture projection in isolation."""
import argparse
from pathlib import Path
import subprocess
import sys

import numpy as np
import soundfile as sf
from threadpoolctl import threadpool_limits

import study as s
import router
import classifier
import selector
import listen_kcbs_iq as listen
import kcbs_harmonic_speech as harmonic
from receive_drm_iq import export_voiced_pitch,export_generic_pitch,export_estimated_voiced_pitch
from estimate_kcbs_speech import observed


def load():
    fit = s.read(s.HERE/"fit.json")
    assert fit["protocol"]==s.REG and fit["router"]==s.digest(Path(router.__file__))
    with np.load(s.checked(s.HERE/"model.npz",fit["model"]),allow_pickle=False) as z:
        trees = dict(z)
    old = classifier.load_model(s.PRIOR/"models.npz")
    return fit,trees,old


def mixture(words,speech,music,models):
    fit,trees,old = models
    x = classifier.features(words)
    prob = router.probabilities(x.astype("f4"),trees)
    c = fit["chosen"]
    states = router.states(prob,c["threshold"],c["confirm"],c["lock"])
    weight = router.weight(states)
    chosen = router.audio(speech,music,weight)
    prior,pweight = classifier.mix(words,speech,music,old)
    vote,vweight = selector.mix(words[:,0],speech,music)
    return dict(probs=prob,states=states,weights=weight,prior_weights=pweight,vote_weights=vweight,
                selected=chosen,prior=prior,vote=vote,speech=speech,music=music)


def forecast(take):
    s.register()
    name = s.WORK/"authored"/take
    native = name/"rx"
    adapter = name/"specialists"
    adapter.mkdir(exist_ok=False)
    # This modulator emits its published EF0201 test service and two transport
    # counter markers. The fixture demodulator authenticates its signaling.
    # Use its fixed marker rule before applying exactly the ordinary signed DSP.
    inp = native/"direct-slots.npz"
    projection = adapter/"projection.npz"
    with np.load(inp,allow_pickle=False) as z:
        ticks = z["ticks"]
        keep = ~np.isin((ticks//3)>>16,[0xf80,0xf81])
        np.savez(projection,**{k:(v[keep] if v.ndim and v.shape[0]==len(ticks) else v) for k,v in z.items()})
    coords,words = observed(projection)
    assert len(coords) and np.all(np.diff(coords)==1)
    # The three production pitch exporters require received fields and the
    # actual clock only. A fixture report gives them the identical file schema.
    pitch,gen,voiced = adapter/"bounds.npz",adapter/"generic.npz",adapter/"voiced.npz"
    export_voiced_pitch(projection,pitch)
    export_generic_pitch(projection,gen)
    export_estimated_voiced_pitch(pitch,voiced)
    s.write(adapter/"report.json",dict(direct_generic_pitch={"file":gen.name},estimated_voiced_pitch={"file":voiced.name}))
    subprocess.run([sys.executable,"-B",s.ROOT/"scripts/estimate_kcbs_speech.py",projection,adapter/"estimated-speech",
                    "--waveform-speech"],check=True,stdout=subprocess.DEVNULL)
    module,prepared = listen.prepare_speech(listen.GRAPH)
    output = adapter/"context"
    output.mkdir()
    speech_report = module.playback(adapter,output,prepared)
    harmonic.apply_received(adapter,output,speech_report["files"])
    speech_file, = speech_report["files"]
    speech,sr = sf.read(s.checked(output/speech_file["file"],speech_file["sha256"]),dtype="int16")
    assert sr==32000 and len(speech)==640*len(words)
    music_mod = listen.playback_module("expanded_routing_music",listen.MUSIC/"half-hop/half_hop_runtime.py")
    music = np.concatenate(list(music_mod.synthesize(words,coords,music_mod.load_models())))
    values = mixture(words,speech.reshape(-1,640),music,load())
    out = s.WORK/"forecasts"
    out.mkdir(parents=True,exist_ok=True)
    dest = out/(take+".npz")
    np.savez_compressed(dest,coords=coords,**values)
    rec = dict(file=dest.name,sha256=s.digest(dest),words=len(coords),first=int(coords[0]),last=int(coords[-1]),
               iq=s.digest(name/"challenge.wav"),native_projection=s.digest(inp),native_report=s.digest(native/"report.json"),
               clip_projection=s.digest(projection),music_weights=music_mod.WEIGHTS_SHA,speech_graph=speech_report["graph_sha256"],
               speech_equalizer=speech_report["equalizer_sha256"],signed_speech=speech_file["sha256"],
               protocol=s.REG,fit=s.digest(s.HERE/"fit.json"))
    s.write(out/(take+".json"),rec)


def seal():
    out = s.WORK/"forecasts"
    rows = {name:s.read(out/(name+".json")) for name in ("a","b")}
    for v in rows.values():
        s.checked(out/v["file"],v["sha256"])
    assert rows["a"]["iq"]!=rows["b"]["iq"] and rows["a"]["sha256"]==rows["b"]["sha256"]
    manifest = dict(protocol=s.REG,evaluation=s.EVAL,trainer=s.digest(s.HERE/"fit.json"),code=s.digest(Path(__file__)),
                    music_model=rows["a"]["music_weights"],forecasts=rows)
    s.write(out/"forecasts.json",manifest)
    s.write(s.HERE/"forecasts.json",manifest)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage",choices=("a","b","seal"))
    stage = p.parse_args().stage
    with threadpool_limits(limits=1):
        if stage=="seal":
            seal()
        else:
            forecast(stage)
