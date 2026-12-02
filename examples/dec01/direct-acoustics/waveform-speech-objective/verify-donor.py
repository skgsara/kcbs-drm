"""Check s01's guarded training blocks against the original full 240-second receiver renderer."""
import argparse
from hashlib import file_digest, sha256
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from threadpoolctl import threadpool_limits


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
AC = ROOT / "examples/dec01/direct-acoustics"
WORK = ROOT / "work/dec02-spectrum"
FIRST, END, HOP = 7800, 10200, 640
GUARD = slice(FIRST-1, END+1)
WINDOW = slice((FIRST-1)*HOP-HOP//2, (END+1)*HOP+HOP//2)
CORE = slice(FIRST*HOP, END*HOP)
PROTOCOL = AC / "waveform-speech-objective/protocol.md"
PREVIOUS = WORK / "low-band-categorical/donors"
CODEC = ROOT / "work/evs_gcc_independent/EVS_dec"
BASE_MODEL = WORK / "partial-speech-rf/model.npz"
STRONG = WORK / "speech-donor-duration/out/weights-0.npz"
GAIN_FILE = AC / "intelligibility-training/calibration.json"
SOURCE = ROOT / "work/dec01-iq/seoul-speech/prepared/s01/speech.192"
PINS = {PROTOCOL: "c9fef1de332c894f0967b99835179e93968acf0d84518bab42ecb338b6f3a035",
        CODEC: "e07384175dad995379fb738a79e949cd2d25b002f65ad0fa6bda6b8f7a1f0184",
        BASE_MODEL: "872ea667c3fc14732eb518b9d2bb819880ccebac212450931e18a97d9fd20c30",
        STRONG: "7d24c0f31d472ef10fad8c52e81b39995f85aa5295bb64ccfe4c13e3221419aa",
        GAIN_FILE: "109f09ffe17ecd101a8c4bd7e605081325b4e34ca2e8bcbeeeec16d174e5d597",
        SOURCE: "3b6b9b815838ed71202c4e5702a85fa04e8788047cfb3dc1ec5a9c238346157a",
        PREVIOUS/"manifest.json": "16ab30092b2a51885ef4d94a176cc4ad9ae8d51f8fddecc522c922474c453c60"}
STOCK_HASH = "a00f7557ed792c0488b5ff6c2d0804e8e02f896648c0de66e7c984efdc1ba52d"
WORD_HASH = "df29bda1be9ab60af0954719f3242f5835dd3ab454f6c2839eefc9c83196c73c"


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


donor = module("s01_pinned_spectrum", AC / "low-band-categorical/donors.py")
pulse = module("s01_guarded_pulse", AC / "waveform-speech-objective/carrier.py")
sys.path.insert(0, str(AC / "intelligibility-training"))
import score_seoul as original


def digest(path):
    with path.open("rb") as source:
        return file_digest(source, "sha256").hexdigest()


def check(path, expected):
    if digest(path) != expected:
        raise ValueError(f"Unexpected hash for {path}")


def fingerprint(array):
    return dict(dtype=array.dtype.str, shape=list(array.shape), sha256=sha256(array.tobytes(order="C")).hexdigest())


def playback(wave, gain):
    return np.clip(np.rint(wave * gain), -32767, 32767).astype("<i2")


def compare_blocks(data, canonical, gain):
    results = []
    for pos in range(0, END-FIRST, 80):
        context = slice(pos, pos+82)
        model = pulse.PulseBlock(data["carrier"][pos*HOP:(pos+83)*HOP],
                                 data["eligible"][context], 0, FIRST-1+pos)
        wave, _ = model.forward(data["baseline"][context])
        expected = canonical[pos*HOP:(pos+80)*HOP]
        error = float(np.max(np.abs(wave-expected)))
        pcm = playback(wave, gain)
        target = playback(expected, gain)
        mismatch = int(np.count_nonzero(pcm!=target))
        if not np.isfinite(error) or error >= 1e-8 or mismatch:
            raise ValueError(f"Original renderer differs in s01 block {pos//80}: {error}/{mismatch}")
        results.append(dict(block=pos//80, first_absolute_word=FIRST+pos,
                            first_guard_word=FIRST+pos-1, max_abs_float_error_sample_units=error,
                            pcm16_mismatches=mismatch, pcm16_sha256=fingerprint(pcm)["sha256"],
                            maximum_guarded_phase_index=(FIRST+pos+81)*641-1))
    return results


def expected():
    for path, pin in PINS.items():
        check(path, pin)
    previous = json.loads((PREVIOUS / "manifest.json").read_bytes())
    old = previous["sources"]["s01"]
    check(PREVIOUS / old["file"], old["sha256"])
    pin = previous["folds"][0]["outputs"]["s01"]
    check(PREVIOUS / pin["file"], pin["sha256"])
    words = donor.direct_words(SOURCE)
    if words.shape != (12000, 33) or fingerprint(words[:, donor.VISIBLE])["sha256"] != WORD_HASH:
        raise ValueError("Full native direct-word control differs")
    with np.load(PREVIOUS / old["file"], allow_pickle=False) as earlier:
        np.testing.assert_array_equal(words[3000:11000], earlier["words"])
        published_truth = earlier["mel"][FIRST-3000:END-3000, :19]
    with np.load(BASE_MODEL, allow_pickle=False) as archive, np.load(STRONG, allow_pickle=False) as correction:
        ridge = {k: archive[k] for k in ("band_coef", "band_intercept", "band_keep", "band_low", "band_high")}
        _, bands = donor.predict(*donor.acoustic_inputs(words), (ridge, correction))
        np.testing.assert_array_equal(bands[3000:11000], np.load(PREVIOUS / pin["file"], allow_pickle=False))
        carrier, eligible = original.carrier_from_iq(words, archive)
    if bands.shape != (12000, 32) or carrier.shape != (12000*HOP,) or eligible.shape != (12000,):
        raise ValueError("Incomplete 240-second baseline")
    gain = json.loads(GAIN_FILE.read_bytes())["folds"][0]["gain"]
    canonical = pulse.fusion.synthesize(bands, carrier, eligible, 0)[0]["normalized"]
    with TemporaryDirectory(dir=HERE) as tmp:
        raw = Path(tmp) / "stock.pcm"
        subprocess.run([CODEC,"-q","32",SOURCE,raw], check=True, capture_output=True)
        check(raw, STOCK_HASH)
        pcm = np.fromfile(raw, "<i2")
        if pcm.shape != (12000*HOP,):
            raise ValueError("Incomplete 240-second stock reference")
    mel = donor.prior.spectral_labels(pcm[(FIRST-1)*HOP:(END+1)*HOP])[1:-1, :19]
    np.testing.assert_array_equal(mel, published_truth)
    indices = np.arange(FIRST-1, END+1)
    data = dict(baseline=bands[GUARD], continuous=np.concatenate([bands[indices+d] for d in (-2,0,2)],axis=1),
                modes=words[GUARD,0], truth=mel, stock=pcm[CORE], carrier=carrier[WINDOW], eligible=eligible[GUARD])
    blocks = compare_blocks(data, canonical[CORE], gain)
    canonical_file = HERE / "s01-canonical-center.npy"
    np.save(canonical_file, canonical[CORE], allow_pickle=False)
    registry = json.loads((AC / "speech-donor-duration/training.json").read_bytes())
    paired = json.loads((WORK / "paired-spectral-encoding/encodings/manifest.json").read_bytes())
    excluded = [[0, int(registry["early_duration_per_speaker_seconds"]*50)],
                [int(s*50) for s in registry["late_crop_seconds"]], paired["scored_word_interval"]]
    if excluded != [[0,2400],[12000,24000],[3050,6150]] or any(a<END and b>FIRST for a,b in excluded):
        raise ValueError("Donor training source interval overlaps prior training intervals")
    receipt = dict(speaker="s01", fold=0, full_frames=len(words), core_frames=[FIRST,END],
                   guarded_word_interval=[FIRST-1,END+1], feature_context_extrema=[FIRST-3,END+2],
                   guarded_carrier_sample_interval=[WINDOW.start,WINDOW.stop], core_stock_samples=[CORE.start,CORE.stop],
                   previous_training_and_paired_scoring_intervals_frames=excluded, disjoint=True,
                   prepared_from={str(p.relative_to(ROOT)):h for p,h in PINS.items()}, normal_stock_sha256=STOCK_HASH,
                   previous_middle_8000_bands_and_words_exact=True, previous_stock_labels_exact=True, gain=gain,
                   full_bands=fingerprint(bands), full_ordered_carrier=fingerprint(carrier),
                   full_eligibility=fingerprint(eligible), full_waveform=fingerprint(canonical),
                   expected_arrays={k:fingerprint(a) for k,a in data.items()}, blocks=blocks,
                   tested_core_samples=len(canonical[CORE]), all_pcm16_bit_exact=True,
                   max_abs_float_error_sample_units=max(r["max_abs_float_error_sample_units"] for r in blocks),
                   canonical_center_file_sha256=digest(canonical_file), script_sha256=digest(Path(__file__)))
    (HERE / "reference.json").write_text(json.dumps(receipt,indent=2)+"\n")
    print("full-source and guarded receiver agreement", receipt["max_abs_float_error_sample_units"], flush=True)


def actual(cache):
    independent = json.loads((HERE/"reference.json").read_bytes())
    canonical = HERE / "s01-canonical-center.npy"
    check(canonical, independent["canonical_center_file_sha256"])
    with np.load(cache, allow_pickle=False) as archive:
        data = {k:archive[k] for k in independent["expected_arrays"]}
    for name, a in data.items():
        if fingerprint(a) != independent["expected_arrays"][name]:
            raise ValueError(f"Trainer's {name} differs from independent full receiver")
    checks = compare_blocks(data, np.load(canonical, mmap_mode="r", allow_pickle=False), independent["gain"])
    if checks != independent["blocks"]:
        raise ValueError("Trainer's guarded blocks differ")
    report = dict(speaker="s01", fold=0, cache=str(cache.relative_to(ROOT)), cache_sha256=digest(cache),
                  reference_receipt_sha256=digest(HERE/"reference.json"), all_input_arrays_exact=True,
                  verified_keys=list(data), tested_blocks=len(checks), tested_samples=independent["tested_core_samples"],
                  all_pcm16_bit_exact=True, max_abs_float_error_sample_units=independent["max_abs_float_error_sample_units"],
                  script_sha256=digest(Path(__file__)))
    (HERE/"check.json").write_text(json.dumps(report,indent=2)+"\n")
    print(report, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("reference","cache"))
    parser.add_argument("--cache",type=Path,default=HERE.parent/"donors/fold-0/s01.npz")
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        expected() if args.stage=="reference" else actual(args.cache.resolve())
