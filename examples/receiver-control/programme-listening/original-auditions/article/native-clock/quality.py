"""Score the two sealed signed waveforms only on the physically qualified clock."""
import json
from pathlib import Path
import subprocess
import warnings

import numpy as np
from pystoi import stoi
from scipy import signal
from scipy.io import wavfile

from measure import BASE, FIELD, HERE, NATIVE, PROTOCOL, ROOT, digest


def read(path):
    return json.loads(path.read_bytes())


def score(clean, estimate):
    np.random.seed(20261115)
    with warnings.catch_warnings(record=True) as notices:
        value=float(stoi(clean,estimate,12000,extended=True))
    return {"estoi":value,"warnings":[str(n.message) for n in notices]}


def main():
    pins=read(HERE/"results.json")
    assert pins["protocol"]==PROTOCOL and digest(NATIVE)==pins["projection"]
    with np.load(NATIVE,allow_pickle=False) as src:
        coord=(20*src["ticks"].astype("i8")[:,None]+np.arange(20)-2580295440).ravel()
        full=(src["direct_octet_mask"].sum(axis=2)==22).ravel()
    coverage=np.zeros(9840,bool)
    active=full&(coord>=0)&(coord<len(coverage))
    coverage[coord[active]]=True
    assert coverage.sum()==8376
    waves={}
    for key in ("speech","music"):
        wave=ROOT/f"work/original-iq-listening/3205-{key}.wav"
        assert digest(wave)==pins[key+"_wav"]
        rate,x=wavfile.read(wave)
        assert rate==32000 and x.shape==(9840*640,) and x.dtype==np.int16
        waves[key]=signal.resample_poly(x.astype(float)/32768,3,8)
    result=dict(clock=digest(HERE/"results.json"),code=digest(Path(__file__)),files={})
    for name,row in pins["files"].items():
        case=row["global_result"]
        if not case["passed"]:
            result["files"][name]=dict(qualified=False)
            continue
        path=BASE/(name+".mp3")
        assert digest(path)==row["sha256"]
        ref=np.frombuffer(subprocess.check_output(["ffmpeg","-v","error","-i",str(path),"-map","0:a:0",
                          "-ac","1","-ar","12000","-f","f64le","-"]),dtype="<f8")
        lag=case["discovery"]["iq_minus_article_words"]
        rows=[]
        for article_start in range(2,67,8):
            native=article_start*50+lag
            received=int(coverage[native:native+400].sum())
            out=dict(article_start_s=article_start,native_start_s=native/50,received_words=received)
            if received>=360:
                out["speech_estimate_vs_article"]={}
                for shift in (0,-5,5):
                    lo=(article_start+shift)*12000
                    if lo>=0 and lo+96000<=len(ref):
                        out["speech_estimate_vs_article"][str(shift)]=score(ref[lo:lo+96000],
                                                                waves["speech"][native*240:(native+400)*240])
            rows.append(out)
        result["files"][name]=dict(qualified=True,tiles=rows,iq_minus_article_seconds=lag/50,
                                   article_self=score(ref[120000:216000],ref[120000:216000]))
    (HERE/"quality.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
