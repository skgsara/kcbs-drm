"""Seal and score the fixed non-station broadcast correction on independent fixtures."""
import argparse
from hashlib import file_digest
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.io import wavfile

HERE = Path(__file__).resolve().parent
ROOT = next(path for path in HERE.parents if (path / "scripts/listen_kcbs_iq.py").is_file())
BUNDLED = ROOT / "examples/dec01/direct-acoustics/voiced-pitch/broadcast-prosody/bundled-harmonics"
SCRATCH = Path("/dev/shm/kcbs-original-cross-date-speech-fixtures")
PROTOCOL = "e24de6b9dfa5a0ed2c6f9684b88afd50873e504a3ba42f68567fcbb3ab7b345b"
PRIOR = "b85f1ce1d6a6e0c9922513253ef4dcbf0b1120b7019c21c90a91668312af1bfa"
STUDIO = "9910ea48d696ed9a50f259b5cdac9ddd20d2a132798742b054f65bbd721bc265"
BASELINES = "f040f016a785f5093d8a51e10047cfec73ab03bcea7641036ec20400ce8a03fe"
OLD = "27a71bd3518aa8b56b3e34e52d8bfae23c2b53ee8aa65b50278c61639715fd70"


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def checked(path, pin):
    if digest(path) != pin:
        raise ValueError(f"Different pinned input {path}")
    return path


def read(path):
    return json.loads(path.read_bytes())


def save(filename, data):
    path = HERE / filename
    blob = (json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False)+"\n").encode()
    if path.exists() and path.read_bytes() != blob:
        raise ValueError(f"Different replay receipt {filename}")
    path.write_bytes(blob)


registration = read(checked(HERE.parent / "forecasts.json", PRIOR))
spec = spec_from_file_location("kcbs_original_two_date_speech_driver",
                               checked(HERE.parent / "forecast.py", registration["code"]))
driver = module_from_spec(spec)
spec.loader.exec_module(driver)
from model import restore
from score_mix import COHORT
from pystoi import stoi
checked(driver.FIT / "model.py", registration["model"])


def native_check(row, direct, studio=None):
    with np.load(checked(ROOT / direct["path"], direct["sha256"]), allow_pickle=False) as data:
        octets, observed = data["direct_octets"], data["direct_octet_mask"]
        ticks = data["ticks"].astype("i8")
        coords = (20*ticks[:, None]+np.arange(20)-row["first"]).ravel()
        assert np.array_equal(coords, np.arange(row["words"]))
        words, masks = octets.reshape(-1, 33), observed.reshape(-1, 33)
        assert np.all(~masks[:, 1::3])
        if studio is not None:
            local, native = studio["local_projection"], studio["native_source"]
            assert row["pitch_source"] == local["sha256"]
            with np.load(checked(ROOT / local["path"], local["sha256"])) as speech:
                assert np.array_equal(coords, speech["coords"])
                assert np.array_equal(words, speech["words"]) and np.array_equal(masks, speech["observed"])
            with np.load(checked(ROOT / native["path"], native["sha256"])) as radio:
                use = np.searchsorted(radio["ticks"], ticks)
                assert np.array_equal(ticks, radio["ticks"][use])
                assert np.array_equal(octets, radio["direct_octets"][use])
                assert np.array_equal(observed, radio["direct_octet_mask"][use])
        else:
            assert row["pitch_source"] == direct["sha256"]
        return masks.any(1)


def freeze():
    checked(HERE / "protocol.md", PROTOCOL)
    weights = checked(driver.OUT / "weights.npz", registration["fit_sha256"])
    fitted = restore(weights)
    bundle = read(checked(BUNDLED / "forecasts.json", BASELINES))["sources"]
    studio = read(checked(BUNDLED.parent / "envelope-diagnostic/estimator/studio.json", STUDIO))["sources"]
    transfer = read(checked(BUNDLED / "station-transfer/forecasts.json",
                    "3ea73cb466c65991fbd0f3175c5ffaf912e73f03b500f00fb5a9b926ce3f5059"))["native_sources"]
    cases = {}
    SCRATCH.mkdir(parents=True, exist_ok=True)
    for name in ("kss", "fleurs", *sorted(studio)):
        row = bundle[name]
        baseline = row["arms"]["received"]
        input_row = studio.get(name, transfer[name]["inputs"] if name in transfer else None)
        assert row["first"] == input_row["first"]
        assert baseline["path"].endswith(f"/bundled-harmonics/{name}-received.wav")
        if name in COHORT:
            assert baseline == input_row["baseline"]
        direct = input_row["direct"]
        received = native_check(row, direct, studio.get(name))
        fs, base = wavfile.read(checked(ROOT / baseline["path"], baseline["sha256"]), mmap=True)
        assert fs == 32000 and base.dtype == np.int16 and base.shape == (row["words"]*640,)
        silent = ~base.reshape(-1, 640).any(1)
        # The published "silent" count precedes the bundled renderer's signed
        # headroom gain. Its actual output may have more quantized-zero words.
        assert np.all(silent[~received])
        x, active, _ = driver.design(base, ROOT / direct["path"], row["first"])
        assert np.array_equal(active[::2][:-1], received & ~silent)
        arms = {}
        for arm in driver.ARMS:
            if arm == "baseline":
                wave = base
            else:
                gain = driver.gains(x, active, fitted, arm)
                wave = driver.waveform(base, gain, active)[0]
            assert wave.shape == base.shape and wave.dtype == base.dtype
            peak = max(-int(wave.min()), int(wave.max()))
            rails = int(np.count_nonzero((wave == -32768) | (wave == 32767)))
            frames = wave.reshape(-1, 640)
            filled = int(np.count_nonzero(frames[silent]))
            missing = int(np.count_nonzero(frames[~received]))
            arms[arm] = dict(pcm=driver.signed(wave), peak=peak, rails=rails, filled_silent_samples=filled,
                             filled_missing_samples=missing, passed=peak<=31456 and rails==filled==missing==0)
            sf.write(SCRATCH/f"{name}-{arm}.flac", wave, fs, subtype="PCM_16")
        cases[name] = dict(baseline=baseline, native=direct, first=row["first"], words=row["words"],
                           silent_words=int(silent.sum()), absent_words=int((~received).sum()), arms=arms)
        print("Sealed", name, flush=True)
    assert len(cases) == 10
    save("forecasts.json", dict(protocol=PROTOCOL, code=digest(Path(__file__)), source_model=PRIOR,
         weights=registration["fit_sha256"], bundled=BASELINES, studio=STUDIO, arms=list(driver.ARMS), cases=cases))


def metric(target, wave, index=0):
    np.random.seed(20261202+index)
    return float(stoi(target.astype(float), wave.astype(float), 32000, extended=True))


def summary(rows):
    result = {}
    for arm in driver.ARMS:
        delta = np.array([r[arm]-r["baseline"] for r in rows.values()])
        shuffled = np.array([r[arm]-r["shuffled"] for r in rows.values()])
        result[arm] = dict(median_estoi=float(np.median([r[arm] for r in rows.values()])),
                           median_change_vs_baseline=float(np.median(delta)), improved_vs_baseline=int(sum(delta>0)),
                           median_change_vs_shuffled=float(np.median(shuffled)), improved_vs_shuffled=int(sum(shuffled>0)),
                           at_060=sum(r[arm]>=.6 for r in rows.values()))
    return dict(cases=len(rows), arms=result)


def score():
    frozen = read(HERE / "forecasts.json")
    assert frozen["weights"] == registration["fit_sha256"] and frozen["code"] == digest(Path(__file__))
    old = read(checked(BUNDLED / "results.json", OLD))
    studio = read(checked(BUNDLED.parent / "envelope-diagnostic/estimator/studio.json", STUDIO))["sources"]
    cohorts = {"kss": {}, "fleurs": {}, "seoul": {}}
    references = {}
    for name, case in frozen["cases"].items():
        waves = {}
        for arm, seal in case["arms"].items():
            wave, rate = sf.read(SCRATCH/f"{name}-{arm}.flac", dtype="int16")
            assert rate == 32000 and driver.signed(wave) == seal["pcm"]
            waves[arm] = wave
        if name in COHORT:
            directory, pin, count = COHORT[name]
            folder = driver.WORK / directory
            cohort = read(checked(folder / "frozen.json", pin))
            ref = cohort["files"]["stock"]
            target, rate = sf.read(checked(folder / ref["path"], ref["sha256"]))
            assert rate == 32000 and target.shape == waves["baseline"].shape and len(cohort["utterances"]) == count
            references[name] = dict(fixture=pin, stock=ref["sha256"])
            for i, row in enumerate(cohort["utterances"]):
                title = row["filename"]
                crop = slice(row["start_sample"], row["end_sample"])
                values = {arm: metric(target[crop], wave[crop], i) for arm, wave in waves.items()}
                assert abs(values["baseline"]-old["held"][name]["estoi"][title]["received"]) < 1e-10
                cohorts[name][title] = values
        else:
            ref = studio[name]["stock"]
            target, rate = sf.read(checked(ROOT / ref["path"], ref["sha256"]), dtype="int16")
            assert rate == 32000 and target.shape == waves["baseline"].shape
            references[name] = dict(stock=ref["sha256"])
            values = {arm: metric(target, wave) for arm, wave in waves.items()}
            assert abs(values["baseline"]-old["studio"][name]["received"]) < 1e-10
            cohorts["seoul"][name] = values
    summaries = {k: summary(rows) for k, rows in cohorts.items()}
    health = all(rec["passed"] for row in frozen["cases"].values() for rec in row["arms"].values())
    gates = {}
    for arm in ("dynamic", "full"):
        passes = {domain: info["arms"][arm]["median_change_vs_baseline"] >= -.005 for domain, info in summaries.items()}
        gates[arm] = dict(by_domain=passes, holds_readings=health and passes["kss"] and passes["fleurs"],
                          holds_all_three=health and all(passes.values()))
    save("results.json", dict(forecasts=digest(HERE / "forecasts.json"), code=digest(Path(__file__)), baselines=OLD,
                              references=references, scores=cohorts, summary=summaries, health=health, gates=gates))
    print("Fixture gates", gates)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["freeze", "score"])
    stage = parser.parse_args().stage
    (freeze if stage=="freeze" else score)()
