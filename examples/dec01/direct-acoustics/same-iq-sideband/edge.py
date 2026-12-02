"""Measure reference-pilot offsets and the outer recorded-band levels."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy import signal
import soundfile as sf

from check import HERE, STARTS, db, sha


def measure(iq, fs):
    f, ps = signal.welch(iq, fs, window="hann", nperseg=2*fs, noverlap=fs, detrend=False, return_onesided=False)
    triplets, edges = {}, {}
    for sign in (1,-1):
        pilot = []
        for k in (750, 2250, 3000):
            candidates = np.flatnonzero(abs(f-sign*k)<=20)
            j = candidates[np.argmax(ps[candidates])]
            dist = abs(f-f[j])
            background = np.median(ps[(dist>=30) & (dist<=90)])
            pilot.append(dict(nominal_hz=k*sign, measured_hz=float(f[j]), offset_hz=float(f[j]-k*sign),
                              excess_db=db(ps[j]/background)))
        strong = all(r["excess_db"]>=12 for r in pilot)
        offsets = [r["offset_hz"] for r in pilot]
        triplets[str(sign)] = dict(pilots=pilot, common=bool(strong and np.ptp(offsets)<2),
                                   median_offset_hz=float(np.median(offsets)))
        signed = f*sign
        base = np.median(ps[(signed>=1000)&(signed<4000)])
        ranges = ((4200,4600),(4600,4800),(4800,4900),(4900,4990),(5010,5100),(5100,5250),(5250,5500),(5500,5750))
        edges[str(sign)] = {f"{lo}-{hi}":db(np.median(ps[(signed>=lo)&(signed<hi)])/base) for lo,hi in ranges}
    return dict(triplets=triplets, recorded_psd_relative_db=edges)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--main-result",type=Path,required=True)
    p.add_argument("--iq6140",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    src=json.loads(args.main_result.read_bytes())["sources"]["6140"]
    if sha(args.iq6140)!=src["sha256"] or sha(HERE/"edge-protocol.md")!=(HERE/"edge-protocol.sha256").read_text().split()[0]:
        raise ValueError("input or protocol changed")
    rows=[]
    with sf.SoundFile(args.iq6140) as wav:
        for s, main in zip(STARTS,src["windows"],strict=True):
            assert s==main["start_seconds"]
            wav.seek(s*wav.samplerate)
            x=wav.read(16*wav.samplerate,dtype="float64")
            r=measure(x[:,0]+1j*x[:,1],wav.samplerate)
            r["start_s"]=s
            r["candidate_hz"]=main["centers"]["4995"]["peak_hz"]
            rows.append(r)
    summary={}
    for sign in ("1","-1"):
        aligned=[r for r in rows if r["triplets"][sign]["common"]]
        summary[sign]=dict(common_pilot_windows=len(aligned), median_pilot_offset_hz=float(np.median(
            [r["triplets"][sign]["median_offset_hz"] for r in aligned])) if aligned else None,
            observed_separation_hz=[r["candidate_hz"]-r["triplets"][sign]["median_offset_hz"] for r in aligned],
            median_edge_relative_db={k:float(np.median([r["recorded_psd_relative_db"][sign][k] for r in rows]))
                                     for k in rows[0]["recorded_psd_relative_db"][sign]})
    out=dict(source_sha256=src["sha256"], main_receipt_sha256=sha(args.main_result), code_sha256=sha(Path(__file__)),
             protocol_sha256=sha(HERE/"edge-protocol.md"), summary=summary, windows=rows)
    payload=json.dumps(out,indent=2,allow_nan=False) + "\n"
    with args.out.open("x") as f:
        f.write(payload)


if __name__=="__main__":
    main()
