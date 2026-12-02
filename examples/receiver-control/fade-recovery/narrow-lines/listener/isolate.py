"""Reproduce an opt-in listening delivery with one broadcast IQ and a private runtime."""
import argparse
from importlib.util import module_from_spec,spec_from_file_location
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
PUBLIC = ROOT/"examples/receiver-control/programme-listening"
spec=spec_from_file_location("listening_stage",PUBLIC/"standalone.py")
package=module_from_spec(spec)
spec.loader.exec_module(package)
SOURCE="3a557ddb03d27afe1981d437012ee74ac3e04b1d548b532766aaa5f0879b0ed8"


def run(stage,original,dream):
    pack=package.staging
    pack.IQ_SHA=SOURCE
    env,receipt=pack.stage_runtime(stage,original,dream,manifest=PUBLIC/"runtime-files.json")
    graph=stage/package.GRAPH
    if not graph.exists():
        shutil.copyfile(ROOT/package.GRAPH,graph)
    assert pack.digest(graph)==package.GRAPH_SHA
    site=stage/"packages"
    site.mkdir()
    package.packages(site)
    signals=sorted(str(p.relative_to(stage)) for p in stage.rglob("*") if p.is_file() and p.suffix.lower() in package.SIGNALS)
    assert signals==["input.wav"]
    (site/"sitecustomize.py").write_text(package.GUARD)
    entries=stage/"entrypoints"
    env.update(PYTHONPATH=str(site),KCBS_EXCLUDED_CHECKOUT=str(ROOT),KCBS_ENTRYPOINTS=str(entries),HOME=str(stage))
    guard="import os\ntry: open(os.path.join(os.environ['KCBS_EXCLUDED_CHECKOUT'],'README.md'))\nexcept PermissionError: pass\nelse: raise RuntimeError('original tree visible')"
    subprocess.run([sys.executable,"-B","-c",guard],env=env,cwd=stage,check=True)
    with (stage/"listen.log").open("w") as log:
        proc=subprocess.run([sys.executable,"-B","scripts/listen_kcbs_iq.py","input.wav","result","--recover-narrow-lines"],
                            env=env,cwd=stage,stdout=log,stderr=subprocess.STDOUT)
    if proc.returncode:
        raise RuntimeError((stage/"listen.log").read_text()[-4500:])
    out=stage/"result"
    doc=json.loads((out/"report.json").read_bytes())
    radio=json.loads((out/"radio/report.json").read_bytes())["diversity"]
    assert doc["iq_sha256"]==SOURCE and doc["verified_audio_words"]==0 and doc["speech"]["received_slots"]==4478
    narrow=radio["fade_recovery"]["narrow_lines"]
    assert narrow["status"]=="combined" and radio["crc_valid_assigned_units"]==208 and radio["unique_complete_counters"]==54
    calls=entries.read_text().splitlines()
    assert calls.count("listen_kcbs_iq.py")==calls.count("receive_drm_iq.py")==1
    hashes={k:pack.digest(out/doc[k]["files"][0]["file"]) for k in ("music","speech")}
    return dict(**receipt,code=pack.digest(Path(__file__)),input=SOURCE,only_signals=signals,fixed_graph=package.GRAPH_SHA,
                output_sha256=hashes,projection=doc["speech"]["projection_sha256"],samples=doc["consumed_sample_pairs"],
                words=4478,complete_units=208,complete_groups=54,verified_evs_words=0,filtered_iq=narrow["filtered_sha256"],
                excluded_original_checkout=True,entrypoints=calls)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("iq","dream","receipt"):
        p.add_argument(key,type=Path)
    args=p.parse_args()
    with TemporaryDirectory(prefix="kcbs-lines-") as d:
        result=run(Path(d),args.iq,args.dream)
    args.receipt.write_text(json.dumps(result,indent=2)+"\n")
