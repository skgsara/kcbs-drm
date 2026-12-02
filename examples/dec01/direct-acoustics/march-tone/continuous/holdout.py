"""Generate test-only 32 kHz FFmpeg oscillator controls, each independently encoded."""
import argparse
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

RATE = 32000
SEED = 2026122031
VISIBLE = np.arange(33) % 3 != 1


@dataclass(frozen=True)
class Trial:
    hz: float
    level_db: float
    background: str
    start_sample: int
    fade_samples: int
    noise_seed: int
    snr_db: float


def trials():
    """Stratified off-grid list with explicit center and hard-alias frequencies."""
    rng = np.random.default_rng(SEED)

    def grid(low, high, count):
        return low + (np.arange(count) + rng.uniform(.15, .85, count)) * (high - low) / count

    hz = np.r_[grid(970, 1030, 49), 1000, grid(875, 949, 6), grid(949, 970, 12),
               grid(1030, 1050, 12), grid(1050, 1110, 14), [1082, 1085, 1088], grid(1110, 1125, 3),
               grid(250, 875, 10), grid(1125, 3500, 10)]
    result = []
    for i, frequency in enumerate(rng.permutation(hz)):
        result.append(Trial(float(frequency), float(rng.uniform(-31, -10)), "pink" if i % 3 == 0 else "clean",
                            int(rng.integers(1, RATE)), int(rng.integers(640, 6401)),
                            int(rng.integers(1, 2**31-1)), float(rng.uniform(25, 39))))
    return result


def lavfi(graph):
    pcm = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", graph,
                          "-ac", "1", "-f", "f64le", "pipe:1"], check=True, stdout=subprocess.PIPE).stdout
    signal = np.frombuffer(pcm, "<f8")
    if signal.shape != (3 * RATE,):
        raise ValueError("FFmpeg input did not contain exactly three seconds")
    return signal


def waveform(trial):
    end = trial.start_sample + 3 * RATE
    tone = lavfi(f"sine=frequency={trial.hz:.15f}:sample_rate={RATE}:duration=4,"
                 f"atrim=start_sample={trial.start_sample}:end_sample={end}")
    clean = tone * (32767 * 10**(trial.level_db / 20) / np.max(np.abs(tone[RATE:])))
    if trial.background == "pink":
        noise = lavfi(f"anoisesrc=sample_rate={RATE}:duration=3:color=pink:seed={trial.noise_seed}")
        clean += noise * (np.linalg.norm(clean[RATE:]) / (np.linalg.norm(noise[RATE:]) * 10**(trial.snr_db / 20)))
    clean[:trial.fade_samples] *= np.linspace(0., 1., trial.fade_samples)
    if np.max(np.abs(clean)) > 32767 or not np.all(np.isfinite(clean)):
        raise ValueError("invalid signal level")
    return np.rint(clean).astype("<i2")


def verify_peak(pcm, hz):
    # Two full seconds, Hann-windowed. Interpolate the largest log-magnitude peak on its 0.5 Hz grid.
    tone = pcm[RATE:].astype(float)
    spectrum = np.abs(np.fft.rfft(tone * np.hanning(len(tone))))
    k = int(np.argmax(spectrum))
    left, center, right = np.log(spectrum[k-1:k+2])
    measured = (k + .5 * (left-right) / (left-2*center+right)) * RATE / len(tone)
    if abs(measured - hz) > .05:
        raise ValueError(f"rendered frequency differs from requested {hz:.6f}: {measured:.6f}")
    return float(measured)


def encode(encoder, temp, pcm):
    source, stream = temp/"holdout.s16", temp/"holdout.g192"
    source.write_bytes(pcm.tobytes())
    subprocess.run([encoder, "-q", "-max_band", "SWB", "13200", "32", source, stream],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    raw = np.fromfile(stream, "<u2").reshape(-1, 266)
    if len(raw) not in (150,151) or not np.all(raw[:,:2] == [0x6b21,264]):
        raise ValueError("expected an unbroken three-second EVS 13.2 kb/s stream")
    received = raw[50:150,2:][:,np.repeat(VISIBLE,8)]
    if not np.isin(received,[0x7f,0x81]).all():
        raise ValueError("invalid received EVS symbols")
    return np.packbits(received == 0x81,axis=1)


def cases(encoder, temp):
    for trial in trials():
        pcm = waveform(trial)
        measured = verify_peak(pcm, trial.hz)
        yield trial, encode(encoder, temp, pcm), sha256(pcm.tobytes()).hexdigest(), measured


def independent_controls(encoder, temp):
    """Yield frequencies, clean peak dBFS, background IDs and 100 x 22 direct word matrices."""
    with TemporaryDirectory(dir=temp) as folder:
        for trial, words, _, _ in cases(Path(encoder).resolve(), Path(folder)):
            yield trial.hz, trial.level_db, trial.background, words


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("encoder", type=Path, help="Stock EVS encoder executable")
    p.add_argument("output", type=Path, help="Fresh NPZ file")
    p.add_argument("--codec", required=True, choices=("float", "fixed"))
    args = p.parse_args()
    encoder = args.encoder.resolve(strict=True)
    ffmpeg = subprocess.run(["ffmpeg","-version"], check=True, capture_output=True, text=True).stdout.splitlines()[0]
    with TemporaryDirectory() as tmp:
        rows = list(cases(encoder,Path(tmp)))
    specs, words, hashes, measured = zip(*rows, strict=True)
    with args.output.open("xb") as out:
        np.savez_compressed(out, hz=[s.hz for s in specs], level=[s.level_db for s in specs],
                            background=[s.background for s in specs], words=np.stack(words), pcm_sha256=hashes,
                            measured_hz=measured, seed=SEED, spec_json=json.dumps([asdict(s) for s in specs]),
                            codec=args.codec, encoder_sha256=sha256(encoder.read_bytes()).hexdigest(),
                            generator_sha256=sha256(Path(__file__).read_bytes()).hexdigest(), ffmpeg_version=ffmpeg)
    print(json.dumps(dict(trials=len(rows),codec=args.codec, ffmpeg=ffmpeg, center_word_shape=words[0].shape,
                          max_physical_frequency_error_hz=float(np.max(np.abs(np.array(measured)-[s.hz for s in specs]))),
                          pcm_distinct=len(set(hashes)), output_sha256=sha256(args.output.read_bytes()).hexdigest())))


if __name__ == "__main__":
    main()
