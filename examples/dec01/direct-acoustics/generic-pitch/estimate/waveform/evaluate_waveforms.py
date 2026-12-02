"""Compare estimated GENERIC pitch branches in one fixed four-source speech renderer."""
import argparse
from dataclasses import replace
import importlib.util
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy.signal import lfilter, resample_poly
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
ACOUSTICS = HERE.parents[2]
FUSION = ACOUSTICS / "voiced-pitch/trajectory/band-fusion"
sys.path[:0] = [str(FUSION), str(HERE.parent)]
from select_branch import estimate

spec = importlib.util.spec_from_file_location("registered_voiced_band_fusion", FUSION/"score.py")
fusion = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fusion)
trajectory, causal = fusion.trajectory, fusion.causal
PROTOCOL = "19e0d765f0c08d1b9cec5faf23fa66a444a13f9fcf273c37e4bcfcccd2d9aea3"


def ordered_feedback(words, known, ordinal):
    core = causal.core_field_words(words, known)
    carrier, feedback = causal.adaptive.observed_inputs(core, known)
    full, tracks = causal.fixed_codebook_pulses(core, known)
    partial, mask = trajectory.voiced.partial_fixed_codebook_pulses(core, known)
    full_mask = np.tile(tracks, (1, 1, 16))
    np.testing.assert_array_equal(full[full_mask], partial[full_mask])
    if not mask[full_mask].all() or np.any(partial[~mask]):
        raise ValueError("invalid direct pulse coverage")
    _, energy = causal.scaled_innovation_energy(core, known)
    _, _, factor = causal.joint_gains(core, known)
    seen = np.maximum.accumulate(np.where(np.isfinite(factor), np.arange(4), -1), axis=1)
    held = np.take_along_axis(factor, np.maximum(seen, 0), axis=1)
    amp = np.where(seen>=0, held, 1.) * np.power(10., np.nan_to_num(energy.astype(float))[:,None]/20.)
    rms = np.sqrt((full.astype(float)**2).mean(axis=-1))
    gain = np.divide(amp*np.sqrt(tracks.mean(axis=-1)),rms,out=np.zeros_like(rms),where=rms>0)
    signal = causal.adaptive.previous.Carrier((partial*gain[...,None]).reshape(-1,256),carrier.eligible,words[:,0])
    delays, width, _ = trajectory.estimates(words, known, ordinal)
    period = delays["ordered"]
    apply = (~np.isfinite(feedback.lag) & np.isfinite(period) & (width<=16)
             & (feedback.selector>=0) & (feedback.gain_source>=0) & carrier.eligible[:,None])
    return signal, replace(feedback,lag=np.where(apply,period,feedback.lag),enabled=feedback.enabled|apply)


def options(words, known, signal, base, ordinal):
    pairs, ordered, ambiguous = estimate(words, known)
    shuffled_pairs, shuffled, shuffled_ambiguous = estimate(words, known, shuffle_seed=[20261224,ordinal,0])
    np.testing.assert_array_equal(pairs, shuffled_pairs)
    np.testing.assert_array_equal(ambiguous, shuffled_ambiguous)
    restrained = np.where(np.isfinite(pairs[:,1,0]),1,np.where(np.isfinite(pairs[:,0,0]),0,-1))
    controls = {"restrained":restrained,"estimated":ordered,"shuffled":shuffled}
    arms = {"baseline":base}
    generic = np.isin(words[:,0] & 0xfc,[0x50,0x98])
    previous = base.lag[:,2:]
    allowed = (generic[:,None] & signal.eligible[:,None] & ~np.isfinite(previous)
               & (base.selector[:,2:]>=0) & (base.gain_source[:,2:]>=0))
    inserted = None
    for key, choices in controls.items():
        p = pairs[np.arange(len(words)),np.maximum(choices,0)]
        add = allowed & (choices[:,None]>=0) & np.isfinite(p)
        if inserted is None:
            inserted = add
        else:
            np.testing.assert_array_equal(inserted,add)
        lag, enabled = base.lag.copy(), base.enabled.copy()
        lag[:,2:] = np.where(add,p,previous)
        enabled[:,2:] |= add
        arms[key] = replace(base,lag=lag,enabled=enabled)
    counts = {"eligible_generic_words":int((generic & signal.eligible).sum()),
              "ambiguous_words":int(ambiguous.sum()),"inserted_by_late_subframe":inserted.sum(axis=0).tolist(),
              "words_with_inserted_feedback":int(inserted.any(axis=1).sum()),
              "ambiguous_words_with_inserted_feedback":int((ambiguous & inserted.any(axis=1)).sum())}
    for key in ("restrained","shuffled"):
        changed = inserted & (arms["estimated"].lag[:,2:] != arms[key].lag[:,2:])
        counts["estimated_vs_"+key] = dict(changed_words=int(changed.any(1).sum()), changed_subframes=int(changed.sum()))
    return arms, counts


def score(source, all_sources, index, references, previous, calibration, bands, renderer):
    words = causal.direct_words(fusion.CACHE/source.name/"speech.192")
    known = np.broadcast_to(causal.VISIBLE,words.shape)
    if (source.name != references["source"] or source.name != calibration["target"] or
            any(v != references[k] for k,v in source.hashes.items()) or
            fusion.band_hash(bands) != references["predicted_band_sha256"]):
        raise ValueError("frozen source or band fingerprint differs")
    supported = np.zeros(len(words),bool)
    supported[source.slots] = True
    filters = np.zeros((len(words),4,17))
    filters[...,0] = 1
    filters[source.slots] = causal.predict([d for d in all_sources if d is not source],source.features)
    prior = previous["arms"]["predicted"]["ordered"]
    if causal.wave_hash(filters) != prior["lpc_sha256"]:
        raise ValueError("source-disjoint LPC fit differs")
    signal,base = ordered_feedback(words,known,index)
    configs,counts = options(words,known,signal,base,index)
    score_curve = np.asarray(calibration["mean_estoi"])
    percentages = np.asarray(calibration["percent_erased"])
    if not np.all(np.diff(score_curve)<0) or not np.all(np.diff(percentages)>0):
        raise ValueError("nonmonotone stock erasure curve")
    arms = {}
    for name,feedback in configs.items():
        excitation = causal.adaptive.resynthesize(signal,feedback).pulses.reshape(-1,4,64)
        wave = resample_poly(lfilter([1.],[1.,-.68],renderer(excitation,filters)),5,2)
        outputs, energy = fusion.synthesize(bands,wave,supported,index)
        out = outputs["normalized"]
        if out.shape != source.pcm.shape or not np.isfinite(out).all():
            raise ValueError("invalid whole-source output")
        np.random.seed(20261206+index)
        estoi = float(causal.stoi(source.pcm.astype(float),out,32000,extended=True))
        eq = ">75" if estoi < score_curve[-1] else float(np.interp(estoi,score_curve[::-1],percentages[::-1]))
        arm = dict(estoi=estoi,equivalent_erasure_percent=eq,excitation_sha256=causal.wave_hash(excitation),
                   carrier_sha256=causal.wave_hash(wave),waveform_sha256=causal.wave_hash(out),
                   maximum_relative_band_power_error=energy["maximum_relative_band_power_error"])
        if name=="baseline":
            old = references["arms"]["ordered_normalized"]
            if (arm["excitation_sha256"] != prior["excitation_sha256"] or
                    arm["carrier_sha256"] != references["carrier_sha256"]["ordered"] or
                    arm["waveform_sha256"] != old["wave_sha256"] or abs(estoi-old["estoi"])>1e-10):
                raise ValueError("registered ordered VOICED waveform or eSTOI differs: "+source.name)
        arms[name] = arm
        del outputs, out
    return dict(source=source.name,**source.hashes,frames=len(words),predicted_band_sha256=fusion.band_hash(bands),
                predicted_lpc_sha256=prior["lpc_sha256"],coverage=counts,arms=arms)


def run(band_dir,output):
    if causal.file_hash(HERE/"protocol.md") != PROTOCOL:
        raise ValueError("waveform protocol changed")
    refs = json.loads((ACOUSTICS/"speech-endpoint-control/receipt.json").read_text())["folds"]
    old = json.loads((FUSION/"result.json").read_text())["folds"]
    previous = json.loads((FUSION.parent/"waveform/result.json").read_text())["folds"]
    calibration = json.loads((ACOUSTICS/"speech-calibration.json").read_text())
    if len(refs)!=4 or len(previous)!=4 or len(old)!=4 or len(calibration)!=4:
        raise ValueError("incomplete reference controls")
    with threadpool_limits(limits=1), TemporaryDirectory() as scratch:
        renderer = causal.native_render(Path(scratch))
        sources = [causal.prepare(r,i,fusion.CACHE,fusion.TRACES) for i,r in enumerate(refs)]
        folds = []
        for i,s in enumerate(sources):
            b = np.load(band_dir/(s.name+".npy"),allow_pickle=False)
            folds.append(score(s,sources,i,old[i],previous[i],calibration[i],b,renderer))
            print(s.name,"complete",flush=True)
    estimates = {k:np.array([f["arms"][k]["estoi"] for f in folds]) for k in folds[0]["arms"]}
    gains = {k:estimates["estimated"]-estimates[k] for k in ("baseline","restrained","shuffled")}
    material = all(v.min()>0 and np.median(v)>=.02 for v in gains.values())
    rates = [f["arms"]["estimated"]["equivalent_erasure_percent"] for f in folds]
    paths = [Path(__file__),HERE/"protocol.md",HERE.parent/"select_branch.py",FUSION/"predict.py",FUSION/"score.py",
             FUSION/"result.json",FUSION.parent/"waveform/score.py",FUSION.parent/"waveform/result.json",
             ACOUSTICS/"pulse-lpc-waveform/evaluate.py",ACOUSTICS/"speech-calibration.json",
             fusion.ROOT/"scripts/evs_generic_pitch.py"]
    out = dict(folds=folds,median_estoi={k:float(np.median(v)) for k,v in estimates.items()},
               per_source_estimated_gain={k:v.tolist() for k,v in gains.items()},
               median_paired_estimated_gain={k:float(np.median(v)) for k,v in gains.items()},
               material=bool(material),demonstration=bool(material and estimates["estimated"][0]>=.60
                                                         and np.median(estimates["estimated"])>=.60),
               all_four_at_or_below_25_percent=all(isinstance(r,float) and r<=25 for r in rates),
               sha256={str(p.relative_to(fusion.ROOT)):causal.file_hash(p) for p in paths})
    output.write_text(json.dumps(out,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bands",type=Path,default=fusion.ROOT/"work/dec02-pitch/trajectory/band-fusion/bands")
    parser.add_argument("--output",type=Path,default=HERE/"result.json")
    args=parser.parse_args()
    run(args.bands,args.output)
