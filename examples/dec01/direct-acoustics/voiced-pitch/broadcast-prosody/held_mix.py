"""Render the studio-selected treatment before opening any held programme references."""
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from forecast import AC, FIELD, HERE, ROOT, WORK, checked, read, save, sha
from harmonic import components, render
from select_mix import PIN
from voiced import generic_pitch_pairs, voiced_pitch_bounds, estimate_trajectory


def known_pitch(name, expected_words):
    if name == "nov28":
        old = read(WORK/"sealed.json")
        path=checked(WORK/"pitch.npz",old["pitch"])
        with np.load(path) as data:
            return int(data["origin"]), data["hz"], sha(path)
    base = FIELD/("kss-readback-labelled" if name=="kss" else "korean-readback/bandwidth-control")
    reg = read(base/"frozen.json")
    file = checked(base/("programme-slots.npz" if name=="kss" else "a/programme-slots.npz"),reg["projection_sha256"])
    with np.load(file) as z:
        ticks, words, mask = z["ticks"], z["direct_octets"].reshape(-1,33), z["direct_octet_mask"].reshape(-1,33)
    if len(words)!=expected_words or np.any(np.diff(ticks)!=1):
        raise ValueError("Authored receiver clock differs from its waveform")
    origin=int(ticks[0])*20
    position=np.arange(expected_words,dtype=np.int64)+origin
    lo, hi, _=voiced_pitch_bounds(words,mask)
    active=np.isfinite(lo).all(axis=1)
    f=np.full(expected_words,np.nan)
    f[active]=12800/estimate_trajectory(position[active],lo[active],hi[active])[:,3]
    g=generic_pitch_pairs(words,mask)[:,:,1]
    same=np.isfinite(g).all(axis=1)&(g[:,0]==g[:,1])
    f[same]=12800/g[same,0]
    return origin,f,sha(file)


def main():
    checked(HERE/"harmonic-protocol.md",PIN)
    sel=read(WORK/"mix-selection.json")
    chosen=sel["selection"]
    if chosen is None:
        raise ValueError("No studio-selected mix")
    original=read(AC/"contextual-speech/waveform-objective/headroom/forecasts.json")["sources"]
    outputs={}
    for name in ("kss","fleurs","nov28"):
        row=original[name]["candidate"]
        iqpath=checked(ROOT/row["path"],row["sha256"])
        fs,wave=wavfile.read(iqpath)
        if fs!=32000 or len(wave)%640:raise ValueError("Invalid speech clock")
        first,f,pin=known_pitch(name,len(wave)//640)
        good=np.isfinite(f)
        wrong=f.copy()
        wrong[good]=np.roll(f[good],int(good.sum())//2)
        arms={}
        for arm,schedule in (("received",f),("rotated",wrong)):
            components_=components(wave,schedule,first,chosen["upper"])
            y,health=render(wave,components_,chosen["power"])
            if y.reshape(-1,640)[~wave.reshape(-1,640).any(axis=1)].any():
                raise ValueError("Gaps contain synthetic audio")
            out=WORK/f"{name}-selected-{arm}.wav"
            wavfile.write(out,32000,y)
            arms[arm]=dict(sha256=sha(out),**health)
        outputs[name]=dict(source=sha(iqpath),pitch_evidence=pin,first_word=first,timeline_words=len(f),eligible=int(good.sum()),arms=arms)
    save(WORK/"mix-seal.json",dict(protocol=PIN, selection_digest=sha(WORK/"mix-selection.json"), selected=chosen,
         code=sha(Path(__file__)), files=outputs))


if __name__=="__main__":
    main()
