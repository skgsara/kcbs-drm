"""Count fixed six-second native-interval successes, with a whole-panel wrong-clock null."""
from pathlib import Path

import numpy as np
from pystoi import stoi
from scipy.signal import hilbert

from read_continuous import AM, DRM, HERE, OUT, WINDOWS, raw, strong
import score as prior

PIN = "eaf5f557c92537188a622b9a7972c1f78acf6b476a0fe980829944fd604fff99"
SIDE_CODE = "ccf35e11f96ef8fb98f512ff7ac47d61d303c983fc859d66ac5a67a400b3e07f"
RATE = 32000
LENGTH = 6


def align(x, a, b):
    grid = a*12000-63120-326*15/16+np.arange((b-a)*RATE)*3/8
    lo, hi = int(np.floor(grid[0])), int(np.ceil(grid[-1]))+1
    return np.interp(grid, np.arange(lo,hi), x[lo:hi])


def sideband_check(combined):
    code = HERE.parents[2]/"simulcast-validation/sideband-reference/receive_am.py"
    rx = prior.module("independent_sideband_replay", raw.checked(code,SIDE_CODE))
    folder = raw.FIELD/"simulcast-validation"
    iq = np.fromfile(raw.checked(folder/"6100-12k.cf32",rx.IQ),dtype="<c8")
    if iq.shape != (3600000,) or not np.isfinite(iq).all():
        raise ValueError("Not the full 300-second AM reception")
    base = iq*np.exp((2j*np.pi*54/rx.FS)*np.arange(len(iq)))
    carrier = rx.filt(base,12,"lowpass")
    aligned = base*np.conj(carrier)/np.maximum(abs(carrier),1e-30)
    bb = rx.filt(aligned,(70,5200),"bandpass")
    quad = hilbert(bb.imag).imag
    upper,lower = bb.real-quad,bb.real+quad
    folder = folder/"sideband-reference"
    header = strong.read(folder/"rf.json")
    if header["reference_sha256"]!=raw.AM or header["receiver_sha256"]!=SIDE_CODE:
        raise ValueError("Earlier RF receipt no longer agrees")
    weights = np.asarray(header["upper_weight_by_am_second"])
    interp = np.interp(np.arange(len(iq)),rx.FS*(np.arange(len(weights))+.5),weights)
    rebuilt = rx.filt(interp*upper+(1-interp)*lower,(100,3400),"bandpass")
    max_diff = float(np.max(abs(rebuilt-combined)))
    if max_diff > max(1e-14,1e-8*float(np.max(abs(combined)))):
        raise ValueError(f"Reconstructed AM reference changed by {max_diff}")
    return rx.filt(upper,(100,3400),"bandpass"),rx.filt(lower,(100,3400),"bandpass"),max_diff


def score(ref,receiver):
    return float(stoi(ref,receiver,RATE,extended=True))


def run():
    raw.checked(HERE/"coverage-protocol.md",PIN)
    drm_digest = raw.digest(OUT/"drm/hypotheses.json")
    am_digest = raw.digest(OUT/"am/hypotheses.json")
    if strong.read(OUT/"am/hypotheses.json")["sealed_drm_hypotheses"]!=drm_digest:
        raise ValueError("AM recognition did not follow the complete DRM seal")
    x = strong.waveform(DRM,strong.SOURCE)
    am = np.load(raw.checked(AM,raw.AM),allow_pickle=False)
    up,down,max_diff = sideband_check(am)
    rng = np.random.default_rng(20261203)
    np.random.seed(20261203)  # Deterministic machine-epsilon dithering in pystoi.
    rows = []
    null = np.full(199,-np.inf)
    for a,b in WINDOWS:
        span = b-a
        y = align(am,a,b)
        receiver = x[RATE*a:RATE*b]
        left,right = align(up,a,b),align(down,a,b)
        geometries = []
        for rel in range(0,span-LENGTH+1,LENGTH):
            sl = slice(RATE*rel,RATE*(rel+LENGTH))
            r = score(y[sl],receiver[sl])
            s = [score(left[sl],right[sl]),score(right[sl],left[sl])]
            rows.append(dict(start=a+rel,stop=a+rel+LENGTH,matched=r,
                             am_upper_to_lower=s[0],am_lower_to_upper=s[1],am_mean=sum(s)/2))
            geometries.append(sl)
        for i,ms in enumerate(rng.integers(2000,span*1000-2000+1,199)):
            offset = int(ms)*32
            shifted = np.roll(y,offset)
            null[i] = max(null[i],max(score(shifted[sl],receiver[sl]) for sl in geometries))
    if len(rows)!=13 or not np.isfinite(null).all():
        raise ValueError("Incomplete fixed tiling")
    good = [r for r in rows if r["matched"]>=.60]
    supported = [r for r in good if r["matched"]>null.max()]
    observed = max(r["matched"] for r in rows)
    strong.save(OUT/"coverage.json",dict(protocol=PIN,score_code=raw.digest(Path(__file__)),
        drm_hypotheses=drm_digest,am_hypotheses=am_digest,drm_source=strong.SOURCE,analogue_source=raw.AM,
        sideband_source_code=SIDE_CODE,maximum_reference_reconstruction_error=max_diff,
        received_seconds=79, tiled_seconds=78,target_seconds=len(good)*LENGTH,
        target_seconds_exceeding_all_displacements=len(supported)*LENGTH,maximum_matched=observed,
        maximum_null=float(null.max()),q95_null=float(np.quantile(null,.95)),
        draws_at_or_above_strongest_match=int(np.sum(null>=observed)),maximum_tile_per_displacement=null.tolist(),tiles=rows))


if __name__=="__main__":
    run()
