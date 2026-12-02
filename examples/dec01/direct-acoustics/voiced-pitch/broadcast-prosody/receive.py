"""Run the KCBS listener on one IQ and add a sparse, time-aligned speech pitch tone."""
import argparse
from hashlib import file_digest
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
sys.path.insert(0, str(ROOT / "scripts"))
from pitch_audio import native_fields, select_file, render_tone


def digest(path):
    with path.open("rb") as f:
        return file_digest(f,"sha256").hexdigest()


def add_tones(listening, dest):
    manifest = json.loads((listening / "report.json").read_bytes())
    result = dict(iq_sha256=manifest["iq_sha256"], received_sample_pairs=manifest["consumed_sample_pairs"],
                  native_report_sha256=manifest["receiver_report_sha256"], files=[])
    if not manifest["music"]["files"]:
        return result
    radio = listening / manifest["receiver_report"]
    if digest(radio) != result["native_report_sha256"]:
        raise ValueError("Listening and receiver reports refer to different evidence")
    fields = native_fields(radio.parent)
    result["projection_sha256"] = manifest["music"]["projection_sha256"]
    for i,item in enumerate(manifest["music"]["files"], start=1):
        first,pitch,cls,third = select_file(fields,item)
        name = f"speech-pitch-{i:03d}.wav"
        archive = f"speech-pitch-{i:03d}.npz"
        render_tone(dest/name,pitch)
        keep = np.flatnonzero(cls)
        np.savez_compressed(dest/archive, native_word=first+keep, hz=pitch[keep],
                            source_class=cls[keep], generic_third_subframe_hz=third[keep])
        result["files"].append(dict(tone=name, sha256=digest(dest/name), archive=archive,
            archive_sha256=digest(dest/archive), first_native_word=first, timeline_words=len(cls), eligible_words=len(keep),
            voiced_words=int((cls==1).sum()), generic_equal_words=int((cls==2).sum()), generic_single_branch_words=int((cls==3).sum())))
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("iq",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--sample-rate",type=int)
    p.add_argument("--offset-hz",type=float)
    p.add_argument("--dream",type=Path)
    p.add_argument("--graph",type=Path)
    p.add_argument("--released-speech",action="store_true")
    p.add_argument("--recover-fades",action="store_true")
    args = p.parse_args()
    source = args.iq.resolve(strict=True)
    out = args.output.resolve()
    out.mkdir(parents=True,exist_ok=False)
    listening = out/"listening"
    command = [sys.executable,"-B",str(ROOT/"scripts/listen_kcbs_iq.py"),str(source),str(listening)]
    for name in ("sample_rate","offset_hz","dream","graph"):
        v = getattr(args,name)
        if v is not None:
            command.extend(["--"+name.replace("_","-"),str(v)])
    for name in ("recover_fades","released_speech"):
        if getattr(args,name):
            command.append("--"+name.replace("_","-"))
    subprocess.run(command,check=True)
    report = add_tones(listening,out)
    (out/"report.json").write_text(json.dumps(report,indent=2)+"\n")
    for row in report["files"]:
        print(out/row["tone"])


if __name__ == "__main__":
    main()
