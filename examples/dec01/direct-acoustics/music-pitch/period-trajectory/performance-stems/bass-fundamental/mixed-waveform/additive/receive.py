"""Render the experimental additive bass mix after a normal single-IQ KCBS listening reception."""
import argparse
from pathlib import Path
import subprocess
import sys

import numpy as np
import soundfile as sf

import partial as a
from partial import s,c


def run(args):
    c.register()
    s.checked(a.HERE/"protocol.md",a.REG)
    fit = s.read(a.HERE/"fit.json")
    out = args.output.resolve()
    out.mkdir(parents=True,exist_ok=False)
    native = out/"normal"
    cmd = [sys.executable,"-B",s.ROOT/"scripts/listen_kcbs_iq.py",args.iq.resolve(strict=True),native]
    if args.sample_rate: cmd.extend(["--sample-rate",str(args.sample_rate)])
    if args.reacquire: cmd.append("--reacquire")
    with (out/"receive.log").open("w") as log:
        subprocess.run(cmd,check=True,stdout=log,stderr=subprocess.STDOUT)
    rep = s.read(native/"report.json")
    raw = s.read(native/"radio/report.json")
    result = dict(protocol=a.REG,model=s.digest(a.HERE/"fit.json"),iq=rep["iq_sha256"],pairs=rep["consumed_sample_pairs"],
                  receiver=native.name,verified_evs_words=rep["verified_audio_words"],files=[])
    if not rep["music"]["files"]:
        s.save(out/"report.json",result)
        return
    assert rep["music"]["half_hop_model_sha256"]==c.MS.WEIGHTS_SHA
    selected = raw.get("diversity",{})
    record = selected if selected.get("status")=="combined" else raw
    proj = s.checked(native/"radio"/record["direct_slots"]["file"],rep["music"]["projection_sha256"])
    coords,words = c.observed(proj)
    models = c.assets()[1:]
    with np.load(s.checked(c.HERE/"weights.npz",fit["source_model"])) as z:
        params = dict(z)
    for i,r in enumerate(rep["music"]["files"],1):
        pcm,rate = sf.read(s.checked(native/r["file"],r["sha256"]),dtype="int16")
        base = pcm.reshape(-1,640)
        assert rate==32000 and len(base)==r["timeline_slots"]
        first = r["first_native_tick"]*20+r["first_slot"]
        revised = np.zeros_like(base)
        clips = 0
        for start,n in r["received_ranges"]:
            sl = slice(start,start+n)
            lo,hi = np.searchsorted(coords,[first+start,first+start+n])
            np.testing.assert_array_equal(coords[lo:hi],np.arange(first+start,first+start+n))
            w = words[lo:hi]
            hz = c.notes.predict(w,*models)["new"]
            delta = a.o.correction(base[sl],w,hz,params)+a.bank(base[sl])
            revised[sl],cut = a.o.render(base[sl],delta,fit["tested"])
            clips += cut
        file = out/f"bass-study-{i:03}.wav"
        sf.write(file,revised.ravel(),32000,subtype="PCM_16")
        result["files"].append(dict(file=file.name,sha256=s.digest(file),pcm=s.raw(revised),prior=r["sha256"],
            first=first,words=len(base),received_ranges=r["received_ranges"],clipped_before_saturation=clips))
    result["direct_projection"] = s.digest(proj)
    s.save(out/"report.json",result)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("iq",type=Path);p.add_argument("output",type=Path)
    p.add_argument("--sample-rate",type=int);p.add_argument("--reacquire",action="store_true")
    run(p.parse_args())
