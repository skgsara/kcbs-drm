"""Apply the registered line detector blindly to the two long KCBS transmissions."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import soundfile as sf

from replay import filter_iq
from survey import DEST,HERE,PIN,detect,read,save,sha
from run import BASE,ROOT,checked_snapshot,confirmed,extract,kcbs_identity,native_pass,new_snapshot,stats
from track_drm_pilots import derotate

NAMES = ("member-centered","nov27-centered")


def run(name):
    old=BASE/"programme-listening"/name/"radio"
    report=read(old/"report.json")
    source=Path(report["source"])
    baseline=old/"diversity/transport"
    native=report["diversity"]
    correction=native["fade_recovery"]
    out=DEST/name
    out.mkdir(exist_ok=False)
    with TemporaryDirectory(dir=out) as scratch:
        temp=Path(scratch)
        iq=source
        if (old/"channel.json").is_file():
            iq=temp/"channel.wav"
            extract(source,iq,0)
        centered=temp/"centered.wav"
        derotate(iq,centered,correction["subtracted_carrier_offset_hz"])
        if sha(centered)!=correction["centered_iq_sha256"]:
            raise ValueError("Different regenerated centered IQ")
        with sf.SoundFile(centered) as file:
            def windows():
                for _ in range(len(file)//(8*file.samplerate)):
                    y=file.read(8*file.samplerate,dtype="float64")
                    yield y[:,0]+1j*y[:,1]
            survey=detect(windows(),file.samplerate)
        result=dict(protocol=sha(HERE/"held.md"),detector_protocol=PIN,source_iq=sha(source),
                    centered=correction["centered_iq_sha256"],survey=survey,code=sha(Path(__file__)))
        if survey["lines"]:
            filtered=temp/"filtered.wav"
            result["processing"]=filter_iq(centered,filtered,survey["lines"])
            passes=native["passes"]+native["reacquisition_windows"]+correction["passes"]
            paths=[confirmed(old/p["directory"]) for p in passes if p.get("identity_accepted",True) and p["native_rows"]]
            for profile,iterations in (("wiener",1),("linear-time",2)):
                directory=out/profile;directory.mkdir()
                _,counts=native_pass(filtered,directory,ROOT/"work/dream-clear-control/dream",profile,iterations)
                if counts["native_rows"] and kcbs_identity(counts["services"]):
                    paths.append(confirmed(directory))
            cache={}
            prior=checked_snapshot(baseline,cache)
            result["baseline"]=stats(baseline,prior)
            result["combined"]=new_snapshot(out/"combined",paths,prior,cache)
        save(out/"receipt.json",result)
        return result


if __name__=="__main__":
    if sha(HERE/"protocol.md")!=PIN:
        raise ValueError("Changed detector")
    for name in NAMES:
        row=run(name)
        print(name,row["survey"],flush=True)
