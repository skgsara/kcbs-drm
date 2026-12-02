"""Apply the registered onset renderer and separately score the fixed 18-second broadcast passage."""
import argparse
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys
from unittest.mock import patch

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter,sosfiltfilt

from onset import HERE,ROOT,HOP,PROTOCOL,RATE,SPAN,render
from study import array_hash,digest,local,save

FIRST=57*50
LAST=75*50
NATIVE=131742453
PROJECTION="a137bf937225c6ccb82d09fa8f7afd2426a6f0cb779ac54a14726b861e30e22e"
PCM_SHA="6dee5b7c844f02379a26b6847404a325337287741f1b465195c14374b25077b1"
MODEL_SHA="70cabf1f23699d4621f3e130a11bf43220d8ae3e1dea3d29cec5ddf4e15c434e"
BOUNDARIES=HERE.parents[1]/"simulcast-validation/extended/boundaries.json"


def freeze(controls,native,out):
    if not json.loads(controls.read_bytes())["passed"] or digest(HERE/"protocol.md")!=PROTOCOL:
        raise ValueError("open control gate not met")
    sys.path.insert(0,str(ROOT/"scripts"))
    from estimate_kcbs_speech import MODEL,observed
    sys.path.insert(0,str(HERE.parents[1]/"intelligibility-training"))
    from receiver import estimate, fusion
    projection=native/"transport/direct-slots.npz"
    target=native/"estimated-speech/estimate-001.wav"
    if digest(projection)!=PROJECTION or digest(target)!=PCM_SHA or digest(MODEL)!=MODEL_SHA:
        raise ValueError("different native broadcast estimate")
    coords,words=observed(projection)
    if not np.array_equal(coords,20*NATIVE+np.arange(14840)):
        raise ValueError("unexpected RF timeline")
    bands=[]
    original=fusion.synthesize
    def observe(b,carrier,eligible,ordinal):
        bands.append(b[FIRST:LAST].copy())
        return original(b,carrier,eligible,ordinal)
    with patch.object(fusion,"synthesize",observe):
        raw,audit=estimate(words[:6050],MODEL)
    rate,production=wavfile.read(target)
    if (len(bands)!=1 or rate!=RATE or production.dtype!=np.int16
            or not np.array_equal(np.clip(np.rint(raw[:6000*640]*audit["gain"]),-32767,32767).astype("<i2"),production[:6000*640])):
        raise ValueError("instrumented first production chunk differed from frozen CLI")
    baseline=production[FIRST*HOP:LAST*HOP]
    rows,waves,details=render(words[FIRST:LAST],bands[0],baseline)
    if len(rows)<10:
        raise ValueError("insufficient broadcast onsets")
    waves["baseline"]=baseline
    out.mkdir(parents=True,exist_ok=False)
    np.savez_compressed(out/"estimates.npz",rows=rows,**waves)
    save(out/"manifest.json",dict(protocol_sha256=PROTOCOL,passed_open_control_sha256=digest(controls),
                source_projection_sha256=PROJECTION,production_wave_sha256=PCM_SHA,model_sha256=MODEL_SHA,
                production_onset_sha256=digest(ROOT/"scripts/kcbs_glottal_waveform.py"),
                drm_relative_seconds=[57,75],words=LAST-FIRST,onsets=len(rows),audit=details,
                estimates_sha256=digest(out/"estimates.npz"),wave_sha256={k:array_hash(v) for k,v in waves.items()}))


def score(frozen,iq,destination):
    m=json.loads((frozen/"manifest.json").read_bytes())
    if m["protocol_sha256"]!=PROTOCOL or digest(frozen/"estimates.npz")!=m["estimates_sha256"]:
        raise ValueError("not the frozen broadcast candidate")
    prior=json.loads(BOUNDARIES.read_bytes())["intervals"][0]
    if not prior["passed"] or prior["drm_seconds"]!=[57,75] or prior["raw_am_seconds_read"]!=[0,70.5]:
        raise ValueError("different strict timing reference")
    with iq.open("rb") as f:
        raw=f.read(int(70.5*12000*8))
    if sha256(raw).hexdigest()!=prior["raw_am_bytes_sha256"]:
        raise ValueError("unexpected 6100 IQ prefix")
    signal=np.frombuffer(raw,"<c8")
    centered=signal*np.exp(2j*np.pi*54*np.arange(len(signal))/12000)
    rf=sosfiltfilt(butter(6,4400,fs=12000,output="sos"),centered)
    am=sosfiltfilt(butter(4,(70,3500),fs=12000,btype="bandpass",output="sos"),abs(rf))
    am=np.rint(am*(32767*10**(-1/20)/np.max(np.abs(am)))).astype("<i2")
    first=FIRST*240-63120-326*15/16
    grid=first+np.arange((LAST-FIRST)*HOP)*3/8
    ref=np.interp(grid,np.arange(len(am)),am)
    arms={}
    with np.load(frozen/"estimates.npz",allow_pickle=False) as z:
        span=z["rows"][:,None]*HOP+np.arange(SPAN)
        for arm in ("baseline","ordered","shuffled"):
            if array_hash(z[arm])!=m["wave_sha256"][arm]:
                raise ValueError("waveform changed")
            arms[arm]=local(z[arm],ref,span,20261202)
    if abs(arms["baseline"]["whole_estoi"]-prior["waveform"]["fixed"])>1e-9:
        raise ValueError("baseline mismatch with the independent AM timing reference")
    save(destination,dict(protocol_sha256=PROTOCOL,manifest_sha256=digest(frozen/"manifest.json"),
            timing_receipt_sha256=digest(BOUNDARIES),scorer_sha256=digest(Path(__file__)),
            raw_am_prefix_sha256=prior["raw_am_bytes_sha256"],direct_onsets=m["onsets"],tested_seconds=18,
            arms=arms,onset_improved_vs_both=bool(arms["ordered"]["median_normalized_error_db"]<
                min(arms["baseline"]["median_normalized_error_db"],arms["shuffled"]["median_normalized_error_db"]))))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest="task",required=True)
    f=s.add_parser("freeze");v=s.add_parser("score")
    for name in ("controls","native","out"):f.add_argument(name,type=Path)
    for name in ("frozen","iq","out"):v.add_argument(name,type=Path)
    a=p.parse_args()
    if a.task=="freeze":freeze(a.controls,a.native,a.out)
    else:score(a.frozen,a.iq,a.out)
