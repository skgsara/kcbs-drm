"""Estimate the 15-band speech envelope and render signed audio from a single KCBS IQ recording."""
import argparse
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

from estimate import CENTERS, HERE, PIN, ROOT, checked, design, read, save, sha, waveform
from train import CONFIG, predict, schedule
from listen_kcbs_iq import relocate_witnesses


def load_model():
    training = HERE / "training.json"
    fit = read(training)
    if fit["protocol"] != PIN or tuple(fit["config"]) not in CONFIG:
        raise ValueError("Unexpected calibration protocol or configuration")
    checked(HERE / "protocol.md", PIN)
    checked(HERE / "estimate.py", fit["extractor"])
    checked(HERE / "train.py", fit["trainer"])
    with np.load(checked(HERE / "weights.npz", fit["weights"]), allow_pickle=False) as archive:
        model = {key: archive[key] for key in archive.files}
    return model, dict(protocol_sha256=PIN, training_sha256=sha(training), weights_sha256=fit["weights"],
                       extractor_sha256=fit["extractor"], trainer_sha256=fit["trainer"], config=fit["config"])


def render_file(listening, dest, direct, item, number, model, config):
    first = int(item["first_native_tick"]) * 20 + int(item["first_slot"])
    baseline = checked(listening / item["file"], item["sha256"])
    rate, pcm = wavfile.read(baseline, mmap=True)
    if (rate != 32000 or pcm.ndim != 1 or pcm.dtype != np.int16 or len(pcm) != item["samples"]
            or not len(pcm) or len(pcm) % 640):
        raise ValueError("Baseline PCM and native word clock differ")
    words = len(pcm) // 640
    received = np.zeros(words, bool)
    for offset, length in item["received_ranges"]:
        if offset < 0 or length < 1 or offset + length > words or received[offset:offset + length].any():
            raise ValueError("Invalid received range")
        received[offset:offset + length] = True
    if pcm.reshape(words, 640)[~received].any():
        raise ValueError("Baseline sounds outside its received ranges")
    features, active, pitch, _, carrier = design(baseline, direct, first)
    gains = schedule(predict(features, model), active, pitch, *config[1:])
    if not np.isfinite(gains).all():
        raise ValueError("Invalid predicted band gain")
    signed, health = waveform(carrier, gains, active)
    if health["filled_silent_words"] or health["rails"] or health["peak"] > 31456:
        raise ValueError("Estimated waveform violates native gap or signed headroom bounds")
    fields = dest / f"envelope-{number:03d}.npz"
    output = dest / f"speech-{number:03d}.wav"
    np.savez_compressed(fields, first=first, native_hop=2 * first + np.arange(len(gains), dtype=np.int64),
                        center_hz=CENTERS, active=active, pitch=pitch, gains=gains)
    wavfile.write(output, rate, signed)
    return dict(file=output.name, sha256=sha(output), fields=fields.name, fields_sha256=sha(fields),
                baseline_file=str(baseline.relative_to(dest)), baseline_sha256=item["sha256"],
                first_native_word=first, words=words, samples=len(signed), sample_rate_hz=rate,
                hop_samples=320, received_ranges=item["received_ranges"], eligible_hops=int(active.sum()),
                eligible_words=int(active[::2][:-1].sum()), existing_harmonic_words=item["harmonic_words"],
                **health)


def render(listening, dest, model, calibration):
    manifest = listening / "report.json"
    report = read(manifest)
    native_path = checked(listening / report["receiver_report"], report["receiver_report_sha256"])
    native = read(native_path)
    speech = report["speech"]
    if speech["profile"] != "pitch_synchronous_contextual_speech":
        raise ValueError("Expected the 4 kHz contextual harmonic speech carrier")
    result = dict(format="kcbs-research-speech-envelope-v1", iq_sha256=report["iq_sha256"],
                  consumed_sample_pairs=report["consumed_sample_pairs"], iq_sample_rate_hz=report["sample_rate_hz"],
                  verified_audio_words=report["verified_audio_words"], calibration=calibration,
                  playback_sha256=sha(Path(__file__)), baseline_profile=speech["profile"],
                  listening_report=str(manifest.relative_to(dest)), listening_report_sha256=sha(manifest),
                  receiver_report=str(native_path.relative_to(dest)), receiver_report_sha256=sha(native_path),
                  files=[])
    meta = native.get("diversity", {}).get("direct_slots") or native.get("direct_slots")
    if meta:
        direct = native_path.parent / meta["file"]
        result.update(projection=str(direct.relative_to(dest)), projection_sha256=sha(direct))
    if speech["files"]:
        if not meta or result["projection_sha256"] != speech["projection_sha256"]:
            raise ValueError("Speech and direct projection receipts differ")
        with np.load(direct, allow_pickle=False) as archive:
            mask = archive["direct_octet_mask"]
            if mask.dtype != bool or mask.shape != (len(archive["ticks"]), 20, 33) or mask[:, :, 1::3].any():
                raise ValueError("Expected directly carried native octets")
        for i, item in enumerate(speech["files"], 1):
            result["files"].append(render_file(listening, dest, direct, item, i, model, calibration["config"]))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("iq", type=Path, help="IQ WAV/FLAC or raw CF32/CS8")
    parser.add_argument("output", type=Path, help="new directory for native clocks, band gains, signed WAVs and receipts")
    parser.add_argument("--sample-rate", type=int, help="complex pairs per second for raw IQ")
    parser.add_argument("--offset-hz", type=float, help="raw IQ channel offset in Hz")
    parser.add_argument("--dream", type=Path, help="finite-input Dream executable")
    parser.add_argument("--graph", type=Path, help="installed copy of the fixed speech graph")
    parser.add_argument("--recover-fades", action="store_true", help="include pilot-centered reception passes")
    parser.add_argument("--reacquire", action="store_true", help="try additional acquisition starts")
    parser.add_argument("--diversity", action="store_true", help="combine reception profiles on this IQ")
    args = parser.parse_args()
    iq = args.iq.resolve(strict=True)
    output = args.output.resolve()
    if output.exists():
        raise FileExistsError(output)
    model, calibration = load_model()
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent, prefix=".speech-envelope-") as temp:
        stage = Path(temp) / "finished"
        stage.mkdir()
        listening = stage / "listening"
        cmd = [sys.executable, "-B", str(ROOT / "scripts/listen_kcbs_iq.py"), str(iq), str(listening)]
        for key in ("sample_rate", "offset_hz", "dream", "graph"):
            value = getattr(args, key)
            if value is not None:
                cmd.extend(["--" + key.replace("_", "-"), str(value)])
        for key in ("recover_fades", "reacquire", "diversity"):
            if getattr(args, key):
                cmd.append("--" + key.replace("_", "-"))
        subprocess.run(cmd, check=True)
        # The native packet ledger records absolute paths to retained RF witnesses.
        relocate_witnesses(listening / "radio", stage, output)
        with threadpool_limits(limits=1):
            receipt = render(listening, stage, model, calibration)
        save(stage / "report.json", receipt)
        output.mkdir()
        try:
            stage.replace(output)
        except OSError:
            output.rmdir()
            raise
    for row in receipt["files"]:
        print(output / row["file"])
    print(output / "report.json")


if __name__ == "__main__":
    main()
