"""Prepare first four minutes of each named Seoul Corpus recording for blinded scoring."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
from zipfile import ZipFile

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "vowel-natural"))
import evaluate as base

FOLDS = (
    ("s01", "s06", "s11", "s16", "s21", "s26", "s31", "s36"),
    ("s02", "s07", "s12", "s17", "s22", "s27", "s32", "s37"),
)
CLASSES = ("aa", "vv", "oo", "uu", "xx", "ii")
LABEL_SHA = "63c3f8ffa6976307a732689d6c5be7b2db4ec20f14bf276faf98c886add0d24b"
SECONDS = 240


def load_labels(root):
    label_archive = root / "label.tgz"
    if base.digest(label_archive) != LABEL_SHA:
        raise ValueError("label archive SHA-256 mismatch")
    with tarfile.open(label_archive) as archive:
        member = archive.getmember("label-TextGrid.zip")
        with ZipFile(BytesIO(archive.extractfile(member).read())) as labels:
            return {Path(n).stem: labels.read(n) for n in labels.namelist()
                    if re.fullmatch(r"s\d{2}[fm]\d{2}[fm]1\.TextGrid", n)
                    and n[:3] in FOLDS[0] + FOLDS[1]}


def extract_sound(root, names):
    """Read named FLACs from the complete OpenSLR tar/ZIP and verify their CRCs."""
    directory = root / "source"
    directory.mkdir(exist_ok=True)
    zipped = root / "sound-flac.zip"
    if not zipped.exists():
        temp = zipped.with_suffix(".tmp")
        with tarfile.open(root / "sound.tgz", "r|gz") as archive:
            member = archive.next()
            if member.name != zipped.name:
                raise ValueError("unexpected sound archive")
            with temp.open("wb") as target:
                shutil.copyfileobj(archive.extractfile(member), target, length=2**20)
        temp.replace(zipped)
    with ZipFile(zipped) as archive:
        for stem in names:
            target = directory / (stem + ".flac")
            raw = archive.read(target.name)
            if target.exists():
                if base.digest(target) != sha256(raw).hexdigest():
                    raise ValueError(f"inconsistent source file {stem}")
            else:
                target.write_bytes(raw)


def intervals(textgrid):
    text = textgrid.decode("utf-16")
    tiers = [tier for tier in re.split(r"item \[\d+\]:", text) if 'name = "phoneme"' in tier]
    if len(tiers) != 1:
        raise ValueError("missing or duplicate phoneme tier")
    pattern = r'intervals \[\d+\]:\s*xmin = ([\d.]+)\s*xmax = ([\d.]+)\s*text = "([^"]*)"'
    rows = re.findall(pattern, tiers[0])
    declared = int(re.search(r"intervals: size = (\d+)", tiers[0])[1])
    if len(rows) != declared:
        raise ValueError("unexpected TextGrid interval format")
    for lo, hi, label in rows:
        start, end = float(lo), float(hi)
        if label not in CLASSES or start < 0 or end > SECONDS:
            continue
        first = int(np.ceil((start + 0.010)*50 - 1e-8))
        stop = int(np.floor((end - 0.010)*50 + 1e-8))
        center = int(np.floor((start+end)*25 + 1e-10))
        if stop-first >= 3 and first <= center < stop:
            yield np.arange(first, stop), center, CLASSES.index(label)


def prepare_file(args):
    root, stem, grid = args
    directory = root / "prepared" / stem[:3]
    directory.mkdir(parents=True, exist_ok=True)
    src = root / "source" / (stem + ".flac")
    provenance = dict(recording=stem, source_sha256=base.digest(src), label_sha256=sha256(grid).hexdigest(),
                      encoder_sha256=base.ENCODER_SHA, script_sha256=base.digest(Path(__file__)))
    receipt = directory / "manifest.json"
    if receipt.exists():
        saved = json.loads(receipt.read_text())
        if all(saved[key] == value for key, value in provenance.items()) and all(
                base.digest(directory/name) == sign for name, sign in saved["files"].items()):
            return stem[:3], saved["tokens"]
    with sf.SoundFile(src) as audio:
        if audio.samplerate != 22050 or audio.channels != 1 or len(audio) < SECONDS*22050:
            raise ValueError(f"unexpected recording format or duration for {stem}")
        clean = audio.read(SECONDS*22050, dtype="float64")
    up = resample_poly(clean, 640, 441)
    gain = min(0.1/np.sqrt(np.mean(up**2)), 10**(-1/20)/np.max(np.abs(up)))
    pcm = np.clip(np.rint(up * gain * 32768), -32768, 32767).astype("<i2")
    pcm.tofile(directory / "input.pcm")
    stream = directory / "speech.192"
    subprocess.run([base.ENCODER, "-q", "-max_band", "SWB", "13200", "32", directory/"input.pcm", stream],
                   check=True, capture_output=True)
    words = base.direct_words(stream)
    if len(words) != (len(pcm)-310+639)//640 or words[:, ~base.DIRECT].any():
        raise ValueError("unexpected frame count or direct projection")
    rows, centers, labels = zip(*intervals(grid))
    lengths = np.array([len(r) for r in rows])
    frames = np.concatenate(rows)
    raw = resample_poly(clean, 320, 441)
    offsets = (frames*320+160)[:, None] + np.arange(-320, 320)
    if np.min(offsets) < 0 or np.max(offsets) >= len(raw):
        raise ValueError("spectral window beyond source")
    power = np.abs(np.fft.rfft(raw[offsets]*np.hanning(640), 1024))**2
    logmel = np.log(np.maximum(power@base.mel_weights().T, 1e-12))
    np.savez_compressed(directory/"tokens.npz", words=words[frames], clean=logmel-logmel.mean(axis=1, keepdims=True),
                        length=lengths, centre=frames == np.repeat(centers, lengths), y=labels)
    saved = dict(**provenance, frames=len(words), tokens=len(labels), interior_frames=len(frames),
                 files={n:base.digest(directory/n) for n in ("input.pcm", "speech.192", "tokens.npz")})
    receipt.write_text(json.dumps(saved, indent=2)+"\n")
    return stem[:3], len(labels)


def prepare(root, workers, available):
    if base.digest(base.ENCODER) != base.ENCODER_SHA:
        raise ValueError("unexpected stock encoder hash")
    grids = load_labels(root)
    if {s[:3] for s in grids} != set(FOLDS[0]+FOLDS[1]) or len(grids) != 16:
        raise ValueError("unexpected speaker list")
    if not available:
        extract_sound(root, grids)
    tasks = [(root, name, grid) for name, grid in sorted(grids.items())
             if (root/"source"/(name+".flac")).is_file()]
    with ProcessPoolExecutor(workers) as pool:
        for sp, count in pool.map(prepare_file, tasks):
            print(f"{sp} {count} eligible tokens", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--available", action="store_true", help="prepare locally staged members as download proceeds")
    args = parser.parse_args()
    prepare(args.corpus.resolve(), args.workers, args.available)
