"""Add only the four phase-aligned partials while preserving the existing native low-band signal."""
from pathlib import Path
import sys

import numpy as np
from scipy.signal import oaconvolve

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import common as c
from common import s
import overlay as o
from forecast_mix import rounding

REG = "fbff4b7872063e4ec8e180b140d4f1fc5fb5ca4541e8cf09036ef49510d42685"
WORK = c.WORK/"additive"
ARMS = ("baseline","candidate","rounded","shifted","shelf")
DOSES = [0,.125,.25,.375,.5]


def bank(pcm):
    source = pcm.ravel().astype(float)
    shelf = oaconvolve(source,o.FIR,mode="same")
    n = min(o.HOP//2,len(source)//2)
    edge = np.sin(np.linspace(0,np.pi/2,n))**2
    shelf[:n] *= edge
    shelf[-n:] *= edge[::-1]
    return shelf


def effects(pcm,words,hz,old,model):
    low = bank(pcm)
    delta = {}
    for k,f in (("candidate",hz),("rounded",rounding(old)),("shifted",np.roll(hz,100))):
        delta[k] = o.correction(pcm,words,f,model)+low
    den = float(low@low)
    gain = np.sqrt((delta["candidate"]@delta["candidate"])/den) if den else 0.
    delta["shelf"] = low*gain
    return delta


def fit():
    c.register()
    s.checked(HERE/"protocol.md",REG)
    prior = s.read(c.HERE/"fit.json")
    assert prior["selected"]==0
    with np.load(s.checked(c.HERE/"weights.npz",prior["weights"])) as z:
        mod = dict(z)
    data = s.read(c.HERE/"inputs.json")
    rows = []
    for r in data["records"]:
        if r["role"]!="development":continue
        with np.load(s.checked(c.WORK/"inputs"/r["file"],r["sha256"])) as z:
            pcm = z["signed"]
            change = o.correction(pcm,z["words"],z["hz"],mod)+bank(pcm)
            target = z["stock"]
        score = []
        for a in DOSES:
            waveform,_ = o.render(pcm,change,a)
            err = o.errors(waveform,target)
            score.append({k:float(err[k][err["mask"]].mean()) for k in ("full","low")})
        rows.append(dict(artist=r["artist"],scores=score))
    summary = {str(a):{k:float(np.median([r["scores"][0][k]-r["scores"][i][k] for r in rows])) for k in ("low","full")} for i,a in enumerate(DOSES)}
    strength = min([a for a in DOSES if summary[str(a)]["full"]>=-.05],key=lambda a:(-summary[str(a)]["low"],a))
    s.save(HERE/"fit.json",dict(protocol=REG,previous_fit=s.digest(c.HERE/"fit.json"),source_model=prior["weights"],tested=strength or .125,
            selected=strength,medians=summary,artist_rows=rows,method=s.digest(Path(__file__))))


if __name__=="__main__":
    fit()
