"""Reference-only 32-band targets for registered A1 and Seoul speech sources."""
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np


ACOUSTICS = Path(__file__).resolve().parent.parent
ROOT = ACOUSTICS.parents[2]
EXTERNAL = ROOT / "work/dec02-spectrum/intelligibility-training/external"
HELD_OUT = frozenset(("s02", "s11", "s27", "s36"))


def check_file(path, digest):
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
            raise ValueError(f"Registered SHA-256 differs for {path}")


def checked_json(path, digest):
    check_file(path, digest)
    return json.loads(path.read_bytes())


_A1 = checked_json(ACOUSTICS / "speech-alignment/receipt.json",
                   "672175867fe6490ab6159ea08be9637d4158971b1701172decfea17169953792")
A1 = {row["source"]: row for row in _A1["folds"]}
_TRAIN = checked_json(ACOUSTICS / "intelligibility-training/training.json",
                      "87ab11fe3eaa5e9241f094578c11e4abbd3a342448ca963ac3abe52040cd6175")
_SEOUL = checked_json(ACOUSTICS / "seoul-temporal/receipt.json",
                      "7286b6901c496c6142c337eeb0c7c2a9cd7d1db07b95aaa8bfa4b510de7f1fa1")
SEOUL = {row["speaker"]: row for row in _SEOUL["training_sources"]}
SYNTHESIS = ACOUSTICS / "synthesis/score.py"
check_file(SYNTHESIS, _SEOUL["hashes"][str(SYNTHESIS.relative_to(ROOT))])
_SPEC = importlib.util.spec_from_file_location("speech_bounds_synthesis_spectra", SYNTHESIS)
_PRIOR = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_PRIOR)


def load_mel(name, frames, *, evaluation: bool):
    """Load one whole registered label interval. The caller owns the A1 fold split."""
    if type(evaluation) is not bool or type(frames) not in (int, np.int32, np.int64):
        raise ValueError("Supply an explicit evaluation flag and an integer frame count")
    if name in A1:
        row = A1[name]
        if frames != row["frames"] or row["stock"]["samples"] != frames * _PRIOR.HOP:
            raise ValueError("Expected the complete registered A1 source")
        pcm_file = ROOT / "work/dec01-iq/issue4-acelp/run1" / name / "clean.pcm"
        check_file(pcm_file, row["stock"]["normal_sha256"])
        mel = _PRIOR.spectral_labels(np.fromfile(pcm_file, "<i2"))
    elif name in HELD_OUT:
        if not evaluation or frames != 3000:
            raise ValueError("Held-out Seoul labels require explicit evaluation of the 3,000-frame interval")
        row = SEOUL[name]
        stream = ROOT / "work/dec01-iq/seoul-speech/prepared" / name / "speech.192"
        decoder = ROOT / "work/evs_gcc_independent/EVS_dec"
        if row["frames"] != 12000 or stream.stat().st_size != 12000 * 266 * 2:
            raise ValueError("Expected the full registered 240-second Seoul stream")
        check_file(stream, row["stream_sha256"])
        check_file(decoder, _SEOUL["hashes"][str(decoder.relative_to(ROOT))])
        with TemporaryDirectory() as temp:
            pcm_file = Path(temp) / "stock.pcm"
            subprocess.run([decoder, "-q", "32", stream, pcm_file], capture_output=True, check=True)
            if pcm_file.stat().st_size != row["frames"] * _PRIOR.HOP * 2:
                raise ValueError("Incomplete Seoul stock decode")
            check_file(pcm_file, row["stock_pcm_sha256"])
            # The final requested centered FFT uses samples from the next frame.
            pcm = np.fromfile(pcm_file, "<i2", count=(frames + 1) * _PRIOR.HOP)
        mel = _PRIOR.spectral_labels(pcm)[:frames]
    elif name in SEOUL:
        if frames != 2400:
            raise ValueError("Expected the registered 2,400-frame Seoul training interval")
        pins = checked_json(EXTERNAL / "manifest.json", _TRAIN["external_cache_sha256"])
        if set(pins) != SEOUL.keys() - HELD_OUT:
            raise ValueError("Unexpected cohort in Seoul training cache")
        archive = EXTERNAL / (name + ".npz")
        check_file(archive, pins[name])
        with np.load(archive, allow_pickle=False) as data:
            mel = data["mel"]
    else:
        raise ValueError(f"Source is outside the registered speech cohorts: {name!r}")
    if mel.shape != (frames, 32) or mel.dtype != np.float32 or not np.isfinite(mel).all():
        raise ValueError(f"Invalid 32-band labels for {name}")
    return mel
