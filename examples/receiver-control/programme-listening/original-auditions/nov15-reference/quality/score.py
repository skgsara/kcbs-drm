"""Conditional signed waveform quality with one fixed, unconfirmed archive clock."""
from pathlib import Path
import sys
import warnings

import numpy as np
from pystoi import stoi
from scipy.signal import resample_poly
import soundfile as sf

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import acoustic as a

PIN = "2540400f4ba50584dfa27f5c59e040a20035a87ebbcb3cfb9582eae3f3047c2e"


def estoi(source,wave):
    np.random.seed(20261115)
    with warnings.catch_warnings(record=True) as notices:
        value = float(stoi(source,wave,12000,extended=True))
    return dict(score=value,warnings=[str(n.message) for n in notices])


def main():
    assert a.digest(HERE/"protocol.md")==PIN
    seal = a.json.loads((HERE.parent/"query.json").read_bytes())
    path = a.FIELD/"broadcast-prosody/current-3205/speech-001.wav"
    assert a.digest(path)==seal["waves"]["speech"]["wav"] and a.digest(a.OUT/"queries.npz")==seal["archive"]
    with np.load(a.OUT/"queries.npz",allow_pickle=False) as z:
        received=z["word_mask"]
    y,rate=sf.read(path)
    assert rate==32000 and len(y)==640*len(received)
    y=resample_poly(y,3,8)
    control = a.json.loads((HERE.parent/"high-band/query.json").read_bytes())["studio_wave"]
    stock = a.ROOT/control["path"]
    assert a.digest(stock)==control["sha256"]
    dry,fs=sf.read(stock,start=32000,frames=8*32000)
    dry=resample_poly(dry,3,8)
    positive=estoi(dry,dry)
    assert fs==32000 and positive["score"]>.99999 and not positive["warnings"]
    refs={}
    streams=a.json.loads((HERE.parent/"reference.json").read_bytes())["windows"]
    for name in ("kst","utc"):
        path=a.ARCHIVE/(name+"-12000-mono.wav")
        assert a.digest(path)==streams[name]["mono"]["sha256"]
        refs[name],fs=sf.read(path)
        assert fs==12000
    tests=(("candidate","kst",84.75),("plus5","kst",89.75),("minus5","kst",79.75),("utc","utc",84.75))
    rows=[]
    for j in range(len(received)//400):
        source=j*400
        n=int(received[source:source+400].sum())
        t=j*8
        row=dict(start_s=t,supported=n,eligible=n>=360)
        if n>=360:
            row["scores"]={}
            for label,name,offset in tests:
                lo=round((offset+t)*12000)
                row["scores"][label]=estoi(refs[name][lo:lo+8*12000],y[t*12000:(t+8)*12000])
        rows.append(row)
    summary={}
    for k,selected in (("all",rows),("first",[r for r in rows if r["start_s"]+4<98.4]),
                      ("second",[r for r in rows if r["start_s"]+4>=98.4])):
        values=[r["scores"] for r in selected if r["eligible"]]
        scores={label:np.array([v[label]["score"] for v in values]) for label,_,_ in tests}
        summary[k]=dict(tiles=len(values),median={s:float(np.median(x)) for s,x in scores.items()},
                      lowest=float(min(scores["candidate"])),highest=float(max(scores["candidate"])),
                      above_060=int((scores["candidate"]>=.60).sum()),
                      median_gain_over_best_displaced=float(np.median(scores["candidate"]-np.maximum(scores["plus5"],scores["minus5"]))))
    a.record(HERE/"results.json",dict(protocol=PIN,code=a.digest(Path(__file__)),signed=seal["waves"]["speech"],
             positive=positive,rows=rows,summary=summary,partial_end_words=len(received)%400))


if __name__=="__main__":
    main()
