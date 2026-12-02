"""Compare already frozen full broadcast playback with previously timed AM intervals."""
import argparse
from hashlib import file_digest
import json
from pathlib import Path
import sys

import numpy as np
import soundfile as sf
from threadpoolctl import threadpool_limits


HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"extended"))
from check_pcm import waveform_quality

def digest(p):
    with p.open("rb") as f:
        return file_digest(f,"sha256").hexdigest()


def score(directory, am_path):
    frozen=directory/"frozen.json"
    manifest=json.loads(frozen.read_bytes())
    if manifest["protocol_sha256"]!=digest(HERE/"protocol.md") or manifest["samples"]!=9497600:
        raise ValueError("Unregistered receiver output")
    waves={}
    for name in ("baseline","mse","waveform"):
        pin=manifest["arms"][name]
        path=directory/pin["file"]
        if digest(path)!=pin["sha256"] or sf.info(path).subtype!="PCM_16":
            raise ValueError("Saved playback differs from freeze")
        waves[name],rate=sf.read(path,dtype="int16")
        if rate!=32000 or waves[name].shape!=(manifest["samples"],):
            raise ValueError("Different production playback grid")
    if digest(am_path)!="c9215072c875deea703b21b0ea4a9072ccbb3ec09ab720e87a7fda404207049a":
        raise ValueError("Different 6100 kHz reference")
    reference,rate=sf.read(am_path)
    if rate!=12000 or reference.ndim!=1:
        raise ValueError("Expected the registered 12 kHz AM programme")
    origin=manifest["first_slot"]
    rows=[]
    for a,b in ((57,76),(95,114),(57,75)):
        scores={}
        for arm,signal in waves.items():
            clip=signal[a*32000:b*32000]
            scores[arm]=waveform_quality(clip,reference,origin+a*50,origin,-326)
        gains={arm:scores["waveform"]["fixed"]-scores[arm]["fixed"] for arm in ("baseline","mse")}
        rows.append(dict(seconds=[a,b],primary=b-a==19,arms=scores,waveform_minus_control=gains,
                         waveform_reaches_060=scores["waveform"]["fixed"]>=.60))
    # Confirm ordinary scoring of the reused baseline against its previous two published intervals.
    old_path=HERE.parent/"donor-duration/result.json"
    old=json.loads(old_path.read_bytes())["rows"]
    for row in rows[:2]:
        earlier=old[str(row["seconds"][0])]["arms"]["candidate"]
        for key in ("fixed","shifted"):
            if abs(row["arms"]["baseline"][key]-earlier[key])>1e-12:
                raise ValueError("Baseline eSTOI differs from the registered prior source")
    return dict(freeze_sha256=digest(frozen),protocol_sha256=manifest["protocol_sha256"],scorer_sha256=digest(Path(__file__)),
                waveform_scorer_sha256=digest(HERE.parent/"extended/check_pcm.py"),source_iq_sha256=manifest["source_iq_sha256"],
                reference_am_sha256=digest(am_path),am_minus_drm_seconds=-5.26-326/12800,
                primary_seconds=38,overlapping_secondary_seconds=18,full_capture=manifest,
                windows=rows,consistent_primary_gain=all(min(r["waveform_minus_control"].values())>0 for r in rows[:2]))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("frozen",type=Path)
    p.add_argument("am",type=Path)
    p.add_argument("output",type=Path)
    args=p.parse_args()
    with threadpool_limits(limits=1):
        results=score(args.frozen,args.am)
    with args.output.open("x") as out:
        json.dump(results,out,indent=2,allow_nan=False)
        out.write("\n")
