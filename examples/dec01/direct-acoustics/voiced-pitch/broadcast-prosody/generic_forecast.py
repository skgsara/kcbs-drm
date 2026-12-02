"""Freeze all new uniquely determined GENERIC subframes and their listening tone."""
from pathlib import Path
import sys

import numpy as np

from forecast import HERE, ROOT, RX, WORK, checked, read, save, sha
from pitch_audio import native_fields, render_tone, select_file
sys.path.insert(0, str(ROOT/"scripts"))

PIN = "f33c396f1c830412d9cbb788737df81911e29156afb38e63e8e3379550edc54f"


def main():
    checked(HERE/"generic-extension.md", PIN)
    original = read(WORK/"sealed.json")
    report = read(RX/"report.json")
    first,f,kind,third = select_file(native_fields(RX/"radio"),report["music"]["files"][0])
    old = f.copy()
    old[kind == 3] = np.nan
    with np.load(checked(WORK/"pitch.npz",original["pitch"])) as prior:
        np.testing.assert_array_equal(old,prior["hz"])
    render_tone(WORK/"old-tone-replayed.wav",old)
    checked(WORK/"old-tone-replayed.wav", original["tone"])
    np.savez_compressed(WORK/"extended.npz", origin=first, hz=f, family=kind, third=third)
    render_tone(WORK/"extended.wav",f)
    save(WORK/"extended-seal.json",dict(protocol=PIN, previous=sha(WORK/"sealed.json"),code=sha(Path(__file__)),
         extractor=sha(HERE/"pitch_audio.py"), fields=sha(WORK/"extended.npz"), tone=sha(WORK/"extended.wav"),
         by_family={str(k):int((kind==k).sum()) for k in range(4)}, old_tone_exact=True))


if __name__ == "__main__":
    main()
