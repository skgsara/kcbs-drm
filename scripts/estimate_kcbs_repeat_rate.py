"""Render a monophonic sonification of the estimated repeat rate on the native word clock."""
import argparse
import json
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

import kcbs_music_repeat_rate as rt
from estimate_kcbs_music import MusicFiles
from estimate_kcbs_speech import ROOT, digest, observed

MODEL = ROOT / "models/kcbs-music-repeat-rate-v1.npz"
MODEL_SHA256 = "92ba15322c829cf83c17e739e40ea54016f1511789bd394cf907eead215f3053"


def render(projection, out, model, first=None, length=None):
    coordinates, words = observed(projection)
    if first is not None and first < 0:
        raise ValueError('Negative native coordinate')
    if length is not None and length <= 0:
        raise ValueError('Duration must be a positive number of words')
    start = first if first is not None else int(coordinates[0]) if len(coordinates) else 0
    selected = coordinates >= start
    if length is not None:
        selected &= coordinates < start + length
    coordinates, words = coordinates[selected], words[selected]

    out.mkdir(parents=True, exist_ok=False)
    writer = MusicFiles(out, int(coordinates[0]) if len(coordinates) else start)
    trajectory = np.empty(len(words), np.uint8)
    independent = np.empty_like(trajectory)
    support = np.empty(len(words), bool)
    boundaries = np.flatnonzero(np.diff(coordinates) != 1) + 1
    runs = np.r_[0, boundaries, len(words)] if len(words) else []
    try:
        for begin, end in zip(runs[:-1], runs[1:]):
            sequence, frame, known = rt.infer(words[begin:end], model)
            trajectory[begin:end], independent[begin:end], support[begin:end] = sequence, frame, known
            for offset, pcm in rt.sonification(sequence):
                writer.append(int(coordinates[begin]) + offset, pcm)
    finally:
        writer.finish()

    track = out / 'periods.npz'
    with track.open('xb') as stream:
        np.savez_compressed(stream, native_word=coordinates, grid_index=trajectory,
                            frame_grid_index=independent, repeat_hz=rt.HZ[trajectory], tcx_support=support)
    return dict(status='estimated_repeat_rate' if len(words) else 'no_complete_words_in_range',
                model_sha256=MODEL_SHA256, projection_sha256=digest(projection),
                requested_native_start=first, requested_duration_words=length, received_words=len(words),
                contiguous_runs=len(boundaries) + int(bool(len(words))), tcx_supported_words=int(support.sum()),
                received_samples=len(words) * 640, silence_samples=sum(item['silence_samples'] for item in writer.files),
                track_file=track.name, track_sha256=digest(track), files=writer.files)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('projection', type=Path)
    parser.add_argument('out', type=Path)
    args = parser.parse_args()
    if digest(MODEL) != MODEL_SHA256:
        raise ValueError('Packaged repeat-rate forest differs from the verified model')
    with threadpool_limits(limits=1):
        receipt = render(args.projection, args.out, rt.load_model(MODEL))
    receipt.update(estimated_samples=receipt['received_samples'], rate_hz=32000)
    (args.out / 'report.json').write_text(json.dumps(receipt, indent=2, allow_nan=False) + '\n')


if __name__ == '__main__':
    main()
