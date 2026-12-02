"""Reproduce the two registered November 27 packet projections from individual IQ files."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile
import wave

import numpy as np


ROOT = Path(__file__).resolve().parents[4]
ORIGINAL = ROOT / "work/dec01-iq/nov27-research"
OUTPUT = ROOT / "work/dec02-spectrum/music-waveform-training/input/radio-reproduction"
PRIOR = {
    3205: ("c3a47ab1cbe110e3cb428660273dc3204acad4dd489a1a2d0509b5c49fa7190c",
           "14278c29def1ddaaf3a56a9e9b3ba6c6751873c444c4f3cc88aa11880ef3ff06"),
    6140: ("9f708e4e206605ad934d9dcddeb183b7f0a011f631b7a998674aa74c5662c6ab",
           "8b4cd5ad3caa7ca69fe1240158d1d437df0ab35d3fa78e7a1312deaede12346c"),
}
PROGRAMME_ORIGIN = 2_631_293_140
PASSAGE = np.arange(2_631_293_400, 2_631_294_000, dtype="<i8")
VISIBLE = np.arange(33) % 3 != 1


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def array_receipt(array):
    return dict(shape=list(array.shape), dtype=array.dtype.str,
                sha256=hashlib.sha256(array.tobytes(order="C")).hexdigest())


def _read(channel, path):
    if sha(path) != PRIOR[channel][1]:
        raise ValueError(f"{channel} projection differs from published receiver digest")
    with np.load(path, allow_pickle=False) as data:
        native = {key: data[key] for key in data.files}
    ticks = native["ticks"]
    coords = (20 * ticks[:, None] + np.arange(20, dtype="<i8")).ravel()
    words = native["direct_octets"].reshape(-1, 33)
    observed = native["direct_octet_mask"].reshape(-1, 33)
    capture = native["received_octet_mask"].reshape(-1, 33)
    if (np.any(np.diff(coords) != 1) or words.dtype != np.uint8 or observed.dtype != bool
            or capture.dtype != bool or not native["packet_ok"].all() or not capture.all()
            or not np.array_equal(observed, capture & VISIBLE) or np.any(words[~observed])):
        raise ValueError(f"{channel} invalid native timeline, evidence mask or placeholder")
    return (coords, words[:, 0], words, observed), native


def load_radio(hz, reproduction_dir=OUTPUT):
    """Load one complete received run; the per-word boolean mask marks known clear octets.

    hz accepts either integer kHz (3205, 6140) or integer Hz. coords are absolute
    20 ms slots. The first octet is directly observed on every supplied frame.
    """
    channel = int(hz)
    if channel in (3_205_000, 6_140_000):
        channel //= 1000
    if channel not in PRIOR:
        raise ValueError("expected the registered 3205 or 6140 kHz channel")
    directory = Path(reproduction_dir) / f"rf-{channel}"
    report = json.loads((directory / "receipt.json").read_bytes())
    if (report["iq_sha256"], report["projection_sha256"]) != PRIOR[channel]:
        raise ValueError("unexpected RF receipt")
    arrays, _ = _read(channel, directory / "transport/direct-slots.npz")
    return arrays


def reproduce(channel, source, root, dream):
    # Use only transport from the finite native receiver. No acoustic predictor or scorer is called.
    sys.path.insert(0, str(ROOT / "scripts"))
    from direct_kcbs_text import kcbs_identity
    from project_evs_group import save_packet_projection
    from receive_drm_iq import assemble, native_pass, offline_dream

    iq = source / f"KCBS2_20261127T061722Z_{channel}kHz_IQ.wav"
    digest = sha(iq)
    with wave.open(str(iq)) as handle:
        layout = (handle.getnframes(), handle.getframerate(), handle.getnchannels(), handle.getsampwidth())
    if digest != PRIOR[channel][0] or iq.stat().st_size != 1_440_044 or layout != (360_000, 12_000, 2, 2):
        raise ValueError(f"{channel} does not match the original stereo s16 IQ capture")
    out = root / f"rf-{channel}"
    out.mkdir(parents=True, exist_ok=False)
    dream = offline_dream(dream)
    _, counts = native_pass(iq, out, dream, "wiener", 1)
    if not kcbs_identity(counts["services"]):
        raise ValueError(f"{channel} service identity missing")
    counts.update(assemble([out / "rf/msc.bin"], out))
    projection = out / "transport/direct-slots.npz"
    summary = save_packet_projection(out / "transport/packets.npz", projection)
    arrays, native = _read(channel, projection)
    coords, modes, words, observed = arrays
    # Only after the new projection is complete, check each value and evidence bit against the earlier replay.
    old_arrays, old_native = _read(channel, source / f"rf-{channel}/transport/direct-slots.npz")
    if (native.keys() != old_native.keys()
            or any(not np.array_equal(a, b) for a, b in zip(arrays, old_arrays, strict=True))
            or any(not np.array_equal(a, old_native[key]) for key, a in native.items())):
        raise ValueError("fresh replay differs from prior native arrays")
    start = int(np.searchsorted(coords, PASSAGE[0]))
    end = start + len(PASSAGE)
    if (not np.array_equal(coords[start:end], PASSAGE) or start < 2 or end + 2 > len(coords)
            or not observed[start - 2:end + 2, VISIBLE].all()):
        raise ValueError("published passage or its required two-frame context was not received")
    report = dict(frequency_khz=channel, iq_name=iq.name, iq_sha256=digest, iq_bytes=iq.stat().st_size,
                  input_sample_pairs=layout[0], input_rate_hz=layout[1], input_channels=layout[2],
                  sample_bytes=layout[3], consumed_iq_pairs=layout[0], dream_sha256=sha(dream),
                  receiver_profile="wiener", mlc_iterations=1, projection_sha256=sha(projection),
                  packet_snapshot_sha256=sha(out / "transport/packets.npz"), **counts,
                  projection=summary, native_arrays={key: array_receipt(a) for key, a in native.items()},
                  receive_programme_frame_origin=PROGRAMME_ORIGIN, frame_period_seconds=0.02,
                  first_absolute_coordinate=int(coords[0]), last_absolute_coordinate=int(coords[-1]),
                  whole_timeline_frames=len(coords),
                  whole_timeline_programme_slice=[int(coords[0])-PROGRAMME_ORIGIN, int(coords[-1])+1-PROGRAMME_ORIGIN],
                  passage_programme_slice=[260, 860], passage_reception_slice=[start, end],
                  passage_coordinates_inclusive=[int(PASSAGE[0]), int(PASSAGE[-1])], passage_frames=len(PASSAGE),
                  prior_all_arrays_identical=True, direct_octet_indices=np.flatnonzero(VISIBLE).tolist(),
                  published_passage_has_both_context_frames=True)
    for subset, sl in (("all_fields", slice(None)), ("passage_fields", slice(start, end))):
        fields = dict(coords=coords, modes=modes, words=words, observed=observed,
                      capture=native["received_octet_mask"].reshape(-1, 33))
        report[subset] = {key: array_receipt(a[sl]) for key, a in fields.items()}
    (out / "receipt.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


def write_manifest(root):
    receipts = {channel: root / f"rf-{channel}/receipt.json" for channel in PRIOR}
    if not all(path.is_file() for path in receipts.values()):
        return
    channels = {}
    for channel, path in receipts.items():
        info = json.loads(path.read_bytes())
        if (info["iq_sha256"], info["projection_sha256"]) != PRIOR[channel]:
            raise ValueError(f"{channel} IQ/projection pin mismatch")
        fields = ("iq_name", "iq_sha256", "projection_sha256", "first_absolute_coordinate",
                  "last_absolute_coordinate", "whole_timeline_frames", "whole_timeline_programme_slice",
                  "passage_reception_slice", "passage_fields", "all_fields")
        channels[channel] = {key: info[key] for key in fields}
        channels[channel].update(receipt=str(path.relative_to(root)), receipt_sha256=sha(path))
    manifest = dict(capture_start_utc_from_names="2026-11-27T06:17:22Z",
                    programme_frame_zero_absolute_coordinate=PROGRAMME_ORIGIN,
                    origin_basis="Fixed published programme coordinate. Each absolute slot is 20*tick+slot.",
                    passage_programme_slice=[260, 860], passage_seconds=[5.20, 17.20],
                    clear_mask="observed[N,33] marks directly confirmed clear octets including the mode. "
                               "Every other word entry is a zero placeholder.",
                    capture_mask="The independent native received_octet_mask records all octets physically "
                                 "received in CRC-accepted packets, including those with unknown clear value.",
                    channels=channels, prepare_script_sha256=sha(Path(__file__)))
    with NamedTemporaryFile("w", dir=root, delete=False) as output:
        json.dump(manifest, output, indent=2)
        output.write("\n")
    Path(output.name).replace(root / "manifest.json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--khz", type=int, choices=PRIOR, nargs="+", default=list(PRIOR))
    parser.add_argument("--original", type=Path, default=ORIGINAL)
    parser.add_argument("--out", type=Path, default=OUTPUT)
    parser.add_argument("--dream", type=Path, default=ROOT / "work/dream-clear-control/dream")
    args = parser.parse_args()
    for channel in args.khz:
        report = reproduce(channel, args.original.resolve(), args.out.resolve(), args.dream)
        print(channel, report["whole_timeline_frames"], report["projection_sha256"], flush=True)
    write_manifest(args.out.resolve())
