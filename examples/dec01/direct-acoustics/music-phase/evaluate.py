"""Fixed 32-iteration phase retrieval on five pinned A1 development music sources."""
import argparse
import importlib.util
import json
import os
from pathlib import Path

for variable in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","BLIS_NUM_THREADS"):
    os.environ[variable] = "1"

import numpy as np
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent


def load(name, path):
    import sys
    spec = importlib.util.spec_from_file_location(name,path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


music = load("music_magnitude_baseline", HERE.parent/"music-spectrum/evaluate.py")
speech = load("speech_consistent_phase", HERE.parent/"band-resynthesis/evaluate.py")
original = music.original


def bin_magnitudes(pcm):
    padded = np.pad(pcm, (original.HOP//2,original.HOP//2))
    frames = np.lib.stride_tricks.sliding_window_view(padded,original.WIDTH)[::original.HOP]
    out = np.empty((len(frames),original.WIDTH//2+1), dtype=np.float64)
    for i in range(0,len(frames),speech.CHUNK):
        subset = frames[i:i+speech.CHUNK]
        out[i:i+len(subset)] = np.abs(np.fft.rfft(subset * original.WINDOW))
    return out


def full_bin_griffin_lim(magnitude, initial):
    """Use the speech study's update with full-bin constraints instead of interpolated bands."""
    hop,width = original.HOP,original.WIDTH
    n = len(magnitude)
    norm = np.zeros((n+1)*hop)
    for i in range(n):
        norm[i*hop:i*hop+width] += original.WINDOW ** 2
    crop = slice(hop//2, n*hop+hop//2)
    current = initial
    for _ in range(32):
        padded = np.pad(current, (hop//2, hop//2))
        frames = np.lib.stride_tricks.sliding_window_view(padded,width)[::hop]
        output = np.zeros_like(padded)
        for lo in range(0,n,speech.CHUNK):
            hi = min(lo+speech.CHUNK,n)
            fft = np.fft.rfft(frames[lo:hi] * original.WINDOW)
            size = np.abs(fft)
            phase = np.divide(fft,size,out=np.ones_like(fft),where=size!=0)
            waveform = np.fft.irfft(magnitude[lo:hi] * phase) * original.WINDOW
            output[lo*hop:hi*hop] += waveform[:,:hop].ravel()
            output[(lo+1)*hop:(hi+1)*hop] += waveform[:,hop:].ravel()
        current = output[crop] / norm[crop]
    return current


def verify_update():
    # Validate the generalized full-bin implementation against the pre-existing
    # narrow-band helper when both are constrained by exactly the same magnitudes.
    bands = np.random.default_rng(18973).normal(5,1,(37,32))
    initial = original.synthesize(bands,0)
    magnitude = np.exp(np.array([np.interp(original.BIN_MEL,original.CENTERS,b) for b in bands]))
    np.testing.assert_array_equal(full_bin_griffin_lim(magnitude,initial), speech.griffin_lim(bands,initial))


def score(wave, target):
    if wave.shape != target.pcm.shape or not np.isfinite(wave).all():
        raise ValueError("invalid timeline or waveform")
    values = np.rint(wave)
    pcm = np.clip(values,-32768,32767).astype("<i2")
    lsd = music.steady.metrics(pcm.astype(np.float32),target.pcm.astype(np.float32),False)["lsd_lo"]
    return dict(lsd_lo_db=lsd,equivalent_erasure_percent=music.equivalent(lsd,target.curve),
                saturated_fraction=float(np.mean((values < -32768) | (values > 32767))),
                pcm_sha256=speech.array_hash(pcm,"<i2"))


def fold(sources,i,previous):
    target = sources[i]
    if (previous["target"] != target.name or previous["frames"] != len(target.bands)
            or previous["lsd_lo_erasure_calibration_db"] != target.curve
            or any(previous[k] != v for k,v in target.provenance.items())):
        raise ValueError("music development source differs from the previous experiment")
    estimated = music.predict(target,[s for j,s in enumerate(sources) if i!=j])
    rng = np.random.default_rng([20261211,i])
    order = np.arange(len(estimated))
    for mode in np.unique(target.modes):
        positions = np.flatnonzero(target.modes == mode)
        order[positions] = rng.permutation(positions)
    control = music.diagnostic_waveforms(target,estimated,i)
    identity = score(control.pop("identity"),target)
    reference_hash = speech.array_hash(target.pcm,"<i2")
    if identity["pcm_sha256"] != reference_hash or identity["lsd_lo_db"] != 0.:
        raise ValueError("true-complex identity did not reproduce the reference")
    full_start = control.pop("all_magnitudes_noise")
    del control
    full_magnitude = bin_magnitudes(target.pcm)
    conditions = {}
    names = ("all_magnitudes_noise","true_bands","ordered","within_mode_shuffle")
    for name, labels in zip(names,(None,target.bands,estimated,estimated[order]),strict=True):
        if labels is None:
            initial = full_start
            fixed_sha = speech.array_hash(full_magnitude,"<f8")
            final = full_bin_griffin_lim(full_magnitude,initial)
        else:
            initial = original.synthesize(labels,i)
            fixed_sha = speech.array_hash(labels,"<f4")
            final = speech.griffin_lim(labels,initial)
        before = score(initial,target)
        after = score(final,target)
        recorded = previous["arms"][name]
        if (abs(before["lsd_lo_db"]-recorded["lsd_lo_db"]) > 1e-6
                or before["saturated_fraction"] != recorded["saturated_fraction"]
                or before["equivalent_erasure_percent"] != recorded["equivalent_erasure_percent"]):
            raise ValueError(f"random-phase starting point changed for {target.name} {name}")
        conditions[name] = dict(magnitude_sha256=fixed_sha, random_phase=before, griffin_lim=after,
                                improvement_db=before["lsd_lo_db"]-after["lsd_lo_db"])
    return dict(target=target.name, frames=len(estimated), samples=len(target.pcm), **target.provenance,
                reference_pcm_sha256=reference_hash, identity=identity, erasure_curve_lsd_lo_db=target.curve,
                conditions=conditions)


def below(value):
    return isinstance(value,(float,int)) and value < 25


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--a1",type=Path,default=original.BASELINE)
    parser.add_argument("--previous",type=Path,default=HERE.parent/"music-spectrum/receipt.json")
    parser.add_argument("--output",type=Path,required=True)
    args = parser.parse_args()
    previous = json.loads(args.previous.read_bytes())
    if previous["erasure_calibration_percent"] != list(music.steady.ERASURE):
        raise ValueError("unexpected erasure calibration rates")
    verify_update()
    sources = [music.prepare(name,args.a1) for name in music.NAMES]
    rows = []
    for i, prior in enumerate(previous["folds"]):
        result = fold(sources,i,prior)
        rows.append(result)
        print(result["target"],{k:a["griffin_lim"]["equivalent_erasure_percent"]
              for k,a in result["conditions"].items()},flush=True)
    if len(rows) != len(music.NAMES):
        raise ValueError("incomplete evaluation")
    medians = {}
    meets = {}
    for arm in rows[0]["conditions"]:
        reports = [r["conditions"][arm]["griffin_lim"] for r in rows]
        erasures = [r["equivalent_erasure_percent"] for r in reports]
        middle = sorted(erasures,key=lambda v: 76. if v==">75" else v)[2]
        medians[arm] = dict(lsd_lo_db=float(np.median([r["lsd_lo_db"] for r in reports])),
                            equivalent_erasure_percent=middle,sources_below_25=sum(below(v) for v in erasures))
        meets[arm] = below(middle) and below(erasures[-1])
    pairs = [r["conditions"]["within_mode_shuffle"]["griffin_lim"]["lsd_lo_db"]
             -r["conditions"]["ordered"]["griffin_lim"]["lsd_lo_db"] for r in rows]
    tools = [Path(__file__),HERE/"protocol.md",HERE.parent/"music-spectrum/evaluate.py",
             HERE.parent/"band-resynthesis/evaluate.py",original.HERE/"score.py",music.bench.EVS_COD,music.bench.EVS_DEC]
    data = dict(iterations=32,fft_width=original.WIDTH,hop=original.HOP,sample_rate=original.RATE,
                baseline_receipt_sha256=music.file_digest(args.previous),folds=rows,medians=medians,
                below_25_median_and_nov27=meets,paired_ordered_benefit_over_shuffle_db=pairs,
                broadcast_demonstration_eligible=bool(meets["ordered"] and min(pairs)>0),
                sha256={str(f.relative_to(music.ROOT)):music.file_digest(f) for f in tools})
    args.output.parent.mkdir(exist_ok=True,parents=True)
    with args.output.open("x") as output:
        json.dump(data,output,indent=2,allow_nan=False)
        output.write("\n")


if __name__ == "__main__":
    with threadpool_limits(1):
        main()
