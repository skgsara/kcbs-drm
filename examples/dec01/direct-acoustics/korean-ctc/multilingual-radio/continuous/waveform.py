"""Measure programme intelligibility on the complete, independently confirmed spans."""
from pathlib import Path

import numpy as np
from pystoi import stoi
from read_continuous import AM, DRM, HERE, OUT, WINDOWS, raw, strong

PIN = "e06a5a31de09892f2989735e94c4428e511237b3566ba6fcc34cee67e30e1b75"


def run():
    raw.checked(HERE/"waveform-protocol.md", PIN)
    drm_hash = raw.digest(OUT/"drm/hypotheses.json")
    if strong.read(OUT/"am/hypotheses.json")["sealed_drm_hypotheses"] != drm_hash:
        raise ValueError("Independent recognition seals incomplete")
    drm = strong.waveform(DRM,strong.SOURCE)
    am = np.load(raw.checked(AM, raw.AM),allow_pickle=False)
    np.random.seed(20261203)  # Machine-epsilon dithering in pystoi.
    panels = {}
    for a,b in dict.fromkeys([*WINDOWS,(54,57),(76,95),(57,76),(95,114)]):
        x = drm[a*32000:b*32000]
        loc = a*12000-63120-326*15/16+np.arange(len(x))*3/8
        lo,hi = int(np.floor(loc[0])),int(np.ceil(loc[-1]))+1
        y = np.interp(loc,np.arange(lo,hi),am[lo:hi])
        shift = 3 if b-a==6 else 5
        panels[f"{a}-{b}"] = dict(seconds=b-a, shifted_seconds=shift,
                    matched=float(stoi(y,x,32000,extended=True)),
                    shifted=float(stoi(np.roll(y,round(shift*32000)),x,32000,extended=True)),
                    reversed=float(stoi(y,x[::-1],32000,extended=True)))
    strong.save(OUT/"waveform.json",dict(protocol=PIN,script=raw.digest(Path(__file__)),drm_sha256=strong.SOURCE,
        am_sha256=raw.AM,drm_hypotheses=drm_hash,am_hypotheses=raw.digest(OUT/"am/hypotheses.json"),panels=panels))


if __name__=="__main__":
    run()
