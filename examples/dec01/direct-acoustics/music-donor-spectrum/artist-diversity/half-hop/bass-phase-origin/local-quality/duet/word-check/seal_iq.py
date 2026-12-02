"""Freeze time-stamped prompt-free Korean recognition on the radio-only excerpt."""
from hashlib import file_digest, sha256
import json
from pathlib import Path
import sys

import soundfile as sf

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p/".git").is_dir())
READERS = ROOT/"examples/dec01/direct-acoustics/voiced-pitch/broadcast-prosody/bundled-harmonics/readback"
sys.path.insert(0,str(READERS))
from decode import models, without_phase


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream,"sha256").hexdigest()


def save(path, data):
    if path.exists():
        assert json.loads(path.read_bytes()) == data
    else:
        path.write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+"\n")


def main():
    source=HERE.parent/"longing-iq-40s.flac"
    signed,rate=sf.read(source,dtype="int16")
    assert rate==32000 and signed.shape==(1280000,)
    pcm=sha256(signed.astype("<i2",copy=False)).hexdigest()
    assert pcm=="af04a87bb8dca44a4a8b6c7f05ec2544e2eaa5c382dedef32527ebda11d26425"
    recognize,pins=models()
    signal=signed.astype(float)/32768
    rows={arm:recognize(wave) for arm,wave in (("received",signal),("phase_scramble",without_phase(signal,20)))}
    save(HERE/"iq-hypotheses.json",dict(protocol=digest(HERE/"protocol.md"),code=digest(Path(__file__)),
        reader=digest(READERS/"decode.py"),models=pins,file_sha256=digest(source),signed_pcm_sha256=pcm,arms=rows))


if __name__=="__main__":
    main()
