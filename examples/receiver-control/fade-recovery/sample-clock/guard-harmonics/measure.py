"""Estimate the received symbol repetition frequency directly from lag-product harmonics."""
from argparse import ArgumentParser
import json
from math import gcd
from pathlib import Path
import sys

import numpy as np
from scipy.fft import fft, next_fast_len
from scipy.signal import resample_poly
import soundfile as sf

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from measure import MODES, RATE, ROOT, SYMBOL, authored, quadratic, sha

SECONDS = 40
SAMPLE_COUNT = SECONDS * RATE
FREQUENCY = RATE / SYMBOL


def harmonic_lines(x, lag):
    product = x[:-lag].conj()*x[lag:]
    nfft = next_fast_len(4*len(x))
    spec = np.abs(fft(product*np.hanning(len(product)),nfft))**2
    step = RATE/nfft
    rows = []
    for order in (1,2,3,4):
        center = order*FREQUENCY
        bins = np.arange(int((center-2.01)/step),int((center+2.01)/step)+1)
        power = .5*(spec[bins]+spec[-bins])
        offsets = abs(bins*step-center)
        search = np.flatnonzero(offsets <= center*.004)
        loc = search[np.argmax(power[search])]
        peak = (bins[0]+quadratic(power,loc))*step
        floor = np.median(power[(offsets >= .75) & (offsets <= 2.)])
        contrast = 10*np.log10(power[loc]/max(float(floor),1e-100))
        rows.append(dict(harmonic=order, ppm=float(1e6*(peak-center)/center),
                         line_db=float(contrast), interior=bool(search[0]<loc<search[-1])))
    return rows


def window(x, useful):
    lines = harmonic_lines(x,useful)
    displaced = harmonic_lines(x,useful-11)
    good = [r["ppm"] for r,c in zip(lines,displaced,strict=True) if r["interior"]
            and r["line_db"]>=12 and r["line_db"]-c["line_db"]>=3]
    cluster = consensus(good)
    return dict(qualified=bool(cluster), ppm=float(np.median(cluster)) if cluster else None,
                retained=len(good), direct=lines, displaced=displaced)


def consensus(values):
    if len(values) >= 3 and np.ptp(values) <= 100:
        return values
    ordered = sorted(values)
    groups = [ordered[i:i+3] for i in range(len(ordered)-2) if ordered[i+2]-ordered[i] <= 100]
    return groups[0] if len(groups)==1 else []


def control(kind,scale,multipath=False,skip=False):
    x = np.concatenate([authored(j,kind,scale,-17.,False) for j in range(6)])
    if multipath:
        t = np.arange(len(x))/RATE
        delayed = np.r_[np.zeros(32,complex),x[:-32]]
        change = .5+.48*np.sin(2*np.pi*t/5.3)
        x = (1-.68*change)*x + change*delayed*np.exp(.8j)
    ix = np.arange(SAMPLE_COUNT)
    if skip:
        ix += 32*(ix//(2*RATE))
    return window(x[ix],MODES[kind])


def controls():
    out={}
    for name,mode,ppm,paths,skips in (
            ("fast","B",450,False,False),("slow","A",-450,False,False),
            ("common","B",0,False,False),("multipath","B",-450,True,False),
            ("regular_skips","B",-450,False,True)):
        result = control(mode,ppm,paths,skips)
        out[name] = dict(input_ppm=ppm, measured=result)
    for k,eps in (("fast",35),("slow",35),("common",35),("multipath",50)):
        row=out[k]
        if not row["measured"]["qualified"] or abs(row["measured"]["ppm"]-row["input_ppm"])>eps:
            return out,False
    return out,True


def broadcast():
    pilot_result = json.loads((HERE.parent/"wide/results.json").read_bytes())["inputs"]["original-6140"]
    pilot = pilot_result["result"]["pilot_pairs"]
    iq = ROOT / "work/captures/6140you.wav"
    assert sha(iq) == pilot_result["iq_sha256"]
    rows = []
    with sf.SoundFile(iq) as src:
        ratio = gcd(src.samplerate,RATE)
        for j in range(src.frames//(SECONDS*src.samplerate)):
            sample = src.read(SECONDS*src.samplerate,dtype="float64")
            x = resample_poly(sample[:,0]+1j*sample[:,1],RATE//ratio,src.samplerate//ratio)
            rows.append(dict(start=SECONDS*j,**window(x,MODES["B"])))
    halves = {}
    mid = len(rows)//2
    for name,part in (("early",rows[:mid]),("late",rows[mid:])):
        available = [r["ppm"] for r in part if r["qualified"]]
        reference = pilot[name]["750-3000"]["median"]
        median = float(np.median(available)) if available else None
        halves[name] = dict(pilot_ppm=reference, qualified_windows=len(available), median=median,
                            agrees=bool(len(available)>=2 and abs(median-reference)<=max(25,.10*abs(reference))))
    return dict(iq=sha(iq),windows=rows,halves=halves,qualifies=all(x["agrees"] for x in halves.values()))


if __name__=="__main__":
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("stage",choices=("controls","broadcast"))
    stage=parser.parse_args().stage
    if stage=="controls":
        assert not consensus([-300,-299,500,501])
        assert not consensus([0,90,95,105])
        assert consensus([410,420,430,-590])==[410,420,430]
        rows,ok=controls()
        result=dict(cases=rows,passed=ok)
    else:
        control_result=json.loads((HERE/"controls.json").read_bytes())
        assert control_result["passed"] and control_result["code"]==sha(Path(__file__))
        result=broadcast()
    result.update(protocol=sha(HERE/"protocol.md"),code=sha(Path(__file__)))
    (HERE/(stage+".json")).write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
