"""Verify the whole-recording CS8 receiver against the authored EF0201 sender after reception."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[3]
FIXTURE = ROOT / "examples/receiver-control/counter-discovery"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path, help="fresh directory for raw IQ and demodulation")
    parser.add_argument("--dream", type=Path, help="finite-file Dream with signalling and MSC output")
    args = parser.parse_args()
    work = args.work.resolve()
    work.mkdir(parents=True, exist_ok=False)
    source = FIXTURE / "iq48.flac"
    if digest(source) != "aefb03b842162624e4d8bbd4749e13d82cce9749e0e78460378dd6cdf2d95046":
        raise ValueError("authored EF0201 fixture changed")
    iq, rate = sf.read(source, dtype="float64", always_2d=True)
    if rate != 48000 or iq.shape != (1670400, 2):
        raise ValueError("unexpected authored IQ format")

    # Move the signal to +12 kHz before quantizing. At 48 kHz its phasor repeats every four pairs.
    offset = 12000
    rotated = (iq[:, 0] + 1j * iq[:, 1]) * (1j ** (np.arange(len(iq)) % 4))
    pairs = np.column_stack((rotated.real, rotated.imag))
    quantized = np.rint(pairs * 128).clip(-128, 127).astype(np.int8)
    raw = work / "fixture.cs8"
    quantized.tofile(raw)
    out = work / "receiver"
    command = [sys.executable, str(ROOT / "scripts/receive_drm_iq.py"), str(raw), str(out),
               "--sample-rate", str(rate), "--offset-hz", str(offset), "--diversity"]
    if args.dream:
        command.extend(["--dream", str(args.dream.resolve())])
    with (work / "stdout.json").open("w") as log:
        subprocess.run(command, stdout=log, check=True)
    report = json.loads((out / "report.json").read_bytes())
    channel = json.loads((out / "channel.json").read_bytes())
    if (report["status"] != "clear_audio" or report["source_format"] != "CS8" or
            report["consumed_sample_pairs"] != len(iq) or channel["source_sample_range"] != [0, len(iq)] or
            channel["output_frames"] != len(iq) or channel["offset_hz"] != offset):
        raise ValueError("receiver provenance or service acquisition differs")

    # Read the known sender ledger only after native RF demodulation and clear-service extraction finish.
    catalog = out / "audio/groups/catalog.json"
    scored = subprocess.run([sys.executable, str(FIXTURE / "holdout.py"), "score", str(FIXTURE / "sender.json"),
                             str(catalog), "--truth-sha256", "dccb8e7960e6a014b82ac815aebd0104a211d7cbf7faab6089adfcd2d3fd023f",
                             "--catalog-sha256", digest(catalog)], capture_output=True, text=True, check=True)
    score = json.loads(scored.stdout)
    (work / "word-score.json").write_text(scored.stdout)
    print(json.dumps(dict(input_flac_sha256=digest(source), raw_sha256=digest(raw),
                          dream_sha256=digest(Path(report["dream"])), source_pairs=len(iq),
                          raw_rate_hz=rate, raw_offset_hz=offset, consumed_pairs=report["consumed_sample_pairs"],
                          native_rows=report["native_rows"], native_msc_sha256=digest(out / "rf/msc.bin"),
                          catalog_sha256=digest(catalog), diversity=report["diversity"]["status"],
                          service=report["audio"]["service_id"], words=report["audio"]["supplied_words"],
                          pcm_samples=report["audio"]["pcm_samples"], text_records=report["text"]["records"],
                          word_score=score), indent=2))


if __name__ == "__main__":
    main()
