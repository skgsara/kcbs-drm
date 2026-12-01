"""Measure frame-level acoustics on the four pinned A1 syn-dev speech sources."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np
from scipy.stats import spearmanr


SOURCES = (
    ("librivox-ko-hyun-01", "short_stories_01_hyun_128kb.mp3", 150),
    ("librivox-en-spc160-duringmusic", "spc160_duringmusic_el_128kb.mp3", None),
    ("librivox-en-spc160-withaflower", "spc160_withaflower_ljs_128kb.mp3", None),
    ("librivox-en-spc160-anticipation", "spc160_anticipation_ss_128kb.mp3", None),
)
FAMILIES = {"generic": range(0x50, 0x54), "voiced": range(0x58, 0x5c)}


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def create_stream(source, seconds, binary, scratch):
    # Match A1's ffmpeg trim after decode and peak-constrained RMS normalization.
    command = ["ffmpeg", "-v", "error", "-nostdin", "-i", str(source)]
    if seconds is not None:
        command.extend(["-ss", "0", "-t", str(seconds)])
    command.extend(["-ac", "1", "-ar", "32000", "-f", "s16le", "-"])
    pcm = np.frombuffer(subprocess.run(command, check=True, stdout=subprocess.PIPE).stdout,
                        dtype="<i2").astype(np.float64)
    rms = np.sqrt(np.mean(pcm ** 2)) or 1.0
    peak = np.max(np.abs(pcm)) or 1.0
    gain = min(32768 * 10 ** (-20 / 20) / rms, 32767 * 10 ** (-1 / 20) / peak)
    raw = scratch / "encoder-input.pcm"
    np.clip(np.round(pcm * gain), -32768, 32767).astype("<i2").tofile(raw)
    stream = scratch / "speech.192"
    subprocess.run([binary, "-q", "-max_band", "SWB", "13200", "32", raw, stream],
                   check=True, capture_output=True)
    return stream


def rank_correlation(x, y):
    if len(x) < 2 or np.ptp(x) == 0 or np.ptp(y) == 0:
        return None
    return round(float(spearmanr(x, y).statistic), 6)


def measure(words, pcm, ordinal, extractor):
    if len(pcm) != len(words) * 640:
        raise ValueError("unexpected decoded duration")
    samples = pcm.astype(np.float64).reshape(-1, 640)
    level = 20 * np.log10(np.maximum(np.sqrt(np.mean(samples ** 2, axis=1)), 0.5) / 32768)
    mask = np.ones(words.shape, dtype=bool)
    mask[:, 1::3] = False
    # In every fourth slot (role 3), the last otherwise opaque octet is direct.
    mask[3::4, 31] = True
    index, energy = extractor(np.where(mask, words, np.uint8(0)), mask)
    mode = words[:, 0]
    supported = np.isin(mode, list(FAMILIES["generic"]) + list(FAMILIES["voiced"]))
    if not np.array_equal(supported, index >= 0) or not np.array_equal(supported, np.isfinite(energy)):
        raise ValueError("extractor eligibility differs from the registered modes")
    shuffled = energy.copy()
    exact, families = {}, {}
    for category, modes in FAMILIES.items():
        for code in modes:
            selected = mode == code
            rng = np.random.Generator(np.random.PCG64([20261201, ordinal, code]))
            shuffled[selected] = rng.permutation(energy[selected])
            exact[f"0x{code:02x}"] = describe(selected, energy, level, shuffled)
        families[category] = describe(np.isin(mode, modes), energy, level, shuffled)
    return dict(frames=len(words), eligible=int(supported.sum()),
                coverage=round(float(supported.mean()), 6), mode_octets=exact, families=families)


def describe(selected, energy, level, shuffled):
    observed = level[selected]
    return dict(n=int(selected.sum()), rho=rank_correlation(energy[selected], observed),
                shuffled_rho=rank_correlation(shuffled[selected], observed))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=Path.cwd(), help="repository root")
    p.add_argument("--baseline", type=Path, required=True, help="replayed A1 receipts and sources/")
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    scripts = args.root.resolve() / "scripts"
    sys.path.insert(0, str(scripts))
    from evs_direct_acoustics import scaled_innovation_energy

    tools = args.root.resolve() / "work/evs_gcc_independent"
    encoder, decoder = tools / "EVS_cod", tools / "EVS_dec"
    receipt = dict(method="Within-source association on A1 synthetic development speech only",
                   protocol_sha256=sha256(Path(__file__).with_name("protocol.md")),
                   scorer_sha256=sha256(Path(__file__)), extractor_sha256=sha256(scripts / "evs_direct_acoustics.py"),
                   encoder_sha256=sha256(encoder), decoder_sha256=sha256(decoder), sources=[])
    for ordinal, (name, filename, seconds) in enumerate(SOURCES):
        baseline = json.loads((args.baseline / (name + ".json")).read_text())
        source = args.baseline / "sources" / name / filename
        source_hash = sha256(source)
        if baseline["source"] != name or source_hash != baseline["input_sha256"]:
            raise ValueError(f"{name}: A1 source mismatch")
        with tempfile.TemporaryDirectory() as temp:
            scratch = Path(temp)
            stream = create_stream(source, seconds, encoder, scratch)
            stream_hash = sha256(stream)
            if stream_hash != baseline["encoder_stream_sha256"]:
                raise ValueError(f"{name}: A1 encoded stream mismatch")
            rows = np.fromfile(stream, dtype="<u2").reshape(-1, 266)
            if (len(rows) != baseline["frames"] or not np.all(rows[:, 0] == 0x6B21)
                    or not np.all(rows[:, 1] == 264)
                    or not np.all(np.isin(rows[:, 2:], [0x7f, 0x81]))):
                raise ValueError(f"{name}: expected good 264-bit G.192 frames throughout")
            words = np.packbits(rows[:, 2:] == 0x81, axis=1)
            raw = scratch / "reference.pcm"
            subprocess.run([decoder, "-q", "-no_delay_cmp", "32", stream, raw], check=True, capture_output=True)
            result = measure(words, np.fromfile(raw, dtype="<i2"), ordinal, scaled_innovation_energy)
            receipt["sources"].append(dict(source=name, source_sha256=source_hash,
                                           stream_sha256=stream_hash, pcm_sha256=sha256(raw), **result))
    args.output.write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
