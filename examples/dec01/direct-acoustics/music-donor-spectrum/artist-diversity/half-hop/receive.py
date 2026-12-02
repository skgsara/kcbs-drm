"""Render the frozen overlapping-grid music estimate using one broadcast IQ file."""
import argparse
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import half_hop_runtime as runtime
from receive_drm_iq import receive as native_receive


def run(a):
    output = a.output.resolve()
    iq = a.iq.resolve(strict=True)
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=output.parent,prefix=".half-hop-") as tmp:
        stage = Path(tmp)/"reception"
        stage.mkdir()
        radio = native_receive(iq,stage/"radio",a.dream,runtime.artist.ROOT/"work/evs_gcc_independent/EVS_dec",
                         diversity=a.diversity,reacquire=a.reacquire,sample_rate=a.sample_rate,offset_hz=a.offset_hz)
        result = runtime.render_received(stage/"radio",stage/"music")
        result.update(iq_sha256=runtime.artist.digest(iq),consumed_sample_pairs=radio["consumed_sample_pairs"],
                      radio_report_sha256=runtime.artist.digest(stage/"radio/report.json"),music_directory="music")
        (stage/"report.json").write_text(json.dumps(result,indent=2)+"\n")
        stage.rename(output)
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("iq",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--dream",type=Path,default=os.getenv("KCBS_DREAM"))
    parser.add_argument("--sample-rate",type=int)
    parser.add_argument("--offset-hz",type=float,default=0.)
    parser.add_argument("--diversity",action="store_true")
    parser.add_argument("--reacquire",action="store_true")
    run(parser.parse_args())
