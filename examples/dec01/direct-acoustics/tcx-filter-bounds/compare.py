"""Compare already frozen intervals with independent stock observers at original coordinates."""
import argparse
import json
from pathlib import Path
import numpy as np

from bounds import HERE,REGISTRATION,digest
from observe import BEGIN


def compare(physical,stock,out):
    meta=json.loads((physical/"physical.json").read_bytes())
    if meta["protocol_sha256"]!=REGISTRATION:
        raise ValueError("different physical estimand")
    result={}
    for name in ("authored","nov27-3205","nov27-6140"):
        control="authored" if name=="authored" else "historical"
        radio=physical/(name+".npz")
        ref=stock/control/"stock.npz"
        if digest(radio)!=meta["results"][name]["archive_sha256"]:
            raise ValueError("frozen evidence differs")
        with np.load(radio,allow_pickle=False) as z, np.load(ref,allow_pickle=False) as sr:
            coord=sr["frames"] if control=="authored" else BEGIN+(sr["frames"]-260)
            if not np.array_equal(z["coords"],coord):
                raise ValueError("stock window or coordinate mismatch")
            result[name]=dict(observations_sha256=digest(radio),stock_trace_sha256=digest(ref))
            for arm,tag in (("residual","residual_hz"),("endpoint","endpoint_hz")):
                box=z[arm]; value=sr[tag]
                finite=np.isfinite(box).all(axis=(1,2))
                low,high=box[finite,0],box[finite,1]
                v=value[finite]
                misses=int(((v<low)|(v>high)).sum())
                if misses:
                    raise ValueError(f"{name}: {misses} stock coordinates outside {arm} bounds")
                result[name][arm]=dict(frames_checked=int(finite.sum()),coordinates_checked=int(v.size),
                     outside=misses, median_width_hz=float(np.median(high-low)),
                     median_absolute_midpoint_error_hz=float(np.median(np.abs(v-(low+high)/2))))
    report=dict(authored_stock=json.loads((stock/"authored/receipt.json").read_bytes()),
                comparison_only_historical_stock=json.loads((stock/"historical/receipt.json").read_bytes()),matches=result,
                sha256={p:digest(HERE/p) for p in ("protocol.md","bounds.py","tables.c","observe.py","stock.py","compare.py","acoustic.py","test_bounds.py")})
    with out.open("x") as f:
        json.dump(report,f,indent=2,allow_nan=False);f.write("\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("physical","stock","out"):p.add_argument(k,type=Path)
    a=p.parse_args(); compare(a.physical,a.stock,a.out)
