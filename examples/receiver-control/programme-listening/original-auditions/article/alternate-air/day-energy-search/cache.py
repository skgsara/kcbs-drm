"""Stream the authenticated whole day into a 16 MB float32 20 ms energy table."""
from hashlib import file_digest, sha256
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
from scipy.signal import butter,sosfiltfilt

HERE=Path(__file__).resolve().parent
ROOT=next(x for x in HERE.parents if (x/"scripts/listen_kcbs_iq.py").exists())
WORK=ROOT/"work/dec02-spectrum"
ARCHIVE=WORK/"original-nov15-reference/kcbs2.2026-11-15.04_15_01.complete.m4a"
PIN="53ca50936ea5d5d3bdae71e2600a88840f8a285573a4b1d25076f8879e3f96f4"
RATE=12000
WORD=240
SECONDS=81754.24
FILTER=butter(5,(200,3000),btype="bandpass",fs=RATE,output="sos")

def digest(p):
    with p.open("rb") as f:
        return file_digest(f,"sha256").hexdigest()

def build(path):
    assert digest(ARCHIVE)==PIN
    total=round(SECONDS*RATE)
    table=np.lib.format.open_memmap(path,mode="w+",dtype="<f4",shape=(total//WORD,))
    cmd=["ffmpeg","-nostdin","-v","error","-i",ARCHIVE,"-map","0:a:0","-ac","1","-ar",str(RATE),"-f","f64le","-"]
    chunk=120*RATE
    guard=2*RATE
    with subprocess.Popen(cmd,stdout=subprocess.PIPE) as proc:
        def read():
            return np.frombuffer(proc.stdout.read(8*chunk),"<f8")
        current,following=read(),read()
        previous=np.empty(0)
        samples=0
        checks={}
        while len(current):
            full=np.concatenate((previous,current,following[:guard]))
            filtered=sosfiltfilt(FILTER,full)[len(previous):len(previous)+len(current)]
            n=len(current)//WORD
            out=10*np.log10(np.maximum(np.mean(filtered[:n*WORD].reshape(n,WORD)**2,axis=1),1e-22))
            table[samples//WORD:samples//WORD+n]=out
            if samples%(6000*RATE)==0:
                print("Completed archive seconds",samples//RATE,flush=True)
            samples+=len(current)
            previous,current,following=current[-guard:],following,read()
        assert proc.wait()==0 and samples==total
    table.flush()
    del table
    pin=digest(path)
    result=dict(script=digest(Path(__file__)),protocol=digest(HERE/"protocol.md"),archive=PIN,source_seconds=SECONDS,
                samples=total,words=total//WORD,cache_bytes=path.stat().st_size,cache_sha256=pin,
                word_rate_hz=50,band_hz=[200,3000],chunk_s=120,guard_s=2)
    (HERE/"cache.json").write_text(json.dumps(result,indent=2)+"\n")
    print(pin)

if __name__=="__main__":
    build(Path(sys.argv[1]))
