"""Repeat all nine actual transfer RF surveys with the production measurement code."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import json

import numpy as np
import soundfile as sf

import controls as c

sys.path.insert(0,str(c.HERE.parent/"transfer"))
from measure_transfer import raw_chunks


def main():
    root=c.HERE.parent/"transfer"
    reg=json.loads((root/"inputs.json").read_bytes())
    srcs=reg["sources"]
    old=json.loads((root/"results.json").read_bytes())
    assert len(old["results"])==9 and old["registration"]==c.sha(root/"inputs.json")
    expected=json.loads((c.HERE/"results.json").read_bytes())["screens"]["independent_transfer"]
    results={}
    with TemporaryDirectory(dir="/dev/shm",prefix="kcbs-nine-pilot-") as td:
        for name,ref in old["results"].items():
            row=srcs[name]; original=c.ROOT/row["path"]
            assert c.sha(original)==row["sha256"] and not row["excluded"]
            path=original
            if path.suffix==".cs8":
                # Store the unquantized, nominally channelized signed-byte capture in a file readable by libsndfile.
                path=Path(td)/"nominal-cs8.wav"
                with sf.SoundFile(path,"w",12000,2,subtype="DOUBLE") as f:
                    for s in raw_chunks(original,row["nominal_rate"]):
                        f.write(np.column_stack((s.real,s.imag)))
            final=c.production.survey(path)
            check=c.check_implementation(expected[name]["decision"],final)
            assert final["windows"]==row["windows"]
            assert final["guard_support"]==ref["guard_support"]
            assert final["mode"]==ref["mode"] or (final["mode"] is None and ref["guard_support"]==0)
            max_error=0.
            for half in ref["pilot_pairs"]:
                for pair,t in ref["pilot_pairs"][half].items():
                    now=final["pilot_pairs"][half][pair]
                    assert now["n"]==t["n"] and (now["median"] is None)==(t["median"] is None)
                    if now["median"] is not None:
                        max_error=max(max_error,abs(t["median"]-now["median"]))
            assert max_error<1e-8
            results[name]=dict(sha256=row["sha256"],source_rate=row["nominal_rate"],windows=final["windows"],
                prepared="registered 16s CS8 nominal 12 kHz complex128 written losslessly as double WAV" if path!=original else "original stereo RF container",
                maximum_pair_median_difference_ppm=max_error,all_six_pair_counts_agree=True,
                pilot_spacing_gates=final["pilot_spacing_gates"],production=check)
            if path!=original:path.unlink()
            print(name,check["qualification"],max_error,flush=True)
    report=dict(code=c.sha(Path(__file__)),research_receipt=c.sha(root/"results.json"),
                controls=c.sha(c.HERE/"results.json"),production=c.sha(Path(c.production.__file__)),sources=results)
    (c.HERE/"transfer-replay.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":main()
