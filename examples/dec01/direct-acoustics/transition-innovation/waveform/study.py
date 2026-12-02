"""Freeze a direct transition innovation intervention, then evaluate its waveform on open controls."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from scipy.signal import butter, resample_poly, sosfiltfilt
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
PRIOR = HERE.parents[1] / "transition-glottal/waveform"
sys.path.insert(0, str(PRIOR))
sys.path.insert(0, str(ROOT / "scripts"))
from evs_transition_innovation import transition_innovation
from kcbs_glottal_waveform import minimum_phase
from sources import A1, DIRECT, SEOUL, SOURCES, file_hash, load_estimate, load_reference

STUDY = "61b0980174267901b64c697cd3894274345270ddb1e69a57324f0127d31eab20"
PRIOR_MANIFEST = "c89a4676c239129c2b6deba7fa36ad846debf209aca389e4da9f36a9382455f6"
PRIOR_WORK = ROOT / "work/dec02-spectrum/transition-glottal-waveform/frozen"
HOP, SUB, RATE = 640, 160, 32000
FADE = np.ones(SUB)
FADE[:32] = .5 - .5*np.cos(np.pi*np.arange(32)/31)
FADE[-32:] = FADE[:32][::-1]


def array_hash(x):
    return sha256(np.asarray(x, dtype="<i2").tobytes()).hexdigest()


def json_out(path, obj):
    with path.open("x") as f:
        json.dump(obj, f, indent=2, allow_nan=False)
        f.write("\n")


def production(name):
    path = PRIOR_WORK / "manifest.json"
    if file_hash(path) != PRIOR_MANIFEST:
        raise ValueError("unexpected first-glottal freeze")
    row = json.loads(path.read_bytes())["sources"][name]
    archive = PRIOR_WORK / (name + ".npz")
    if file_hash(archive) != row["file_sha256"]:
        raise ValueError("unexpected first-glottal archive")
    with np.load(archive, allow_pickle=False) as z:
        baseline = z["ordered"]
    if array_hash(baseline) != row["wave_sha256"]["ordered"]:
        raise ValueError("unexpected first-glottal baseline PCM")
    return baseline


def controls(words, rows, subs):
    order = np.arange(len(rows))
    rng = np.random.Generator(np.random.PCG64(2026120283))
    for mode in np.unique(words[rows, 0]):
        for sub in (2, 3):
            group = np.flatnonzero((words[rows, 0] == mode) & (subs == sub))
            order[group] = rng.permutation(group)
    return order


def local_samples(pulses, bands, baseline, low, index, share):
    raised = resample_poly(np.pad(pulses.astype(float), (0, 64)), 5, 2)
    component = np.convolve(raised, minimum_phase(bands))[:SUB]
    scale = np.linalg.norm(component)
    if scale == 0:
        return baseline[index], 0, True
    lower = low[index]
    mixed = (np.sqrt(share)*component*(np.linalg.norm(lower)/scale) +
             np.sqrt(1-share)*lower)
    unquantized = np.rint(baseline[index] + FADE*(mixed-lower))
    if not np.isfinite(unquantized).all():
        raise ValueError("nonfinite excitation render")
    return np.clip(unquantized,-32767,32767).astype(np.int16), int((np.abs(unquantized)>32767).sum()), False


def freeze(out):
    if file_hash(HERE / "protocol.md") != STUDY:
        raise ValueError("changed protocol")
    out.mkdir(parents=True, exist_ok=False)
    receipt = {}
    for name in SOURCES:
        words, bands, _, provenance = load_estimate(name)
        baseline = production(name)
        x, known = transition_innovation(words, np.broadcast_to(DIRECT, words.shape))
        if x.shape != (len(words),4,64) or x.dtype != np.int8 or known.dtype != bool or np.any(x[~known]):
            raise ValueError("invalid transition innovation projection")
        rows, subs = np.nonzero(np.any(known & (x!=0), axis=2) & (np.arange(4)>=2))
        if not np.all(np.isin(words[rows,0], [0x60,0x61,0x62,0x63])):
            raise ValueError("unsupported mode")
        pulses = x[rows,subs]
        shares = np.minimum(1, np.abs(pulses).sum(axis=1)/8)
        moved = controls(words, rows, subs)
        indices = rows[:,None]*HOP + subs[:,None]*SUB + np.arange(SUB)
        low = sosfiltfilt(butter(4, 4000, fs=RATE, output="sos"), baseline.astype(float))
        segments = {}
        audits = {}
        for arm, source in (("ordered",np.arange(len(rows))), ("shuffled",moved)):
            parts = np.empty((len(rows),SUB), dtype=np.int16)
            clipped = zero = 0
            for i, pos in enumerate(source):
                parts[i], rails, silent = local_samples(pulses[pos], bands[rows[i]], baseline, low,
                                                        indices[i], shares[i])
                clipped += rails
                zero += silent
            full = baseline.copy()
            full[indices] = parts
            segments[arm] = parts
            audits[arm] = dict(whole_pcm_sha256=array_hash(full), changed_samples=int(np.sum(full!=baseline)),
                               clipped_before_delivery=clipped, zero_component_windows=zero,
                               rail_samples=int((np.abs(full.astype(int))>=32767).sum()))
        path = out / (name + ".npz")
        np.savez_compressed(path, rows=rows, subs=subs, **segments)
        receipt[name] = dict(source=provenance, region_count=len(rows), signed_nonzero_samples=int(np.count_nonzero(pulses)),
                             total_unit_pulses=int(np.abs(pulses).sum()), control_rows_moved=int(np.sum(moved!=np.arange(len(rows)))),
                             control_components_changed=int(np.any(pulses[moved]!=pulses, axis=1).sum()),
                             baseline_pcm_sha256=array_hash(baseline), baseline_rail_samples=int((np.abs(baseline.astype(int))>=32767).sum()),
                             arms=audits, frozen_segment_sha256=file_hash(path))
    json_out(out / "manifest.json",dict(protocol_sha256=STUDY, generator_sha256=file_hash(Path(__file__)),
             parser_sha256=file_hash(ROOT / "scripts/evs_transition_innovation.py"), prior_manifest_sha256=PRIOR_MANIFEST,
             sources=receipt))


def score(frozen, path, pin):
    from pystoi import stoi
    if file_hash(frozen / "manifest.json") != pin or file_hash(HERE / "protocol.md") != STUDY:
        raise ValueError("freeze or registration differs")
    manifest = json.loads((frozen / "manifest.json").read_bytes())
    if manifest["protocol_sha256"] != STUDY:
        raise ValueError("freeze belongs to a different registration")
    bandpass = butter(4, (200,4000), fs=RATE, btype="bandpass", output="sos")
    results = {}
    for ordinal, name in enumerate(SOURCES):
        item = manifest["sources"][name]
        archive = frozen / (name + ".npz")
        baseline = production(name)
        if file_hash(archive) != item["frozen_segment_sha256"] or array_hash(baseline) != item["baseline_pcm_sha256"]:
            raise ValueError("frozen comparison arrays differ")
        ref = load_reference(name)
        reference = sosfiltfilt(bandpass, ref.astype(float))
        arms = {}
        with np.load(archive, allow_pickle=False) as z:
            index = z["rows"][:,None]*HOP + z["subs"][:,None]*SUB + np.arange(SUB)
            target = reference[index]
            energy = np.sum(target**2, axis=1)
            for arm in ("baseline","ordered","shuffled"):
                wav = baseline.copy()
                if arm != "baseline":
                    wav[index] = z[arm]
                    if array_hash(wav) != item["arms"][arm]["whole_pcm_sha256"]:
                        raise ValueError("restored whole PCM hash differs")
                obs = sosfiltfilt(bandpass, wav.astype(float))[index]
                loss = 10*np.log10((np.sum((obs-target)**2,axis=1)+1)/(energy+1))
                cosine = np.sum(obs*target,axis=1)/np.maximum(1e-20,np.sqrt(np.sum(obs**2,axis=1)*energy))
                np.random.seed(20261206+ordinal)
                arms[arm] = dict(median_error_db=float(np.median(loss)) if len(index) else None,
                                 median_cosine=float(np.median(cosine)) if len(index) else None,
                                 whole_waveform_estoi=float(stoi(ref.astype(float),wav.astype(float),RATE,extended=True)))
        results[name] = dict(regions=item["region_count"], arms=arms, reference_pcm_sha256=array_hash(ref))
    cohorts = {}
    for key, sources in (("A1", A1), ("Seoul", SEOUL)):
        subset = [results[k]["arms"] for k in sources if results[k]["regions"]]
        summary = {}
        for other in ("baseline", "shuffled"):
            delta = [a[other]["median_error_db"]-a["ordered"]["median_error_db"] for a in subset]
            summary[other] = dict(sources_improved=int(np.sum(np.array(delta)>0)),
                                  median_gain_db=float(np.median(delta)) if delta else None)
        delta = [results[k]["arms"]["ordered"]["whole_waveform_estoi"]-results[k]["arms"]["baseline"]["whole_waveform_estoi"] for k in sources]
        summary["median_estoi_change"] = float(np.median(delta))
        summary["passed"] = bool(subset and summary["median_estoi_change"]>=-.002 and all(
            summary[control]["sources_improved"]>=3 and summary[control]["median_gain_db"]>=.20 for control in ("baseline","shuffled")))
        cohorts[key] = summary
    json_out(path, dict(protocol_sha256=STUDY, freeze_sha256=pin, sources=results, cohorts=cohorts,
                        passed=all(c["passed"] for c in cohorts.values())))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    cmd = parser.add_subparsers(dest="action", required=True)
    gen = cmd.add_parser("freeze")
    gen.add_argument("out", type=Path)
    test = cmd.add_parser("score")
    test.add_argument("frozen", type=Path)
    test.add_argument("output", type=Path)
    test.add_argument("manifest_sha256")
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        if args.action == "freeze":
            freeze(args.out)
        else:
            score(args.frozen, args.output, args.manifest_sha256)
