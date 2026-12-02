"""Paired ablation of the explicit nominal LSF midpoint codebook representation."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import sys

for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "BLIS_NUM_THREADS",
            "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"

import numpy as np
from pystoi import stoi
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parent / "predicted-lpc"
spec = importlib.util.spec_from_file_location("predicted_lpc_previous", PREVIOUS / "run.py")
previous = importlib.util.module_from_spec(spec)
spec.loader.exec_module(previous)
from evs_direct_lsf import midpoint_lsf_weights

neural, prior, lpc = previous.neural, previous.prior, previous.lpc
digest = prior.envelope.sha256


def summarize(rows):
    offsets = np.arange(len(rows))[:, None] + np.arange(-2, 3)
    context = rows[np.clip(offsets, 0, len(rows) - 1)]
    return np.concatenate((context[:,0], context[:,2], context[:,4], context.mean(axis=1)), axis=1)


def additional(words, shuffle_ordinal=None):
    mask = np.broadcast_to(neural.VISIBLE, words.shape)
    index, weight = midpoint_lsf_weights(words, mask)
    known = index >= 0
    ratios = np.column_stack((np.nan_to_num(weight), known.astype(np.float32)))
    categorical = np.zeros((len(words), 48), np.float32)
    supported = np.flatnonzero(known)
    # Generic and voiced have separate index tables, sized 32 and 16.
    encoded = index[supported] + 32 * ((words[supported,0] & 0xfc) == 0x58)
    categorical[supported,encoded] = 1
    shuffled = None
    if shuffle_ordinal is not None:
        raw = ratios.copy()
        for mode in np.unique(words[known,0]):
            where = np.flatnonzero(known & (words[:,0] == mode))
            rng = np.random.default_rng([20261206,shuffle_ordinal,int(mode)])
            raw[where,:16] = ratios[rng.permutation(where), :16]
        shuffled = summarize(raw)
    return np.concatenate((summarize(ratios), summarize(categorical)), axis=1), known, shuffled


def public_rows(manifest, ordinal, pinned):
    # Reuse the previous experiment's exact base features and training targets.
    base, labels = previous.supplement(manifest, ordinal, pinned)
    entries = json.loads(manifest.read_bytes())["sources"]
    rng = np.random.default_rng([neural.SEED, ordinal])
    where = np.sort(rng.choice(pinned["frames"], pinned["selected_frames"], replace=False))
    if lpc.digest(where,"<i8") != pinned["centers_sha256"]:
        raise ValueError("different training frame positions")
    start, extras = 0, []
    for entry in entries:
        count = entry["frames"]
        selection = where[(start <= where) & (where < start + count)] - start
        start += count
        if not len(selection):
            continue
        path = manifest.parent / entry["npz"]
        if digest(path) != entry["sha256"]:
            raise ValueError("public training source changed")
        with np.load(path, allow_pickle=False) as saved:
            words = saved["direct_octets"]
        rows, _, _ = additional(words)
        extras.append(rows[selection])
    return np.column_stack((base, np.concatenate(extras))), labels


def render(bands, predictions, ordinal):
    # Start every arm with the same predicted magnitudes and seeded phase.
    # Only the low-bin shape differs. Verify the original PCM against its published hash.
    n = len(bands)
    waves = {k: np.zeros((n + 1) * prior.HOP) for k in ("original", *predictions)}
    norm = np.zeros_like(waves["original"])
    errors = {k: 0.0 for k in predictions}
    phases = np.random.Generator(np.random.PCG64([20261202, ordinal]))
    for i, log_bands in enumerate(bands):
        magnitude = np.exp(np.interp(prior.BIN_MEL, prior.CENTERS, log_bands))
        target_power = lpc.WEIGHTS @ np.square(magnitude[lpc.LOW])
        phase = phases.uniform(-np.pi,np.pi,len(magnitude))
        phase[[0,-1]] = np.where(phase[[0,-1]] >= 0,0,np.pi)
        unit = np.exp(1j * phase)
        region = slice(i*prior.HOP,i*prior.HOP+prior.WIDTH)
        waves["original"][region] += np.fft.irfft(magnitude * unit) * prior.WINDOW
        norm[region] += prior.WINDOW**2
        for k, values in predictions.items():
            low = np.exp(np.interp(prior.BIN_MEL[lpc.LOW],prior.CENTERS[lpc.BAND_IDS],values[i]))
            low *= np.sqrt(target_power / (lpc.WEIGHTS @ np.square(low)))
            errors[k] = max(errors[k], abs((lpc.WEIGHTS @ np.square(low))/target_power - 1))
            magnitude[lpc.LOW] = low
            waves[k][region] += np.fft.irfft(magnitude * unit) * prior.WINDOW
    crop = slice(prior.HOP//2,n*prior.HOP + prior.HOP//2)
    if max(errors.values()) > 1e-12:
        raise ValueError("spectral substitution changed low-band power")
    return {k: v[crop]/norm[crop] for k,v in waves.items()}, errors


def subspace(stats, cols):
    gram, cross, summed, target_sum, count = stats
    return gram[np.ix_(cols,cols)], cross[cols], summed[cols], target_sum, count


def run(args):
    prev_receipt = json.loads((PREVIOUS/"result.json").read_bytes())
    registered = json.loads((previous.NEURAL/"neural-result.json").read_bytes())
    if any(digest(prior.ROOT/p) != h for p,h in prev_receipt["hashes"].items()):
        raise ValueError("previous LPC experiment's code or receipts changed")
    public = [public_rows(path, i, registered[key]) for i,(path,key) in enumerate(
              ((args.english,"english"),(args.korean,"korean")))]
    x = np.concatenate([row[0] for row in public])
    y = np.concatenate([row[1] for row in public])
    del public
    mean = x.mean(axis=0, dtype=np.float64)
    scale = np.maximum(x.std(axis=0, dtype=np.float64), .05)
    external = previous.moments(x,y,mean,scale)
    del x
    library = json.loads((HERE.parent/"band-resynthesis/result.json").read_bytes())["folds"]
    sources, base, labels, _ = previous.a1_sources(args.development,library)
    features, shuffles, eligible = [], [], []
    for i, source in enumerate(sources):
        words = neural.direct_words(args.development/source.name/"speech.192")
        extra, supported, shuffled = additional(words,i)
        features.append(np.column_stack((base[i],extra)))
        shuffles.append(np.column_stack((base[i],shuffled)))
        eligible.append(supported)
    size = base[0].shape[1]
    w_end = size+17*4
    cols = {"base": np.arange(size),"weights": np.arange(w_end),
            "index_only": np.r_[np.arange(size),np.arange(w_end,len(mean))]}
    stats = [previous.moments(xx,yy,mean,scale) for xx,yy in zip(features,labels,strict=True)]
    results = []
    for i,(fold,ref) in enumerate(zip(library,prev_receipt["folds"],strict=True)):
        target = sources[i]
        if target.name != ref["target"]:
            raise ValueError("different development source ordering")
        donors = [j for j in range(4) if j != i]
        bands = lpc.predict_spectra([sources[j] for j in donors],target.inputs)
        if lpc.digest(bands,"<f4") != fold["predicted"]["band_f32le_sha256"]:
            raise ValueError("reference broad-band estimate differs")
        donor_labels = [y]+[labels[j] for j in donors]
        lo = np.min([v.min(axis=0) for v in donor_labels],axis=0)
        hi = np.max([v.max(axis=0) for v in donor_labels],axis=0)
        predictions = {}
        for name, ix in cols.items():
            parts = [subspace(s,ix) for s in [external]+[stats[j] for j in donors]]
            test = features[i][:,ix]
            if name == "weights":
                test = np.row_stack((test,shuffles[i]))
            value = previous.prediction(parts,test,mean[ix],scale[ix],lo,hi)
            predictions[name] = value[:len(bands)]
            if name == "weights":
                predictions["weights_shuffled"] = value[len(bands):]
        waves, errors = render(bands,predictions,i)
        original_sha = lpc.digest(waves.pop("original"),"<f8")
        if original_sha != ref["baseline_wave_sha256"]:
            raise ValueError("untouched broad-spectrum waveform changed")
        scores = {}
        selected = eligible[i]
        for name, shape in predictions.items():
            np.random.seed(20261201+i)
            estoi = float(stoi(target.pcm.astype(np.float64),waves[name],prior.RATE,extended=True))
            diff = shape[selected]-labels[i][selected]
            diff -= diff.mean(axis=1,keepdims=True)
            error = float(20/np.log(10) * np.median(np.sqrt(np.square(diff).mean(axis=1))))
            scores[name] = dict(estoi=estoi, eligible_median_shape_rmse_db=error,
                                max_relative_power_error=errors[name], wave_sha256=lpc.digest(waves[name],"<f8"))
        if abs(scores["base"]["estoi"]-ref["ordered"]["estoi"]) > 1e-8:
            raise ValueError("original physical-only low-band score changed")
        results.append(dict(target=target.name, frames=len(bands), eligible_frames=int(selected.sum()),
                            donors=[sources[d].name for d in donors], original_wave_sha256=original_sha,
                            **target.hashes, arms=scores))
        print(target.name,{k:(v["estoi"],v["eligible_median_shape_rmse_db"]) for k,v in scores.items()},flush=True)
    keys = list(results[0]["arms"])
    medians = {k:float(np.median([r["arms"][k]["estoi"] for r in results])) for k in keys}
    paired = {k:np.array([r["arms"]["weights"]["estoi"]-r["arms"][k]["estoi"] for r in results])
              for k in ("base","weights_shuffled","index_only")}
    helpful = all(np.median(paired[k]) >= .02 and np.all(paired[k] > 0) for k in ("base","weights_shuffled"))
    passed = helpful and medians["weights"] >= .60 and results[0]["arms"]["weights"]["estoi"] >= .60
    files = [Path(__file__),HERE/"protocol.md",PREVIOUS/"run.py",PREVIOUS/"result.json",
             prior.ROOT/"scripts/evs_direct_lsf.py",previous.LPC/"evaluate.py",previous.NEURAL/"neural-result.json"]
    receipt = dict(folds=results, english=registered["english"],korean=registered["korean"],
                   context_columns={k:len(v) for k,v in cols.items()},median_estoi=medians,
                   median_paired_weight_gain={k:float(np.median(v)) for k,v in paired.items()},
                   material_feature_gain=bool(helpful),broadcast_demonstration_eligible=bool(passed),
                   hashes={str(p.relative_to(prior.ROOT)):digest(p) for p in files})
    args.output.parent.mkdir(exist_ok=True,parents=True)
    with args.output.open("x") as stream:
        json.dump(receipt,stream,indent=2,allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    work = prior.ROOT/"work/dec01-iq"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--english",type=Path,default=work/"speech-generalization/extra/manifest.json")
    parser.add_argument("--korean",type=Path,default=work/"speech-generalization/fleurs/training/manifest.json")
    parser.add_argument("--development",type=Path,default=work/"issue4-acelp/run1")
    parser.add_argument("--output",type=Path,required=True)
    with threadpool_limits(limits=1):
        run(parser.parse_args())
