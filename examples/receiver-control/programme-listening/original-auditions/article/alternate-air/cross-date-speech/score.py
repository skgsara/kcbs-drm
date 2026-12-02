"""Apply fixed clean-reference clocks after the original-IQ waveforms are sealed."""
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np
from pystoi import stoi

HERE=Path(__file__).resolve().parent
ROOT=next(p for p in HERE.parents if (p/"scripts/listen_kcbs_iq.py").is_file())
WORK=ROOT/"work/dec02-spectrum"
OUT=WORK/"original-nov15-article/cross-date-speech"
ARMS=("baseline","dynamic","full","shuffled")


def digest(path):
    with path.open("rb") as src:
        return hashlib.file_digest(src,"sha256").hexdigest()


def signed(w):
    assert w.ndim==1 and w.dtype==np.int16
    return hashlib.sha256(w.tobytes()).hexdigest()


ARCHIVE=WORK/"original-nov15-reference/kcbs2.2026-11-15.04_15_01.complete.m4a"
RATE=32000


def reference(offset):
    data=subprocess.check_output(["ffmpeg","-v","error","-ss",format(31545.70+offset,".2f"),"-i",str(ARCHIVE),
                        "-map","0:a:0","-t","18","-ac","1","-ar","32000","-f","f64le","-"])
    arr=np.frombuffer(data,"<f8")
    assert arr.size==18*RATE and np.isfinite(arr).all()
    return arr


def main():
    assert digest(ARCHIVE)=="53ca50936ea5d5d3bdae71e2600a88840f8a285573a4b1d25076f8879e3f96f4"
    meta=json.loads((HERE/"forecasts.json").read_bytes())
    assert digest(OUT/"forecasts.npz")==meta["archive"]
    references={d:reference(d) for d in (0,5,-5,25200)}
    rows={}
    with np.load(OUT/"forecasts.npz",allow_pickle=False) as forecast:
        assert all(signed(forecast[k])==meta["crops"][k] for k in ARMS)
        for a,b in ((0,8),(8,16),(0,18)):
            s=slice(a*RATE,b*RATE)
            covered=int(forecast["baseline"][s].reshape(-1,640).any(axis=1).sum())
            row=dict(received_words=covered,desired_words=(b-a)*50,estoi={})
            if covered>=.9*(b-a)*50:
                for key in ARMS:
                    x=forecast[key][s].astype(float)/32768.
                    row["estoi"][key]={}
                    for d,r in references.items():
                        np.random.seed(20261115)
                        row["estoi"][key][str(d)]=float(stoi(r[s],x,RATE,extended=True))
            rows[f"{a+60}-{b+60}"]=row
    small=[rows[k]["estoi"] for k in ("60-68","68-76")]
    all_=rows["60-78"]["estoi"]
    passed=bool(all(m and m["dynamic"]["0"]>max(m["baseline"]["0"],m["shuffled"]["0"]) for m in small)
                and all_ and all_["dynamic"]["0"]>=all_["baseline"]["0"]+.01
                and all_["dynamic"]["0"]>max(all_["dynamic"][k] for k in ("5","-5","25200")))
    result=dict(forecasts=digest(HERE/"forecasts.json"),code=digest(Path(__file__)),rows=rows,
                crossed_independent_date_gate=passed)
    (HERE/"results.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
