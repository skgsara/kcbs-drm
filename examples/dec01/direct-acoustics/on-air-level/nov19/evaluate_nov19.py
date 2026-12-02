"""Frozen November 19 CS8 inference and independent timing checks on two historical audio publications."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np
from scipy.io import wavfile
from scipy.signal import fftconvolve
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import evaluate_level as level

ROOT = level.model.ROOT
IQ_SHA = "0764eb4f22d318efdda8572efe78269796f6ae8bd6257b63738537c95617486f"
PROJECTION_SHA = "d550cd4b248d926a341b345328911bbfed2b579870f3e46eb9d79108aa042b9b"
WAV_SHA = "ebb86eab03fe3531306f81aa9e67aa173b6539b20f0597d55b9c7b574f8a1fa2"
MP3_SHA = "f2f124facfc0b8d73e342851eb90021bdcae87f76e1a674bd3d06871c683b1fc"
COEFFICIENTS = np.array([0.383600285157722, -0.7380273425533421, 0.3550629928753027, -0.7360589462037392])
RATE = 16000


class FrozenLevel:
    def predict(self, features):
        return features @ COEFFICIENTS


def quantized_digest(x):
    keep = sha256()
    for i in range(0, len(x), 256):
        keep.update(np.clip(np.rint(x[i:i+256]), -32768, 32767).astype("<i2").tobytes())
    return keep.hexdigest()


def infer(iq, receiver, a1):
    if iq.stat().st_size != 597076480 or level.digest(iq) != IQ_SHA:
        raise ValueError("expected the complete original November 19 CS8")
    if not receiver.exists():
        subprocess.run([sys.executable, "-B", ROOT / "scripts/receive_drm_iq.py", iq, receiver,
                        "--sample-rate", "912000"], check=True, stdout=subprocess.DEVNULL)
    report = json.loads((receiver / "report.json").read_text())
    if (report["consumed_sample_pairs"] != iq.stat().st_size // 2 or report["sample_rate_hz"] != 912000
            or report["channel_offset_hz"] != 0):
        raise ValueError("incomplete or off-frequency raw replay")
    projection = receiver / "transport/direct-slots.npz"
    if level.digest(projection) != PROJECTION_SHA:
        raise ValueError("full-replay native projection changed")
    if json.loads((HERE.parent / "receipt.json").read_text())["coefficients_db"] != COEFFICIENTS.tolist():
        raise ValueError("registered coefficients changed")
    fit, donors = level.train(a1)
    estimate, predictions = level.infer_level(level.infer_one(fit, projection), FrozenLevel(), projection)
    coords = estimate["coordinates"]
    eligible = np.isfinite(predictions["level"])
    if not np.array_equal(eligible, np.isfinite(predictions["shuffled_level"])):
        raise ValueError("level arm eligibility mismatch")
    coverage = dict(iq_sha256=IQ_SHA, iq_bytes=iq.stat().st_size, source_pairs=report["consumed_sample_pairs"],
                    source_rate_hz=report["sample_rate_hz"], duration_seconds=report["consumed_sample_pairs"]/912000,
                    services=report["services"], receiver_status=report["status"], native_msc_rows=report["native_rows"],
                    native_msc_sha256=level.digest(receiver / "rf/msc.bin"), crc_valid_packets=report["crc_valid_packets"],
                    crc_valid_assigned_units=report["crc_valid_assigned_units"], complete_groups=report["unique_complete_counters"],
                    accepted_transport_slots=report["coverage"]["accepted_transport_slots"],
                    supplied_programme_words=report["coverage"]["supplied_audio_words"],
                    projection_sha256=PROJECTION_SHA, complete_universal_slots=len(coords),
                    full_context_slots=int(estimate["interior"].sum()), native_coordinate_ranges=level.quality.ranges(coords),
                    tcx_gain_eligible_slots=int(eligible.sum()), spectrum_sha256=sha256(
                        estimate["arms"]["uncorrected"]["log_bands"].astype("<f4").tobytes()).hexdigest(),
                    waveform_sha256={k:quantized_digest(a["waveform"]) for k,a in estimate["arms"].items()},
                    eligible_coordinate_sha256=sha256(coords[eligible].astype("<i8").tobytes()).hexdigest(),
                    relative_levels_sha256={k:sha256(a[eligible].astype("<f8").tobytes()).hexdigest()
                                            for k,a in predictions.items()})
    return estimate, predictions, donors, coverage


def historical_audio():
    wav = ROOT / "examples/nov19/mothers-voice-fully-supplied-8s4.wav"
    mp3 = ROOT / "examples/nov19/mothers-voice.mp3"
    if level.digest(wav) != WAV_SHA or level.digest(mp3) != MP3_SHA:
        raise ValueError("published audio changed")
    rate, short = wavfile.read(wav)
    if rate != RATE or short.shape != (420 * 320,) or short.dtype != np.int16:
        raise ValueError("unexpected WAV format")
    cmd = ["ffmpeg", "-v", "error", "-i", mp3, "-ac", "1", "-ar", str(RATE), "-f", "s16le", "pipe:1"]
    long = np.frombuffer(subprocess.run(cmd, capture_output=True, check=True).stdout, dtype="<i2")
    return short, long


def match(template, track):
    v, x = template.astype(np.float64), track.astype(np.float64)
    v -= np.mean(v)
    n = len(v)
    dot = fftconvolve(x, v[::-1], mode="valid")
    def running_sum(values):
        prefix = np.r_[0., np.cumsum(values)]
        return prefix[n:] - prefix[:-n]
    power = np.maximum(running_sum(x*x) - running_sum(x)**2/n, 0)
    scores = dot / np.sqrt(np.maximum(power, 1.) * (v @ v))
    best = int(scores.argmax())
    runner = float(max(np.max(scores[:max(0, best-RATE)], initial=-1),
                       np.max(scores[best+RATE+1:], initial=-1)))
    return best, float(scores[best]), runner


def locate(short, long):
    origin, corr, other = match(short, long)
    thirds = []
    for start in range(0, len(short), len(short)//3):
        position, value, _ = match(short[start:start+len(short)//3], long)
        thirds.append(dict(inferred_origin_samples=position-start, correlation=value))
    consistent = all(abs(d["inferred_origin_samples"] - origin) <= 16 for d in thirds)
    return dict(wav_sha256=WAV_SHA, mp3_sha256=MP3_SHA, sample_rate_hz=RATE, wav_samples=len(short),
                mp3_decoded_samples=len(long), decoded_mp3_pcm_sha256=sha256(long.tobytes()).hexdigest(),
                mp3_start_sample=origin, mp3_start_seconds=origin/RATE, mp3_frame_ordinal=origin//320,
                within_frame_sample=origin%320, normalized_correlation=corr, nonlocal_runner_up_correlation=other,
                three_thirds=thirds, historical_relative_match_verified=corr>.80 and corr-other>.10 and consistent)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iq", type=Path, default=ROOT / "work/dec01-iq/nov19-level/original.cs8")
    parser.add_argument("--receiver", type=Path, help="reuse previously generated matching whole-file receiver output")
    parser.add_argument("--a1", type=Path, default=level.model.BASELINE)
    parser.add_argument("--output", type=Path, default=HERE / "receipt.json")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp, threadpool_limits(limits=1):
        receiver = args.receiver if args.receiver else Path(tmp) / "receiver"
        _, _, donors, radio = infer(args.iq, receiver, args.a1)
        # The radio predictions and their fingerprints are now complete.
        short, long = historical_audio()
        location = locate(short, long)
    receipt = dict(study="Public November 19 whole-CS8 level estimation, publication-coordinate prerequisite",
                   source_url="https://github.com/skgsara/kcbs-drm/releases/download/samples-2026-11-28/onair_drm_6.140MHz_0.912Msps_20261119-173139.cs8",
                   donors=donors, coefficients_db=COEFFICIENTS.tolist(), original_iq=radio, historical_audio=location,
                   published_absolute_start_coordinate=None, published_coordinate_waveform_scores=None,
                   reason="Neither historical publication supplies a native counter, phase or slot anchor.",
                   hashes={str(f.relative_to(ROOT)):level.digest(f) for f in (
                       HERE / "protocol.md", Path(__file__), HERE.parent / "evaluate_level.py", HERE.parent / "receipt.json",
                       level.QUALITY / "predict.py", level.model.HERE / "score.py",
                       ROOT / "scripts/receive_drm_iq.py", ROOT / "scripts/evs_direct_tcx.py")})
    args.output.write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
