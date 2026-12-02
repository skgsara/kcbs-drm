"""Seal native estimates and three signed treatments before opening the held acoustic targets."""
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from mix import AC, FIELD, HERE, OUT, PIN, ROOT, WORK, checked, observed, pcm, read, render, save, sha
from train import predict
from held_mix import known_pitch
from forecast import RX


def item(path):
    return dict(path=str(path.relative_to(ROOT)),sha256=sha(path))


def projection(name):
    if name=="nov28":
        native=RX/"radio"
        row=read(native/"report.json")["direct_slots"]
        return checked(native/row["file"],read(WORK/"sealed.json")["projection"])
    folder=FIELD/("kss-readback-labelled" if name=="kss" else "korean-readback/bandwidth-control")
    return checked(folder/("programme-slots.npz" if name=="kss" else "a/programme-slots.npz"),
                   read(folder/"frozen.json")["projection_sha256"])


def main():
    checked(HERE/"protocol.md",PIN)
    calibration=read(HERE/"training.json")
    checked(HERE/"train.py",calibration["trainer"])
    checked(HERE/"mix.py",calibration["implementation"])
    models=read(AC/"contextual-speech/waveform-objective/headroom/forecasts.json")["sources"]
    prior=read(WORK/"mix-seal.json")
    assert prior["selected"]==dict(upper=4000,power=1.)
    OUT.mkdir(exist_ok=True,parents=True)
    files={}
    with np.load(checked(HERE/"weights.npz",calibration["weights"]),allow_pickle=False) as m:
        for name,r in prior["files"].items():
            baseline=checked(WORK/(name+"-selected-received.wav"),r["arms"]["received"]["sha256"])
            src=models[name]["candidate"]
            context=checked(ROOT/src["path"],src["sha256"])
            base=pcm(baseline)
            dry=pcm(context)
            direct=projection(name)
            first,pitch,_=known_pitch(name,len(base)//640)
            ix,hz,x=observed(direct,first,base)
            compare=np.flatnonzero(np.isfinite(pitch)&base.reshape(-1,640).any(1))
            np.testing.assert_array_equal(ix,compare)
            np.testing.assert_allclose(hz,pitch[ix],rtol=1e-6)
            val=calibration["strength"]*predict(x,m)
            schedules=dict(received=val,rotated=np.roll(val,len(val)//2,axis=0),
                           constant=np.broadcast_to(calibration["strength"]*m["target"],val.shape))
            schedule=OUT/(name+"-fractions.npz")
            np.savez_compressed(schedule,first=first,native_word=first+ix,hz=hz,**schedules)
            record=dict(baseline=item(baseline),context=item(context),projection=item(direct),fields=item(schedule),
                        words=len(base)//640,first_native_word=int(first),eligible_words=len(ix),arms={})
            for arm,frac in schedules.items():
                wave,health=render(base,dry,ix,hz,frac)
                out=OUT/(name+"-"+arm+".wav")
                wavfile.write(out,32000,wave)
                record["arms"][arm]=dict(**item(out),**health)
            files[name]=record
            print(name,len(ix),flush=True)
    save(HERE/"forecasts.json",dict(protocol=PIN,training=sha(HERE/"training.json"),prior=sha(WORK/"mix-seal.json"),
                                     freezer=sha(Path(__file__)),files=files))


if __name__=="__main__":
    main()
