"""Freeze four unprompted Korean hypotheses, then score their utterances against fixed references."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from importlib.util import module_from_spec, spec_from_file_location
import multiprocessing
from pathlib import Path
import sys

import numpy as np
import soundfile as sf
from pystoi import stoi
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parent / "korean-readback"
sys.path.insert(0, str(PREVIOUS))
import lexical

PREVIOUS_SHA = "d8e723b790d28398f3dc04a0cb5db782a8d38099650323f553b343b7c97a5eaf"
PROTOCOL = "856dcdbee55397dedc8b4f75290fc4e235e480638e9f71d1248c33a18a55a792"
WORK = lexical.ROOT / "work/dec02-spectrum/kss-readback"
ARMS = lexical.ARMS
RATE = lexical.RATE


def delivery(work):
    lexical.check(PREVIOUS / "lexical.py", PREVIOUS_SHA)
    lexical.check(lexical.OLD / "recognize.py", lexical.RECOGNIZER)
    manifest = work / "frozen.json"
    record = lexical.read(manifest)
    lexical.check(HERE / "protocol.md", PROTOCOL)
    if record["protocol_sha256"] != PROTOCOL or record["sample_rate"] != RATE or set(record["files"]) != set(ARMS):
        raise ValueError("Unexpected registered protocol, clock or waveform roster")
    files = {}
    for arm in ARMS:
        item = record["files"][arm]
        path = lexical.check(work / item["path"], item["sha256"])
        info = sf.info(path)
        if (info.samplerate, info.channels, info.subtype, info.frames) != (RATE, 1, "PCM_16", record["samples"]):
            raise ValueError(f"Incomplete 32 kHz PCM16 waveform: {arm}")
        files[arm] = (path, item["sha256"], info.frames)
    provenance = dict(protocol_sha256=PROTOCOL, waveform_seal_sha256=lexical.digest(manifest),
                      code_sha256=lexical.digest(Path(__file__)), prior_lexical_sha256=PREVIOUS_SHA,
                      recognizer_sha256=lexical.RECOGNIZER, asr_model_sha256=lexical.ZIP_SHA)
    return record, files, provenance


def recognize_all(work, token_path, workers):
    _, files, provenance = delivery(work)
    lexical.model_check(lexical.MODEL)
    # Only one whole WAV, its hash and sample count are passed to each worker.
    jobs = [(name, *files[name]) for name in ARMS]
    with ProcessPoolExecutor(max_workers=workers, max_tasks_per_child=1,
                             mp_context=multiprocessing.get_context("spawn")) as pool:
        arms = dict(pool.map(lexical.listen, jobs))
    if tuple(arms) != ARMS:
        raise ValueError("Incomplete four-arm hypothesis seal")
    lexical.save(token_path, dict(**provenance, arms=arms))


def lexical_metric():
    # Load the pinned original CER normalizer by path; this entry point also has the name score.py.
    path = lexical.check(lexical.OLD / "score.py", lexical.SCORER)
    spec = spec_from_file_location("original_korean_cer", path)
    metric = module_from_spec(spec)
    spec.loader.exec_module(metric)
    return metric


def rms_dbfs(energy, samples):
    return float(10*np.log10(energy/samples/32768**2)) if energy else None


def compare(work, token_path, reference_hash):
    manifest, files, provenance = delivery(work)
    sealed = lexical.read(token_path)
    if any(sealed.get(key) != value for key, value in provenance.items()) or set(sealed["arms"]) != set(ARMS):
        raise ValueError("The token seal does not match this scorer, model and full waveform set")
    for arm in ARMS:
        item = sealed["arms"][arm]
        if item["wav_sha256"] != files[arm][1] or lexical.hashed_json(item["tokens"]) != item["timed_tokens_sha256"]:
            raise ValueError(f"Substituted hypothesis or WAV: {arm}")

    segments = manifest["utterances"]
    starts = [row["start_sample"] for row in segments]
    ends = [row["end_sample"] for row in segments]
    filenames = [row["filename"] for row in segments]
    if (len(segments) != 32 or len(set(filenames)) != 32 or starts[0] != 0 or
            any(not 0 <= a < b <= n for a, b, n in zip(starts, ends, starts[1:] + [manifest["samples"]]))):
        raise ValueError("Invalid 32-utterance KSS coverage")
    if any((row["original_samples"]*320 + 440)//441 != b-a for row, a, b in zip(segments, starts, ends)):
        raise ValueError("Scoring interval does not span the complete resampled 44.1 kHz utterance")
    cutoffs = np.array(starts, dtype=np.int64)
    hypotheses = {arm: lexical.assigned(sealed["arms"][arm]["tokens"], cutoffs, manifest["samples"]) for arm in ARMS}

    # Reference strings enter only this scoring process after all four timed streams have been checked.
    reference_path = lexical.check(work / "references.json", reference_hash)
    prompts = lexical.read(reference_path)
    if set(prompts) != set(filenames):
        raise ValueError("Expanded-script mapping must name precisely the 32 enrolled utterances")
    metric = lexical_metric()
    references = [[word for token in prompts[name].split() if (word := metric.hangul(token))] for name in filenames]
    if not all(references):
        raise ValueError("Empty normalized reference")
    signals = {arm: wavfile.read(files[arm][0], mmap=True)[1] for arm in ARMS}
    energies = {arm: 0.0 for arm in ARMS}
    sample_count = sum(b-a for a, b in zip(starts, ends))
    rows = []
    for i, row in enumerate(segments):
        a, b = starts[i], ends[i]
        following = (i + 1) % len(segments)
        stock = signals["stock"][a:b].astype(np.float64)
        outcomes = {}
        for arm in ARMS:
            words = [word for token in hypotheses[arm][i] if (word := metric.hangul(token))]
            chunk = signals[arm][a:b].astype(np.float64)
            energy = float(chunk @ chunk)
            energies[arm] += energy
            np.random.seed(20261202 + i)
            quality = float(stoi(stock, chunk, RATE, extended=True))
            outcomes[arm] = dict(estoi_vs_stock=quality, rms_dbfs=rms_dbfs(energy, len(chunk)),
                                 pcm16_rail_samples=int(np.count_nonzero((chunk==-32768)|(chunk==32767))),
                                 abs_pcm_ge_32767_samples=int(np.count_nonzero(np.abs(chunk)>=32767)),
                                 hypothesis_words_sha256=lexical.hashed_json(words),
                                 matched=lexical.compare(references[i], words, metric.distance),
                                 rotated=lexical.compare(references[following], words, metric.distance))
        rows.append(dict(utterance=i, filename=row["filename"], start_sample=a, end_source_sample=b,
                         end_scoring_bin_sample=starts[i+1] if i+1 < len(starts) else manifest["samples"],
                         rotated_reference_utterance=following, reference_words_sha256=lexical.hashed_json(references[i]),
                         arms=outcomes))
    aggregate = {}
    for arm in ARMS:
        items = [row["arms"][arm] for row in rows]
        scores = {cond: lexical.aggregate([item[cond] for item in items]) for cond in ("matched", "rotated")}
        correct, wrong = scores["matched"], scores["rotated"]
        if any(correct[k] != wrong[k] for k in ("reference_characters", "hypothesis_characters", "reference_words", "hypothesis_words")):
            raise ValueError("Reference rotation changed the pooled denominator")
        scores.update(median_estoi_vs_stock=float(np.median([item["estoi_vs_stock"] for item in items])),
                      at_or_above_060=sum(item["estoi_vs_stock"]>=.60 for item in items),
                      source_interval_rms_dbfs=rms_dbfs(energies[arm], sample_count),
                      pcm16_rail_samples=sum(item["pcm16_rail_samples"] for item in items),
                      abs_pcm_ge_32767_samples=sum(item["abs_pcm_ge_32767_samples"] for item in items),
                      matched_edits_saved_vs_rotated=wrong["edits"]-correct["edits"],
                      wav_sha256=files[arm][1], timed_tokens_sha256=sealed["arms"][arm]["timed_tokens_sha256"])
        aggregate[arm] = scores
    gains = np.array([row["arms"]["waveform"]["estoi_vs_stock"]-row["arms"]["baseline"]["estoi_vs_stock"] for row in rows])
    return dict(**provenance, metric_sha256=lexical.SCORER, token_seal_sha256=lexical.digest(token_path),
                references_sha256=reference_hash, iq_sha256=manifest["iq_sha256"],
                rate_hz=RATE, samples=manifest["samples"], source_seconds=sample_count/RATE,
                aggregate=aggregate, utterances=rows,
                median_paired_estoi_gain=float(np.median(gains)), waveform_improved_utterances=int(np.sum(gains>0)),
                waveform_at_or_above_060=sum(r["arms"]["waveform"]["estoi_vs_stock"]>=.60 for r in rows))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("recognize", "score"))
    parser.add_argument("--work", type=Path, default=WORK)
    parser.add_argument("--tokens", type=Path)
    parser.add_argument("--output", type=Path, default=HERE / "scores.json")
    parser.add_argument("--workers", type=int, default=2, choices=range(1, 5))
    parser.add_argument("--references-sha256", help="the prepared expanded-script map fingerprint, required for scoring")
    args = parser.parse_args()
    path = args.tokens or args.work / "asr-tokens.json"
    with threadpool_limits(limits=1):
        if args.action == "recognize":
            recognize_all(args.work, path, args.workers)
        else:
            if args.references_sha256 is None:
                parser.error("score requires --references-sha256")
            lexical.save(args.output, compare(args.work, path, args.references_sha256))


if __name__ == "__main__":
    main()
