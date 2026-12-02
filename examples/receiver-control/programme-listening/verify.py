"""Compare saved single-IQ listening runs with independent, complete-range receiver outputs."""
import argparse
from hashlib import file_digest, sha256
import json
from pathlib import Path
import wave

import numpy as np

HERE = Path(__file__).resolve().parent
ACOUSTICS = HERE.parents[1] / "dec01/direct-acoustics"
HEADROOM = ACOUSTICS / "contextual-speech/waveform-objective/headroom"
MUSIC_SHA = "3f749fa5ba862a87879a0afc99fd140ebd2f7c24cf263d438700e4d35b81c7f9"
EDO = "e04f6ff1cd41eb3cfe84046f04de425ee129268494667ce4e76246365445f9df"
NOV = "c3a47ab1cbe110e3cb428660273dc3204acad4dd489a1a2d0509b5c49fa7190c"
CF32 = "0972ce82793b2559d6c21299f555b4db0776f7b8e349da3e6dabf1426537a7a0"


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def check_wav(path, row):
    if digest(path) != row["sha256"]:
        raise ValueError(f"{path} differs from its receipt")
    with wave.open(str(path)) as wav:
        if (wav.getnchannels(), wav.getframerate(), wav.getsampwidth()) != (1, 32000, 2):
            raise ValueError(f"Unexpected format for {path}")
        pcm = wav.readframes(wav.getnframes())
    samples = np.frombuffer(pcm, "<i2").reshape(-1, 640)
    received = np.zeros(len(samples), bool)
    for start, length in row["received_ranges"]:
        if length < 1 or start < 0 or start + length > len(samples) or received[start:start + length].any():
            raise ValueError("Invalid native range")
        received[start:start + length] = True
    silence = int((~received).sum()) * 640
    if (samples[~received].any() or silence != row["silence_samples"] or not samples[received].any()):
        raise ValueError("Unexpected nonzero gap, silence length or empty received audio")
    return dict(wav_sha256=row["sha256"], signed_pcm_sha256=sha256(pcm).hexdigest(),
                timeline_words=len(samples), received_words=int(received.sum()), silence_samples=silence,
                nonzero_samples=int(np.count_nonzero(samples)), rail_samples=int(np.count_nonzero(
                    (samples == -32768) | (samples == 32767))))


def check_reception(directory, expected_iq, expected_pairs, expected_words):
    result = load(directory / "report.json")
    if (result["iq_sha256"], result["consumed_sample_pairs"], result["receiver_status"],
            result["verified_audio_words"]) != (expected_iq, expected_pairs, "transport_only", 0):
        raise ValueError(f"Unexpected reception quantities for {directory.name}")
    native = directory / result["receiver_report"]
    if digest(native) != result["receiver_report_sha256"]:
        raise ValueError("The normal receiver report changed")
    radio = load(native)
    projection = radio.get("diversity", {}).get("direct_slots") or radio["direct_slots"]
    delivered = {}
    waves = {}
    for name in ("speech", "music"):
        row, = result[name]["files"]
        if result[name]["projection_sha256"] != digest(native.parent / projection["file"]):
            raise ValueError("Estimates used inconsistent native slots")
        waves[name] = row
        delivered[name] = check_wav(directory / row["file"], row)
        if delivered[name]["received_words"] != expected_words:
            raise ValueError("Unexpected count of complete native words")
    for key in ("first_native_tick", "first_slot", "received_ranges"):
        if waves["speech"][key] != waves["music"][key]:
            raise ValueError("Estimated outputs differ on the native clock")
    return dict(iq_sha256=expected_iq, iq_pairs=expected_pairs, sample_rate_hz=result["sample_rate_hz"],
                services=[r["service_id"] for r in radio["services"]], verified_audio_words=0,
                projection_sha256=result["music"]["projection_sha256"],
                first_native_word=20 * waves["music"]["first_native_tick"] + waves["music"]["first_slot"],
                contiguous_ranges=len(waves["music"]["received_ranges"]), **delivered)


def independent(directory, result, profile):
    receipt = load(directory / "report.json")
    row, = receipt["files"]
    path = directory / receipt.get("music_directory", "") / row["file"]
    if (result["iq_sha256"] != receipt["iq_sha256"] or result["projection_sha256"] != receipt["projection_sha256"]
            or result[profile]["wav_sha256"] != row["sha256"] or digest(path) != row["sha256"]):
        raise ValueError(f"The {profile} WAV differs from the independent standalone reception")
    return dict(report_sha256=digest(directory / "report.json"), full_wav_byte_equality=True)


def controls(work):
    checks = {}
    for name, status, words in (("empty", "no_msc_output", 0), ("foreign", "clear_audio", 600)):
        out = work / name
        r = load(out / "report.json")
        if (r["receiver_status"], r["verified_audio_words"], r["speech"]["files"], r["music"]["files"]) != (
                status, words, [], []):
            raise ValueError(f"Unexpected control result for {name}")
        native = load(out / r["receiver_report"])
        hashes = []
        for path, row in zip(r["verified_audio_files"], native["audio"]["runs"], strict=True):
            p = out / path
            if p.name != row["wav"] or not p.is_file():
                raise ValueError("Missing ordinary decoded audio")
            hashes.append(digest(p))
        if bool(hashes) != bool(words):
            raise ValueError("Unexpected ordinary output list")
        checks[name] = dict(iq_sha256=r["iq_sha256"], receiver_status=status, verified_audio_words=words,
                            estimated_wavs=0, verified_wavs_sha256=hashes)
    return checks


def verify(work, speech_runs, music_runs):
    results = {}
    for name, iq, pairs, nwords in (("edogawa", EDO, 8640000, 6438), ("nov27", NOV, 360000, 1320),
                                    ("cf32", CF32, 3600000, 14840), ("released", NOV, 360000, 1320)):
        results[name] = check_reception(work / name, iq, pairs, nwords)
    for name, independent_music in (("edogawa", music_runs / "receive-edogawa"), ("nov27", music_runs / "receive-bass-3205")):
        r = results[name]
        r["independent_speech"] = independent(speech_runs / ("legacy-speech-" + name), r, "speech")
        r["independent_music"] = independent(independent_music, r, "music")
    if results["nov27"]["music"]["wav_sha256"] != MUSIC_SHA:
        raise ValueError("Registered November 27 full-context bass waveform differs")
    old_cf32 = load(HEADROOM / "native-cf32.json")
    if results["cf32"]["speech"]["wav_sha256"] != old_cf32["files"][0]["sha256"]:
        raise ValueError("Registered raw CF32 speech waveform differs")
    results["cf32"]["published_speech_receipt_sha256"] = digest(HEADROOM / "native-cf32.json")
    r = results["released"]
    released_wav = load(speech_runs / "legacy-speech-nov27/report.json")["files"][0]["released_sha256"]
    if r["speech"]["wav_sha256"] != released_wav or r["music"] != results["nov27"]["music"]:
        raise ValueError("Bundled profile differs from its release or unexpectedly alters the music")
    return dict(receptions=results, controls=controls(work))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path, help="directory containing the combined replay outputs")
    parser.add_argument("speech_runs", type=Path, help="directory containing legacy-speech-nov27 and legacy-speech-edogawa")
    parser.add_argument("music_runs", type=Path, help="directory containing the two independent artist/bass receptions")
    parser.add_argument("result", type=Path)
    args = parser.parse_args()
    data = verify(args.work, args.speech_runs, args.music_runs)
    with args.result.open("x") as dest:
        dest.write(json.dumps(data, indent=2, sort_keys=True) + "\n")
