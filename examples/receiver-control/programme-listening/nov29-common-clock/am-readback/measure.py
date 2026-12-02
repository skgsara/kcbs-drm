"""Test reference-only word coincidences on independently demodulated radio audio."""
from hashlib import file_digest, sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import sys

import numpy as np
from scipy.io import wavfile

HERE=Path(__file__).resolve().parent
ROOT=next(p for p in HERE.parents if (p/"scripts/listen_kcbs_iq.py").is_file())
AC=ROOT/"examples/dec01/direct-acoustics"
FIELD=ROOT/"work/dec02-spectrum"
sys.path.insert(0,str(HERE.parent))
from evaluate import speech_rows


def load(name,path):
    spec=spec_from_file_location(name,path)
    module=module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def file_hash(path):
    with path.open("rb") as f:
        return file_digest(f,"sha256").hexdigest()


def retained(rows):
    return [(r["word"],(r["start"]+r["end"])/2) for r in rows
            if r["conf"]>=.75 and sum("가"<=c<="힣" for c in r["word"])>=2]


def coincidences(a,b,delay,shift):
    lo,hi=10.,290.
    first=[(w,t) for w,t in a if lo<=t<hi]
    second=[(w,(t-delay-lo+shift)%(hi-lo)+lo) for w,t in b if lo<=t-delay<hi]
    candidates=sorted((abs(t-s),i,j) for i,(w,t) in enumerate(first)
                      for j,(k,s) in enumerate(second) if w==k and abs(t-s)<=.5)
    used_a,used_b=set(),set()
    rows=[]
    for d,i,j in candidates:
        if i in used_a or j in used_b:
            continue
        used_a.add(i)
        used_b.add(j)
        rows.append(dict(word=first[i][0],time=first[i][1],absolute_error=d))
    return len({v["word"] for v in rows}),rows


def comparison(model,files,delay):
    streams=[speech_rows(model,a) for a in files]
    a,b=map(retained,streams)
    count,matched=coincidences(a,b,delay,0.)
    controls={str(shift*sign):coincidences(a,b,delay,shift*sign)[0]
              for shift in (5,10,15,20,30,45,60,90,120) for sign in (-1,1)}
    return dict(raw_counts=[len(v) for v in streams],eligible_counts=[len(v) for v in (a,b)],
                recognized_streams=[sha256(json.dumps(v,sort_keys=True).encode()).hexdigest() for v in streams],
                clock_difference_s=delay,distinct=count,matches=matched,displaced_counts=controls,
                qualified=count>=3 and count>max(controls.values()))


if __name__=="__main__":
    korean=load("published_open_korean",AC/"open-korean-recognition/recognize.py")
    korean.SetLogLevel(-1)
    modeldir=FIELD/"open-speech/vosk-model-small-ko-0.22"
    korean.model_check(modeldir)
    model=korean.Model(str(modeldir))
    control=load("kcbs_dual_analogue",AC/"simulcast-validation/sideband-reference/listening/compare.py")
    sides=control.sidebands()
    control_input=[]
    for name in ("upper","lower"):
        x=sides[name]
        assert len(x)==3600000
        control_input.append(np.rint(x*(.92*32767/max(abs(x)))).astype(np.int16))
    positive=comparison(model,control_input,0.)
    root=FIELD/"public-reference-access/recordings/offline-am"
    source=[]
    files=[]
    for site in ("7l4iou","jl1edu"):
        archive=root/site
        meta=json.loads((archive/"am.json").read_bytes())
        path=archive/"upper.wav"
        assert file_hash(path)==meta["tracks"]["upper"]["wav_sha256"]
        rate,x=wavfile.read(path)
        assert rate==12000 and x.shape==(3600000,) and x.dtype==np.int16
        files.append(x)
        source.append(dict(site=site,source=meta["source_sha256"],wav=file_hash(path)))
    timing=HERE.parent/"am-comparison.json"
    delay=json.loads(timing.read_bytes())["timestamp_prediction_samples"]/12000
    case=comparison(model,files,delay)
    result=dict(protocol=file_hash(HERE/"protocol.md"),code=file_hash(Path(__file__)),model=korean.ZIP_SHA,
                november28_positive=positive,november29=case,source=source,receiver_clock=file_hash(timing),
                eligible_cross_site_speech=bool(positive["qualified"] and case["qualified"]))
    (HERE/"results.json").write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+"\n")
