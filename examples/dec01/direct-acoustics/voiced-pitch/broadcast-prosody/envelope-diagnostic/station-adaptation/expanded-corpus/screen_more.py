"""Select disjoint speech clips at fixed archive coordinates and reserve held sources."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys

import numpy as np
from scipy.signal import resample_poly

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import screen as previous

PIN="7cfc25d719ec7be219b4ed5be8303075cf0193188a93898dd656cc1c14f3bf69"
OLD_SCREEN="61bde006918b1e107b72447e494a45b9c7819479afdec4c4ae0ba3de63a20ad4"
OLD_CODE="58c52f188bb7e733cb35347e48c18c210127016e2bce6d27fe548eff7a31e918"
OLD_TRAIN="75276b9aa2f7b0177b8e92e1404d28df298436bea46170a4902927e4a3d119ab"
DURATION=81754.24
START=4*3600+15*60+1
QUOTAS={"fresh-validation":(1,1,1,1), "train":(6,6,6,7)}


def pinned(path,pin):
    if previous.digest(path)!=pin:
        raise ValueError(f"Input changed: {path}")
    return path


def blocked(t,old):
    def overlaps(a,b):
        return t<b and t+24>a
    if any(overlaps(x["t"]-120,x["t"]+24+120) for x in old if x["day"]==15):
        return "previous_selection"
    if any(overlaps(o-600,o+600) for o in (56563.75,64551.35)):
        return "repeated_opening"
    if overlaps(5*3600-START,5*3600+180-START):
        return "sign_on"
    if any(overlaps(hour-START-180,hour-START+180) for hour in range(0,31*3600,3600)):
        return "nominal_hour"
    if any(overlaps(hour,hour+180) for hour in range(0,24*3600,3600)):
        return "file_hour"
    return None


def grid(old):
    bins={(s,role):[] for s in range(4) for role in QUOTAS}
    rejected={}
    for j,t in enumerate(range(157,int(DURATION)-23,300)):
        sector=int(t/(DURATION/4))
        role="fresh-validation" if j%5==2 else "train"
        reason = "sector_boundary" if t+24>(sector+1)*DURATION/4 else blocked(t,old)
        if reason is not None:
            rejected[t]=reason
            continue
        key=sha256(f"kcbs-expanded-v1:{j}".encode("ascii")).hexdigest()
        bins[sector,role].append((key,t))
    return {k:[t for _,t in sorted(v)] for k,v in bins.items()},rejected


def speech_counts(model,backend,wave):
    model_pcm=np.clip(np.rint(resample_poly(wave.astype(float),1,2)),-32768,32767).astype("<i2")
    rec=backend.KaldiRecognizer(model,16000)
    rec.SetWords(True)
    words=[]
    for i in range(0,len(model_pcm),4000):
        if rec.AcceptWaveform(model_pcm[i:i+4000].tobytes()):
            words.extend(json.loads(rec.Result()).get("result",[]))
    words.extend(json.loads(rec.FinalResult()).get("result",[]))
    good=[w for w in words if w["conf"]>=.75 and re.fullmatch("[가-힣]{2,}",w["word"])
          and 0<=(w["start"]+w["end"])/2<24]
    return len(good),len({w["word"] for w in good}),len({int((w["start"]+w["end"])/12) for w in good})


def historical(old):
    archive=previous.load("expanded_sparse_archive",previous.ROOT/"examples/receiver-control/repeated-programme/archive_audio.py")
    sources={15:previous.DAY}
    for day in (19,20):
        path,meta=archive.get_source(str(day),previous.SPARSE,False)
        if json.loads(json.dumps(meta))!=old["dated_sparse"][str(day)]:
            raise ValueError("Historical archive ranges differ")
        sources[day]=path
    records=[]
    for row in old["selected"]:
        y=previous.pcm(sources[row["day"]],row["t"])
        pin=sha256(y.tobytes()).hexdigest()
        assert pin==row["pcm"]
        records.append((f'{row["day"]}/{row["t"]}',pin,previous.spectra(y)))
    return records


def main():
    pinned(HERE/"screen-protocol.md",PIN)
    pinned(HERE.parent/"screen.py",OLD_CODE)
    old=json.loads(pinned(HERE.parent/"screen.json",OLD_SCREEN).read_bytes())
    enrolled=json.loads(pinned(HERE.parent/"training.json",OLD_TRAIN).read_bytes())
    pinned(previous.DAY,previous.PIN15)
    duration=float(subprocess.check_output(["ffprobe","-v","error","-select_streams","a:0",
                   "-show_entries","stream=duration","-of","csv=p=0",str(previous.DAY)]))
    if abs(duration-DURATION)>.001:
        raise ValueError("Different archive clock")
    fingerprints=historical(old)
    assert len(fingerprints)==13
    nested=[dict(day=r["day"],t=r["t"],pcm=r["source"]) for r in enrolled["examples"]]
    assert len(nested)==7 and all(any(x["day"]==r["day"] and x["t"]==r["t"] and x["pcm"]==r["pcm"]
                                      for x in old["selected"]) for r in nested)
    queues,excluded=grid(old["selected"])
    initial={f"{s}/{r}":len(q) for (s,r),q in queues.items()}
    sys.path.append(str(previous.FIELD/"open-speech/python"))
    backend=previous.load("expanded_station_vosk",previous.AC/"open-korean-recognition/recognize.py")
    model_path=previous.FIELD/"open-speech/vosk-model-small-ko-0.22"
    backend.model_check(model_path)
    assert backend.ZIP_SHA==old["vosk"]
    backend.SetLogLevel(-1)
    model=backend.Model(str(model_path))
    counts=Counter()
    selected,trials=[],[]
    while True:
        attempted=False
        for sector in range(4):
            for role in QUOTAS:
                group=sector,role
                if counts[group]>=QUOTAS[role][sector] or not queues[group]:
                    continue
                attempted=True
                t=queues[group].pop(0)
                wave=previous.pcm(previous.DAY,t)
                pin=sha256(wave.tobytes()).hexdigest()
                n,types,quarters=speech_counts(model,backend,wave)
                row=dict(day=15,t=t,sector=sector,role=role,words=n,types=types,quarters=quarters,pcm=pin)
                accept=types>=6 and quarters>=3
                row["speech_eligible"]=accept
                if accept:
                    shape=previous.spectra(wave)
                    measured=[(key,previous.similarity(shape,v)) for key,_,v in fingerprints]
                    nearest,peak=max(measured,key=lambda p:p[1])
                    duplicate=any(pin==h for _,h,_ in fingerprints)
                    row.update(comparisons=len(measured),comparison_max=peak,nearest=nearest,
                               exact_duplicate=duplicate,similarities=dict(measured))
                    accept=not duplicate and peak<.70
                row["accepted"]=accept
                trials.append(row)
                if accept:
                    fingerprints.append((f"15/{t}",pin,shape))
                    counts[group]+=1
                    selected.append({k:v for k,v in row.items() if k!="similarities"})
                print(f"{sector} {role} {t} {types} {quarters} {'accepted' if accept else 'rejected'} total={len(selected)}",flush=True)
        if not attempted:
            break
    result=dict(protocol=PIN,code=previous.digest(Path(__file__)),source=previous.PIN15,duration=duration,
                previous_screen=OLD_SCREEN,previous_training=OLD_TRAIN,vosk=old["vosk"],
                previous_exclusions=[dict(day=r["day"],t=r["t"],role=r["role"],pcm=r["pcm"]) for r in old["selected"]],
                nested_training=nested,sector_edges=[i*DURATION/4 for i in range(5)],quotas=QUOTAS,
                achieved={k:[counts[s,k] for s in range(4)] for k in QUOTAS},grid_after_guards=initial,
                excluded_grid_times=excluded,selected=selected,trials=trials)
    previous.save(HERE/"screen.json",result)
    assert (HERE/"screen.json").stat().st_size<5_000_000


if __name__=="__main__":
    main()
