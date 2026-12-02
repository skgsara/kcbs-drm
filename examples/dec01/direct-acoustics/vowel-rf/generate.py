"""Author isolated resonator vowels and a file-only partial-EVS DRM transmission."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
from scipy.signal import sosfilt
import soundfile as sf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
from project_evs_group import DIRECT_COLUMNS, WORD_OFFSETS
from salvage_msc_packets import PACKET_HEADERS, crc

TEMPLATES = np.array([(750, 1200, 2600), (530, 1860, 2650), (310, 2300, 3000),
                      (460, 870, 2500), (330, 780, 2250), (610, 1400, 2600)])
TRAIN = [(89, .93), (116, 1.04), (129, .97), (153, 1.12), (164, .88), (195, 1.02), (213, .95), (245, 1.08)]
TEST = [(100, .90), (145, 1.06), (182, .96), (230, 1.12)]
RATE = 32000
FIRST_COUNTER = 1300000
FRAMES_PER_TOKEN = 30
TOKENS_PER_VOICE = 48
CENTERS = np.arange(10, 20)
N_FRAMES = FRAMES_PER_TOKEN * TOKENS_PER_VOICE


def file_hash(path):
    h = sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def voice(number, f0, scale):
    rng = np.random.default_rng([20261214, number])
    classes = rng.permutation(np.repeat(np.arange(len(TEMPLATES)), 8))
    time = np.arange(12800) / RATE
    waveform = np.zeros((len(classes), 19200), dtype="<i2")
    labels = np.zeros((len(classes), 3))
    for i, vowel in enumerate(classes):
        formants = TEMPLATES[vowel] * scale * np.exp(rng.normal(0, .035, 3))
        fundamental = f0 * np.exp(rng.normal(0, .065))
        drift = 1 + rng.uniform(-.035, .035) * np.linspace(-1, 1, len(time))
        phase = np.cumsum(fundamental * drift / RATE) + rng.random()
        # A differentiable glottal-cycle surrogate with a fundamental and harmonics.
        phase = np.remainder(phase, 1)
        source = (2 * phase - 1) + .35 * np.sin(2 * np.pi * phase)
        resonances = [*formants, 3500 * scale, 4600 * scale]
        bandwidths = np.array([65, 90, 135, 220, 320]) * scale
        radius = np.exp(-np.pi * bandwidths / RATE)
        a1 = -2 * radius * np.cos(2 * np.pi * np.array(resonances) / RATE)
        sos = np.column_stack([np.ones(5), np.zeros((5, 2)), np.ones(5), a1, radius ** 2])
        sound = sosfilt(sos, source)
        fade = np.minimum(1, np.minimum(time, .4 - time) / .025)
        sound *= .5 - .5 * np.cos(np.pi * fade)
        gain = (32768 * 10 ** (rng.uniform(-23., -17.) / 20)) / np.sqrt(np.mean(sound ** 2))
        waveform[i, 3200:16000] = np.rint(sound * min(gain, 32000 / np.max(np.abs(sound)))).astype("<i2")
        labels[i] = [vowel, *formants[:2]]
    return waveform.ravel(), labels


def pack_rows(words):
    rng = np.random.default_rng(20261216)
    rows = []
    for n, block in enumerate(words.reshape(-1, 20, 33)):
        counter, phase = divmod(n, 3)
        unit = np.zeros(716, np.uint8)
        unit[1] = phase << 4
        emitted = block.copy()
        emitted[:, ~DIRECT_COLUMNS] = rng.integers(0, 256, size=(20, (~DIRECT_COLUMNS).sum()), dtype=np.uint8)
        unit[WORD_OFFSETS] = emitted
        if phase == 0:
            unit[664:668] = np.frombuffer((FIRST_COUNTER + counter).to_bytes(4, "big"), np.uint8)
        unit[714:] = np.frombuffer(crc(unit[:714]).to_bytes(2, "big"), np.uint8)
        for header, payload in zip(PACKET_HEADERS, unit.reshape(4, 179), strict=True):
            body = bytes([header]) + payload.tobytes()
            rows.append(body + crc(body).to_bytes(2, "big"))
    return b"".join(rows)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument("--modulator", type=Path, required=True)
    args = p.parse_args()
    work = args.work.resolve()
    work.mkdir(parents=True, exist_ok=False)
    codec = ROOT / "work/evs_gcc_independent"
    held_words, sources = [], []
    for i, (f0, scale) in enumerate(TRAIN + TEST):
        folder = work / f"voice-{i:02d}"
        folder.mkdir()
        pcm, labels = voice(i, f0, scale)
        raw, stream, clean = (folder / k for k in ("input.raw", "encoded.192", "reference.raw"))
        pcm.tofile(raw)
        subprocess.run([codec / "EVS_cod", "-q", "-max_band", "SWB", "13200", "32", raw, stream],
                       check=True, capture_output=True)
        subprocess.run([codec / "EVS_dec", "-q", "32", stream, clean], check=True, capture_output=True)
        rows = np.fromfile(stream, "<u2").reshape(-1, 266)
        if (rows.shape != (N_FRAMES, 266) or not np.all(rows[:, 0] == 0x6b21) or not np.all(rows[:, 1] == 264)
                or not np.isin(rows[:, 2:], [0x7f, 0x81]).all() or clean.stat().st_size != N_FRAMES * 1280):
            raise ValueError(f"invalid stock output for voice {i}")
        bits = rows[:, 2:][:, np.repeat(DIRECT_COLUMNS, 8)]
        direct = np.zeros((N_FRAMES, 33), np.uint8)
        direct[:, DIRECT_COLUMNS] = np.packbits(bits == 0x81, axis=1)
        data = folder / "source.npz"
        np.savez_compressed(data, direct=direct, labels=labels)
        if i >= len(TRAIN):
            held_words.append(direct)
        sources.append(dict(voice=i, f0_hz=f0, tract_scale=scale, train=i < len(TRAIN),
                            input_sha256=file_hash(raw), encoded_sha256=file_hash(stream),
                            reference_sha256=file_hash(clean), source_npz_sha256=file_hash(data)))
    submitted = work / "rows.bin"
    submitted.write_bytes(pack_rows(np.concatenate(held_words)))
    iq = work / "challenge.wav"
    subprocess.run([args.modulator.resolve(), submitted, iq], check=True, stdout=subprocess.DEVNULL, cwd=work)
    info = sf.info(iq)
    if (info.frames, info.channels, info.samplerate) != ((54 + len(TEST) * N_FRAMES // 20) * 19200, 2, 48000):
        raise ValueError("incorrect RF duration or format")
    result = dict(protocol_sha256=file_hash(HERE / "protocol.md"), generator_sha256=file_hash(__file__),
                  modulator_sha256=file_hash(args.modulator), encoder_sha256=file_hash(codec / "EVS_cod"),
                  decoder_sha256=file_hash(codec / "EVS_dec"), source_voices=sources,
                  submitted_sha256=file_hash(submitted), iq_sha256=file_hash(iq), sample_pairs=info.frames)
    (work / "sender.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
