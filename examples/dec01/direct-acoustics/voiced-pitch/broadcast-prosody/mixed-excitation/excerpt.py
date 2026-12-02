"""Export or verify the published 57–76 s mixed-excitation excerpt from the frozen IQ waveform."""
from hashlib import file_digest, sha256
import json
from pathlib import Path

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def main():
    manifest = HERE / "forecasts.json"
    pin = json.loads(manifest.read_text())["files"]["nov28"]["arms"]["received"]
    path = ROOT / pin["path"]
    assert digest(path) == pin["sha256"]
    rate, start, end = 32000, 57, 76
    expected, sr = sf.read(path, start=start*rate, stop=end*rate, dtype="int16")
    assert sr == rate and expected.shape == ((end-start)*rate,)
    excerpt = HERE / "nov28-57-76-mixed.flac"
    if not excerpt.exists():
        sf.write(excerpt, expected, rate, subtype="PCM_16")
    actual, sr = sf.read(excerpt, dtype="int16")
    assert sr == rate
    np.testing.assert_array_equal(actual, expected)
    receipt = dict(forecast_sha256=digest(manifest), source_wave=pin["sha256"], start_sample=start*rate,
                   samples=len(actual), sample_rate=rate, signed_pcm16_le=sha256(actual.astype("<i2").tobytes()).hexdigest(),
                   verifier=digest(Path(__file__)))
    (HERE/"excerpt.json").write_text(json.dumps(receipt, indent=2)+"\n")


if __name__ == "__main__":
    main()
