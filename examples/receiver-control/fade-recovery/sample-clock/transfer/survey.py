"""Seal eligible original receiver metadata before estimating any clock slope."""
from hashlib import file_digest
import json
from pathlib import Path
import sys

import soundfile as sf

HERE=Path(__file__).resolve().parent
ROOT=next(p for p in HERE.parents if (p/".git").is_dir())
FIELD=ROOT/"work/dec02-spectrum"
TRANSFER=HERE.parents[1]/"narrow-lines/transfer"
WIDE=HERE.parent/"wide"
AC=ROOT/"examples/dec01/direct-acoustics"
CONTROL=ROOT/"examples/receiver-control"
CLOCK=CONTROL/"programme-listening/original-auditions/clock"


def digest(path):
    with path.open("rb") as f:
        return file_digest(f,"sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def write(path,data):
    with path.open("x") as f:
        json.dump(data,f,indent=2,allow_nan=False)
        f.write("\n")


def sources():
    long=read(CLOCK/"anchors.json")["anchors"]["nov27-1317"]["iq"]
    result={"nov27-131709": (ROOT/long["path"],long["sha256"],"chronology anchor nov27-1317")}
    previous=read(HERE.parent/"results.json")["inputs"]
    for key in ("original-3205","edogawa"):
        report=read(FIELD/"narrow-runtime"/key/"radio/report.json")
        result[key]=(Path(report["source"]),previous[key]["sha256"],"eight-second RF survey; new wide screening")
    inbox=FIELD/"fade-recovery/narrow-lines/transfer/inputs"
    for name,entry in read(TRANSFER/"sources.json").items():
        path=ROOT/entry["path"] if "path" in entry else inbox/name
        result[name]=(path,entry["sha256"],"narrow-line transfer inventory")
    a=read(CONTROL/"nov19-other-captures/receptions.json")
    solar=read(CONTROL/"cs8-entry/whole-nov19.json")[0]
    for tm,path,h in (("170052",FIELD/"nov19-170052/170052.cs8",a["170052"]["source_sha256"]),
                      ("170940",FIELD/"nov19-duet/170940.cs8",a["170940"]["source_sha256"]),
                      ("173139",ROOT/"work/dec01-iq/nov19-level/original.cs8",solar["iq_sha256"])):
        result["nov19-"+tm]=(path,h,"November 19 native 912 kHz receiver receipts")
    return result


def main():
    result={}
    used=set()
    for key,(path,pin,origin) in sources().items():
        if digest(path)!=pin or pin in used:
            raise ValueError(f"Different or duplicate input {key}")
        used.add(pin)
        if path.suffix in (".cf32",".cs8"):
            rate,bpp=(12000,8) if path.suffix==".cf32" else (912000,2)
            frames=path.stat().st_size//bpp
            assert frames*bpp==path.stat().st_size
        else:
            info=sf.info(path)
            rate,frames=info.samplerate,info.frames
            assert info.channels==2
        windows=frames//(16*rate)
        reason="no independent calendar timestamp in inventory" if path.suffix==".cf32" else "fewer than 8 complete windows" if windows<8 else None
        result[key]=dict(path=str(path.relative_to(ROOT)),sha256=pin,provenance=origin,nominal_rate=rate,
                         source_frames=frames,seconds=frames/rate,windows=windows,excluded=reason)
    write(HERE/"inputs.json",dict(protocol=digest(HERE/"protocol.md"),metadata_code=digest(Path(__file__)),
          earlier_wide_protocol=digest(WIDE/"protocol.md"),wide_estimator=digest(WIDE/"measure_wide.py"),
          earlier_estimator=digest(HERE.parent/"measure.py"),calibration=digest(WIDE/"controls.json"),
          sources=result))


if __name__=="__main__":
    main()
