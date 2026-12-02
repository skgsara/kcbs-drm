"""Join published full-run forecasts, production WAVs and native direct availability."""
import argparse
from hashlib import file_digest, sha256
import json
from pathlib import Path
import wave

import numpy as np

ROOT = Path(__file__).resolve().parents[4]
DIRECT = np.arange(33) % 3 != 1
PINS = {"3205":"3384fe5e22b333e832e403947a99aa607e835fa428eba563165227cbc0b56ac1",
        "6140":"8be819f5312a01c8941255c0921c4e830e3d7f88f4f9d88b7bd791efcfe6d002"}
IQ = {"3205":"c3a47ab1cbe110e3cb428660273dc3204acad4dd489a1a2d0509b5c49fa7190c",
      "6140":"9f708e4e206605ad934d9dcddeb183b7f0a011f631b7a998674aa74c5662c6ab",
      "170052":"59cc8ec14ca8c7ac3c55e740e07367a04fb31fdd42654f40989b1018a28d77e3"}


def digest(path):
    with path.open("rb") as source:
        return file_digest(source, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def playback(root, profile, projection, coords):
    report = read(root/profile/"report.json")
    if report["projection_sha256"] != digest(projection):
        raise ValueError("Playback used a different native projection")
    waveforms = []
    checked = []
    for item in report["files"]:
        path = root/profile/item["file"]
        if digest(path) != item["sha256"]:
            raise ValueError("WAV hash mismatch")
        with wave.open(str(path)) as wav:
            if (wav.getframerate(), wav.getsampwidth(), wav.getnchannels()) != (32000, 2, 1):
                raise ValueError("Incorrect WAV format")
            pcm = np.frombuffer(wav.readframes(wav.getnframes()), "<i2").reshape(-1, 640)
        start = item["first_native_tick"] * 20 + item["first_slot"]
        ix = np.arange(len(pcm), dtype=np.int64) + start
        good = np.isin(ix, coords)
        stated = np.zeros(len(ix), dtype=bool)
        for first, size in item["received_ranges"]:
            stated[first:first+size] = True
        np.testing.assert_array_equal(stated, good)
        if len(ix) != item["timeline_slots"] or np.any(pcm[~good]) or int((~good).sum()*640) != item["silence_samples"]:
            raise ValueError("Playback timeline or gap PCM differs")
        checked.extend(ix[good])
        waveforms.append(pcm[good])
    np.testing.assert_array_equal(checked, coords)
    data = np.concatenate(waveforms)
    if report["estimated_samples"] != data.size or report["received_slots"] != len(coords):
        raise ValueError("Incorrect music/speech clock")
    return data, report


def measure(root, forecasts):
    result, sets = {}, {}
    for name in (*PINS, "170052"):
        folder = root / name
        report = read(folder/"report.json")
        if (digest(Path(report["source"])) != IQ[name] or report["consumed_sample_pairs"] != report["sample_pairs"]
                or set(x["service_id"] for x in report["services"]) != {"A00002"} or report["audio"]["supplied_words"]):
            raise ValueError("Unexpected input extent, source or service")
        projection = folder/(report.get("diversity", {}).get("direct_slots") or report["direct_slots"])["file"]
        with np.load(projection, allow_pickle=False) as z:
            good = z["direct_octet_mask"][:, :, DIRECT].all(axis=2)
            coords = (z["ticks"][:,None]*20 + np.arange(20))[good]
        pcm, info = playback(folder, "estimated-music", projection, coords)
        sets[name] = coords
        record = dict(source_sha256=IQ[name], sample_pairs=report["sample_pairs"], service_id="A00002",
                      verified_audio_words=0, projection_sha256=digest(projection), report_sha256=digest(folder/"report.json"),
                      model_sha256=info["model_sha256"], refinement_sha256=info["refinement_sha256"],
                      complete_native_words=len(coords), received_samples=pcm.size, all_gaps_zero_samples=info["silence_samples"],
                      pcm_rail_samples=info["pcm_rail_samples"], files=info["files"])
        if name in PINS:
            fp = forecasts/(name+".npz")
            if digest(fp) != PINS[name]:
                raise ValueError("Unregistered reference forecast")
            with np.load(fp, allow_pickle=False) as z:
                np.testing.assert_array_equal(coords, z["coordinates"])
                np.testing.assert_array_equal(pcm, z["candidate"])
            record.update(forecast_sha256=PINS[name], matching_forecast_samples=pcm.size,
                          received_pcm_s16le_sha256=sha256(pcm.tobytes()).hexdigest())
        else:
            _, speech = playback(folder, "estimated-speech", projection, coords)
            record.update(simultaneous_speech_samples=speech["estimated_samples"],
                          speech_silent_gap_samples=speech["silence_samples"],
                          speech_profile_sha256=speech["waveform_profile_sha256"])
        result[name] = record
    common = np.intersect1d(sets["3205"], sets["6140"])
    return dict(results=result, november27_both_observed_words=len(common),
                november27_either_observed_words=len(np.union1d(sets["3205"], sets["6140"])))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("outputs", type=Path)
    p.add_argument("forecasts", type=Path)
    p.add_argument("result", type=Path)
    args = p.parse_args()
    result = measure(args.outputs, args.forecasts)
    with args.result.open("x") as handle:
        handle.write(json.dumps(result, indent=2) + "\n")
