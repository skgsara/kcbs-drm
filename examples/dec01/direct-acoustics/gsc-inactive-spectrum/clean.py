"""Reproduce the complete native signed pulse archive from one CF32 in a clean stage."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
sys.path.insert(0,str(ROOT/"examples/receiver-control/programme-listening"))
import standalone as distribution

IQ="0972ce82793b2559d6c21299f555b4db0776f7b8e349da3e6dabf1426537a7a0"
ARCHIVE="d2cd436dba7c30abfbb395dd27caebebf6a37b37f3ac472d80cca2f1b4300a8e"


def run(stage,iq,dream):
    staging=distribution.staging
    staging.IQ_SHA=IQ
    env,info=staging.stage_runtime(stage, iq, dream,
            manifest=ROOT/"examples/receiver-control/estimated-music/runtime-files.json")
    (stage/"input.wav").rename(stage/"input.cf32")
    signals=sorted(p.name for p in stage.rglob("*") if p.is_file() and p.suffix in distribution.SIGNALS)
    if signals!=["input.cf32"]:
        raise ValueError("Unexpected signal file")
    guard=stage/"guard";guard.mkdir()
    (guard/"sitecustomize.py").write_text(distribution.GUARD)
    env.update(PYTHONPATH=str(guard),KCBS_EXCLUDED_CHECKOUT=str(ROOT),KCBS_ENTRYPOINTS=str(stage/"entries"),HOME=str(stage))
    probe="import os\ntry: open(os.path.join(os.environ['KCBS_EXCLUDED_CHECKOUT'],'README.md'))\nexcept PermissionError: pass\nelse: raise RuntimeError('absent read guard')"
    subprocess.run([sys.executable,"-B","-c",probe],env=env,cwd=stage,check=True)
    cmd=["scripts/receive_drm_iq.py","input.cf32","rx","--sample-rate","12000","--dream","build/dream-src/dream"]
    proc=subprocess.run([sys.executable,"-B",*cmd],env=env,cwd=stage,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    if proc.returncode:
        raise RuntimeError(proc.stdout[-2500:])
    result=json.loads((stage/"rx/report.json").read_bytes())
    if result["consumed_sample_pairs"]!=3600000 or result["audio"]["supplied_words"]!=0:
        raise ValueError("Changed broadcast identity/consumed extent")
    native=stage/"rx"/result["direct_gsc_inactive_pulses"]["file"]
    if staging.digest(native)!=ARCHIVE:
        raise ValueError("Native pulse or gain bounds changed")
    with np.load(native,allow_pickle=False) as z:
        freq=z["center_hz"]; population=z["final_core_bound_mask"]
        if len(freq)!=3326 or population.sum()!=615 or np.any(~np.isin(z["pulse"],[-1,1])):
            raise ValueError("Invalid sparse core signs or coverage")
        levels=z["difference_bounds"]
        if np.any(levels[:,1]<levels[:,0]) or not np.isfinite(levels).all():
            raise ValueError("Invalid sorted signed bounds")
    return dict(**info,iso_source=IQ, sole_signals=signals,signals_at_runtime=len(signals),complex_pairs=3600000,
        archive=ARCHIVE,projection_sha256=staging.digest(stage/"rx"/result["direct_slots"]["file"]),signed_pulses=3326,
        difference_intervals=len(levels),complete_mixed_core_intervals=615,checkout_read_guard=True,command=cmd,
        verifier=staging.digest(Path(__file__)))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("iq",type=Path);p.add_argument("dream",type=Path);p.add_argument("receipt",type=Path)
    a=p.parse_args()
    with TemporaryDirectory(prefix="kcbs-inactive-") as t:
        result=run(Path(t),a.iq,a.dream)
    with a.receipt.open("x") as f:
        json.dump(result,f,indent=2);f.write("\n")
