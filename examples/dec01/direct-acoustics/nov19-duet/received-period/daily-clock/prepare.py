"""Authenticate complete daily AAC files and store only their compact fingerprints."""
from hashlib import sha256
from importlib.util import module_from_spec,spec_from_file_location
import json
from pathlib import Path
import subprocess

import numpy as np

from fetch import HERE,RAM,SOURCES,hashes

ROOT=next(p for p in HERE.parents if (p/".git").is_dir())
AC=ROOT/"examples/dec01/direct-acoustics"
STUDY=AC/"music-pitch/period-trajectory/pcm-fingerprints"
module=spec_from_file_location("archived_performance_fingerprint",STUDY/"fingerprint.py")
fp=module_from_spec(module)
module.loader.exec_module(fp)
OUT=ROOT/"work/dec02-spectrum/nov19-daily-clock"
PINS={
   "04_17_21":"045b86c8035c15b5c9e5914f007f2e10e5ed289ea3eb04ec89408e92c0624a8c",
   "23_05_37":"d2809939199f94645741fbbc8ea29444b30f5466f56d028bb5ca94078ace970b",
}


def source(clock):
    return RAM/f"kcbs2.2026-11-19.{clock}.m4a"


def read(path):
    return json.loads(path.read_bytes())


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    catalogue=read(RAM/"sources.json")
    known=read(STUDY/"results.json")["references"]
    tracks={}
    for key,path in fp.sources().items():
        codes=fp.fingerprint(path)
        if sha256(codes.tobytes()).hexdigest()!=known[key]["fingerprint_sha256"]:
            raise ValueError(f"Published performance fingerprint changed {key}")
        tracks[key]=codes
    np.savez_compressed(OUT/"tracks.npz",**tracks)
    for name,rec in catalogue.items():
        path=source(name)
        if hashes(path)!=(SOURCES[name][1],PINS[name]) or rec["sha256"]!=PINS[name]:
            raise ValueError("Different daily file")
        duration=float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration",
                     "-of","default=nw=1:nk=1",path],text=True).strip())
        codes=fp.fingerprint(path)
        if abs(len(codes)*fp.clock()["step_seconds"]-duration)>5:
            raise ValueError("Daily fingerprint does not cover the published timeline")
        np.save(OUT/(name+".npy"),codes,allow_pickle=False)
        rec.update(duration_seconds=duration,codes=len(codes),fingerprint_sha256=sha256(codes.tobytes()).hexdigest())
        print("fingerprinted",name,duration,len(codes),flush=True)
    fp.write(OUT/"inputs.json",dict(protocol=fp.digest(HERE/"protocol.md"),prepare=fp.digest(Path(__file__)),
              source_fetch=fp.digest(HERE/"fetch.py"),sources=catalogue,clock=fp.clock(),
              catalogue=fp.digest(STUDY/"results.json"),track_codes=fp.digest(OUT/"tracks.npz")))


if __name__=="__main__":
    main()
