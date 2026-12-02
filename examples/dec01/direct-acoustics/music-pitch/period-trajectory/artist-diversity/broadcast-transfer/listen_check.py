"""Verify the normal single-IQ listening output and extract the clocked duet passage."""
import argparse
import json
from pathlib import Path

import numpy as np
import soundfile as sf
from transfer import HERE, OUT, REGISTER, r

IQ_SHA256 = "ebfab80f511044e48966836b70516505c8ecccfce31c49277c9eae92908b3042"
NATIVE_START = 2597251360
SAMPLES_PER_WORD = 640


def check(directory, clip, receipt):
    sealed = json.loads((HERE / "forecasts.json").read_bytes())
    if sealed["protocol"] != REGISTER:
        raise ValueError("Incorrect comparison protocol")
    expected = sealed["sources"]["duet"]
    report = json.loads((directory / "report.json").read_bytes())
    if (report["iq_sha256"], report["consumed_sample_pairs"], report["music"]["projection_sha256"]) != (
            IQ_SHA256, 62746880, expected["source"]):
        raise ValueError("Listening command did not reproduce the complete duet reception")
    entry, = report["music"]["files"]
    path = r.checked(directory / entry["file"], entry["sha256"])
    pcm, rate = sf.read(path, dtype="int16")
    if rate != 32000 or pcm.ndim != 1:
        raise ValueError("Expected 32 kHz mono")
    frames = pcm.reshape(-1, SAMPLES_PER_WORD)
    origin = 20 * entry["first_native_tick"] + entry["first_slot"]
    received = np.zeros(len(frames), bool)
    for start, size in entry["received_ranges"]:
        received[start:start + size] = True
    if frames[~received].any():
        raise ValueError("Audio was written inside a missing reception interval")
    with np.load(r.checked(OUT / "duet.npz", expected["forecast"]), allow_pickle=False) as prediction:
        np.testing.assert_array_equal(np.flatnonzero(received) + origin, prediction["coords"])
        np.testing.assert_array_equal(frames[received], prediction["deployed_audio"])
    excerpt = slice(NATIVE_START - origin, NATIVE_START - origin + 2000)
    wav = frames[excerpt].ravel()
    sf.write(clip, wav, rate, subtype="PCM_16")
    decoded, out_rate = sf.read(clip, dtype="int16")
    if out_rate != rate:
        raise ValueError("Lossless export changed sample rate")
    np.testing.assert_array_equal(wav, decoded)
    r.write(receipt, dict(iq_sha256=IQ_SHA256, consumed_pairs=report["consumed_sample_pairs"],
            receiver_report=r.digest(directory / "report.json"), music_wav_sha256=entry["sha256"],
            projection=expected["source"], forecast=expected["forecast"], whole_timeline_words=len(frames),
            received_words=int(received.sum()), all_received_pcm_samples_verified=int(frames[received].size),
            verified_complete_evs_words=report["verified_audio_words"], excerpt_first_native=NATIVE_START,
            excerpt_words=2000, excerpt_gap_words=int((~received[excerpt]).sum()), file=clip.name,
            file_sha256=r.digest(clip), verifier=r.digest(Path(__file__))))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    p.add_argument("clip", type=Path)
    p.add_argument("receipt", type=Path)
    args = p.parse_args()
    check(args.directory, args.clip, args.receipt)
