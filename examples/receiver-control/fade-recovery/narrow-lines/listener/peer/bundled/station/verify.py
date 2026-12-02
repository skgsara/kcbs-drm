"""Check the graph-free station option on the complete bundled Edogawa IQ file."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[7]
sys.path.insert(0, str(ROOT / "scripts"))
from kcbs_station_speech import MODEL_SHA, apply_received
from listen_kcbs_iq import digest


def read(path):
    return json.loads(path.read_bytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("delivery", type=Path)
    parser.add_argument("receipt", type=Path)
    args = parser.parse_args()
    past = ROOT / "work/dec02-spectrum/narrow-runtime/stable-edogawa"
    before, now = read(past / "report.json"), read(args.delivery / "report.json")
    for key in ("iq_sha256", "consumed_sample_pairs", "sample_rate_hz", "services", "verified_audio_words"):
        assert before[key] == now[key]
    assert now["verified_audio_words"] == 0 and now["speech"]["received_slots"] == 6557
    assert now["speech"]["profile"] == "station_adapted_bundled_pitch_speech"
    relative = "radio/diversity/transport"
    for filename in ("direct-slots.npz", "packets.npz", "data_units.npz", "groups.npz"):
        assert digest(past / relative / filename) == digest(args.delivery / relative / filename)
    speech, = now["speech"]["files"]
    old, = before["speech"]["files"]
    assert speech["station_source_sha256"] == old["sha256"] == digest(past / old["file"])
    assert speech["station_model_sha256"] == MODEL_SHA
    assert speech["received_ranges"] == old["received_ranges"]
    assert speech["sha256"] == digest(args.delivery / speech["file"])
    music, = now["music"]["files"]
    assert music["sha256"] == before["music"]["files"][0]["sha256"] == digest(args.delivery / music["file"])
    # Independently filter the retained old (unadapted) bundled output using
    # its own complete native RF reception. The source lives outside scratch.
    with TemporaryDirectory() as temp:
        row = dict(old, file=str((past / old["file"]).resolve()))
        apply_received(past / "radio", Path(temp), [row])
        assert row["sha256"] == speech["sha256"] == digest(Path(temp) / row["file"])
    signed, rate = sf.read(args.delivery / speech["file"], dtype="int16")
    mask = np.zeros(len(signed) // 640, bool)
    for first, count in speech["received_ranges"]:
        mask[first:first + count] = True
    assert rate == 32000 and len(signed) == 5657600 and mask.sum() == 6557
    words = signed.reshape(-1, 640)
    assert not words[~mask].any()
    peak = max(-int(signed.min()), int(signed.max()))
    assert peak == speech["station_peak"] and peak <= 31456
    result = dict(input=now["iq_sha256"], sample_pairs=now["consumed_sample_pairs"],
                  native_projection=now["speech"]["projection_sha256"], rows=int(mask.sum()),
                  verified_complete_evs_words=0, programme_samples=len(signed), missing_samples=words[~mask].size,
                  verified_silent_gaps=True, speech_peak=peak, independent_station_rerender_exact=True,
                  speech_pcm=sha256(signed.astype("<i2").tobytes()).hexdigest(), speech_wav=speech["sha256"],
                  speech_model=MODEL_SHA, music_wav=music["sha256"], verifier=digest(Path(__file__)))
    args.receipt.write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
