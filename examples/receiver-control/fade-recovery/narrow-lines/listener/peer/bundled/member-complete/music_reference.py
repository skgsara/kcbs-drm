"""Hash the complete music timeline using the independent quadrature experiment."""
from hashlib import file_digest, sha256
import json
from pathlib import Path
import struct
import sys
from tempfile import NamedTemporaryFile

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "scripts/listen_kcbs_iq.py").is_file())
STUDY = ROOT / "examples/dec01/direct-acoustics/music-donor-spectrum/artist-diversity/half-hop/bass-phase-origin"
sys.path[:0] = [str(STUDY), str(ROOT / "scripts")]
from anchor import render, runtime
from estimate_kcbs_speech import observed


def digest(path):
    with path.open("rb") as source:
        return file_digest(source, "sha256").hexdigest()


def main():
    directory = ROOT / "work/dec02-spectrum/narrow-runtime/member"
    doc = json.loads((directory / "report.json").read_bytes())
    prior = json.loads((HERE.parents[2] / "member/member.json").read_bytes())
    seal = json.loads((STUDY / "full-peer/results.json").read_bytes())
    projection = directory / "radio/diversity/transport/direct-slots.npz"
    item, = doc["music"]["files"]
    old_file = directory / item["file"]
    assert digest(projection) == doc["music"]["projection_sha256"] == prior["reception"]["hashes"][projection.name]
    assert digest(old_file) == item["sha256"] == prior["wav"]["music"]["sha256"]
    assert digest(STUDY / "anchor.py") == seal["transform"]
    coords, words = observed(projection)
    first = int(coords[0])
    assert first == item["first_native_tick"] * 20 + item["first_slot"]
    runs = np.split(np.arange(len(coords)), np.flatnonzero(np.diff(coords) != 1) + 1)
    assert len(runs) == 16 and len(coords) == 67224
    samples = int(coords[-1] - first + 1) * 640
    data_bytes = samples * 2
    header = struct.pack("<4sI4s4sIHHIIHH4sI", b"RIFF", 36 + data_bytes, b"WAVE", b"fmt ", 16,
                         1, 1, 32000, 64000, 2, 16, b"data", data_bytes)
    with old_file.open("rb") as src:
        assert header == src.read(44)
    hashes = {arm: (sha256(), sha256(header)) for arm in ("current", "quadrature")}
    models = runtime.load_models()
    next_word = first
    rows = []
    peak = 0
    with sf.SoundFile(old_file) as wav:
        assert (wav.channels, wav.samplerate, wav.subtype, len(wav)) == (1, 32000, "PCM_16", samples)
        for indices in runs:
            native = coords[indices]
            gap = int(native[0]) - next_word
            assert gap >= 0
            if gap:
                assert not wav.read(gap * 640, dtype="int16").any()
                silence = bytes(gap * 640 * 2)
                for pair in hashes.values():
                    for hasher in pair:
                        hasher.update(silence)
            result = render(words[indices], native, models)
            expected = wav.read(len(indices) * 640, dtype="int16")
            np.testing.assert_array_equal(result["current"].ravel(), expected)
            assert result["quadrature"].dtype == np.int16 and result["quadrature"].shape == (len(indices), 640)
            peak = max(peak, -int(result["quadrature"].min()), int(result["quadrature"].max()))
            for arm, pair in hashes.items():
                pcm = memoryview(result[arm].astype("<i2", order="C", copy=False)).cast("B")
                for hasher in pair:
                    hasher.update(pcm)
            rows.append([int(native[0]), len(indices)])
            print("Verified native run", len(rows), "of", len(runs), "with", len(indices), "words", flush=True)
            next_word = int(native[-1]) + 1
            del result
        assert wav.tell() == samples
    assert peak < 32767
    assert hashes["current"][1].hexdigest() == item["sha256"]
    assert hashes["current"][0].hexdigest() == prior["wav"]["music"]["signed_pcm_sha256"]
    record = dict(music_pcm_sha256=hashes["quadrature"][0].hexdigest(), music_wav_sha256=hashes["quadrature"][1].hexdigest(),
                  samples=samples, verified_prior_wav_sha256=item["sha256"], verified_prior_pcm_sha256=hashes["current"][0].hexdigest(),
                  source_iq_sha256=doc["iq_sha256"], native_projection_sha256=digest(projection), first_native_word=first,
                  received_words=len(coords), gap_samples=samples - len(coords) * 640, complete_natural_runs=rows,
                  maximum_signed_magnitude=peak, verifier_sha256=digest(Path(__file__)), experiment_sha256=seal["transform"])
    with NamedTemporaryFile("w", dir=HERE, delete=False) as tmp:
        json.dump(record, tmp, indent=2)
        tmp.write("\n")
    Path(tmp.name).replace(HERE / "music-reference.json")


if __name__ == "__main__":
    main()
