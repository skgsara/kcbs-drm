"""Count direct signed onset to ordinary harmonic-run adjacency on received native timelines."""
from pathlib import Path
import json
import sys

import numpy as np

HERE=Path(__file__).resolve().parent
AC=HERE.parents[1]
PROSODY=AC/"voiced-pitch/broadcast-prosody"
EST=PROSODY/"envelope-diagnostic/estimator"
sys.path.insert(0,str(EST))
from estimate import observation
from forecast import FIELD, PANELS, ROOT, checked, read, save, sha
from evs_generic_pitch import generic_pitch_pairs
from evs_transition_glottal import transition_glottal
from evs_voiced_pitch_bounds import voiced_pitch_bounds

def inputs():
    studio=read(EST/"studio.json")
    for name,rec in studio["sources"].items():
        yield name,rec["direct"],rec["first"],rec["words"]
    previous=read(EST/"forecasts.json")
    for name,val in previous["files"].items():
        yield name,val["direct"],val["first"],val["words"]
    for name in ("original-3205","original-6140"):
        delivery=FIELD/"narrow-runtime"/name
        r=read(delivery/"report.json")
        rx=read(delivery/"radio/report.json")
        wav,=r["speech"]["files"]
        native=delivery/"radio"/rx["diversity"]["direct_slots"]["file"]
        assert sha(native)==r["speech"]["projection_sha256"]
        yield name, dict(path=str(native.relative_to(ROOT)),sha256=sha(native)),wav["first_native_tick"]*20+wav["first_slot"],wav["samples"]//640

def measure(words, mask):
    complete=mask[:,np.arange(33)%3!=1].all(1)
    proto=transition_glottal(words,mask)
    active=complete[proto["source_row"]]
    row=proto["source_row"][active]
    center=proto["position"][active]
    sign=proto["sign_bit"][active]
    generic=generic_pitch_pairs(words,mask)[:,:,1]
    fixed=np.isfinite(generic).all(1)&(generic[:,0]==generic[:,1])
    lo,hi,_=voiced_pitch_bounds(words,mask)
    pitched=complete&(fixed|np.isfinite(lo).all(1))
    starts=np.array([i for i in row if i+1<len(words) and pitched[i+1]],int)
    position=dict(zip(map(int,row),map(int,center)))
    signs=dict(zip(map(int,row),map(int,sign)))
    events=[]
    for i in starts:
        end=i+1
        while end<len(pitched) and pitched[end]: end+=1
        events.append(dict(onset=int(i),center=position[i],sign=signs[i],run=int(end-i-1),
                 exact_initial_generic_late_period=bool(fixed[i+1]),lag_field_observed=bool(mask[i,7]),
                 unobserved_initial_lag_to_run_ms=float((256-position[i])/12.8)))
    return events, row, complete&((words[:,0]&0xfc)==0x60), pitched

def summarize(ev, rows, trans, pitch, low,high):
    selected=[e for e in ev if low<=e["onset"]<high and e["onset"]+1<high]
    return dict(transition_words=int(trans[low:high].sum()),exact_onsets=int(np.sum((rows>=low)&(rows<high))),
        pitched_words=int(pitch[low:high].sum()),adjacent_runs=len(selected),
        following_pitched_words=sum(min(e["run"],high-e["onset"]-1) for e in selected),
        initial_generic_exact=sum(e["exact_initial_generic_late_period"] for e in selected),
        observed_initial_transition_lag=sum(e["lag_field_observed"] for e in selected),
        elapsed_ms_range=[min(x["unobserved_initial_lag_to_run_ms"] for x in selected),max(x["unobserved_initial_lag_to_run_ms"] for x in selected)] if selected else [])

def main():
    sources={}
    for name,direct,first,count in inputs():
        words,mask,_=observation(checked(ROOT/direct["path"],direct["sha256"]),first,count)
        events,row,trans,pitch=measure(words,mask)
        panels={f"{a}-{b}":summarize(events,row,trans,pitch,50*a,50*b) for a,b in PANELS} if name=="nov28" else {}
        sources[name]=dict(input=direct,first_native_word=first,words=count,populations={
            f"{k:02x}":int((trans&(words[:,0]==k)).sum()) for k in range(0x60,0x64)},
            whole=summarize(events,row,trans,pitch,0,count),panels=panels,events=events)
    save(HERE/"coverage.json",dict(protocol=sha(HERE/"protocol.md"),reader=sha(Path(__file__)),sources=sources))

if __name__=="__main__":
    main()
