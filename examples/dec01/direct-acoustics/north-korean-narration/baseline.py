"""Run the same protected IQ feature-to-waveform chain on every northern programme."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

from fetch import HERE, SOURCES, WORK

ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
import listen_kcbs_iq as listen
from estimate_kcbs_speech import digest, observed


def one(name, speech, state, registry):
    d = WORK / "prepared" / name
    folder = WORK / "baseline" / name
    folder.mkdir(parents=True, exist_ok=False)
    assert digest(d / "trimmed.npz") == registry["sources"][name]["trimmed_sha256"]
    subprocess.run([sys.executable, "-B", ROOT / "scripts/estimate_kcbs_speech.py", d / "trimmed.npz",
                    folder / "released", "--waveform-speech"], stdout=subprocess.DEVNULL, check=True)
    receipt = json.loads((folder / "released/report.json").read_bytes())
    row, = receipt["files"]
    assert row["received_ranges"] == [[0, 4800]]
    path = folder / "released" / row["file"]
    rate, pcm = wavfile.read(path)
    assert rate == 32000 and digest(path) == row["sha256"]
    result = speech.equalize_range(pcm, *state)
    wavfile.write(folder / "protected.wav", 32000, result)
    print(name, flush=True)
    return name, dict(wav_sha256=digest(folder / "protected.wav"), released_sha256=row["sha256"],
                      projection_sha256=receipt["projection_sha256"])


def broadcast():
    """Import the authenticated full-range CF32-only forecast and its exact direct feature grid."""
    rdir = WORK.parent / "programme-listening/expanded/cf32"
    report = json.loads((rdir / "report.json").read_bytes())
    row, = report["speech"]["files"]
    assert report["iq_sha256"] == "0972ce82793b2559d6c21299f555b4db0776f7b8e349da3e6dabf1426537a7a0"
    pin = "43adb26e8f772e5fa78a66c8d050a097be3bde2dce1298e2aebf9a0e8de04bf9"
    assert row["sha256"] == pin and digest(rdir / row["file"]) == pin and row["received_ranges"] == [[0, 14840]]
    radio = json.loads((rdir / report["receiver_report"]).read_bytes())
    projection = rdir / "radio" / radio["direct_slots"]["file"]
    assert digest(projection) == report["speech"]["projection_sha256"]
    coords, words = observed(projection)
    assert len(words) == 14840 and (np.diff(coords) == 1).all()
    return rdir / row["file"], words, dict(iq_sha256=report["iq_sha256"], protected_wav_sha256=pin,
                                          projection_sha256=digest(projection), first_native_word=int(coords[0]))


if __name__ == "__main__":
    registry = json.loads((WORK / "prepared.json").read_bytes())
    speech, state = listen.prepare_speech(listen.GRAPH)
    with threadpool_limits(limits=1), ThreadPoolExecutor(2) as group:
        data = dict(group.map(lambda n: one(n, speech, state, registry), SOURCES))
    with (WORK / "baseline.json").open("x") as out:
        out.write(json.dumps(dict(sources=data, broadcast=broadcast()[2], graph_sha256=speech.GRAPH_SHA,
                                  equalizer_sha256=speech.WEIGHT_SHA), indent=2, sort_keys=True) + "\n")
