"""Compare the station-trained speech output with the earlier original-IQ reception."""
import argparse
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "bundled-stable"))
from verify import PRIOR, digest, read, save, transport
from kcbs_harmonic_speech import apply_received as apply_pitch
from kcbs_station_speech import apply_received as apply_station


@contextmanager
def previous_pitch(old, report, bundled):
    """Recreate the bundled pitch base from the previous native reception when needed."""
    if not bundled:
        row, = report["speech"]["files"]
        yield row, old / row["file"]
        return
    radio = old / "radio"
    base = radio / read(radio / "report.json")["estimated_speech"]["report_file"]
    row, = read(base)["files"]
    with TemporaryDirectory() as temporary:
        folder = Path(temporary)
        (folder / row["file"]).symlink_to(base.parent / row["file"])
        row["samples"] = row["timeline_slots"] * 640
        apply_pitch(radio, folder, [row])
        yield row, folder / row["file"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("delivery", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    folder, out = args.delivery.resolve(), args.output
    out.mkdir(parents=True, exist_ok=True)
    old = PRIOR / "original-6140"
    report, past = read(folder / "report.json"), read(old / "report.json")
    bundle = read(HERE.parent / "bundled-stable/6140.json")
    for key in ("consumed_sample_pairs", "iq_sha256", "sample_rate_hz", "services", "verified_audio_words"):
        assert report[key] == past[key]
    assert report["iq_sha256"] == bundle["iq"] and report["verified_audio_words"] == 0
    assert report["receiver_report_sha256"] == digest(folder / "radio/report.json")
    native, coords = transport(old, folder, "diversity/transport")
    assert native["wire_witnesses"] == 12461 and len(coords) == 9512
    row, = report["speech"]["files"]
    profile = report["speech"]["profile"]
    assert profile in {"station_adapted_pitch_synchronous_speech", "station_adapted_bundled_pitch_speech"}
    bundled = profile == "station_adapted_bundled_pitch_speech"
    with previous_pitch(old, past, bundled) as (prior, source), TemporaryDirectory() as scratch:
        assert row["station_source_sha256"] == prior["sha256"] == digest(source)
        if bundled:
            assert prior["sha256"] == bundle["audio"]["speech"]["sha256"]
        earlier, earlier_rate = sf.read(source, dtype="int16")
        verify_row = dict(prior, file=str(source.resolve()))
        apply_station(old / "radio", Path(scratch), [verify_row])
        assert row["sha256"] == verify_row["sha256"] == digest(Path(scratch) / verify_row["file"])
    assert row["sha256"] == digest(folder / row["file"])
    music, = report["music"]["files"]
    assert digest(folder / music["file"]) == music["sha256"] == bundle["audio"]["music"]["sha256"]
    speech, rate = sf.read(folder / row["file"], dtype="int16")
    assert rate == earlier_rate == 32000 and speech.shape == earlier.shape == (10035200,)
    clock = 20 * row["first_native_tick"] + row["first_slot"]
    mask = np.zeros(len(speech) // 640, bool)
    assert row["received_ranges"] == prior["received_ranges"]
    for first, length in row["received_ranges"]:
        mask[first:first + length] = True
    np.testing.assert_array_equal(np.flatnonzero(mask) + clock, coords)
    assert not speech.reshape(-1, 640)[~mask].any()
    peak = max(-int(speech.min()), int(speech.max()))
    assert peak == row["maximum_signed_magnitude"] and peak <= 31456
    audition = bundle["audio"]["speech"]["excerpt"]
    offset = int(audition["first_native_word"] - clock)
    end = offset + audition["words"]
    assert mask[offset:end].all()
    clip = speech[offset * 640:end * 640]
    path = out / "6140-station-speech.flac"
    sf.write(path, clip, rate, subtype="PCM_16")
    decoded, check_rate = sf.read(path, dtype="int16")
    assert rate == check_rate
    np.testing.assert_array_equal(decoded, clip)
    save(out / "results.json", dict(source_iq_sha256=report["iq_sha256"], verifier=digest(Path(__file__)),
        sample_pairs=report["consumed_sample_pairs"], input_rate=report["sample_rate_hz"], projection=native["sha256"],
        wire_witnesses=native["wire_witnesses"], received_words=len(coords), verified_complete_words=0,
        native_words=len(mask), missing_word_samples=int((~mask).sum()) * 640, silence_verified=True,
        profile=profile, changed_samples_from_pitch_source=int(np.count_nonzero(speech != earlier)),
        full_independent_station_rerender=True,
        speech=row, music_wav_sha256=music["sha256"], excerpt_start=audition["first_native_word"],
        excerpt_samples=len(clip), signed_excerpt_sha256=sha256(clip.astype("<i2").tobytes()).hexdigest(),
        excerpt_sha256=digest(path)))


if __name__ == "__main__":
    main()
