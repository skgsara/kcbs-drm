"""Render a music-trained spectral estimate on the received KCBS word clock."""
import argparse
import json
from pathlib import Path
import wave

import numpy as np

from estimate_kcbs_speech import RATE, ROOT, SAMPLES_PER_WORD, digest, observed


MODEL = ROOT / "models/kcbs-music-estimator-v1.npz"
MAX_FILE_WORDS = 30 * 60 * 50
MAX_GAP_WORDS = 30 * 50


class MusicFiles:
    """Write sequential PCM blocks; file splits are independent of spectral context."""

    def __init__(self, directory, origin):
        self.directory = directory
        self.origin = origin
        self.stream = None
        self.files = []
        self.start = self.next_word = self.window = None
        self.record = None

    def begin(self, coord):
        self.finish()
        name = f"estimate-{len(self.files) + 1:03}.wav"
        self.stream = wave.open(str(self.directory / name), "wb")
        self.stream.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        self.start = self.next_word = coord
        self.window = (coord - self.origin) // MAX_FILE_WORDS
        self.record = dict(file=name, first_native_tick=coord // 20, first_slot=coord % 20,
                           received_ranges=[], silence_samples=0, pcm_rail_samples=0)

    def append(self, first, pcm):
        offset = 0
        while offset < len(pcm):
            coord = first + offset
            window = (coord - self.origin) // MAX_FILE_WORDS
            if self.stream is None or window != self.window or coord - self.next_word >= MAX_GAP_WORDS:
                self.begin(coord)
            gap = coord - self.next_word
            if gap < 0:
                raise ValueError("music waveform chunks overlap")
            if gap:
                samples = gap * SAMPLES_PER_WORD
                self.stream.writeframesraw(bytes(2 * samples))
                self.record["silence_samples"] += samples
            boundary = self.origin + (self.window + 1) * MAX_FILE_WORDS
            take = min(len(pcm) - offset, boundary - coord)
            part = pcm[offset:offset + take]
            self.stream.writeframesraw(part.tobytes())
            self.record["pcm_rail_samples"] += int(np.count_nonzero((part == -32768) | (part == 32767)))
            spans = self.record["received_ranges"]
            if spans and spans[-1][0] + spans[-1][1] == coord - self.start:
                spans[-1][1] += take
            else:
                spans.append([coord - self.start, take])
            self.next_word = coord + take
            offset += take

    def finish(self):
        if self.stream is None:
            return
        self.stream.close()
        self.record.update(sha256=digest(self.directory / self.record["file"]),
                           timeline_slots=self.next_word - self.start)
        self.files.append(self.record)
        self.stream = None


def render(projection, out, model, predict_chunks, model_sha256, *, refinement_sha256=None):
    coords, words = observed(projection)
    out.mkdir(parents=True, exist_ok=False)
    files = MusicFiles(out, int(coords[0]) if len(coords) else 0)
    try:
        # Keep the full source-local run available to the bounded DSP. Splitting a
        # playback file must never create a new phase origin or shorten its context.
        starts = np.flatnonzero(np.diff(coords) != 1) + 1
        for run in np.split(np.arange(len(coords)), starts):
            if not len(run):
                continue
            begin, end = int(run[0]), int(run[-1]) + 1
            cursor = begin
            for chunk in predict_chunks(words[begin:end], coords[begin:end], model):
                if (chunk.dtype != np.dtype("<i2") or chunk.ndim != 2 or chunk.shape[1] != SAMPLES_PER_WORD
                        or not len(chunk) or cursor + len(chunk) > end):
                    raise ValueError("music estimator returned a different signed sample grid")
                files.append(int(coords[cursor]), chunk)
                cursor += len(chunk)
            if cursor != end:
                raise ValueError("music estimator omitted received words")
    finally:
        files.finish()
    info = dict(status="estimated" if len(coords) else "no_complete_direct_projections",
                model_sha256=model_sha256, projection_sha256=digest(projection), rate_hz=RATE,
                received_slots=len(coords), estimated_samples=len(coords) * SAMPLES_PER_WORD,
                silence_samples=sum(f["silence_samples"] for f in files.files),
                pcm_rail_samples=sum(f["pcm_rail_samples"] for f in files.files), files=files.files)
    if refinement_sha256 is not None:
        info["refinement_sha256"] = refinement_sha256
    with (out / "report.json").open("x") as f:
        json.dump(info, f, indent=2, allow_nan=False)
        f.write("\n")
    return info


def main():
    from kcbs_music_waveform import iter_run, load_model
    from threadpoolctl import threadpool_limits

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("projection", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--refine-music", action="store_true", help="apply the seven-donor coarse-spectrum model")
    args = p.parse_args()
    with threadpool_limits(limits=1):
        model = load_model(MODEL)
        if args.refine_music:
            import kcbs_music_refinement as refinement

            render(args.projection, args.out, (model, refinement.load_model()), refinement.iter_run,
                   digest(MODEL), refinement_sha256=refinement.MODEL_SHA256)
        else:
            render(args.projection, args.out, model, iter_run, digest(MODEL))


if __name__ == "__main__":
    main()
