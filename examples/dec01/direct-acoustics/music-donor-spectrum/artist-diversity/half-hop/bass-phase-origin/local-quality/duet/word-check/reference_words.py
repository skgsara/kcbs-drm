"""Recognize the two established reference copies after checking the IQ-only seal."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy.signal import resample_poly
import soundfile as sf

from seal_iq import HERE, READERS, digest, models, save

STATION = HERE.parent / "station-playout"
sys.path.insert(0, str(STATION))
from register import ERASURE, FIELD, RATE, register

IQ = "53f156d2a77fba9e41ebd4be0540fcb54847f9b92628af0fea9d494ce7ee5df7"
CLOCK = "80a2d387fbe803a062b248159320a07e6ed188da7fde6d12be61119116b6a652"


def main():
    iq_path = HERE / "iq-hypotheses.json"
    assert digest(iq_path) == IQ
    sealed = json.loads(iq_path.read_bytes())
    assert sealed["protocol"] == digest(HERE / "protocol.md")
    assert sealed["code"] == digest(HERE / "seal_iq.py")
    assert sealed["reader"] == digest(READERS / "decode.py")
    clock_path = STATION / "registration.json"
    assert digest(clock_path) == CLOCK
    expected = json.loads(clock_path.read_bytes())
    assert expected["source_code"] == digest(STATION / "register.py")
    with TemporaryDirectory() as tmp:
        clock, station = register(Path(tmp))
    assert clock["confirmed"] and clock["station_master_pcm_sha256"] == expected["station_master_pcm_sha256"]
    assert clock["source"] == expected["source"]
    master_source = FIELD / "nov19-received-period/reference/170940-audio.wav"
    erasure = json.loads(ERASURE.read_bytes())
    assert digest(master_source) == clock["studio"] == erasure["reference_sha256"]
    samples, rate = sf.read(master_source, frames=52*48000, always_2d=True)
    assert samples.shape == (52*48000, 2) and rate == 48000
    mono = resample_poly(samples.mean(1), 2, 3)
    studio = np.rint(mono * 32768 * erasure["common_gain"])
    assert abs(studio).max() <= 32767
    start = json.loads((HERE.parent / "results.json").read_bytes())["stock"]["first_sample"]
    assert start == round(3.96 * RATE)
    span = slice(start, start + 40*RATE)
    recognize, pins = models()
    assert pins == sealed["models"]
    rows = {}
    for key, signal in (("studio", studio), ("station", station)):
        clip = signal[span].astype("<i2")
        assert clip.shape == (40*RATE,)
        from hashlib import sha256
        rows[key] = dict(signed_pcm_sha256=sha256(clip.tobytes()).hexdigest(),
                         **recognize(clip.astype(float) / 32768))
    save(HERE / "reference-hypotheses.json",
         dict(sealed_iq=IQ, reference_clock=CLOCK, code=digest(Path(__file__)), models=pins,
              studio_source_sha256=clock["studio"], station_master_sha256=clock["station_master_pcm_sha256"],
              performance_sample_range=[span.start, span.stop], rate=RATE, arms=rows))


if __name__ == "__main__":
    main()
