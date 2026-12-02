"""Test whether received octets distinguish a matched pair of spectral changes on an unseen speaker."""
import argparse
from hashlib import file_digest, sha256
import json
from pathlib import Path

import numpy as np
from scipy import sparse
from scipy.optimize import minimize
from scipy.special import expit
from threadpoolctl import threadpool_limits


HERE = Path(__file__).resolve().parent
WORK = HERE.parents[3] / "work/dec02-spectrum/paired-spectral-encoding"
PROTOCOL = "86ffba9a30d2e7ec834bb25880aef20ae98bb2a4dd3038c291739145e65f9507"
SPEAKERS = ("s01", "s06", "s07", "s12", "s16", "s17", "s21", "s22", "s26", "s31", "s32", "s37")
OCTETS = np.flatnonzero(np.arange(33) % 3 != 1)
GROUPS = {"all_22": slice(None), "mode_only": slice(0, 256), "other_21": slice(256, None)}
REGIONS = ("lo", "hi")
SECONDS = 62
HOP = 50
SEED = 20270108
PENALTY = .01


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def array_hash(values):
    return sha256(values.tobytes(order="C")).hexdigest()


def histograms(words):
    """One independent 256-value distribution per physical octet and one-second row."""
    n = SECONDS * HOP
    if words.shape != (n, 33) or words.dtype != np.uint8 or words[:, 1::3].any():
        raise ValueError("Expected 3,100 projected words with the universal direct-octet mask")
    columns = words[:, OCTETS].astype(np.int32) + np.arange(len(OCTETS), dtype=np.int32) * 256
    rows = np.repeat(np.arange(SECONDS, dtype=np.int32), HOP * len(OCTETS))
    matrix = sparse.coo_matrix((np.ones(rows.size), (rows, columns.ravel())),
                               shape=(SECONDS, 256 * len(OCTETS))).tocsr()
    matrix.data /= HOP
    return matrix


def read_inputs(root):
    pin = json.loads((root / "manifest.json").read_bytes())
    if (digest(HERE / "protocol.md") != PROTOCOL or pin["protocol_sha256"] != PROTOCOL
            or tuple(pin["sources"]) != SPEAKERS or pin["scored_word_interval"] != [3050, 6150]):
        raise ValueError("Incorrect protocol, training speakers or stimulus interval")
    encoded = {region: {} for region in REGIONS}
    for speaker in SPEAKERS:
        manifest = root / speaker / "manifest.json"
        if digest(manifest) != pin["source_receipts"][speaker]:
            raise ValueError("Source receipt differs for " + speaker)
        source = json.loads(manifest.read_bytes())
        if source["source"] != speaker or source["protocol_sha256"] != PROTOCOL:
            raise ValueError("Unexpected source identity")
        for region in REGIONS:
            pair = []
            for direction in ("plus", "minus"):
                version = region + "_" + direction
                file = root / speaker / (version + ".npz")
                arm = source["arms"][version]
                if digest(file) != arm["npz_sha256"] or arm["npz_sha256"] != pin["sources_arms"][speaker][version]:
                    raise ValueError(f"Incorrect {speaker}/{version} archive")
                with np.load(file, allow_pickle=False) as data:
                    words = data["words"]
                if array_hash(words) != arm["arrays_sha256"]["words"]:
                    raise ValueError("Projected words differ")
                pair.append(histograms(words))
            encoded[region][speaker] = tuple(pair)
    return encoded


def ranker(training):
    """Minimize mean logistic loss on positive-minus-negative pairs, without an intercept."""
    n, width = training.shape

    def objective(weights):
        margin = training @ weights
        loss = np.logaddexp(0, -margin).mean() + PENALTY * np.dot(weights, weights) / 2
        gradient = PENALTY * weights - training.T @ expit(-margin) / n
        return loss, gradient

    fit = minimize(objective, np.zeros(width), method="L-BFGS-B", jac=True, tol=1e-9,
                   options={"maxiter": 100, "ftol": 1e-9, "gtol": 1e-9})
    if not fit.success or not np.isfinite(fit.x).all():
        raise RuntimeError(f"Pair ranker failed to converge: {fit.message}")
    report = dict(training_pairs=n, iterations=fit.nit, objective=float(fit.fun),
                  max_abs_gradient=float(np.abs(fit.jac).max()), weights_sha256=array_hash(fit.x))
    return fit.x, report


def train_all(encoded):
    models, fits = {}, {}
    for region in REGIONS:
        differences = {s: plus - minus for s, (plus, minus) in encoded[region].items()}
        fits[region] = {}
        for held in SPEAKERS:
            train = sparse.vstack([differences[s] for s in SPEAKERS if s != held], format="csr")
            fits[region][held] = {}
            for name, columns in GROUPS.items():
                weights, audit = ranker(train[:, columns])
                models[region, held, name] = weights
                fits[region][held][name] = audit
    return models, fits


def presentation(pair, order):
    """Supply two unlabeled histogram matrices in a fixed pseudorandom presentation order."""
    bank = sparse.vstack(pair, format="csr")
    index = np.arange(len(order))
    first = bank[index + np.where(order, 0, len(order))]
    second = bank[index + np.where(order, len(order), 0)]
    return first, second


def scorer(encoded, models):
    # The same draws across arms and regions retain the speaker as the resampling unit.
    draws = np.random.Generator(np.random.PCG64(SEED)).integers(len(SPEAKERS), size=(10000, len(SPEAKERS)))
    detailed, summaries = {}, {}
    for r, region in enumerate(REGIONS):
        reports = {}
        for s, speaker in enumerate(SPEAKERS):
            order = np.random.Generator(np.random.PCG64([SEED, r, s])).integers(0, 2, SECONDS).astype(bool)
            first, second = presentation(encoded[region][speaker], order)
            test = first - second
            reports[speaker] = {}
            for name, columns in GROUPS.items():
                neutral_gap = test[:, columns] @ models[region, speaker, name]
                # Resolve which orientation was actually presented only after all margins exist.
                signed = neutral_gap * np.where(order, 1., -1.)
                correct, ties = np.count_nonzero(signed > 0), np.count_nonzero(signed == 0)
                reports[speaker][name] = dict(correct=int(correct), ties=int(ties), total=SECONDS,
                    accuracy=float((correct + .5 * ties) / SECONDS), positive_first=int(order.sum()),
                    presentation_sha256=array_hash(order), neutral_gap_sha256=array_hash(neutral_gap),
                    decisions="".join("+" if x > 0 else "-" if x < 0 else "0" for x in neutral_gap))
        detailed[region] = reports
        summaries[region] = {}
        for name in GROUPS:
            counts = [reports[s][name] for s in SPEAKERS]
            accuracy = np.array([row["accuracy"] for row in counts])
            ci = np.quantile(accuracy[draws].mean(axis=1), [.025, .975])
            summaries[region][name] = dict(speaker_mean_accuracy=float(accuracy.mean()), ci95=ci.tolist(),
                speaker_correct=[row["correct"] for row in counts], speaker_ties=[row["ties"] for row in counts],
                lower_ci_above_chance=bool(ci[0] > .5))
    return summaries, detailed


def save(path, data):
    with path.open("x") as file:
        json.dump(data, file, indent=2, allow_nan=False)
        file.write("\n")


def run(root, output, compact):
    encoded = read_inputs(root)
    all_models, fits = train_all(encoded)
    summaries, rows = scorer(encoded, all_models)
    report = dict(regions_hz={"lo": [500, 1500], "hi": [1500, 4000]}, speakers=SPEAKERS,
                  unseen_pairs_per_speaker=SECONDS, pairs_per_region=len(SPEAKERS) * SECONDS,
                  protocol_sha256=PROTOCOL, script_sha256=digest(Path(__file__)),
                  inputs_manifest_sha256=digest(root / "manifest.json"), summary=summaries,
                  material_both_regions=all(v["all_22"]["lower_ci_above_chance"] for v in summaries.values()),
                  bootstrap=dict(unit="held-out speaker", draws=10000, seed=SEED))
    save(output, dict(report, fits=fits, test=rows))
    save(compact, dict(report, full_receipt_sha256=digest(output)))
    for region, metrics in summaries.items():
        print(region, {arm: row["speaker_mean_accuracy"] for arm, row in metrics.items()}, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--inputs", type=Path, default=WORK / "encodings")
    p.add_argument("--output", type=Path, default=WORK / "direction.json")
    p.add_argument("--compact", type=Path, default=HERE / "direction-result.json")
    args = p.parse_args()
    with threadpool_limits(limits=1):
        run(args.inputs, args.output, args.compact)
