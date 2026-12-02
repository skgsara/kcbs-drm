"""Copy exact signed samples from the frozen November 28 station-trained IQ output."""
from pathlib import Path
import sys

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from freeze_station import digest, rawhash, render
from screen import save
import json


def main():
    hold = HERE.parent / "held.json"
    row = json.loads(hold.read_bytes())["files"]["nov28"]["arms"]["received"]
    full, health = render("nov28", "received")
    if rawhash(full) != row["pcm"] or not (health["rails"] == health["filled_silent_words"] == 0):
        raise ValueError("Different frozen signed receiver output")
    records = []
    for a, b in ((57, 76), (95, 114)):
        samples = full[32000*a:32000*b]
        path = HERE / f"nov28-{a}-{b}-station-speech.flac"
        sf.write(path, samples, 32000, subtype="PCM_16")
        y, rate = sf.read(path, dtype="int16")
        np.testing.assert_array_equal(y, samples)
        assert rate == 32000 and len(y) == 608000
        records.append(dict(file=path.name, sha256=digest(path), signed_pcm_sha256=rawhash(y),
                            start_seconds=a, end_seconds=b, first_sample=32000*a, samples=len(y), rate=rate))
    save(HERE / "excerpts.json", dict(held_sha256=digest(hold), november28_pcm=rawhash(full),
                                     code=digest(Path(__file__)), excerpts=records))


if __name__ == "__main__":
    main()
