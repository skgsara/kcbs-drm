"""Train on one analogue/digital broadcast pair and freeze held signed predictions."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from scipy.io import wavfile

HERE=Path(__file__).resolve().parent
ROOT=next(p for p in HERE.parents if (p/"scripts/listen_kcbs_iq.py").is_file())
WORK=ROOT/"work/dec02-spectrum"
OUT=WORK/"original-nov15-article/cross-date-speech"
FIT=ROOT/"examples/dec01/direct-acoustics/voiced-pitch/broadcast-prosody/bundled-harmonics/station-transfer/broadcast-fit"
sys.path.insert(0,str(FIT))
import train
from model import design, waveform, schedule, digest
from voiced_score import estoi

ARMS=("baseline","dynamic","full","shuffled")
PIN="9a6b125602578ef8cc7e4e1c461674ca878c563035855700cd65067e44bfa899"


def gains(x,active,model,key):
    if key=="full":
        return schedule(x,active,model,"received")
    fitkey="received" if key=="dynamic" else "shuffled"
    fitted=schedule(x,active,model,fitkey)
    static=.5*np.clip(model[fitkey]["offset"],-12,12)
    return np.clip(fitted-static*active[:,None],-6,6)


def signed(w):
    assert w.ndim==1 and w.dtype==np.int16
    return sha256(w.tobytes()).hexdigest()


def main():
    assert digest(HERE/"protocol.md")==PIN
    OUT.mkdir(parents=True,exist_ok=True)
    receipt=json.loads((FIT.parent/"forecasts.json").read_bytes())["native_sources"]["nov28"]["inputs"]
    inp=ROOT/receipt["baseline"]["path"]
    assert digest(inp)==receipt["baseline"]["sha256"]
    fs,base=wavfile.read(inp,mmap=True)
    direct=ROOT/receipt["direct"]["path"]
    assert fs==32000 and digest(direct)==receipt["direct"]["sha256"]
    x,active,p=design(base,direct,receipt["first"])
    am=train.load("kcbs_paired_reference",train.AC/"simulcast-validation/sideband-reference/listening/compare.py")
    refs=am.sidebands()
    y=train.targets(p,active,refs["upper"],am)
    final=train.parameters(x,train.panel_inputs(y,set()))
    np.savez_compressed(OUT/"weights.npz",**train.flatten(final))
    folded={key:np.zeros((len(active),15)) for key in ARMS[1:]}
    for held in train.FOLDS:
        fit=train.parameters(x,train.panel_inputs(y,held))
        for i in held:
            a,b=train.PANELS[i]
            at=slice(100*a,100*b)
            for key in folded:
                folded[key][at]=gains(x[at],active[at],fit,key)
    calibration={}
    for key in ARMS:
        wave=base if key=="baseline" else waveform(base,folded[key],active)[0]
        for a,b in train.PANELS:
            calibration.setdefault(f"{a}-{b}",{})[key]=float(estoi(am.aligned(refs["weighted"],a,(b-a)*32000),
                                                                  wave[a*32000:b*32000]))
    del x,active,p,refs,folded,y,wave,base
    original=ROOT/"work/original-iq-listening/3205-speech.wav"
    original_projection=WORK/"narrow-runtime/original-3205/radio/diversity/transport/direct-slots.npz"
    assert digest(original)=="b50b404a0a87280b1ffc1a42d87d27b57f19a13a20051c681eef0582a20b6cd9"
    assert digest(original_projection)=="be3f975d9cf0da7f3c5c5f501e109992fa5ba4d595c6fd786856a3e0b142e29a"
    fs,base=wavfile.read(original,mmap=True)
    x,active,_=design(base,original_projection,2580295440)
    crops,whole={},{}
    for key in ARMS:
        wave=base if key=="baseline" else waveform(base,gains(x,active,final,key),active)[0]
        assert wave.shape==base.shape
        assert np.all(wave.reshape(-1,640)[~base.reshape(-1,640).any(axis=1)]==0)
        whole[key]=signed(wave)
        crops[key]=np.array(wave[round(169.16*32000):round(187.16*32000)])
    np.savez_compressed(OUT/"forecasts.npz",**crops)
    out=dict(protocol=PIN,code=digest(Path(__file__)),model=digest(FIT/"model.py"),
             prior_driver=digest(FIT/"train.py"),fit_audio=receipt,fit_sha256=digest(OUT/"weights.npz"),
             held_iq_wave=digest(original),held_projection=digest(original_projection),signed_whole=whole,
             crops={k:signed(v) for k,v in crops.items()},archive=digest(OUT/"forecasts.npz"),calibration=calibration)
    (HERE/"forecasts.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
