"""Search timing and spectrum-preserving, phase-randomized solo controls."""
from pathlib import Path

import numpy as np
from scipy.fft import irfft, rfft
import soundfile as sf

from solo import HERE, OUT, PANELS, TARGET, checked_codes, fp, read_json

REG = "8c2b8b1b5aaf48581010869ea7f942150866b24b9c2748a32aaf09441d7c75df"


def run():
    fp.checked(HERE/"gap-control.md",REG)
    receipt,archive=checked_codes()
    inventory=read_json(OUT/"catalogue.json")
    if inventory["queries"]!=fp.digest(OUT/"queries.json"):
        raise ValueError("Changed native fingerprint seal")
    with np.load(fp.checked(OUT/"catalogue.npz",inventory["fingerprints"]),allow_pickle=False) as z:
        refs={k:z[k] for k in z}
    records={}
    step=receipt["clock"]["step_seconds"]
    with archive:
        for name in ("primary","adjacent"):
            r=receipt["panels"][name]
            pcm,rate=sf.read(fp.checked(OUT/r["lossless_file"],r["flac_sha256"]),dtype="int16")
            if rate!=32000 or len(pcm)!=r["samples"]:
                raise ValueError("Incorrect native query extent")
            gaps=archive["gap-"+name]; samples=np.repeat(gaps,640)
            if pcm[samples].any():
                raise ValueError("The signed IQ output has nonzero gap samples")
            original=rfft(pcm.astype("f4"))
            spectrum=abs(original)
            target=147.95+PANELS[name][0]
            cat=fp.Catalogue({k:f for k,f in refs.items() if len(f)>=r["codes"]})
            controls=[]
            for seed in range(20):
                rng=np.random.default_rng(seed)
                phase=rng.uniform(-np.pi,np.pi,len(spectrum)).astype("f4")
                transform=spectrum*np.exp(1j*phase)
                transform[0]=original[0]
                if len(pcm)%2==0:
                    transform[-1]=original[-1]
                y=irfft(transform,n=len(pcm))
                y[samples]=0
                f=fp.fingerprint(samples=y,sr=rate)
                if len(f)!=r["codes"]:
                    raise ValueError("Changed query code clock")
                result=fp.compare(f,cat,TARGET,target,step)
                controls.append(dict(seed=seed,correct_within_half_second=result["correct_within_half_second"],
                    nearest_expected=result["nearest_expected"],best=result["best"]))
            hits=sum(v["correct_within_half_second"] for v in controls)
            records[name]=dict(correct_retrievals=hits,controls=controls)
    fp.write(OUT/"gap-results.json",dict(protocol=REG,queries=fp.digest(OUT/"queries.json"),catalogue=fp.digest(OUT/"catalogue.json"),
              code=fp.digest(Path(__file__)),results=records))


if __name__=="__main__":
    run()
