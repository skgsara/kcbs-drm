"""Render the existing ordered pulse and seeded noise PCM from one DRM receiver."""
import argparse
from pathlib import Path
import sys

import numpy as np
from scipy.io import wavfile

from study import HERE, PROJECTION, PROTOCOL, digest, observed, pcm_hash, permutations, store_arm, wave_shape, write_json

PARTIAL = HERE.parents[1] / "partial-speech-rf"
sys.path.insert(0, str(PARTIAL))
import render


def run(root, model, out):
    words = observed(root, model)
    out.mkdir(parents=True, exist_ok=False)
    names = {"ordered": "speech-pulse", "noise": "speech-noise"}
    shapes, hashes, peaks = ([[] for _ in names] for _ in range(3))
    waveform_meta = {}
    for index, permuted in enumerate(permutations(words)):
        samples, _, audit = render.infer(permuted, model)
        for i, (arm, name) in enumerate(names.items()):
            fs = (samples[arm] / 32768).astype(np.float32)
            shapes[i].append(wave_shape(fs))
            hashes[i].append(pcm_hash(fs))
            peaks[i].append(float(np.max(np.abs(fs))))
            if index == 0:
                path = out / (name + ".wav")
                wavfile.write(path, 32000, fs)
                waveform_meta[name] = dict(wav_sha256=digest(path), ordered_fs_sample_sha256=hashes[i][-1],
                                           peak_full_scale=peaks[i][-1], samples_over_full_scale=int((abs(fs)>1).sum()))
        if index == 0:
            ordered_audit = audit
        if index % 10 == 0:
            print(f"{index}/39", flush=True)
    for i, name in enumerate(names.values()):
        store_arm(out, name, shapes[i], hashes[i], peaks[i])
        waveform_meta[name]["frozen_npz_sha256"] = digest(out / (name + ".npz"))
    write_json(out / "speech.json", dict(protocol_sha256=PROTOCOL, native_projection_sha256=PROJECTION,
               model_sha256=digest(model), code_sha256=digest(Path(__file__)), feature_code_sha256=digest(HERE / "study.py"),
               published_renderer_sha256=digest(PARTIAL / "render.py"), rate_hz=32000, samples_with_context=1902*640,
               ordered_audit=ordered_audit, waveforms=waveform_meta))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "model", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    run(args.root, args.model, args.output)
