"""Score four previously sealed I/Q-only treatments against held-out stock, source and fixed AM."""
from hashlib import file_digest
import json
from pathlib import Path
import re
import subprocess
import sys

import numpy as np
from pystoi import stoi
from scipy.io import wavfile
import soundfile as sf
from threadpoolctl import threadpool_limits

from fetch import HERE, SOURCES, WORK

ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE.parent / "simulcast-validation/extended"))
from check_pcm import waveform_quality

ARMS = ("baseline", "static", "candidate", "shuffled")
PRIMARY = ("address", "weather")
STOCK = ROOT / "work/evs_gcc_independent/EVS_dec"
AM = WORK.parent / "simulcast-validation/comparison/6100.wav"
AM_SHA = "c9215072c875deea703b21b0ea4a9072ccbb3ec09ab720e87a7fda404207049a"


def digest(p):
    with p.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def seal_check():
    seal = read(WORK / "forecasts.json")
    assert set(seal["sources"]) == {*PRIMARY, "snow", "nov28"}
    for name, arms in seal["sources"].items():
        assert set(arms) == set(ARMS)
        for metadata in arms.values():
            assert digest(WORK / metadata["path"]) == metadata["sha256"]
            assert metadata["samples"] == 640 * (14840 if name == "nov28" else 4800)
    assert seal["baseline_receipt_sha256"] == digest(WORK / "baseline.json")
    assert seal["source_screen_sha256"] == digest(WORK / "screen.json")
    return seal


def wavs(inventory):
    result = {}
    for arm, row in inventory.items():
        rate, result[arm] = wavfile.read(WORK / row["path"])
        assert rate == 32000 and result[arm].dtype == np.int16
    return result


def estoi(reference, wav, seed):
    np.random.seed(seed)
    return float(stoi(reference.astype(float), wav.astype(float), 32000, extended=True))


def intervals(diffs, blocks):
    if not blocks:
        return None
    starts = np.asarray(blocks)
    # Keep each resampled pair in one contiguous eligible run. Allow a singleton
    # at an isolated block; wrap consecutive run endpoints to their own beginning.
    split = np.split(np.arange(len(starts)), np.flatnonzero(np.diff(starts) != 1) + 1)
    successor = np.empty(len(starts), int)
    for run in split:
        successor[run] = np.roll(run, -1)
    rng = np.random.default_rng(26020315)
    first = rng.integers(0, len(starts), (10000, (len(starts)+1)//2))
    chosen = np.stack((first, successor[first]), axis=-1).reshape(10000, -1)[:, :len(starts)]
    return dict(paired_mean=float(np.mean(diffs)), interval_95=np.quantile(np.mean(diffs[chosen], axis=1), [.025,.975]).tolist())


def cohort(name, manifest, screen, selection="admitted"):
    d = WORK / "prepared" / name
    rec = read(d / "receipt.json")
    assert digest(d / "speech.192") == rec["stock_stream_sha256"] and digest(d / "input.pcm") == rec["input_pcm_sha256"]
    stock = d / "evaluation-stock.pcm"
    subprocess.run([STOCK, "-q", "32", d / "speech.192", stock], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=True)
    waves = wavs(manifest)
    blocks = [x["block"] for x in screen if x[selection]]
    out = dict(admitted_blocks=blocks, seconds=8 * len(blocks), stock_sha256=digest(stock), stock={}, original={})
    if not blocks:
        return out
    labels = {"stock": stock, "original": d / "input.pcm"}
    length = 8 * 32000
    for group, path in labels.items():
        target = np.fromfile(path, "<i2").reshape(12, length)
        selected = target[blocks].reshape(-1)
        arm_blocks = {}
        for arm, signal in waves.items():
            p = signal.reshape(12, length)
            concatenated = p[blocks].reshape(-1)
            result = [estoi(target[i], p[i], 26020320+i) for i in blocks]
            arm_blocks[arm] = np.array(result)
            out[group][arm] = dict(whole_estoi=estoi(selected, concatenated, 26020320),
                                   block_estoi=result, rms_dbfs=float(20*np.log10(np.sqrt(np.mean(concatenated.astype(float)**2))/32768)))
        out[group]["candidate_minus"] = {a: intervals(arm_blocks["candidate"]-arm_blocks[a], blocks)
                                         for a in ("baseline", "static", "shuffled")}
    return out


def spectrum_modes():
    file = ROOT / "work/ref/evs/src/c-code/lib_com/rom_com.c"
    code = file.read_text()
    table = code.split("ACELP_13k20, 5,", 1)[1].split("ACELP_32k, 4,", 1)[0]
    tags = re.findall(r"SIG2IND\(\s*(\w+),\s*(\w+),\s*([01]),\s*([01])\)", table)
    if len(tags) != 32:
        raise ValueError("Stock signalling table has changed")
    out = {}
    for n in SOURCES:
        words = np.load(WORK / "prepared" / n / "words.npy", allow_pickle=False)
        bands, counts = np.unique([tags[v >> 3][1] for v in words[:,0]], return_counts=True)
        out[n] = {k:int(v) for k,v in zip(bands, counts)}
    return out


def score():
    verified = seal_check()
    scr = read(WORK / "screen.json")
    levels = {}
    for n, meta in verified["sources"].items():
        waves = wavs(meta)
        def rms(v):
            return np.sqrt(np.mean(v.astype(float)**2))
        levels[n] = dict(candidate_minus_baseline_rms_db=float(20*np.log10(rms(waves["candidate"])/rms(waves["baseline"]))),
                         rails={a: int(((p == -32768) | (p == 32767)).sum()) for a,p in waves.items()})
    authors = {n: cohort(n, verified["sources"][n], scr["sources"][n]) for n in (*PRIMARY, "snow")}
    source_only = {n: cohort(n, verified["sources"][n], scr["sources"][n], "speech_eligible") for n in PRIMARY
                   if any(x["speech_eligible"] and not x["admitted"] for x in scr["sources"][n])}
    assert digest(AM) == AM_SHA
    am, rate = sf.read(AM)
    assert rate == 12000
    historical = read(HERE.parent / "contextual-speech/waveform-objective/headroom/results.json")["radio"]
    cut = {}
    w = wavs(verified["sources"]["nov28"])
    for t in (57, 95):
        span = slice(t*32000, (t+19)*32000)
        key = f"{t}-{t+19}"
        cut[key] = {a:waveform_quality(sample[span], am, t*50, 0, -326) for a,sample in w.items()}
        for k in ("fixed","shifted"):
            assert abs(cut[key]["baseline"][k] - historical[key]["candidate"][k]) < 1e-10
    gains = [r["candidate"]["fixed"]-r["baseline"]["fixed"] for r in cut.values()]
    coverage = all(len(authors[p]["admitted_blocks"]) >= 4 for p in PRIMARY)
    authored_gain = {}
    for arm in ("baseline", "static", "shuffled"):
        authored_gain[arm] = [authors[n]["stock"]["candidate"]["whole_estoi"] - authors[n]["stock"][arm]["whole_estoi"]
                              for n in PRIMARY if authors[n]["admitted_blocks"]]
    criteria = dict(primary_voice_coverage=coverage, both_primary_stock_gain=coverage and min(authored_gain["baseline"])>0,
                    median_primary_stock_gain_point01=coverage and float(np.median(authored_gain["baseline"]))>=.01,
                    median_primary_beats_static=coverage and float(np.median(authored_gain["static"]))>0,
                    median_primary_beats_shuffled=coverage and float(np.median(authored_gain["shuffled"]))>0,
                    both_broadcast_gain=min(gains)>0, mean_broadcast_gain_point005=float(np.mean(gains))>=.005,
                    levels_and_rails=all(abs(x["candidate_minus_baseline_rms_db"])<=3 and
                                         x["rails"]["candidate"]<=x["rails"]["baseline"] for x in levels.values()))
    return dict(forecast_sha256=digest(WORK/"forecasts.json"), scorer_sha256=digest(Path(__file__)),
                screening_sha256=digest(WORK/"screen.json"), broadcast_am_sha256=AM_SHA,
                stock_decoder_sha256=digest(STOCK), authored=authors, source_only_additional=source_only, on_air=cut, levels=levels,
                signalled_bandwidths=spectrum_modes(), primary_stock_candidate_minus=authored_gain, radio_deltas=gains,
                gates=criteria, passes=all(criteria.values()), both_on_air_at_point60=all(r["candidate"]["fixed"]>=.6 for r in cut.values()))


if __name__ == "__main__":
    with threadpool_limits(1):
        result = score()
    with (WORK / "results.json").open("x") as out:
        out.write(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n")
