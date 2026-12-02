"""Seal the source-excluded programme forecasts before scoring any new comparison reference."""
import argparse
from hashlib import file_digest, sha256
import importlib.util
import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
WORK = ROOT / "work/dec02-spectrum/programme-selection/source-trained"
PARENT = HERE.parent
sys.path.append(str(PARENT))
import evaluate_control as authored
import evaluate_reference as benchmark

PROTOCOL = "d840dc1c71373233f3a163a6294e79bce79ff36cc01e606f8fbbac8c94a458b0"
ORIGINAL = "bec6e227f845281b37a661af0981c4b67a08d94b49207dda92685055b11e7b61"
NEW_STUDY = "8b33492ca9f1f70b9d54d9392af481661b0521b0ceeaf4b6d96ac4655c842771"
CLASSIFIER_STUDY = "a559e4fc57b5dd8ca8d929f9effb894e135825550a516cc6c7d7aad76c8791a8"
HOP = 640
SETS = (*benchmark.NAMES, "fresh-a", "fresh-b")


def digest(path):
    with path.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def raw(array):
    return sha256(np.ascontiguousarray(array).tobytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def verified(path, expected):
    if digest(path) != expected:
        raise ValueError("unexpected registered fingerprint for " + str(path))
    return path


def write(path, data):
    with path.open("x") as f:
        json.dump(data, f, indent=2, allow_nan=False)
        f.write("\n")


def freeze(args):
    import classifier
    original_path = verified(args.work.parent / "reference-inputs/seal.json", ORIGINAL)
    old = read(original_path)
    tape = read(args.specialist_seal)
    train = read(args.fit)
    if (tape["protocol_sha256"] != NEW_STUDY or set(tape["variants"]) != {"a","b"}
            or not tape["filler_invariant"] or train["protocol_sha256"] != CLASSIFIER_STUDY):
        raise ValueError("different physical control, model fit or independent-filler registration")
    weights = verified(args.weights, train["weights_sha256"])
    dest = args.work / "forecasts"
    dest.mkdir(parents=True, exist_ok=True)
    outputs = {}
    for name in SETS:
        if name.startswith("fresh-"):
            pin = tape["variants"][name[-1]]
            path = verified(args.specialist_seal.parent / pin["file"], pin["sha256"])
            old_arm = "mix"
            excluded = None
        else:
            pin = old["sources"][name]
            path = verified(original_path.parent / (name + ".npz"), pin["file_sha256"])
            old_arm = "selected"
            excluded = name if name in benchmark.MUSIC + benchmark.SPEECH else None
        with np.load(path, allow_pickle=False) as z:
            coords, words, speech, music, vote = (z[k] for k in ("coords","words","speech","music",old_arm))
        if (words.dtype != np.uint8 or words.shape != (len(coords),33) or words[:,1::3].any()
                or not np.all(np.diff(coords) == 1) or speech.shape != (len(coords),HOP)
                or speech.dtype != np.dtype("<i2") or music.shape != speech.shape or music.dtype != speech.dtype):
            raise ValueError("unexpected signed native input " + name)
        model = classifier.load_model(weights, exclude=excluded)
        selected, centers = classifier.mix(words, speech, music, model)
        if selected.shape != speech.shape or selected.dtype != speech.dtype or centers.shape != (len(words),):
            raise ValueError("classifier changed the output grid")
        file = dest / (name + ".npz")
        with file.open("xb") as handle:
            np.savez(handle, coords=coords, words=words, speech=speech, music=music,
                     selected=selected, vote=vote, weights=centers)
        outputs[name] = dict(file=file.name, sha256=digest(file), n=len(coords), first=int(coords[0]),
                             excluded_training_source=excluded, signed_selected_sha256=raw(selected),
                             weights_sha256=raw(centers), received_inputs_sha256=digest(path))
    if (outputs["fresh-a"]["signed_selected_sha256"] != outputs["fresh-b"]["signed_selected_sha256"]
            or outputs["fresh-a"]["weights_sha256"] != outputs["fresh-b"]["weights_sha256"]):
        raise ValueError("independent filler changed the learned routes or signed output")
    write(dest / "seal.json", dict(protocol_sha256=PROTOCOL, evaluator_sha256=digest(Path(__file__)),
          donor_fit_receipt_sha256=digest(args.fit), model_weights_sha256=digest(weights),
          classifier_sha256=digest(HERE / "classifier.py"), original_specialists_sha256=ORIGINAL,
          fresh_specialist_receipt_sha256=digest(args.specialist_seal), sources=outputs))


def archive(work, name, pin):
    with np.load(verified(work / "forecasts" / (name + ".npz"), pin["sha256"]), allow_pickle=False) as z:
        return {k:z[k] for k in z.files}


def signals(data, indices):
    return {k: data[k][indices] for k in ("selected","speech","music","vote")}


def references(work, seal):
    sys.path.insert(0,str(benchmark.AC / "music-waveform-training"))
    import score_music as original
    historic = benchmark.music_receipts()
    speech_ref = benchmark.speech_receipts()
    music_pin = benchmark.read(benchmark.AC / "music-waveform-training/result.json")
    speech, music, air = {}, {}, {}
    for name in benchmark.MUSIC + benchmark.SPEECH:
        data = archive(work, name, seal["sources"][name])
        arms, weights = signals(data, slice(None)), data["weights"]
        if name in benchmark.MUSIC:
            ref = np.load(benchmark.SPEC / "music-waveform-training/input/pcm" / (name + ".npy"), allow_pickle=False)
            if raw(ref) != music_pin["folds"][name]["stock_pcm_sha256"]:
                raise ValueError("different A1 music reference")
            music[name] = benchmark.distances(ref, arms, weights, historic["folds"][name])
        else:
            pin = speech_ref[name]
            target = verified(benchmark.A1 / name / "clean.pcm", pin["registered_stock_pcm_sha256"])
            speech[name] = benchmark.speech_scores(np.fromfile(target, "<i2"), arms, weights,
                                20261206 + pin["calibration_fold"], pin["arms"]["waveform"]["pcm16_estoi"])
    ids, _, stock, _, _, provenance = original.history.reference()
    if provenance != historic["historical_reference"]:
        raise ValueError("different historical programme provenance")
    cut = slice(original.history.START, original.history.STOP)
    np.testing.assert_array_equal(ids[cut], benchmark.FIXED)
    for name in benchmark.AIR[:2]:
        data = archive(work, name, seal["sources"][name])
        ix = np.searchsorted(data["coords"], benchmark.FIXED)
        np.testing.assert_array_equal(data["coords"][ix], benchmark.FIXED)
        air[name] = benchmark.distances(stock.reshape(-1,HOP)[cut], signals(data, ix), data["weights"][ix],
                                        historic["receivers"][name.split("-")[1]])
    import soundfile as sf
    official = read(verified(ROOT / "examples/receiver-control/estimated-speech/waveform-scores.json",
               "1218b4054f60ef0aa36ae3848dde5c5412f448597b24e2207c0542aa6defc4d1"))
    am, rate = sf.read(verified(benchmark.SPEC / "simulcast-validation/comparison/6100.wav", official["am_sha256"]))
    if rate != 12000:
        raise ValueError("different AM sampling rate")
    data = archive(work, "nov28", seal["sources"]["nov28"])
    air["nov28"] = []
    for pin in official["intervals"]:
        if pin["primary"]:
            a,b = pin["seconds"]
            ix = slice(a*50,b*50)
            ref = benchmark.am_grid(am, a, (b-a)*32000)
            stats = benchmark.speech_scores(ref, signals(data, ix), data["weights"][ix], benchmark.SEED,
                                           pin["fixed_estoi"], normalized=True, shift=True)
            air["nov28"].append(dict(seconds=[a,b], **stats))
    sm = float(np.median([row["paired"]["speech"]["whole_estoi_loss"] for row in speech.values()]))
    mm = float(np.median([row["paired"]["music"]["increase_db"] for row in music.values()]))
    gates = dict(a1_speech=sm <= .010, a1_music=mm <= .50,
                 nov28_speech=all(r["paired"]["speech"]["whole_estoi_loss"] <= .010 for r in air["nov28"]),
                 nov27_music=all(air[k]["paired"]["music"]["increase_db"] <= .10 for k in benchmark.AIR[:2]))
    return dict(a1_speech=speech, a1_music=music, a1_median_speech_loss=sm, a1_median_music_loss=mm,
                broadcast=air, gates=gates, all_reference_gates=all(gates.values()))


def measured_routing(states, kind, sl, active):
    desired = kind == "music"
    correct = states[sl] == desired
    return dict(correct=int(correct.sum()), total=len(correct), correct_fraction=float(correct.mean()),
                active_correct=int(correct[active].sum()), active_total=int(active.sum()),
                active_correct_fraction=float(correct[active].mean()) if active.any() else None)


def mixed(work, seal, comparison):
    data = archive(work, "fresh-a", seal["sources"]["fresh-a"])
    n = len(data["words"])
    source = read(comparison)
    file = verified(comparison.parent / source["stock_file"], source["stock_sha256"])
    stock = np.load(file, allow_pickle=False)
    if stock.shape != (n,HOP) or stock.dtype != np.dtype("<i2") or raw(stock) != source["stock_pcm_sha256"]:
        raise ValueError("unregistered new soundtrack")
    _, vote_centers = authored.mix(data["words"][:,0], data["speech"], data["music"])
    choices = {"trained": data["weights"] >= .5, "vote": vote_centers >= .5}
    segments = source["segments"]
    if [r["kind"] for r in segments] != ["music","speech"]*4 or n != 4680:
        raise ValueError("unexpected new content schedule")
    rows = []
    for i, s in enumerate(segments):
        kind, start, end = s["kind"], s["start_word"], s["end_word"]
        inner = slice(start+25,end-25)
        active = np.mean(stock[inner].astype(np.float64)**2,axis=1) > (32768*10**(-45/20))**2
        routes = {k:measured_routing(v,kind,inner,active) for k,v in choices.items()}
        scores = {}
        for name, arm in (("trained","selected"),("vote","vote")):
            sigs = {"mix":data[arm], "speech":data["speech"], "music":data["music"]}
            scores[name] = authored.quality(sigs,stock,kind,slice(start,end),i)
        rows.append(dict(source=s["source"],kind=kind,start_word=start,end_word=end,routes=routes,quality=scores,
                         trained_gain_against_vote=scores["vote"]["loss_against_correct_specialist"] - scores["trained"]["loss_against_correct_specialist"]))
    by_type = {}
    for kind in ("speech","music"):
        group = [r for r in rows if r["kind"]==kind]
        route = {k:sum(r["routes"][k]["correct"] for r in group)/sum(r["routes"][k]["total"] for r in group) for k in choices}
        active_route = {k:sum(r["routes"][k]["active_correct"] for r in group)/sum(r["routes"][k]["active_total"] for r in group) for k in choices}
        by_type[kind] = dict(routing_accuracy=route,active_routing_accuracy=active_route,
                    median_loss_against_specialist=float(np.median([r["quality"]["trained"]["loss_against_correct_specialist"] for r in group])),
                    median_gain_vs_vote=float(np.median([r["trained_gain_against_vote"] for r in group])))
    shifts = {k:authored.transitions(v,segments) for k,v in choices.items()}
    a, b = by_type["speech"], by_type["music"]
    balanced = {k:.5*(a["routing_accuracy"][k]+b["routing_accuracy"][k]) for k in choices}
    gs,gm = a["median_gain_vs_vote"], b["median_gain_vs_vote"]
    gates = dict(interior_speech=a["routing_accuracy"]["trained"]>=.90, interior_music=b["routing_accuracy"]["trained"]>=.90,
                 all_transitions=shifts["trained"]["captured"]==7, speech_loss=a["median_loss_against_specialist"]<=.010,
                 music_loss=b["median_loss_against_specialist"]<=.50, classification_gain=balanced["trained"]-balanced["vote"]>=.05,
                 audio_gain=(gs>=.005 and gm>=-.05) or (gm>=.10 and gs>=-.002))
    return dict(reference_receipt_sha256=digest(comparison),reference_frames=n,sources=rows,summary=by_type,
                transitions=shifts,balanced_accuracy=balanced,gates=gates,passes_mixed_gate=all(gates.values()))


def score(args):
    seal_file = args.work / "forecasts/seal.json"
    seal = read(seal_file)
    if (set(seal["sources"]) != set(SETS) or seal["donor_fit_receipt_sha256"] != digest(args.fit)
            or seal["fresh_specialist_receipt_sha256"] != digest(args.specialist_seal)
            or seal["model_weights_sha256"] != digest(args.weights)):
        raise ValueError("new forecast or donor seal disagrees")
    for name,pin in seal["sources"].items():
        verified(args.work / "forecasts" / (name+".npz"), pin["sha256"])
    ref = references(args.work, seal)
    control = mixed(args.work, seal, args.reference)
    fit = read(args.fit)
    donor_score = fit["loso_balanced_accuracy"]
    passes = donor_score >= .75 and ref["all_reference_gates"] and control["passes_mixed_gate"]
    write(args.output,dict(protocol_sha256=PROTOCOL,seal_sha256=digest(seal_file),
          classified_from_observed_octets_only=True,donor_loso_balanced_accuracy=donor_score,
          registered_lookahead_seconds=fit["maximum_lookahead_seconds"],test=control,repeats=ref,
          passes_all_gates=passes,scorer_sha256=digest(Path(__file__))))


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=("freeze","score"))
    p.add_argument("--work",type=Path,default=WORK)
    p.add_argument("--weights",type=Path,default=WORK / "models.npz")
    p.add_argument("--fit",type=Path,default=WORK / "fit.json")
    p.add_argument("--specialist-seal",type=Path,default=WORK / "controls/seal.json")
    p.add_argument("--reference",type=Path,default=WORK / "controls/reference.json")
    p.add_argument("--output",type=Path,default=HERE / "result.json")
    args=p.parse_args()
    verified(HERE / "evaluation-protocol.md",PROTOCOL)
    verified(HERE / "controls-protocol.md",NEW_STUDY)
    verified(HERE / "classifier-protocol.md",CLASSIFIER_STUDY)
    with threadpool_limits(limits=1):
        if args.action=="freeze":
            freeze(args)
        else:
            score(args)
