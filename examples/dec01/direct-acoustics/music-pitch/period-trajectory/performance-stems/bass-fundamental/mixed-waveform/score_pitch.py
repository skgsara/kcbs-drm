"""Measure whether the added bass is present in the actual mixed PCM at the established clocks."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.signal import resample_poly

import common as c
from common import s
from forecast_mix import ARMS
previous = c.listen.playback_module("registered_bass_stem_scores",s.HERE/"score.py")
target_for = previous.target_for
PANELS = previous.PANELS


def hits(q,gold,mask):
    eligible = np.isfinite(gold)&mask
    joint = eligible&np.isfinite(q)
    good = joint&(np.abs(1200*np.log2(q/gold))<=100)
    return np.array([eligible.sum(),joint.sum(),good.sum()],int)


def row(a):
    n,measured,correct = map(int,a)
    return dict(reference_words=n,measurable=measured,hits=correct,fixed_fraction=correct/n if n else None,
            conditional_fraction=correct/measured if measured else None)


def signal(pin,key):
    if "baseline_archive" in pin:
        import sys
        sys.path.insert(0,str(c.HERE/"additive"))
        import access
        waves,mask = access.waves(pin,[key])
        return waves[key],mask
    with np.load(s.checked(c.WORK/"forecasts"/pin["file"],pin["sha256"])) as z:
        return z[key],z["received"]


def radio_arm(task):
    name,key,pin = task
    wave,mask = signal(pin,key)
    heard = resample_poly(wave.ravel().astype(float)/32768,1,2).astype("f4")
    outputs = {}
    for label,start,n in PANELS[name]:
        where = int(round(start*50))
        supported = mask[where:where+n]
        q = s.pitches(heard,start,n,"query")
        q[~supported] = np.nan
        outputs[label] = q
    return name,key,outputs


def studio_arm(task):
    target,pin,arms = task
    with np.load(s.checked(c.WORK/"targets"/target["file"],target["sha256"])) as z:
        bass = z["bass_hz"]
    result = {}
    for key in arms:
        wave,mask = signal(pin,key)
        heard = resample_poly(wave.ravel().astype(float)/32768,1,2).astype("f4")
        q = s.pitches(heard,0,len(bass),"query")
        result[key] = hits(q,bass,mask)
    return target["id"],{k:row(v) for k,v in result.items()}


def aggregate(name,measured,pin,arms):
    totals = {k:np.zeros(3,int) for k in arms}
    comparable = {k:np.zeros(3,int) for k in arms}
    timing = {k:np.zeros(3,int) for k in ("aligned","early","late","down","up")}
    detail = {}
    per_second = []
    _,mask = signal(pin,"baseline")
    for label,t,n in PANELS[name]:
        where = round(t*50)
        supported = mask[where:where+n]
        bass,_,pin_target = target_for(name,label)
        shared = supported & np.isfinite(measured["baseline"][label]) & np.isfinite(measured["candidate"][label])
        sub = {}
        for k in arms:
            query = measured[k][label]
            m = hits(query,bass,supported)
            totals[k] += m
            comparable[k] += hits(query,bass,shared)
            sub[k] = row(m)
        temporal = supported&np.isfinite(bass)&np.isfinite(np.roll(bass,100))&np.isfinite(np.roll(bass,-100))
        q = measured["candidate"][label]
        for k,b in (("aligned",bass),("early",np.roll(bass,100)),("late",np.roll(bass,-100)),("down",bass*.5),("up",bass*2)):
            timing[k] += hits(q,b,temporal)
        for off in range(0,n,50):
            sl = slice(off,off+50)
            a,b = [hits(measured[k][label][sl],bass[sl],supported[sl]) for k in ("candidate","baseline")]
            per_second.append([a[0],a[2]-b[2]])
        detail[label] = dict(target=pin_target,arms=sub)
    blocks = np.array(per_second)
    draws = blocks[np.random.default_rng(2026120344).integers(0,len(blocks),size=(2000,len(blocks)))].sum(axis=1)
    valid = draws[:,0]>0
    ci = np.quantile(draws[valid,1]/draws[valid,0],[.025,.975]).tolist()
    counts = {k:row(v) for k,v in totals.items()}
    gain = counts["candidate"]["fixed_fraction"]-counts["baseline"]["fixed_fraction"]
    gates = dict(gain=gain>=.03,coverage=counts["candidate"]["measurable"]>=75,
                 beats_controls=all(counts["candidate"]["hits"]>counts[k]["hits"] for k in arms if k not in ("baseline","candidate")))
    return dict(arms=counts,shared_baseline_and_candidate={k:row(v) for k,v in comparable.items()},
                candidate_timing={k:row(v) for k,v in timing.items()},panels=detail,paired_gain=gain,second_bootstrap_ci=ci,
                gates=gates,passes=all(gates.values()))


def evaluate(cases,out,arms):
    tar = s.read(c.HERE/"targets.json")
    work = [(r,cases[r["id"]],arms) for r in tar["records"]]
    jobs = [(name,key,cases[name]) for name in ("duet","solo") for key in arms]
    measures = {k:{} for k in ("duet","solo")}
    with ProcessPoolExecutor(max_workers=2) as pool:
        for name,k,q in pool.map(radio_arm,jobs):
            measures[name][k] = q
        studio = dict(pool.map(studio_arm,work))
    radio = {name:aggregate(name,v,cases[name],arms) for name,v in measures.items()}
    all_source = {}
    for key in arms:
        counts = np.array([[v[key][field] for field in ("reference_words","measurable","hits")] for v in studio.values()]).sum(axis=0)
        all_source[key] = row(counts)
    s.save(out/"pitch.json",dict(protocol=s.digest(out/"protocol.md"),forecasts=s.digest(out/"forecasts.json"),scorer=s.digest(Path(__file__)),
                studio=studio,studio_pooled=all_source,broadcast=radio,passes=all(v["passes"] for v in radio.values())))


def run():
    c.register()
    seal = s.read(c.HERE/"forecasts.json")
    tar = s.read(c.HERE/"targets.json")
    assert tar["forecast"]==s.digest(c.HERE/"forecasts.json")
    evaluate(seal["cases"],c.HERE,ARMS)


if __name__=="__main__":
    run()
