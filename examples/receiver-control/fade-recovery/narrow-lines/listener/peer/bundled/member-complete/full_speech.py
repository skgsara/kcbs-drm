"""Produce a reference hash using streaming raw samples and the independently measured file gain."""
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
import wave

import numpy as np
from scipy.io import wavfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "speech"))
from compare import OUT, RATE, WORD, peer, raw_slices, received_pitch


def main():
    radio = OUT / "member/radio"
    previous = peer.read(HERE.parent / "speech/results.json")["member"]
    report = peer.read(radio / "estimated-speech/report.json")
    row, = report["files"]
    base = radio / "estimated-speech" / row["file"]
    assert peer.digest(base) == previous["base_wav"] and report["projection_sha256"] == previous["native_projection"]
    fs, x = wavfile.read(base, mmap=True)
    assert fs == RATE and x.size == previous["base_complete_samples"]
    origin = row["first_native_tick"] * 20 + row["first_slot"]
    presence = np.zeros(row["timeline_slots"], dtype=bool)
    for i, n in row["received_ranges"]:
        presence[i:i+n] = True
    ids, hz = received_pitch(radio)
    use = np.isin(ids, origin + np.flatnonzero(presence), assume_unique=True)
    pitch = np.full(len(presence), np.nan)
    pitch[ids[use] - origin] = hz[use]
    eligible = np.isfinite(pitch) & x.reshape(-1, WORD).any(axis=1)
    gain = previous["gain"]
    maximum = 0.
    done = 0
    signed_hash = sha256()
    # Python wave writes a canonical PCM header; all lengths are known up front.
    example_header = io.BytesIO()
    with wave.open(example_header, "wb") as header:
        header.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
    header = bytearray(example_header.getvalue())
    assert len(header) == 44
    header[4:8] = (36 + 2*x.size).to_bytes(4, "little")
    header[40:44] = (2*x.size).to_bytes(4, "little")
    wav_hash = sha256(header)
    for offset, values in raw_slices(x, pitch, eligible, origin):
        assert offset == done
        done += len(values)
        maximum = max(maximum, -float(values.min()), float(values.max()))
        signed = np.rint(values.astype(float) * gain).astype("<i2").tobytes()
        signed_hash.update(signed)
        wav_hash.update(signed)
    assert done == x.size and maximum == previous["full_peak_before_headroom"]
    result = dict(speech_pcm_sha256=signed_hash.hexdigest(), speech_wav_sha256=wav_hash.hexdigest(), samples=done,
                  input_base_sha256=previous["base_wav"], projection=previous["native_projection"], peak_before_headroom=maximum,
                  whole_file_gain=gain, measured_harmonic_words=int(eligible.sum()), estimated_gap_samples=int((~presence).sum()) * WORD,
                  code=peer.digest(Path(__file__)), overlap_reference_sha256=peer.digest(HERE.parent / "speech/results.json"))
    (HERE / "speech-reference.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
