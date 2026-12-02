"""Measure motifs and time-signal pips within the independent archived recordings."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess

import numpy as np
from scipy import signal


NAMES = ("williams", "reiff", "fahey-6140", "fahey-3205", "vok", "pyongyang-fm")
SOURCES = {
    "williams": "https://www.nktechlab.org/wp-content/uploads/2010/11/101105-kcbs-signon.mp3",
    "reiff": "https://static1.squarespace.com/static/51a013dee4b0a2a2d2ef73e9/t/5c19164f0e2e724de16fa8af/1545148021255/2016-11-16_202736UTC_2850kHz_KCBS%2BPyongyang%2Bsignon_Daegu.mp3",
    "fahey-6140": "https://archive.org/download/6140-dprk-drm/KCBS%20DPRK%206140%202022-10-04.mp3",
    "fahey-3205": "https://archive.org/download/6140-dprk-drm/KCBS%20DPRK%203205%202022-10-04.mp3",
    "vok": "https://www.intervalsignals.net/sounds/kre-vo_korea_140412.mp3",
    "pyongyang-fm": "https://www.intervalsignals.net/sounds/kre-pyongyangfm_160811.mp3",
}
RATE = 8000
HOP = 400


def samples(path):
    proc = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:a:0",
                           "-ar", str(RATE), "-ac", "1", "-f", "f32le", "pipe:1"],
                          capture_output=True, check=True)
    return np.frombuffer(proc.stdout, "<f4"), bool(proc.stderr)


def features(y):
    windows = np.lib.stride_tricks.sliding_window_view(y, 800)[::HOP]
    fft = np.fft.rfft(windows * signal.windows.hann(800, sym=False), axis=1)
    power = np.abs(fft[:, 40:116])
    return power / np.maximum(np.linalg.norm(power, axis=1, keepdims=True), 1.e-6)


def ranked_positions(feature, template):
    similarity = sum(signal.correlate(feature[:, k], template[:, k], mode="valid", method="fft")
                     for k in range(template.shape[1])) / len(template)
    # Keep the strongest placement in each disjoint 8-second neighborhood.
    remaining = similarity.copy()
    best = []
    for _ in range(6):
        peak = int(np.argmax(remaining))
        best.append(dict(seconds=peak * HOP / RATE, mean_spectral_cosine=round(float(similarity[peak]), 6)))
        remaining[max(0, peak - 159):peak + 160] = -np.inf
    return best


def time_pips(y, anchor):
    """Measure four consecutive nominal-pip windows, each centering the FFT on the pip."""
    result = []
    for i in range(4):
        start = anchor - 3 + i
        length = 0.12 if i < 3 else 1.0
        lo = round((start + 0.04) * RATE)
        part = y[lo:lo + round(length * RATE)]
        fft = np.abs(np.fft.rfft(part * np.hanning(len(part)), n=65536))
        dominant = np.argmax(fft[round(200 / RATE * 65536):round(1800 / RATE * 65536)]) + round(200 / RATE * 65536)
        result.append(dict(approximate_onset_seconds=start, measurement_duration_seconds=length,
                           dominant_hz=round(float(dominant) * RATE / 65536, 2)))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference_dir", type=Path)
    parser.add_argument("new_receipt", type=Path)
    args = parser.parse_args()
    records, all_features = {}, {}
    for name in NAMES:
        path = args.reference_dir / (name + ".mp3")
        info = json.loads(subprocess.check_output([
            "ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
            "stream=sample_rate,channels,codec_name:format=duration", "-of", "json", str(path)]))
        y, warnings = samples(path)
        stream = info["streams"][0]
        records[name] = dict(file=path.name, sha256=sha256(path.read_bytes()).hexdigest(), bytes=path.stat().st_size,
                             url=SOURCES[name], source_rate=int(stream["sample_rate"]), channels=stream["channels"],
                             container_seconds=float(info["format"]["duration"]), decoded_8k_samples=len(y),
                             decoder_printed_warning=warnings)
        all_features[name] = features(y)
        if name in ("williams", "reiff", "pyongyang-fm"):
            anchor = {"williams": 88.76, "reiff": 145.05, "pyongyang-fm": 85.29}[name]
            records[name]["hour_pips"] = time_pips(y, anchor)
    # 100-ms windows starting at [1.00, 11.40] inclusive, all within the nominated audio slice.
    template = all_features["williams"][20:229]
    for name, feature in all_features.items():
        records[name]["strongest_separated_positions_seconds"] = ranked_positions(feature, template)
    out = dict(clock="seconds from FFmpeg decoded audio start, downmixed to mono 8 kHz; no UTC alignment assumed",
               primary=dict(source="williams", seconds=[1.0, 11.5]), wrong_tune=dict(source="pyongyang-fm", seconds=[0.5, 11.0]),
               search="reference-only open inventory, cosine on 400–1150 Hz normalized magnitude at 50 ms steps; same fixed pitch and rate",
               sources=records)
    with args.new_receipt.open("x") as f:
        json.dump(out, f, indent=2, allow_nan=False)
        f.write("\n")


if __name__ == "__main__":
    main()
