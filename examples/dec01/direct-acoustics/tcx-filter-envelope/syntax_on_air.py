"""Check TCX lattice norm intervals on each November 27 original IQ projection."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import subprocess

import numpy as np

from syntax_bounds import norm_bounds, public_lattice
from syntax_stock import HERE, ROOT, SRC, digest

INPUTS = {"3205":"14278c29def1ddaaf3a56a9e9b3ba6c6751873c444c4f3cc88aa11880ef3ff06",
          "6140":"8b4cd5ad3caa7ca69fe1240158d1d437df0ab35d3fa78e7a1312deaede12346c"}
BEGIN = 2631293400


def observe(projection, expected_hash, tables):
    if digest(projection) != expected_hash:
        raise ValueError("unrecognized original November 27 projection")
    with np.load(projection, allow_pickle=False) as src:
        coords = (20*src["ticks"][:,None]+np.arange(20)).ravel()
        take = (coords >= BEGIN) & (coords < BEGIN+600)
        words, mask = (src[k].reshape(-1,33)[take] for k in ("direct_octets","direct_octet_mask"))
    coords = coords[take]
    if not np.array_equal(coords, np.arange(BEGIN, BEGIN+600)) or not mask[:,0].all():
        raise ValueError("original projection missing excerpt")
    positions = np.flatnonzero(words[:,0] >= 0xfc)
    out = norm_bounds(words[positions],mask[positions],tables)
    lo, hi = out[...,0].min(axis=(1,2)), out[...,1].max(axis=(1,2))
    global_max = max(t.upper.max() for t in tables.values())
    def extent(a):
        return dict(zip(("minimum","median","maximum"),map(float,np.percentile(a,[0,50,100])),strict=True))
    result = dict(window_slots=len(coords),eligible_tcx_slots=len(lo),positive_lower=int((lo>0).sum()),
                  reduced_upper=int((hi<global_max).sum()),reduced_width=int((hi-lo<global_max).sum()),
                  lower_hz=extent(lo), upper_hz=extent(hi), width_hz=extent(hi-lo),
                  bounds_sha256=hashlib.sha256(out.astype("<f8").tobytes()).hexdigest(),
                  projection_sha256=expected_hash)
    return result,(positions,out)


def validate_all(predictions, reference, observer, work):
    old = json.loads((HERE.parent / "tcx-ltp-pitch/on-air/result.json").read_text())["sources"]
    if digest(reference) != old["g192_sha256"]:
        raise ValueError("historical G.192 checksum differs")
    pcm = work / "historical.s16le"
    with (work / "historical.log").open("wb") as log:
        subprocess.run([observer,"-q","-no_delay_cmp","16",reference,pcm], stdout=log,stderr=log,check=True)
    if digest(pcm) != old["stock_and_traces_pcm_sha256"]:
        raise ValueError("historical PCM checksum differs")
    log = (work / "historical.log").read_text(errors="replace")
    layout = {int(f): (int(start)-10,int(safe)) for f,start,safe in re.findall(
        r"SYN (\d+) (\d+) 2 11 11 (\d) ",log)}
    observed = {}
    for s in re.findall(r"RES (\d+ [^\r\n]+)",log):
        frame,safe,width,ber,*residual = s.split()
        if int(ber) or len(residual) != 8 or int(safe) != layout[int(frame)][1]:
            raise ValueError("historical stock observer did not match its syntax parser")
        observed[int(frame)] = np.linalg.norm(np.float32(residual).astype(np.float64))
    results = {}
    for freq,(position,ranges) in predictions.items():
        frames = 260 + position
        bins = Counter()
        for i,frame in enumerate(frames):
            window,safe = layout[frame]
            lo,hi = ranges[i,window,safe]
            if not lo <= observed[frame] <= hi:
                raise ValueError("historical native residual outside received bounds")
            bins[("short","long")[window]+"_"+("ar","safety_net")[safe]]+=1
        results[freq] = dict(native_residual_and_applicable_range_agree=len(frames),layouts=dict(bins))
    return dict(g192_sha256=old["g192_sha256"],unmodified_and_observer_pcm_sha256=digest(pcm),
                reference_prior_erased_slots=70,by_frequency=results)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base",type=Path,default=ROOT/"work/dec01-iq/nov27-research")
    p.add_argument("--work",type=Path,required=True,help="existing syntax_stock.py output")
    p.add_argument("--reference",type=Path,default=ROOT/"work/dec01-iq/tcx-observed/nov27/programme.192")
    args=p.parse_args()
    protocol=HERE/"syntax-on-air-protocol.md"
    if digest(protocol)!=(HERE/"syntax-on-air-protocol.sha256").read_text().split()[0]:
        raise ValueError("protocol changed")
    tables=public_lattice(SRC/"lib_com/rom_com.c")
    reports,predictions={},{}
    for freq,h in INPUTS.items():
        reports[freq],predictions[freq] = observe(args.base/f"rf-{freq}/transport/direct-slots.npz",h,tables)
    # Only after obtaining both original observations does the external reference enter.
    historical=validate_all(predictions,args.reference,args.work/"EVS_dec",args.work)
    out=dict(start_coordinate=BEGIN,stop_exclusive=BEGIN+600,source_independent_maximum_hz=float(max(t.upper.max() for t in tables.values())),
             original_iq=reports,historical_comparison=historical,sha256={p.name:digest(p) for p in (protocol,Path(__file__),HERE/"syntax_bounds.py")})
    (args.work/"syntax-on-air.json").write_text(json.dumps(out,indent=2)+"\n")


if __name__=="__main__":
    main()
