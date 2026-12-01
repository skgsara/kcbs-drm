"""Prepare A1-matched EVS streams and directly observed pulse tracks for the four speech clips."""
import argparse
import importlib.util
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
from evs_direct_pulses import fixed_codebook_pulses

# The parent study fixes the source names, clipping, normalization and encoding.
PREPARER = HERE.parent / "score.py"
spec = importlib.util.spec_from_file_location("a1_envelope", PREPARER)
envelope = importlib.util.module_from_spec(spec)
spec.loader.exec_module(envelope)
sha256 = envelope.sha256

# Independently recorded SHA-256s for the A1 inputs and the resulting stock G.192 streams.
HASHES = {
    "librivox-ko-hyun-01": ("ed452141858a7573edca5254cf4ba1150dfb22d32dbb57f688a6ee424aa78c02",
                            "b4c2bfb0b5d55bc439e1ca05ad2cdb24079229e290916e1cce4704b534f1cbf3"),
    "librivox-en-spc160-duringmusic": ("ff853bd1263f8fed9f727ad78c716c964fa1f2ad8d61c4c6061dec6402500b10",
                                       "e32be02b138700c038a2fdaec058795e62cf7492d76fee8204c0d38a9252dbf7"),
    "librivox-en-spc160-withaflower": ("f76de68d452937db825456a3cfc7f76a248fb73dcb1e6ce441114652a1855e14",
                                       "54767e310b47bca2f62c6f9f252aac581d275439424eea245134206db18608ff"),
    "librivox-en-spc160-anticipation": ("02201621eb172d9969a3d4a735ae7f680520663ddc112963399109d3792b5618",
                                       "7e04d59a58dff251f128891501d12105133e170f22c5e09357415fc4cc16769b"),
}
VISIBLE = np.arange(33) % 3 != 1


def prepare_source(output, source_dir, encoder, name, filename, duration):
    source = source_dir / name / filename
    if not source.is_file():
        source = source_dir / filename
    source_hash, stream_hash = HASHES[name]
    if sha256(source) != source_hash:
        raise ValueError(f"{name}: source differs from A1")

    dest = output / name
    dest.mkdir()
    with TemporaryDirectory(dir=output) as scratch:
        stream = envelope.create_stream(source, duration, encoder, Path(scratch))
        if sha256(stream) != stream_hash:
            raise ValueError(f"{name}: EVS stream differs from A1")
        stream.rename(dest / "stream.192")

    wire = np.fromfile(dest / "stream.192", "<u2").reshape(-1, 266)
    if not ((wire[:, 0] == 0x6b21).all() and (wire[:, 1] == 264).all()):
        raise ValueError(f"{name}: expected complete 264-bit EVS words")
    bits = wire[:, 2:][:, np.repeat(VISIBLE, 8)]
    if not np.isin(bits, (0x7f, 0x81)).all():
        raise ValueError(f"{name}: invalid G.192 softbit")
    direct = np.zeros((len(wire), 33), dtype=np.uint8)
    direct[:, VISIBLE] = np.packbits(bits == 0x81, axis=1)
    pulses, tracks = fixed_codebook_pulses(direct, np.broadcast_to(VISIBLE, direct.shape))
    mask = np.packbits(tracks, axis=-1, bitorder="little").squeeze(-1)
    mask.tofile(dest / "track-mask.u8")
    direct[:, 0].tofile(dest / "modes.u8")
    np.save(dest / "expected-pulses.npy", pulses, allow_pickle=False)
    files = {part: sha256(dest / part)
             for part in ("stream.192", "modes.u8", "track-mask.u8", "expected-pulses.npy")}
    metadata = dict(source=name, frames=len(wire), source_file=filename, source_sha256=source_hash,
                    a1_encoder_stream_sha256=stream_hash, files=files)
    (dest / "manifest.json").write_text(json.dumps(metadata, indent=2) + "\n")
    return metadata


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", required=True, type=Path,
                        help="directory containing the four MP3s, directly or under per-source directories")
    parser.add_argument("--out", required=True, type=Path, help="new inputs directory")
    parser.add_argument("--encoder", type=Path, default=ROOT / "work/evs_gcc_independent/EVS_cod")
    args = parser.parse_args()
    if tuple(s[0] for s in envelope.SOURCES) != tuple(HASHES):
        raise ValueError("A1 source definitions have changed")
    if args.out.exists():
        parser.error("--out must be a new directory")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=args.out.parent) as stage:
        staged = Path(stage) / "inputs"
        staged.mkdir()
        records = [prepare_source(staged, args.source_dir, args.encoder, *entry) for entry in envelope.SOURCES]
        sources = (Path(__file__), PREPARER, ROOT / "scripts/evs_direct_pulses.py",
                   ROOT / "scripts/evs_direct_acoustics.py")
        metadata = dict(visible_word_octets=np.flatnonzero(VISIBLE).tolist(), encoder_sha256=sha256(args.encoder),
                        code_sha256={str(p.relative_to(ROOT)): sha256(p) for p in sources}, sources=records)
        (staged / "manifest.json").write_text(json.dumps(metadata, indent=2) + "\n")
        staged.rename(args.out)
    for record in records:
        print(record["source"], record["frames"], record["a1_encoder_stream_sha256"])


if __name__ == "__main__":
    main()
