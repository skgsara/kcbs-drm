"""Read the independently fixed archive window and seal two open Korean outputs."""
from hashlib import sha256
from pathlib import Path
import subprocess
import sys

import numpy as np
from scipy.signal import resample_poly

HERE = Path(__file__).resolve().parent
ARTICLE = HERE.parents[1]
sys.path.insert(0, str(ARTICLE/"readback"))
from recognize_article import AUDITIONS, ROOT, SIGNED_WAV, previous, source_identity

PIN = "50240660e450fc3fcf9dce4db528e70e6ad16fa2483d7e161c6ca76e3e9f63a9"
EXTERNAL = "63f5081164ca41b5f80675d54865dc399bcb2e869a12e2c59556ddf2262e72e4"
IQ_SEAL = "f98aa10305fc9b5afb99a5ed7aa46f423cc9bbd836e00830fb15150483fbc3fb"
ARCHIVE = previous.FIELD/"original-nov15-reference/kcbs2.2026-11-15.04_15_01.complete.m4a"
ARCHIVE_SHA = "53ca50936ea5d5d3bdae71e2600a88840f8a285573a4b1d25076f8879e3f96f4"
NATIVE_START = 169.16
ARCHIVE_START = 31545.70
RATE = 32000
DURATION = 18
OTHER_HOUR = 7*3600


def check():
    previous.checked(HERE/"protocol.md", PIN)
    previous.checked(ARCHIVE, ARCHIVE_SHA)
    clock = previous.read(previous.checked(ARTICLE/"reference-clock/edit-clocks/alternate.json", EXTERNAL))
    assert clock["origin"]+60 == ARCHIVE_START and all(clock["held"][k]["passes"] for k in ("60-70","70-80"))
    iq = previous.read(previous.checked(ARTICLE/"readback/iq.json", IQ_SEAL))
    path, identity = source_identity("iq",None,None)
    assert iq["received_ranges"] == identity["received_ranges"] and iq["source"] == SIGNED_WAV
    previous.checked(previous.FIELD/"original-nov15-reference/article-readback/iq.json",iq["raw_sha256"])
    return iq,path


def archive(start, length):
    command = ["ffmpeg","-v","error","-ss",format(start,".2f"),"-i",str(ARCHIVE),
               "-map","0:a:0","-t",str(length),"-ac","1","-ar",str(RATE),"-f","f64le","-"]
    data = np.frombuffer(subprocess.check_output(command),"<f8")
    assert data.shape==(length*RATE,) and np.isfinite(data).all()
    return data


def main():
    iq,_ = check()
    decode,pins = previous.models()
    assert iq["models"] == pins and iq["reader_code"] == previous.digest(Path(previous.__file__))
    rows = {}
    for name,offset in (("matched",0),("other_hour",OTHER_HOUR)):
        x = archive(ARCHIVE_START+offset, DURATION)
        wave = resample_poly(x,1,2)
        gain = min(.1/max(1e-12,np.sqrt(np.mean(wave**2))),.95/max(1e-12,np.max(abs(wave))))
        pcm = np.rint(32768*gain*wave).astype("<i2")
        rows[name] = dict(archive_start_s=ARCHIVE_START+offset, samples=len(pcm),
                          float64_mono_32k=sha256(x.tobytes()).hexdigest(),
                          normalized_s16_16k=sha256(pcm.tobytes()).hexdigest(),tokens=decode(pcm))
    previous.save(HERE/"clean-hypotheses.json",dict(protocol=PIN,archive=ARCHIVE_SHA,external_clock=EXTERNAL,
                  signed_iq_word_seal=IQ_SEAL,signed_iq_wav=SIGNED_WAV,code=previous.digest(Path(__file__)),
                  models=pins,arms=rows))


if __name__=="__main__":
    main()
