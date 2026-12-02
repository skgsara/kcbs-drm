"""Seal one prediction and its time-rotated control before listening-reference scoring."""
from pathlib import Path
import sys

import numpy as np
from scipy.io import wavfile

from estimate import HERE, OUT, PIN, ROOT, WORK, checked, design, read, save, sha, waveform
from train import predict, schedule

# Reuse the authenticated three-cohort projection reader with its native receipts.
import importlib.util
folder = HERE.parents[1]/"generic-harmonics"
spec = importlib.util.spec_from_file_location("generic_harmonic_freeze", folder/"freeze.py")
sys.path.insert(0,str(folder))
generic = importlib.util.module_from_spec(spec)
spec.loader.exec_module(generic)


def arm(path, **info):
    return dict(path=str(path.relative_to(ROOT)), sha256=sha(path), **info)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    checked(HERE/"protocol.md", PIN)
    fit = read(HERE/"training.json")
    assert fit["extractor"] == sha(HERE/"estimate.py") and fit["trainer"] == sha(HERE/"train.py")
    old = read(WORK/"mix-seal.json")
    assert old["selected"] == {"upper":4000,"power":1.0}
    files = {}
    with np.load(checked(HERE/"weights.npz", fit["weights"])) as weights:
        for name, reference in old["files"].items():
            baseline = checked(WORK/f"{name}-selected-received.wav", reference["arms"]["received"]["sha256"])
            direct = generic.projection(name)
            x, active, pitch, _, carrier = design(baseline, direct, reference["first_word"])
            gains = schedule(predict(x,weights), active, pitch, *fit["config"][1:])
            rotated = gains.copy()
            rotated[active] = np.roll(gains[active], active.sum()//2, axis=0)
            receipt = OUT/f"{name}-gains.npz"
            np.savez_compressed(receipt, active=active,pitch=pitch,gains=gains,rotated=rotated,first=reference["first_word"])
            info = dict(baseline=arm(baseline),direct=arm(direct),gains=arm(receipt),
                        first=reference["first_word"],words=reference["timeline_words"],
                        eligible_hops=int(active.sum()),outside_pitched=int((active&~pitch).sum()),arms={})
            for label, profile in (("received", gains), ("rotated", rotated)):
                out,health=waveform(carrier,profile,active)
                wav=OUT/f"{name}-{label}.wav"
                wavfile.write(wav,32000,out)
                info["arms"][label]=arm(wav,**health)
            files[name]=info
            print(name,info["eligible_hops"],flush=True)
    save(HERE/"forecasts.json",dict(protocol=PIN, prior=sha(WORK/"mix-seal.json"),training=sha(HERE/"training.json"),
                                     weights=fit["weights"],extractor=fit["extractor"],freezer=sha(HERE/"freeze.py"),files=files))


if __name__ == "__main__":
    main()
