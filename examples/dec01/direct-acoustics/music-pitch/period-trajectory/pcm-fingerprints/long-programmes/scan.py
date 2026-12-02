"""Freeze overlapping native long-IQ queries, then scan the fixed music catalogue."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys

import numpy as np
from scipy.io import wavfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import fingerprint as fp

PIN = "f696046e45b2fed8e1ae96753e41d4303b07c9a6a0997ad0e564863585c6e83e"
W = fp.FIELD / "broadcast-prosody"
OUT = W / "long-fingerprints"
SEGMENTS = ((0,60),(0,30),(30,30),(0,20),(20,20),(40,20))
NAMES = ("member-centered","nov27-centered")
PROFILE = ("new","prior")


def load(path):
    return json.loads(path.read_bytes())


def native(name):
    delivery = fp.FIELD / "programme-listening" / name
    doc = load(delivery/"report.json")
    radio = delivery / doc["receiver_report"]
    met = load(fp.checked(radio,doc["receiver_report_sha256"]))
    iq = fp.checked(Path(met["source"]),doc["iq_sha256"])
    projection = doc["music"]["projection_sha256"]
    fp.checked(radio.parent/met["diversity"]["direct_slots"]["file"],projection)
    alt = W / ("updated-"+name)
    current = load(alt/"full-report.json")
    if current["projection_sha256"] != projection:
        raise ValueError("New profile used a different native timeline")
    old, = doc["music"]["files"]
    new, = current["files"]
    fields = ("received_ranges","timeline_slots","first_native_tick","first_slot")
    if any(old[k]!=new[k] for k in fields):
        raise ValueError("Listening profiles differ in native coordinates")
    waves = {}
    for arm,base,row in (("new",alt,new),("prior",delivery,old)):
        fs,x = wavfile.read(fp.checked(base/row["file"],row["sha256"]),mmap=True)
        if fs!=32000 or x.dtype!=np.int16 or x.shape != (640*row["timeline_slots"],):
            raise ValueError("Invalid signed recording")
        waves[arm] = x
    mask = np.zeros(old["timeline_slots"],bool)
    for a,n in old["received_ranges"]:
        mask[a:a+n] = True
    if any(x.reshape(-1,640)[~mask].any() for x in waves.values()):
        raise ValueError("Nonzero samples in radio gap")
    return waves,mask,dict(iq_sha256=fp.digest(iq),new=new["sha256"],prior=old["sha256"],projection=projection,
                           first_word=20*old["first_native_tick"]+old["first_slot"],received_words=int(mask.sum()))


def freeze():
    fp.checked(HERE/"protocol.md",PIN)
    OUT.mkdir(exist_ok=True)
    queries,records={},{}
    for name in NAMES:
        waves,mask,meta = native(name)
        panels = [s for s in range(0,len(mask)//50-59,30) if np.mean(mask[s*50:(s+60)*50])>=.8]
        spans = sorted({(s+a,d) for s in panels for a,d in SEGMENTS})
        def encode(task):
            arm,start,length = task
            return f"{name}/{arm}/{start}/{length}",fp.fingerprint(samples=waves[arm][start*32000:(start+length)*32000])
        with ThreadPoolExecutor(max_workers=3) as pool:
            queries.update(pool.map(encode,[(arm,a,d) for a,d in spans for arm in PROFILE]))
        records[name]=dict(**meta,panels=panels,spans=len(spans))
    np.savez_compressed(OUT/"queries.npz",**queries)
    fp.write(OUT/"queries.json",dict(protocol=PIN,code=fp.digest(Path(__file__)),archive=fp.digest(OUT/"queries.npz"),
                                     clock=fp.clock(),sources=records,queries=len(queries)))


def match(codes,catalogue,step):
    rows=catalogue.errors(codes)
    rankings=sorted((int(v.min()),k,int(np.argmin(v))) for k,v in rows.items())
    best,track,point=rankings[0]
    if np.unpackbits((codes ^ catalogue.refs[track][point:point+len(codes)]).view(np.uint8)).sum()!=best:
        raise ValueError("Direct XOR does not match ranked minimum")
    return dict(track=track,at=point*step,bits=32*len(codes),different=best,error=best/(32*len(codes)),
        competitor_margin=(rankings[1][0]-best)/(32*len(codes)),
        unique=sum(int(np.sum(r==best)) for r in rows.values())==1,positions=sum(map(len,rows.values())))


def score():
    registered = load(OUT/"queries.json")
    if registered["protocol"] != PIN:
        raise ValueError("Unexpected query set")
    historic = load(HERE.parent/"solo/catalogue.json")
    base = fp.OUT/"solo/catalogue.npz"
    with np.load(fp.checked(base,historic["fingerprints"]),allow_pickle=False) as z:
        catalogue = fp.Catalogue(dict(z))
    with np.load(fp.checked(OUT/"queries.npz",registered["archive"]),allow_pickle=False) as queries:
        results={k:match(queries[k],catalogue,registered["clock"]["step_seconds"]) for k in queries.files}
    panels={}
    for name,group in registered["sources"].items():
        for t in group["panels"]:
            key=f"{name}/{t}"
            main=results[f"{name}/new/{t}/60"]
            other=results[f"{name}/prior/{t}/60"]
            def confirmed(candidate,delta):
                return candidate["unique"] and candidate["track"]==main["track"] and abs(candidate["at"]-main["at"]-delta)<=.5
            count=sum(confirmed(results[f"{name}/new/{t+a}/{d}"],a) for a,d in SEGMENTS[1:])
            panels[key]=dict(subwindows_agree=count,prior_agrees=confirmed(other,0),full=main,passed=bool(
                main["unique"] and main["error"]<=.43 and main["competitor_margin"]>=.015 and count==5 and confirmed(other,0)))
    fp.write(OUT/"scores.json",dict(protocol=PIN,forecast=fp.digest(OUT/"queries.json"),catalogue=fp.digest(base),
        hits=[k for k,r in panels.items() if r["passed"]],panels=panels,queries=results))


if __name__ == "__main__":
    {"freeze":freeze,"score":score}[sys.argv[1]]()
