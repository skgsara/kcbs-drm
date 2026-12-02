"""Score registered spectral-shape errors after verifying the full Korean forecast seal."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
from threadpoolctl import threadpool_limits

import study

HERE = Path(__file__).resolve().parent
spec = spec_from_file_location("broadband_primary_score", HERE / "score.py")
primary = module_from_spec(spec)
spec.loader.exec_module(primary)
REGISTRATION = "9abf8fe476adf0ab7c922ecb8fd80289292c93b790050de3c957ad315bfdf2dc"
SEOUL_REFERENCE = "e68fc3087233acac3928ea90a538a969c98328057c833d4a3ea442c674a83249"
ARMS = primary.ARMS
DB_PER_NEPER = 20 / np.log(10)


def coefficients(pcm):
    return (study.logbands(pcm).astype(np.float64) * DB_PER_NEPER) @ study.DCT


def stock_active(pcm):
    # The threshold is on summed ERB power before flooring the individual bands.
    weights = study.BANK.sum(axis=1) * (2 / (study.NFFT * np.sum(study.WIN ** 2)))
    return np.concatenate([(np.abs(spectrum) ** 2 @ weights) > 1e-5
                           for _, spectrum in study.spectra(pcm)])


def measure(reference, waves, ledger):
    if any(w.shape != reference.shape for w in waves.values()):
        raise ValueError("Stock and forecast clocks differ")
    target = coefficients(reference)
    active = stock_active(reference)
    clock = np.arange(len(active)) * study.HOP
    estimates = {arm: coefficients(samples) for arm, samples in waves.items()}
    rows = {}
    for name, start, end in ledger:
        if name in rows or not 0 <= start < end <= len(reference):
            raise ValueError(f"Invalid extent for {name}")
        keep = (clock >= start) & (clock < end) & active
        if not np.any(keep):
            raise ValueError(f"No stock speech above the floor for {name}")
        row = dict(start_sample=start, end_sample=end, active_hops=int(keep.sum()))
        for arm, estimate in estimates.items():
            residual = estimate[keep] - target[keep]
            centered = residual - residual.mean(axis=0)
            row[arm] = {key: float(np.sqrt(np.sum(diff**2) / (24 * len(diff))))
                        for key, diff in (("shape_db", residual), ("movement_db", centered))}
        rows[name] = row
    return rows


def summarize(rows):
    totals = {}
    for metric in ("shape_db", "movement_db"):
        err = {arm: np.array([r[arm][metric] for r in rows.values()]) for arm in ARMS}
        comparison = {}
        for other in ("source", "static", "shuffled"):
            change = err["candidate"] - err[other]
            comparison[other] = dict(median_candidate_minus_arm_db=float(np.median(change)),
                                     candidate_lower=int((change < 0).sum()),
                                     equal=int((change == 0).sum()), candidate_higher=int((change > 0).sum()))
        totals[metric] = dict(median={arm: float(np.median(v)) for arm, v in err.items()},
                              comparisons=comparison)
    return totals


def evaluate(seal_path, frozen_hash):
    base = primary.base
    base.checked(HERE / "shape-check.md", REGISTRATION)
    seal = base.read(base.checked(seal_path, frozen_hash))
    base.checked(Path(study.__file__), seal["source_sha256"])
    base.checked(seal_path.parent.parent / "weights.npz", seal["weights_sha256"])
    files, _, forced = primary.inventory(seal_path)
    for name, entry in seal["sources"].items():
        projection, _ = study.projection(name)
        base.checked(projection, entry["projection_sha256"])
    # All 44 forecast WAVs, the projections, weights and forecast code are verified.
    def delivered(name):
        return {arm: base.load_wave(Path(files[name][arm]["path"])) for arm in ARMS}

    results = {}
    references = {}
    kss = base.read(base.checked(primary.previous.KSS / "frozen.json", primary.KSS_SEAL))
    for name, directory, meta, count in (("kss", primary.previous.KSS, kss, 32),
                                          ("fleurs", primary.previous.FLEURS, forced, 24)):
        record = meta["files"]["stock"]
        ref = base.load_wave(base.checked(directory / record["path"], record["sha256"]))
        ledger = [(r["filename"], r["start_sample"], r["end_sample"]) for r in meta["utterances"]]
        if len(ledger) != count:
            raise ValueError(f"Incorrect number of {name} utterances")
        results[name] = measure(ref, delivered(name), ledger)
        references[name] = record["sha256"]

    fresh = base.read(base.checked(HERE.parent / "waveform-speech-objective/level-calibration/fresh-eight.json",
                                   SEOUL_REFERENCE))
    decoder = base.checked(primary.ROOT / "work/evs_gcc_independent/EVS_dec", fresh["decoder_sha256"])
    results["seoul"] = {}
    if sorted(row["source"] for row in fresh["sources"]) != sorted(base.HOLD):
        raise ValueError("Unexpected Seoul speaker roster")
    with TemporaryDirectory() as tmp:
        for row in fresh["sources"]:
            name = row["source"]
            stream = base.checked(primary.FIELD / "speaker-diversity/holdouts" / name / "speech.192",
                                  row["reference_stream_sha256"])
            out = Path(tmp) / f"{name}.pcm"
            subprocess.run([decoder, "-q", "32", stream, out], check=True, capture_output=True)
            ref = np.fromfile(base.checked(out, row["reference_pcm_s16le_sha256"]), "<i2")
            references[name] = row["reference_pcm_s16le_sha256"]
            results["seoul"].update(measure(ref, delivered(name), [(name, 0, len(ref))]))
    base.checked(seal_path, frozen_hash)
    return dict(registration_sha256=REGISTRATION, forecast_seal_sha256=frozen_hash,
                scorer_sha256=base.digest(Path(__file__)), reference_sha256=references,
                active_floor_dbfs=-50, sample_rate=study.RATE, hop=study.HOP,
                error_units="RMS dB over 24 ERB bands from the eleven nonconstant cepstra",
                change_convention="Negative candidate-minus-comparator errors mean a closer match.",
                cohorts={k: summarize(rows) for k, rows in results.items()}, sources=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seal", type=Path, default=primary.OUT / "seal.json")
    parser.add_argument("--seal-sha256", required=True)
    parser.add_argument("--out", type=Path, default=HERE / "shape.json")
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        result = evaluate(args.seal, args.seal_sha256)
    study.save(args.out, result)
