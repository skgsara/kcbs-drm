"""Apply the unchanged wide RF clock gates on each metadata-eligible recording."""
import argparse
from math import gcd
from pathlib import Path
import sys

import numpy as np
from scipy.signal import resample_poly

from survey import HERE, ROOT, WIDE, digest, read, write

sys.path.insert(0,str(WIDE))
from measure_wide import analyze, captured


def raw_chunks(path, rate):
    count=rate*16
    divisor=gcd(rate,12000)
    with path.open("rb") as f:
        for _ in range(path.stat().st_size//(count*2)):
            block=np.fromfile(f,dtype=np.int8,count=count*2).reshape(-1,2)
            signal=np.empty(len(block),dtype=np.complex128)
            signal.real=block[:,0]/128.
            signal.imag=block[:,1]/128.
            yield resample_poly(signal,12000//divisor,rate//divisor)


def main():
    registration=read(HERE/"inputs.json")
    for key,src in (("protocol",HERE/"protocol.md"),("wide_estimator",WIDE/"measure_wide.py"),
                    ("earlier_estimator",HERE.parent/"measure.py"),("calibration",WIDE/"controls.json"),
                    ("earlier_wide_protocol",WIDE/"protocol.md")):
        if digest(src)!=registration[key]:
            raise ValueError(f"Changed protocol or estimate implementation: {src.name}")
    results={}
    for name,row in registration["sources"].items():
        if row["excluded"]:
            continue
        path=ROOT/row["path"]
        if digest(path)!=row["sha256"]:
            raise ValueError(f"Changed RF input {name}")
        chunks=raw_chunks(path,row["nominal_rate"]) if path.suffix==".cs8" else captured(path)
        result=analyze(chunks)
        if len(result.pop("guard_observations"))!=8*row["windows"] or len(result.pop("raw_pilot_offsets_hz"))!=row["windows"]:
            raise ValueError("Incomplete RF scan")
        results[name]=result
        print(name,result["qualified"],result["guard"]["early"]["ppm"],result["guard"]["late"]["ppm"],
              {k:v for k,v in result["gates"].items() if not v},flush=True)
    positive={n:r["guard"]["early"]["ppm"] for n,r in results.items() if r["qualified"]}
    write(HERE/"results.json",dict(registration=digest(HERE/"inputs.json"),code=digest(Path(__file__)),
          qualified_early_guard_ppm=positive,examined=len(results),results=results))


if __name__=="__main__":
    main()
