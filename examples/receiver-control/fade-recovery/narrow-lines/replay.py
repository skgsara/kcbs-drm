"""Test spectrally selective complex subtraction against the current CRC-checked packet union."""
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import butter,sosfiltfilt

from survey import DEST,HERE,PIN,WORK,PINS,read,save,sha
from run import ROOT, checked_snapshot, confirmed, kcbs_identity, native_pass, new_snapshot, stats


def filter_iq(source,output,lines):
    y,rate = sf.read(source,dtype="float64")
    x = y[:,0]+1j*y[:,1]
    t = np.arange(len(x))/rate
    result = x.copy()
    filt = butter(2,2,fs=rate,output="sos")
    removed = {}
    for row in lines:
        hz = row["hz"]
        oscillator = np.exp(2j*np.pi*hz*t)
        line = oscillator*sosfiltfilt(filt,x*oscillator.conj())
        result -= line
        removed[str(hz)] = float(np.vdot(line,line).real/np.vdot(x,x).real)
    z = np.column_stack([result.real,result.imag])
    clipped = int(np.count_nonzero((z < -1) | (z > 32767/32768)))
    sf.write(output,np.clip(np.rint(z*32768),-32768,32767).astype("<i2"),rate,subtype="PCM_16")
    if sf.info(output).frames!=len(y):
        raise ValueError("Filtered IQ sample count changed")
    return dict(removed_power_fractions=removed,clipped_components=clipped,source_samples=len(x),filtered_sha256=sha(output))


def main():
    survey = read(DEST/"survey.json")
    if survey["protocol"]!=PIN:
        raise ValueError("Unknown registered RF selection")
    results={}
    for name,case in survey["sources"].items():
        if not case["lines"]:
            results[name] = dict(status="no_qualifying_line")
            continue
        source = WORK/"repeat"/name/"constant/treated.wav"
        if sha(source)!=case["centered_sha256"]:
            raise ValueError("Unexpected source IQ")
        old = WORK/"delivered"/name/"radio"
        report = read(old/"report.json")
        if sha(Path(report["source"]))!=PINS[name][0]:
            raise ValueError("Input source differs from baseline")
        native=report["diversity"]
        paths=[confirmed(old/item["directory"]) for item in native["passes"]+native["reacquisition_windows"]+native["fade_recovery"]["passes"]
               if item.get("identity_accepted",True) and item["native_rows"]]
        out=DEST/name
        out.mkdir(exist_ok=False)
        filtered = out/"processed.wav"
        correction=filter_iq(source,filtered,case["lines"])
        cache={}
        folder=old/"diversity/transport"
        prior=checked_snapshot(folder,cache)
        baseline=stats(folder,prior)
        profiles=[]
        for profile,iterations in (("wiener",1),("linear-time",2)):
            directory=out/profile
            directory.mkdir()
            _,counts=native_pass(filtered,directory,ROOT/"work/dream-clear-control/dream",profile,iterations)
            accepted=kcbs_identity(counts["services"])
            if accepted and counts["native_rows"]:
                paths.append(confirmed(directory))
            profiles.append(dict(profile=profile,identity=accepted,native_rows=counts["native_rows"],
                                 crc_valid_wire_packets=counts["crc_valid_packets"]))
        merged=new_snapshot(out/"combined",paths,prior,cache)
        results[name]=dict(status="tested",front_end=correction,profiles=profiles,baseline=baseline,combined=merged)
    save(DEST/"replay.json",dict(protocol=PIN,survey=sha(DEST/"survey.json"),code=sha(Path(__file__)),sources=results))
    for k,r in results.items():
        print(k,r["status"],{u:r["combined"][u]-r["baseline"][u] for u in ("packets","units","groups","all_direct_words")} if "combined" in r else None)


if __name__=="__main__":
    main()
