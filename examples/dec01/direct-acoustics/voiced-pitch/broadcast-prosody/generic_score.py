"""Score newly admitted one-branch GENERIC pitch on precisely the old RF clocks."""
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from conditional import score
from evaluate import frequencies, load_module
from forecast import AC, HERE, PANELS, WORK, checked, read, save, sha
from generic_forecast import PIN
from voiced_score import word_pitch


def third_pitch(a, n, sidebands):
    grid = a*12000 - 63120 - 326*15/16 + (np.arange(n*256+512)-256)*15/16
    lo, hi = int(np.floor(grid[0])), int(np.ceil(grid[-1])) + 1
    out = []
    for side in ("upper","lower"):
        y = np.interp(grid,np.arange(lo,hi),sidebands[side][lo:hi])
        w = np.lib.stride_tricks.sliding_window_view(y,512)[160+np.arange(n)*256]
        out.append(frequencies(w))
    mid = np.sqrt(out[0]*out[1])
    mid[np.abs(1200*np.log2(out[0]/out[1]))>50] = np.nan
    return mid


def main():
    checked(HERE/"generic-extension.md",PIN)
    seal=read(WORK/"extended-seal.json")
    prior=read(WORK/"result.json")
    with np.load(checked(WORK/"extended.npz",seal["fields"])) as src:
        full,classes,third=src["hz"],src["family"],src["third"]
    fs,wave=wavfile.read(checked(WORK/"extended.wav",seal["tone"]))
    if fs!=32000: raise ValueError("Different emitted frequency")
    at=np.flatnonzero(classes)
    audible=np.full(len(full),np.nan)
    audible[at]=word_pitch(wave,at)
    am = load_module("two_am_sidebands",AC/"simulcast-validation/sideband-reference/listening/compare.py").sidebands()
    panels={}
    direction=dict(rising=0,falling=0,rising_correct=0,falling_correct=0)
    with np.load(checked(WORK/"measurements.npz",prior["measurements"])) as archived:
        for a,b in PANELS:
            key=f"{a}-{b}"; sl=slice(a*50,b*50)
            cls=classes[sl]
            ref=archived[key+"_reference"]
            new=cls==3
            data={}
            for name, query, mask in (("added",full[sl],new),("added_tone",audible[sl],new),
                                      ("union",full[sl],cls>0),("union_tone",audible[sl],cls>0)):
                obj=score(np.where(mask,query,np.nan),ref)
                obj["available"]=int(mask.sum())
                if name.startswith("added"):
                    obj["passes_added"]=(obj["n"]>=50 and obj["eligible_shifts"]>=19 and
                        obj["correct"]>.40*obj["n"] and obj["correct"]/obj["n"] >= obj["displaced_fraction_95"]+.10)
                data[name]=obj
            prior_f0=third_pitch(a,(b-a)*50,am)
            valid=new&np.isfinite(prior_f0)&np.isfinite(ref)
            r=1200*np.log2(ref[valid]/prior_f0[valid])
            p=1200*np.log2(full[sl][valid]/third[sl][valid])
            counts=dict(rising=int((r>30).sum()),falling=int((r < -30).sum()),
                        rising_correct=int(((r>30)&(p>15)).sum()),falling_correct=int(((r < -30)&(p < -15)).sum()))
            for k,j in counts.items(): direction[k]+=j
            panels[key]=dict(**data,subframe_direction=counts)
    direction["balanced_accuracy"]=.5*(direction["rising_correct"]/max(1,direction["rising"])+
                                      direction["falling_correct"]/max(1,direction["falling"]))
    direction["passes"]=min(direction["rising"],direction["falling"])>=40 and direction["balanced_accuracy"]>.65
    gates=dict(added_primary=all(panels[k]["added"]["passes_added"] for k in ("57-76","95-114")),
               added_signed_primary=all(panels[k]["added_tone"]["passes_added"] for k in ("57-76","95-114")),
               combined_signed=all(panels[k]["union_tone"]["passed"] for k in ("57-76","95-114","38-51","76-95")))
    save(WORK/"extended-results.json",dict(protocol=PIN,seal=sha(WORK/"extended-seal.json"),scorer=sha(Path(__file__)),
         panels=panels,change_at_5ms=direction,gates=gates))


if __name__ == "__main__":
    main()
