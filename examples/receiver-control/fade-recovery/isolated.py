"""Reproduce an entire pilot-centered listening result in a single-source distribution."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"programme-listening"))
import standalone as packaging
from verify import check_wav

SOURCE="39d8c862b82af3797531f4df53c374c220f89e6d95e8c1746000c445633959f0"


def check(stage,iq,dream,reference):
    stage_code=packaging.staging
    if stage_code.digest(iq)!=SOURCE:
        raise ValueError("Expected original November 15 3205 kHz IQ")
    stage_code.IQ_SHA=SOURCE
    manifest=packaging.HERE/"runtime-files.json"
    env,setup=stage_code.stage_runtime(stage,iq,dream,manifest=manifest)
    graph=stage/packaging.GRAPH
    shutil.copyfile(packaging.ROOT/packaging.GRAPH,graph)
    if stage_code.digest(graph)!=packaging.GRAPH_SHA:
        raise ValueError("Unknown acoustic graph")
    site=stage/"packages"
    site.mkdir()
    packaging.packages(site)
    signals=sorted(str(p.relative_to(stage)) for p in stage.rglob("*") if p.is_file() and p.suffix.lower() in packaging.SIGNALS)
    if signals!=["input.wav"]:
        raise ValueError("Unexpected calibration signal or second programme")
    (site/"sitecustomize.py").write_text(packaging.GUARD)
    trace=stage/"entrypoints.txt"
    env.update(PYTHONPATH=str(site),KCBS_EXCLUDED_CHECKOUT=str(packaging.ROOT),KCBS_ENTRYPOINTS=str(trace),HOME=str(stage))
    probe="import os\ntry: open(os.path.join(os.environ['KCBS_EXCLUDED_CHECKOUT'],'README.md'))\nexcept PermissionError: pass\nelse: raise RuntimeError('missing source guard')"
    subprocess.run([sys.executable,"-B","-c",probe],env=env,cwd=stage,check=True)
    args=["scripts/listen_kcbs_iq.py","input.wav","output","--contextual-speech","--prior-music","--recover-fades","--dream","build/dream-src/dream"]
    proc=subprocess.run([sys.executable,"-B",*args],env=env,cwd=stage,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    if proc.returncode:
        raise RuntimeError(proc.stdout[-3000:])
    entries=trace.read_text().splitlines()
    if [entries.count(p) for p in ("listen_kcbs_iq.py","receive_drm_iq.py")]!=[1,1]:
        raise ValueError("Wrong receiver invocation count")
    product=stage/"output"
    output=json.loads((product/"report.json").read_bytes())
    other=json.loads((reference/"report.json").read_bytes())
    same=["iq_sha256","verified_audio_words","consumed_sample_pairs","sample_rate_hz","receiver_status"]
    if any(output[key]!=other[key] for key in same) or output["iq_sha256"]!=SOURCE or output["verified_audio_words"]:
        raise ValueError("Independent receiver input identity changed")
    native=json.loads((product/"radio/report.json").read_bytes())
    center=native["diversity"]["fade_recovery"]
    if center["status"]!="combined" or len(center["passes"])!=2:
        raise ValueError("Missing checked pilot-centered reception")
    wavs={}
    for arm in ("speech","music"):
        row=output[arm]
        if row["received_slots"]!=8368 or other[arm]["projection_sha256"]!=row["projection_sha256"]:
            raise ValueError("Mismatch with independently received direct words")
        waves=[]
        for actual,expected in zip(row["files"],other[arm]["files"],strict=True):
            if actual["sha256"]!=expected["sha256"] or actual["received_ranges"]!=expected["received_ranges"]:
                raise ValueError("Signed listening file differs from independent full receiver")
            waves.append(check_wav(product/actual["file"],actual))
        wavs[arm]=waves
    return dict(**setup,protocol_input=SOURCE,consumed_pairs=output["consumed_sample_pairs"],sole_signals=signals,
        graph=packaging.GRAPH_SHA,entrypoints={"listen":1,"receive":1},checked_pilot_passes=len(center["passes"]),
        centered_iq=center["centered_iq_sha256"],projection=output["music"]["projection_sha256"],estimated_words=8368,
        verified_complete_evs_words=0,compared_listening_report=stage_code.digest(reference/"report.json"),
        signed_wavs=wavs,checkout_read_guard=True,verifier=stage_code.digest(Path(__file__)))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("iq",type=Path);p.add_argument("dream",type=Path)
    p.add_argument("reference",type=Path);p.add_argument("receipt",type=Path)
    args=p.parse_args()
    with TemporaryDirectory(prefix="kcbs-checked-fades-") as tmp:
        result=check(Path(tmp),args.iq,args.dream,args.reference)
    with args.receipt.open("x") as out:
        json.dump(result,out,indent=2)
        out.write("\n")
