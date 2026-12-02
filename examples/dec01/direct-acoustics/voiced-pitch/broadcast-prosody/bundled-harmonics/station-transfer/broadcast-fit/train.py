"""Freeze November 28 block-held predictions and the independent-date model."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from model import HERE, ROOT, checked, design, digest, fit, powers, rawhash, read, schedule, waveform
from freeze_transfer import OUT, STATION
from screen import AC, load
from voiced_score import estoi

ARMS = ("received","shuffled","static")
PANELS = ((6,12),(38,51),(54,57),(57,76),(76,95),(95,114))
FOLDS = ((0,1),(2,3),(4,5))


def save(name, data):
    (HERE/name).write_text(json.dumps(data,indent=2,allow_nan=False)+"\n")


def inputs():
    earlier = read(HERE.parent/"forecasts.json")["native_sources"]["nov28"]
    fs, base = wavfile.read(checked(OUT/"nov28.wav",earlier["signed_wav_sha256"]),mmap=True)
    direct = earlier["inputs"]["direct"]
    assert fs == 32000 and rawhash(base) == earlier["arms"]["received"]["pcm"]
    path = checked(ROOT/direct["path"],direct["sha256"])
    return base, path, earlier["inputs"]["first"], dict(station_wav=earlier["signed_wav_sha256"],
        station_pcm=rawhash(base),direct=direct,first=earlier["inputs"]["first"])


def normalized(energy, active):
    strength = np.percentile(energy[active].sum(axis=1),95)
    return 10*np.log10(np.maximum(energy / max(strength,1e-20),1e-7))


def targets(carrier_power, active, sideband, am):
    output = {}
    for a,b in PANELS:
        pos = np.arange(100*a,100*b+1)
        target = am.aligned(sideband,a,32000*(b-a))
        valid = active[pos].copy()
        valid[:4] = valid[-4:] = False
        guide = normalized(powers(target),valid)
        source = normalized(carrier_power[pos],valid)
        residual = np.clip(guide-source,-18,18)
        output[(a,b)] = pos[valid],residual[valid]
    return output


def panel_inputs(target, held):
    data = []
    for p, (a,b) in enumerate(PANELS):
        if p in held:
            continue
        pos, y = target[(a,b)]
        keep = np.ones(len(pos),bool)
        for index in held:
            lo,hi = PANELS[index]
            keep &= (pos < 100*lo-50) | (pos > 100*hi+50)
        data.append((pos[keep],y[keep]))
    return data


def parameters(x, data):
    return {k:fit(x,data,k=="shuffled") for k in ("received","shuffled")}


def flatten(model):
    return {arm+"_"+key:value for arm,data in model.items() for key,value in data.items()}


def prepare():
    base,path,first,source = inputs()
    am = load("broadcast_fit_nov28_reference",AC/"simulcast-validation/sideband-reference/listening/compare.py")
    refs = am.sidebands()
    x,active,power = design(base,path,first)
    source.update(design_columns=x.shape[1],eligible_hops=int(active.sum()),am_iq=am.am.IQ,
                  am_weighted_witness=am.REFERENCE_PIN)
    target = targets(power,active,refs["upper"],am)
    gains = {k:np.zeros((len(active),15)) for k in ARMS}
    folds = []
    for held in FOLDS:
        panels = panel_inputs(target,held)
        model = parameters(x,panels)
        for i in held:
            a,b = PANELS[i]
            pos = np.arange(100*a,100*b)
            for k in ARMS:
                gains[k][pos] = schedule(x[pos],active[pos],model,k)
        folds.append(dict(held=[PANELS[i] for i in held],train_rows=[len(v[0]) for v in panels]))
    final = parameters(x,panel_inputs(target,set()))
    waves = {"baseline":base}
    health = {}
    for arm in ARMS:
        waves[arm],health[arm] = waveform(base,gains[arm],active)
        assert health[arm]["rails"] == health[arm]["filled_silent_words"] == 0
    signed = {k: {f"{a}-{b}":rawhash(w[32000*a:32000*b]) for a,b in PANELS} for k,w in waves.items()}
    return final,waves,refs,am,source,folds,signed,health


def main(score):
    final,waves,refs,am,source,folds,signed,health = prepare()
    state = HERE/"weights.npz"
    registration = dict(protocol=digest(HERE/"protocol.md"),model=digest(HERE/"model.py"),driver=digest(Path(__file__)),
                        independent_protocol=digest(HERE/"fixture-protocol.json"),
                        source=source, folds=folds, signed=signed, health=health)
    if not score:
        np.savez_compressed(state,**flatten(final))
        save("seal.json",dict(**registration,weights=digest(state)))
        print("Sealed",state,digest(state),flush=True)
        return
    if read(HERE/"seal.json") != json.loads(json.dumps(dict(**registration,weights=digest(state)))):
        raise ValueError("Signed held forecasts or training recipe differ from initial seal")
    with np.load(state,allow_pickle=False) as weights:
        assert all(np.array_equal(weights[k],v) for k,v in flatten(final).items())
    records, gates = {}, {}
    for side in ("lower","weighted"):
        rows = {}
        for a,b in PANELS:
            target = am.aligned(refs[side],a,32000*(b-a))
            rows[f"{a}-{b}"] = {k:estoi(target,w[a*32000:b*32000]) for k,w in waves.items()}
        primary = [rows[k] for k in ("57-76","95-114")]
        secondary = [(rows[f"{a}-{b}"],b-a) for a,b in PANELS if (a,b) not in ((57,76),(95,114))]
        gates[side] = dict(over_baseline=all(r["received"]-r["baseline"]>=.010 for r in primary),
                beats_controls=all(r["received"]>r[k] for r in primary for k in ("shuffled","static")),
                control_mean=all(np.mean([r["received"]-r[k] for r in primary])>=.005 for k in ("shuffled","static")),
                positive_extensions=sum((r["received"]-r["baseline"])*n for r,n in secondary)>0)
        records[side] = rows
    save("nov28.json",dict(seal=digest(HERE/"seal.json"),scores=records,gates=gates,
                           passed=all(all(g.values()) for g in gates.values())))
    print("Held November 28 gates",gates,flush=True)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--score",action="store_true")
    main(parser.parse_args().score)
