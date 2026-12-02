"""Measure held fundamental and absolute-note progression on the presealed signed clock."""
from pathlib import Path

import numpy as np

import events
import study as s
from forecast import PANELS
from fit import EVENTS

CODE = ("signed","previous_signed","ordered","previous_ordered","prior")
CONTROL = ("aligned","early","late","down","up")


def target_for(group,key):
    if group=="duet":
        target = s.read(s.EARLIER/"performance-target-seal.json")["rows"][key]
        path = s.checked(s.EARLIER/target["file"],target["sha256"])
    else:
        earlier = s.FIELD/"music-period-trajectory/pcm-fingerprints/solo/stems"
        pin = s.read(earlier/"target.json")["rows"][key]
        path = s.checked(earlier/("target-"+key+".npz"),pin)
    with np.load(path) as z:
        return z["bass"],z["voice"],s.digest(path)


def hit_count(hz,reference,mask):
    error = np.abs(1200*np.log2(hz/reference))
    finite = np.isfinite(error)&mask
    good = (error<=100)&mask
    return dict(total=int(mask.sum()),measured=int(finite.sum()),hits=int(good.sum()),
                fraction=float(good.sum()/mask.sum()) if mask.any() else None)


def marks(panel):
    ref,voice = panel["bass"],panel["voice"]
    obs = panel["received"]
    refs = dict(aligned=ref,early=np.roll(ref,100),late=np.roll(ref,-100),down=ref*.5,up=ref*2.)
    common = obs&np.isfinite(panel["signed"])&np.isfinite(panel["previous_signed"])&np.isfinite(ref)
    common_time = common&np.isfinite(refs["early"])&np.isfinite(refs["late"])
    different = obs&np.isfinite(ref)&np.isfinite(voice)&(np.abs(1200*np.log2(ref/voice))>200)
    out = {}
    for arm in CODE:
        q = panel[arm]
        all_ref = {k:hit_count(q,v,obs&np.isfinite(v)) for k,v in refs.items()}
        out[arm] = dict(fixed_reference=all_ref,shared_signed=hit_count(q,ref,common),
                common_time={k:hit_count(q,refs[k],common_time) for k in CONTROL},
                distinct={k:hit_count(q,v,different) for k,v in (("bass",ref),("voice",voice))})
    return out


def pool(values):
    exemplar = values[0]
    if "hits" in exemplar:
        counts = {k:sum(r[k] for r in values) for k in ("total","measured","hits")}
        return dict(**counts,fraction=counts["hits"]/counts["total"] if counts["total"] else None)
    return {k:pool([v[k] for v in values]) for k in exemplar}


def block_bootstrap(panels):
    count = []
    for p in panels:
        gold = p["bass"]
        keep = p["received"]&np.isfinite(p["signed"])&np.isfinite(p["previous_signed"])&np.isfinite(gold)
        correct = [(np.abs(1200*np.log2(p[k]/gold))<=100)&keep for k in ("signed","previous_signed")]
        for i in range(0,len(gold),50):
            sl = slice(i,i+50)
            count.append([keep[sl].sum(),correct[0][sl].sum()-correct[1][sl].sum()])
    counts = np.array(count,int)
    rng = np.random.default_rng(2026120344)
    draws = counts[rng.integers(0,len(counts),size=(2000,len(counts)))].sum(axis=1)
    valid = draws[:,0]>0
    return np.quantile(draws[valid,1]/draws[valid,0],[.025,.975]).tolist() if valid.any() else None


def load_case(cases,group,r):
    panels = []
    with np.load(s.checked(s.WORK/"forecasts"/r["file"],r["sha256"])) as z:
        for key,t,n in PANELS[group]:
            lo = round(t*50)
            sl = slice(lo,lo+n)
            bass,voice,pin = target_for(group,key)
            assert len(bass)==n and len(voice)==n
            panels.append(dict(label=key,first=int(z["first"])+lo,bass=bass,voice=voice,target=pin,
                  received=z["received"][sl],both_layouts=z["both_layouts"][sl],
                  signed=z["new_"+key],previous_signed=z["original_"+key],
                  ordered=z["new"][sl],previous_ordered=z["original"][sl],prior=z["prior"][sl]))
    return panels


def broadcast(groups):
    results = {}
    for group,panels in groups.items():
        data = {p["label"]:dict(target=p["target"],counts=marks(p)) for p in panels}
        stats = pool([v["counts"] for v in data.values()])
        supported = pool([marks(dict(p,received=p["received"]&p["both_layouts"])) for p in panels])
        c = stats["signed"]
        old = stats["previous_signed"]
        cc = c["shared_signed"]
        gain = cc["fraction"]-old["shared_signed"]["fraction"]
        timing = c["common_time"]
        match = timing["aligned"]["fraction"]
        gates = dict(coverage=cc["total"]>=75,absolute=cc["fraction"]>=.30,gain=gain>=.05,
                     timing=match>max(timing[k]["fraction"] for k in ("early","late")),
                     octave=match>max(timing[k]["fraction"] for k in ("down","up")))
        results[group] = dict(full=stats,supported_tcx=supported,panels=data,paired_gain=gain,
                paired_block_ci=block_bootstrap(panels),gates=gates,passes=all(gates.values()))
    return results


def studio(rows,pins):
    all_rows,eligible,contrasts = {},[],[]
    for target in pins:
        key = target["id"]
        pin = rows[key]
        with np.load(s.checked(s.WORK/"forecasts"/pin["file"],pin["sha256"])) as z, np.load(
                s.checked(s.WORK/"studio-held-targets"/target["file"],target["sha256"])) as ref:
            bass,voice = ref["bass"],ref["voice"]
            p = dict(bass=bass,voice=voice,received=np.ones(len(bass),bool),signed=z["new_full"],previous_signed=z["original_full"],
                     ordered=z["new"],previous_ordered=z["original"],prior=z["prior"])
            row = marks(p)
        now = row["ordered"]["fixed_reference"]["aligned"]
        old = row["previous_ordered"]["fixed_reference"]["aligned"]
        signed = row["signed"]["fixed_reference"]["aligned"]
        comparison = row["previous_signed"]["fixed_reference"]["aligned"]
        good = now["total"]>=75
        gain = now["fraction"]-old["fraction"] if now["total"] else None
        all_rows[key] = dict(artist=pin["artist"],qualifies=good,ordered_gain=gain,ordered=now,previous_ordered=old,
                 signed=signed,previous_signed=comparison,distinct=row["signed"]["distinct"],fixed_controls=row["signed"]["fixed_reference"])
        if good:
            eligible.append(gain)
        contrasts.append(row["signed"]["distinct"])
    delta = np.asarray(eligible)
    rng = np.random.default_rng(2026120344)
    med = float(np.median(delta))
    ci = np.quantile(np.median(delta[rng.integers(0,len(delta),size=(2000,len(delta)))],axis=1),[.025,.975]).tolist()
    distinct = pool(contrasts)
    role = distinct["bass"]["fraction"]-distinct["voice"]["fraction"]
    gates = dict(enough_artists=len(delta)>=8,median_gain=med>=.05,positive_artists=np.mean(delta>0)>=.6,
                 distinct_coverage=distinct["bass"]["total"]>=75,role_contrast=role>=.15)
    gates = {k:bool(v) for k,v in gates.items()}
    return dict(artists=all_rows,eligible=len(delta),positive=int((delta>0).sum()),median_gain=med,median_ci=ci,
                distinct=distinct,role_contrast=role,gates=gates,passes=all(gates.values()))


def run():
    s.checked(s.HERE/"events-protocol.md",EVENTS)
    file = s.HERE/"forecasts.json"
    data = s.read(file)
    labels = s.read(s.HERE/"held-studio-labels.json")
    assert labels["forecasts"]==s.digest(file)
    cases = data["forecasts"]
    held = studio(cases,labels["sources"])
    groups = {k:load_case(cases,k,cases[k]) for k in PANELS}
    real = broadcast(groups)
    chronology = events.compare(groups)
    s.save(s.HERE/"events.json",dict(forecasts=s.digest(file),event_protocol=EVENTS,scorer=s.digest(s.HERE/"events.py"),**chronology))
    checks = dict(studio=held["passes"],duet=real["duet"]["passes"],solo=real["solo"]["passes"],chronology=chronology["passes"])
    s.save(s.HERE/"scores.json",dict(protocol=s.PROTO,event_protocol=EVENTS,forecast=s.digest(file),
                scorer=s.digest(Path(__file__)),studio=held,broadcast=real,event_results=s.digest(s.HERE/"events.json"),
                gates=checks,passes=all(checks.values())))


if __name__=="__main__":
    run()
