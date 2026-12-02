"""Separate a slowly unwrapped OFDM guard clock from unaligned raw pilot spectra."""
from math import gcd
from pathlib import Path
import json
import sys

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import measure as prior

PIN="6e37e498f8abbb255d922ef733e1f4a4f11cd054446fe360caeb82ac3e1143be"


def guards(x, first):
    out=[]
    for i,chunk in enumerate(np.split(x,8)):
        cp={k:prior.cyclic_prefix(chunk,u) for k,u in prior.MODES.items()}
        m,b=sorted(prior.MODES,key=lambda k:cp[k]["contrast"],reverse=True)
        good=cp[m]["coherence"]>=.20 and cp[m]["contrast"]>=.10 and cp[m]["contrast"]>=1.5*cp[b]["contrast"]
        out.append([first+2*i, m if good else None, cp[m]["phase"] if good else None])
    return out


def lines(x):
    tuning=[f for a in np.split(x,2) if (f:=prior.common_offset(a)) is not None]
    if not tuning:
        return [None]*3
    common=np.median(tuning)
    p=abs(np.fft.fft(x*np.hanning(len(x))))**2
    result=[]
    for f in prior.FREQ:
        center=(f+common)*16
        indices=np.arange(int(np.ceil(center-2.5*16)),int(np.floor(center+2.5*16))+1)
        i=int(indices[np.argmax(p[indices])])
        floor_inds=np.arange(round(center-12*16),round(center+12*16)+1)
        floor=np.median(p[floor_inds[abs(floor_inds-center)>=3*16]])
        good=(i not in (indices[0],indices[-1]) and floor>0 and p[i]>=10**1.2*floor)
        result.append(float(prior.quadratic(p,i)/16-f) if good else None)
    return result


def boundary(rows,mode):
    slopes=[]
    sequence=[]
    for seconds,m,phase in rows:
        if m!=mode:
            sequence=[]
            continue
        delta=0
        if sequence:
            delta=((phase-sequence[-1][1]+160)%320)-160
            if abs(delta)>40 or seconds-sequence[-1][0]!=2:
                sequence=[]
        point=sequence[-1][2]+delta if sequence else phase
        sequence=[r for r in sequence if seconds-r[0]<=96]
        for t,_,previous in sequence:
            dt=seconds-t
            if 24<=dt<=96:
                slopes.append(-1e6*(point-previous)/(prior.RATE*dt))
        sequence.append((seconds,phase,point))
    return dict(pairs=len(slopes),ppm=float(np.median(slopes)) if slopes else None,
                p10_p90=np.quantile(slopes,[.1,.9]).tolist() if slopes else [])


def analyze(chunks):
    guard=[]
    pilots=[]
    for i, x in enumerate(chunks):
        guard.extend(guards(x,16*i))
        pilots.append(lines(x))
    mode=max(prior.MODES,key=lambda k:sum(k==v[1] for v in guard))
    support=sum(k==mode for t,k,p in guard)/len(guard)
    half=len(pilots)//2
    timings={label:boundary(segment,mode) for label,segment in (("early",guard[:8*half]),("late",guard[8*half:]))}
    target=timings["early"]["ppm"]
    pairs={}
    for halfname,panel in (("early",pilots[:half]),("late",pilots[half:])):
        summary={}
        for i,j in prior.PAIRS:
            ppm=[(a[j]-a[i])*1e6/(prior.FREQ[j]-prior.FREQ[i]) for a in panel if a[i] is not None and a[j] is not None]
            summary[f"{prior.FREQ[i]}-{prior.FREQ[j]}"]=dict(n=len(ppm),median=float(np.median(ppm)) if ppm else None,
                p10_p90=np.quantile(ppm,[.1,.9]).tolist() if ppm else [])
        pairs[halfname]=summary
    def near(value,a,b):
        return target is not None and value is not None and target*value>0 and abs(value-target)<=max(a,b*abs(target))
    checks=dict(guard_support=support>=.6 and all(r["pairs"]>=30 for r in timings.values()),
                usable_scale=target is not None and 10<=abs(target)<=1000,
                guard_replication=near(timings["late"]["ppm"],6,.15),
                spectral_support=all(r["n"]>=4 for half in pairs.values() for r in half.values()),
                spectral_replication=all(near(r["median"],10,.30) for half in pairs.values() for r in half.values()))
    return dict(qualified=all(checks.values()),gates=checks,mode=mode,guard_support=support,guard=timings,
                pilot_pairs=pairs,raw_pilot_offsets_hz=pilots,guard_observations=guard)


def reference(kind,ppm,common,bias):
    for i in range(16):
        yield np.concatenate([prior.authored(2*i+j,kind,ppm,common,bias) for j in (0,1)])


def captured(path):
    with sf.SoundFile(path) as src:
        g=gcd(prior.RATE,src.samplerate)
        n=16*src.samplerate
        for i in range(len(src)//n):
            a=src.read(n,dtype="float64")
            x=a[:,0]+1j*a[:,1]
            yield resample_poly(x,prior.RATE//g,src.samplerate//g) if src.samplerate!=prior.RATE else x


if __name__=="__main__":
    assert prior.sha(HERE/"protocol.md")==PIN
    if sys.argv[1:]==["controls"]:
        items={}
        for name,kind,ppm,tune,bias in (("fast","B",400,11,False),("slow","A",-400,-17,False),
                                        ("common","A",0,-15,False),("middle","B",0,23,True)):
            z=analyze(reference(kind,ppm,tune,bias))
            assert z["qualified"]==bool(ppm) and abs(z["guard"]["early"]["ppm"]-ppm)<=6, (name,z["gates"],z["guard"],z["pilot_pairs"])
            z.pop("guard_observations")
            items[name]=dict(ppm=ppm,common_hz=tune,middle_hz=.18 if bias else 0,result=z)
        prior.save(HERE/"controls.json",dict(protocol=PIN,scorer=prior.sha(Path(__file__)),original_scorer=prior.sha(HERE.parent/"measure.py"),cases=items))
    elif sys.argv[1:]==["broadcast"]:
        controls=json.loads((HERE/"controls.json").read_bytes())
        assert controls["scorer"]==prior.sha(Path(__file__)) and controls["original_scorer"]==prior.sha(HERE.parent/"measure.py")
        out={}
        for name in ("original-6140","member"):
            folder=prior.ROOT/"work/dec02-spectrum/narrow-runtime"/name
            path=Path(json.loads((folder/"radio/report.json").read_bytes())["source"])
            digest=prior.sha(path)
            assert digest==json.loads((folder/"report.json").read_bytes())["iq_sha256"]
            out[name]=dict(iq_sha256=digest,result=analyze(captured(path)))
        prior.save(HERE/"results.json",dict(protocol=PIN,scorer=controls["scorer"],controls=prior.sha(HERE/"controls.json"),inputs=out))
    else:
        raise SystemExit("specify controls or broadcast")
