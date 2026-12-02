"""Render the fixed three-music-donor noise-phase arm from the 6140 projection."""
import argparse
from hashlib import sha256
import importlib.util
import json
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from study import observed, permutations, store_arm, wave_shape


HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[1] / "on-air-music-quality/predict.py"
# Donor-only hashes transcribed from on-air-music-quality/receipt.json.
# Columns are the source file, local EVS encoding and 32 kHz stock PCM.
DONOR_HASHES = {
    "librosa-brahms": (
        "8e93ff0182a93168b15346c497b164cb49d2a97bf1e987a1149ea579e914532e",
        "2d07174e4e1d31c8c4b2db7a03207386ce11e37a72821caffc6b9770e0e95503",
        "b663f4d3ed4d2bcaf51b1ec6564eabb752a5f0f8e5df0ad88f861d82b9a6d214",
    ),
    "librosa-fishin": (
        "85901bde0bc5f2cad28acb83487ccf99bd6908d7359f1a449fd799d8bebb3319",
        "2e939343505d5c68d39c0081b2985d9915c3dc70b0123c349f4c40cb5c2d8103",
        "8bb60ce156ffa4f5ca23fdde0a8252603cb80bad8bba2a568762dcfad09c249e",
    ),
    "librosa-vibeace": (
        "73d6443ef90a7c022f164e5aa90e56c2291585930b39b1656d0765abbc1f1779",
        "4e067f24567a358e0192d0dfb06c08d76533776802443a04e1a3da580ffb5393",
        "edf96b72446a0eac97fda2e29adff21c8620a6dbb2e62f81d94b80c2dd07d31d",
    ),
}
FIRST_TICK = 3 * 43914151


def render(root, out):
    spec = importlib.util.spec_from_file_location("published_music_predictor", SOURCE)
    predictor = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(predictor)
    words = observed(root)
    if words.shape != (1902, 33) or words.dtype != np.uint8:
        raise ValueError("expected the complete registered interval plus both context slots")
    (fit, keep, low, high), donors = predictor.train(predictor.model.BASELINE)
    pins = {d["name"]: tuple(d[k] for k in ("input_sha256", "stream_sha256", "pcm_sha256")) for d in donors}
    if pins != DONOR_HASHES:
        raise ValueError("the published donor inputs or stock builds differ")
    coordinates = 20*FIRST_TICK + np.arange(3799, 5701, dtype=np.int64)
    masks = np.broadcast_to(predictor.VISIBLE, words.shape)
    out.mkdir(parents=True, exist_ok=False)
    shapes, hashes, peaks = [], [], []
    ordered_out_of_range = 0
    for index, arm_words in enumerate(permutations(words)):
        features = predictor.model.acoustic_features(arm_words, masks)
        bands = np.clip(fit.predict(features[:, keep]), low, high).astype(np.float32)
        full_wave = predictor.synthesize(bands, coordinates).ravel()
        pcm = np.asarray(full_wave / 32768., dtype="<f4")
        if pcm.shape != (1902 * 640,) or not np.all(np.isfinite(pcm)):
            raise ValueError("invalid 32 kHz waveform")
        if index == 0:
            wavfile.write(out / "music.wav", 32000, pcm)
            ordered_out_of_range = int(np.count_nonzero(np.abs(pcm) > 1))
        shapes.append(wave_shape(pcm))
        hashes.append(sha256(pcm.tobytes()).hexdigest())
        peaks.append(float(np.max(np.abs(pcm))))
    if len(shapes) != 40:
        raise ValueError("expected the ordered waveform and 39 permutations")
    store_arm(out, "music", shapes, hashes, peaks)
    details = dict(model="published three-donor music Ridge with absolute-coordinate seeded noise",
                   donors=donors, predictor_sha256=sha256(SOURCE.read_bytes()).hexdigest(),
                   arm_script_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
                   absolute_slots_including_context=[int(coordinates[0]), int(coordinates[-1])],
                   predicted_frames=len(words), scored_frames=1900, sample_rate_hz=32000,
                   full_scale_divisor=32768, waveform_samples=1902*640, ordered_wave_sha256=hashes[0],
                   ordered_peak_full_scale=peaks[0], ordered_out_of_range_samples=ordered_out_of_range)
    (out / "music.json").write_text(json.dumps(details, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="study work root containing the 6140 IQ receiver outputs")
    parser.add_argument("out", type=Path, help="new music result directory")
    args = parser.parse_args()
    render(args.root, args.out)
