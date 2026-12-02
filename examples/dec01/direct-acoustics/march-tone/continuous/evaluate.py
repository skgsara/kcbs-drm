"""Estimate a tone band from independently calibrated, continuously sampled laboratory controls."""
import argparse
import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from sklearn.ensemble import ExtraTreesClassifier

from bank import HERE, PROTOCOL, RADII, ROOT, descriptors, fingerprint, stock_words
from score import ORIGIN, VISIBLE


def probabilities(model, x):
    return np.cumsum(model.predict_proba(x)[:, :3], axis=1)


def support(actual, called, radius):
    distance = abs(actual - 1000)
    inside = distance <= radius
    outside = distance > radius
    near = outside & (distance <= 150)
    return {key: {"called": int(np.sum(called & subset)), "trials": int(subset.sum())}
            for key, subset in (("inside", inside), ("outside", outside), ("near_outside", near))}


def meets(counts):
    pos, neg, near = (counts[k] for k in ("inside", "outside", "near_outside"))
    return bool(pos["trials"] and neg["trials"] and near["trials"] and
                pos["called"] >= .2 * pos["trials"] and neg["called"] <= .01 * neg["trials"] and
                near["called"] <= .02 * near["trials"])


def decisions(prob, thresholds):
    return prob >= np.array([float("inf") if x is None else x for x in thresholds])


def evaluate_set(hz, prob, thresholds, aliases=False):
    called = decisions(prob, thresholds)
    report = {}
    for i, radius in enumerate(RADII):
        calls = called[:, i]
        counts = support(hz, calls, radius)
        false = calls & (abs(hz - 1000) > radius)
        alias = np.isin(hz, [1082, 1085, 1088])
        report[str(radius)] = dict(**counts, passed=meets(counts) and not (aliases and np.any(false & alias)),
                                   false_positive_hz=hz[false].tolist(),
                                   detected_in_band_hz=hz[calls & ~false].tolist())
        if aliases:
            report[str(radius)]["previous_aliases"] = {str(int(f)): bool(c) for f, c in zip(hz[alias], calls[alias], strict=True)}
    return report


def natural(encoder, model, thresholds):
    def score_file(path, pin):
        if fingerprint(path) != pin:
            raise ValueError(f"natural control hash mismatch: {path}")
        words = stock_words(path)
        data = [descriptors(words[i:i+100]) for i in range(0, len(words)-99, 100)]
        called = decisions(probabilities(model, data), thresholds)
        return dict(stream_sha256=pin, windows=len(data), calls={
            str(radius): (np.flatnonzero(called[:, i])*2).tolist() for i,radius in enumerate(RADII)})

    reference_path = HERE.parent.parent / "score.py"
    spec = importlib.util.spec_from_file_location("reference_encoder", reference_path)
    reference = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reference)
    cache = ROOT / "work/dec01-iq"
    sources = {}
    for entry in json.loads((HERE.parent.parent / "issue4-acelp/result.json").read_bytes())["sources"]:
        name = entry["name"]
        sources[name] = score_file(cache/"issue4-acelp"/"run1"/name/"speech.192", entry["stream_sha256"])
    music = (("librosa-brahms", "Hungarian_Dance_number_5_-_Allegro_in_F_sharp_minor_(string_orchestra).hq.ogg"),
             ("librosa-fishin", "Karissa_Hobbs_-_Lets_Go_Fishin.hq.ogg"),
             ("librosa-vibeace", "Kevin_MacLeod_-_Vibe_Ace.hq.ogg"))
    with TemporaryDirectory() as temp:
        for name, filename in music:
            meta = json.loads((cache/"a1-baseline"/(name + ".json")).read_bytes())
            source = cache/"a1-baseline"/"sources"/name/filename
            if fingerprint(source) != meta["input_sha256"]:
                raise ValueError(f"natural source changed: {name}")
            stream = reference.create_stream(source, 90, encoder, Path(temp))
            sources[name] = score_file(stream, meta["encoder_stream_sha256"])
    return sources


def broadcast(projection, model, thresholds):
    with np.load(projection, allow_pickle=False) as src:
        ticks = src["ticks"].astype(np.int64)
        keep = src["direct_octet_mask"][..., VISIBLE].all(axis=-1)
        coords = (20*ticks[:,None] + np.arange(20))[keep] - ORIGIN
        words = src["direct_octets"][..., VISIBLE][keep]
    if np.any(np.diff(coords) <= 0):
        raise ValueError("duplicate or unordered native coordinates")
    results = {}
    for start, end in ((20, 80), (100, 220)):
        rows, features, eligible = [], [], []
        for second in range(start, end, 2):
            left, right = np.searchsorted(coords, [50*second, 50*second+100])
            row = dict(second=second, observed=int(right-left))
            rows.append(row)
            data = descriptors(words[left:right], coords[left:right])
            if data is not None:
                eligible.append(row)
                features.append(data)
        if features:
            prob = probabilities(model, features)
            for row, scores, calls in zip(eligible, prob, decisions(prob, thresholds), strict=True):
                row.update(probability=scores.tolist(), accepted=calls.tolist())
        results[f"{start}-{end}s"] = rows
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("projection", "bank", "float_holdout", "fixed_holdout", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--encoder", type=Path, default=ROOT/"work/evs_gcc_independent/EVS_cod")
    args = parser.parse_args()
    if fingerprint(HERE/"protocol.md") != PROTOCOL:
        raise ValueError("preregistration mismatch")
    with np.load(args.bank, allow_pickle=False) as bank:
        if (str(bank["encoder_sha256"]) != fingerprint(args.encoder) or str(bank["protocol_sha256"]) != PROTOCOL
                or str(bank["generator_sha256"]) != fingerprint(HERE/"bank.py")
                or str(bank["stock_reader_sha256"]) != fingerprint(HERE.parent/"score.py")):
            raise ValueError("unverified training data")
        hz, split, kind, x = (bank[key] for key in ("hz", "split", "kind", "x"))
    target = np.searchsorted(RADII, abs(hz-1000))
    target[~np.isfinite(hz)] = 4
    train = split == "train"
    model = ExtraTreesClassifier(n_estimators=512, max_features=.5, class_weight="balanced", min_samples_leaf=2,
                                 random_state=20261202, n_jobs=1).fit(x[train], target[train])
    if not np.array_equal(model.classes_, np.arange(5)):
        raise ValueError("missing training class")
    cal = (split == "calibrate") & np.isfinite(hz)
    cal_prob = probabilities(model, x[cal])
    calibration, thresholds = {}, []
    for i, radius in enumerate(RADII):
        thresholds.append(None)
        calibration[str(radius)] = []
        for percent in range(50, 96, 5):
            threshold = percent / 100
            counts = support(hz[cal], cal_prob[:, i] >= threshold, radius)
            calibration[str(radius)].append(dict(threshold=threshold, **counts))
            if thresholds[-1] is None and meets(counts):
                thresholds[-1] = threshold
    blind = (split == "test") & (kind == "continuous")
    scores = {"continuous": evaluate_set(hz[blind], probabilities(model, x[blind]), thresholds)}
    control_provenance, paired_pcm = {}, None
    for name, path in (("independent_float", args.float_holdout), ("independent_fixed", args.fixed_holdout)):
        with np.load(path, allow_pickle=False) as lab:
            tones, words = lab["hz"], lab["words"]
            identity = list(zip(tones.tolist(), lab["pcm_sha256"].tolist(), strict=True))
            encoder_hash = str(lab["encoder_sha256"])
            if (str(lab["codec"]) != name.split("_")[-1] or
                    str(lab["generator_sha256"]) != fingerprint(HERE/"holdout.py") or
                    len(set(lab["pcm_sha256"])) != 120 or
                    (name == "independent_float") != (encoder_hash == fingerprint(args.encoder)) or
                    (paired_pcm is not None and identity != paired_pcm)):
                raise ValueError("independent encoders must score identical verified oscillator signals")
            paired_pcm = identity
            control_provenance[name] = dict(encoder_sha256=encoder_hash, ffmpeg=str(lab["ffmpeg_version"]),
                                            maximum_pcm_peak_error_hz=float(np.max(abs(lab["measured_hz"]-tones))))
        if words.shape != (120,100,22) or tones.shape != (120,) or not np.isfinite(tones).all():
            raise ValueError("unexpected independent oscillator data")
        scores[name] = evaluate_set(tones, probabilities(model, [descriptors(word) for word in words]), thresholds, True)
    controls = natural(args.encoder, model, thresholds)
    radio = broadcast(args.projection, model, thresholds)
    background = (split == "test") & ~np.isfinite(hz)
    background_calls = decisions(probabilities(model, x[background]), thresholds).sum(axis=0)
    gates = {}
    for i, radius in enumerate(RADII):
        key = str(radius)
        tone, quiet = (sum(r.get("accepted", [False]*3)[i] for r in rows) for rows in radio.values())
        natural_calls = sum(len(c["calls"][key]) for c in controls.values())
        natural_windows = sum(c["windows"] for c in controls.values())
        passing = (thresholds[i] is not None and all(s[key]["passed"] for s in scores.values())
                   and natural_calls < .01*natural_windows and tone >= 24 and quiet <= 1)
        gates[key] = dict(threshold=thresholds[i], passed=passing, natural_calls=natural_calls,
                          natural_windows=natural_windows, march_tone_calls=tone, march_quiet_calls=quiet,
                          synthetic_background_calls=int(background_calls[i]), synthetic_background_windows=int(background.sum()))
    report = dict(protocol_sha256=PROTOCOL, scorer_sha256=fingerprint(Path(__file__)),
                  generator_sha256=fingerprint(HERE/"bank.py"), independent_generator_sha256=fingerprint(HERE/"holdout.py"),
                  stock_reader_sha256=fingerprint(HERE.parent/"score.py"), natural_reader_sha256=fingerprint(HERE.parent.parent/"score.py"),
                  encoder_sha256=fingerprint(args.encoder), projection_sha256=fingerprint(args.projection),
                  bank_sha256=fingerprint(args.bank), float_holdout_sha256=fingerprint(args.float_holdout),
                  fixed_holdout_sha256=fingerprint(args.fixed_holdout), training_trials=int(train.sum()),
                  independent_provenance=control_provenance, threshold_calibration=calibration, held_out=scores, natural=controls,
                  broadcast=radio, gates=gates, narrowest_passing_band_half_width_hz=next(
                      (r for r in RADII if gates[str(r)]["passed"]), None))
    with args.output.open("x") as out:
        out.write(json.dumps(report, indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
