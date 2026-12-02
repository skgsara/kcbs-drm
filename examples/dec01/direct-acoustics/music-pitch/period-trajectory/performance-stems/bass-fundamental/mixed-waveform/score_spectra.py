"""Score sealed signed waveforms against independently clocked stock, CD and performance masters."""
from pathlib import Path
import numpy as np

import common as c
from common import s
from forecast_mix import ARMS
import overlay as o

REFERENCE = c.listen.playback_module("bass_mixture_offline_targets",c.HALF/"evaluate.py")


def checked_waves(row):
    with np.load(s.checked(c.WORK/"forecasts"/row["file"],row["sha256"])) as z:
        return {k:z[k] for k in ARMS},z["received"]


def measure(waves,ref,present,gain=1.,source_active=None):
    target = np.asarray(ref,float).reshape(-1,640)*gain
    mask = REFERENCE.active(target) if source_active is None else source_active
    mask &= present
    assert mask.any() and target.shape==(len(present),640)
    rows = {}
    by_arm = {}
    for arm,pc in waves.items():
        res = o.errors(pc,target)
        rows[arm] = dict(full=float(res["full"][mask].mean()),low=float(res["low"][mask].mean()),signed=s.raw(pc))
        by_arm[arm] = res
    # Fixed received-word weighting of one-second contiguous timeline blocks.
    delta = {m:by_arm["baseline"][m]-by_arm["candidate"][m] for m in ("full","low")}
    rng = np.random.default_rng(2026120344)
    block = np.arange(len(mask))//50
    nb = block[-1]+1
    counts = np.bincount(block[mask],minlength=nb)
    draw = rng.integers(0,nb,size=(2000,nb))
    den = counts[draw].sum(axis=1)
    ci = {}
    for k,d in delta.items():
        sums = np.bincount(block[mask],weights=d[mask],minlength=nb)
        boot = sums[draw].sum(axis=1)[den>0]/den[den>0]
        ci[k] = np.quantile(boot,[.025,.975]).tolist()
    return dict(words=len(mask),active=int(mask.sum()),reference=s.raw(target),gain=gain,arms=rows,delta95=ci,
                gains={k:rows["baseline"][k]-rows["candidate"][k] for k in ("full","low")})


def artists(cases,targets,load=checked_waves):
    groups = {}
    for cohort,source in (("fma",REFERENCE.fma_cases()),
                          ("studio",((r["id"],np.load(s.checked(c.WORK/"targets"/r["file"],r["sha256"]))["stock"]) for r in targets))):
        rows = {}
        for name,ref in source:
            waves,mask = load(cases[name])
            rows[name] = measure(waves,ref,mask)
        summary = {}
        for k in ("full","low"):
            a = np.array([v["gains"][k] for v in rows.values()])
            samples = np.random.default_rng(2026120344).choice(a,(2000,len(a)))
            summary[k] = dict(median=float(np.median(a)),improved=int((a>0).sum()),artists=len(a),
                   artist_bootstrap=np.quantile(np.median(samples,axis=1),[.025,.975]).tolist())
        groups[cohort] = dict(sources=rows,summary=summary)
    return groups


def radio(cases,load=checked_waves):
    rows = {}
    hist = REFERENCE.history()
    for k in ("3205","6140"):
        w,obs = load(cases[k])
        rows["historical-"+k] = measure({a:x[120:720] for a,x in w.items()},hist,obs[120:720])
    for label in ("primary","second","duet","solo"):
        _,master,signed,stock,p,gain = REFERENCE.studio_master(label)
        radio_key = "3205" if label in ("primary","second") else label
        w,obs = load(cases[radio_key])
        if label=="solo":
            n,lo = 5500,0
        elif label=="duet":
            n,lo = 300,2597253360-cases["duet"]["first"]
        else:
            n,lo = 600,120 if label=="primary" else 720
        signals = {k:v[lo:lo+n] for k,v in w.items()}
        pick = slice(p,p+n*640)
        current = signed[pick] if label=="solo" else master[pick]
        amp = 1. if label=="solo" else gain
        active = REFERENCE.active(current)
        masks = {"received":obs[lo:lo+n]}
        if label=="solo": masks["all"] = np.ones(n,bool)
        for key,mask in masks.items():
            rows[label+"-"+key] = measure(signals,current,mask,amp,active.copy())
            rows[label+"-"+key+"-stock"] = measure(signals,stock[pick],mask)
    return rows


def run():
    c.register()
    seal = s.read(c.HERE/"forecasts.json")
    targets = s.read(c.HERE/"targets.json")
    assert targets["forecast"]==s.digest(c.HERE/"forecasts.json")
    groups = artists(seal["cases"],targets["records"])
    air = radio(seal["cases"])
    v = groups["studio"]["summary"]
    gates = dict(selected_nonzero=bool(seal["selected"]),held_low=v["low"]["median"]>=.10,
           held_positive=v["low"]["improved"]/v["low"]["artists"]>=.60,held_full=v["full"]["median"]>=-.05,
           all_radio_full=all(z["gains"]["full"]>=-.05 for z in air.values()),
           historic=all(air["historical-"+freq]["gains"]["full"]>=.02 for freq in ("3205","6140")),
           cd_low=all(air[k+"-received"]["gains"]["low"]>0 for k in ("primary","second")),
           no_clipping=all(all(v==0 for v in r["clips"].values()) for r in seal["cases"].values()),
           carriers_agree=all(r["both"]==0 for r in seal["nov27_sample_differences"].values()))
    s.save(c.HERE/"spectra.json",dict(protocol=c.REG,forecasts=s.digest(c.HERE/"forecasts.json"),targets=s.digest(c.HERE/"targets.json"),
              scorer=s.digest(Path(__file__)),artist_groups=groups,broadcast=air,gates=gates,passes=all(gates.values())))


if __name__=="__main__":
    run()
