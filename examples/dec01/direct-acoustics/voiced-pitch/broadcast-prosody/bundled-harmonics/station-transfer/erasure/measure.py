"""Compare two fixed station receivers against matched continuous stock loss curves."""
import argparse
from pathlib import Path
import sys

import numpy as np
from scipy.io import wavfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from freeze_transfer import STATION, checked, digest, load, native, output, rawhash, read
from freeze_station import adjusted, native as graph_native

CAL=HERE.parents[4]/"headroom-erasure"
erasure=load("same_stock_erasure",CAL/"run.py")
CURVES="74042bf5e3b699a1cf9884b0d5c7a5ec378aa8e349a80f49d67e0e7549c12a2f"
RESULT_PINS={
    "graph":"f83eea0b41bd847a79d7c04c30405bdf1dd9b7b50bec7ef13da067920a6ac13b",
    "bundled":"bab0507bd38b866483b7664c54128c9df92a5ef39a3b23ecec28e4e862769279",
}
CANDIDATES=("graph","bundled")


def score_curve(curve,individual,measured):
    equivalent=erasure.equivalent(curve,measured)
    draws=individual["25"]
    return dict(estoi=measured,equivalent_percent=equivalent["percent"],bracket=equivalent["bracket"],
                at_mean_25=bool(measured>=curve[1]),at_median_25=bool(measured>=np.median(draws)),
                at_all_25=bool(measured>=max(draws)),at_060=bool(measured>=.60))


def stats(rows):
    values=[r["equivalent_percent"] for r in rows]
    finite=[v for v in values if v is not None]
    center=float(np.median([np.inf if v is None else v for v in values]))
    return dict(count=len(rows),median_estoi=float(np.median([r["estoi"] for r in rows])),
                median_equivalent_percent=center if np.isfinite(center) else None,
                finite_percent_range=[min(finite),max(finite)] if finite else [],
                censored_above_75=len(rows)-len(finite),above_25_to_50=sum(25<v<=50 for v in finite),
                above_50_to_75=sum(50<v<=75 for v in finite),
                **{k:sum(r[k] for r in rows) for k in ("at_mean_25","at_median_25","at_all_25","at_060")})


def paired(group,baseline,candidate):
    left=[v[baseline] for v in group]
    right=[v[candidate] for v in group]
    gains=[r["estoi"]-l["estoi"] for l,r in zip(left,right)]
    admissible=[]
    exact=[]
    for l,r in zip(left,right):
        a,b=l["equivalent_percent"],r["equivalent_percent"]
        if a is None and b is None:
            limits=(-np.inf,np.inf)
        elif a is None:
            limits=(75.-b,np.inf)
        elif b is None:
            limits=(-np.inf,a-75.)
        else:
            limits=(a-b,a-b)
            exact.append(a-b)
        admissible.append(limits)
    bounds=np.median(admissible,axis=0)
    return dict(complete_count=len(group),improved_estoi=sum(g>0 for g in gains),
                median_estoi_gain=float(np.median(gains)),
                both_uncensored=len(exact),both_uncensored_median_erasure_reduction_points=float(np.median(exact)),
                all_readings_median_erasure_reduction_bounds_points=[float(v) if np.isfinite(v) else None for v in bounds])


def main(dest):
    curves=read(CAL/"results.json",CURVES)
    checked(CAL/"run.py",curves["scorer_sha256"])
    checked(CAL/"protocol.md",curves["protocol_sha256"])
    checked(CAL/"decodes.json",curves["decoder_manifest_sha256"])
    repeat=read(CAL/"repeat.json")
    if repeat["repeated_result_sha256"]!=CURVES or not repeat["primary_numerical_results_identical"]:
        raise ValueError("Different independent stock calibration")
    source={k:read(p/"results.json",RESULT_PINS[k]) for k,p in (("graph",STATION),("bundled",HERE.parent))}
    cases={}
    for name,count in (("kss",32),("fleurs",24)):
        stream,pcm,manifest=erasure.paths(name)
        labels=read(manifest)
        raw=np.memmap(pcm,'<i2','r')
        stock=labels["files"]["stock"]
        wav=checked(manifest.parent/stock["path"],stock["sha256"])
        rate,reference=wavfile.read(wav,mmap=True)
        if rate!=erasure.RATE or len(raw)!=labels["samples"] or not np.array_equal(raw,reference):
            raise ValueError(f"Stock raw and WAV PCM differ on {name}")
        queries={}
        for receiver in CANDIDATES:
            if receiver=="graph":
                x,active,pitch,base=graph_native(name)
                expected=read(STATION/"held.json",source[receiver]["forecasts"])["files"][name]
            else:
                x,active,pitch,base,_=native(name)
                expected=read(HERE.parent/"forecasts.json",source[receiver]["forecasts"])["native_sources"][name]
            if source[receiver]["cohorts"][name]["cohort_sha256"]!=digest(manifest):
                raise ValueError(f"{receiver} training/reading manifest changed at {name}")
            y,_=adjusted(x,active,pitch,base,"received")
            if rawhash(y)!=expected["arms"]["received"]["pcm"]:
                raise ValueError(f"Different signed {receiver}/{name} PCM")
            if len(raw)!=len(base) or len(raw)!=len(y):
                raise ValueError("Length mismatch")
            queries[receiver+"_pitch"]=base
            queries[receiver]=y
        caseset=curves["cohorts"][name]
        utterances=labels["utterances"]
        keys=[s["filename"] for s in utterances]
        if (len(set(keys))!=count or set(keys)!=(set(caseset)-{"full_programme"}) or
            any(set(keys)!=set(source[k]["cohorts"][name]["estoi"]) for k in CANDIDATES)):
            raise ValueError("Mismatched reading identities")
        rows={}
        deviations={k:0. for k in queries}
        # Match the erasure study's raw PCM scale and per-utterance RNG reseeding.
        for i,u in enumerate([*utterances,dict(filename="full_programme",start_sample=0,end_sample=len(raw))]):
            key=u["filename"]
            lo,hi=u["start_sample"],u["end_sample"]
            known=caseset[key]
            if known["sample_range"]!=[lo,hi]:
                raise ValueError("Different raw PCM crop")
            curve=np.array([np.mean(known["curve_seed_scores"][str(p)]) for p in erasure.PERCENTS])
            np.testing.assert_array_equal(curve,known["curve_mean"])
            rows[key]={}
            for label,signal in queries.items():
                seed=erasure.SEEDS[0] if key=="full_programme" else 20261202+i
                val=erasure.quality(raw[lo:hi],signal[lo:hi],seed)
                if key!="full_programme":
                    receiver=label.split("_")[0]
                    role="baseline" if label.endswith("_pitch") else "received"
                    prior=source[receiver]["cohorts"][name]["estoi"][key][role]
                    deviations[label]=max(deviations[label],abs(val-prior))
                rows[key][label]=score_curve(curve,known["curve_seed_scores"],val)
        group=[rows[k] for k in keys]
        cases[name]=dict(utterances=count,reference_raw=digest(pcm),reference_wav=digest(wav),clean_stream=digest(stream),
            reading_manifest=digest(manifest),maximum_estoi_difference_from_station_score_receipts=deviations,
            samples_checked=len(raw),rates=list(erasure.PERCENTS),uncensored_median_per_reader=True,
            summary={k:stats([row[k] for row in group]) for k in queries},
            paired={k:paired(group,k+"_pitch",k) for k in CANDIDATES},
            graph_minus_bundled=paired(group,"bundled","graph"),readings=rows)
        print("checked",name,flush=True)
    keys=("graph","bundled")
    totals={k:dict(readings=sum(v["utterances"] for v in cases.values()),
                   at_mean_25=sum(v["summary"][k]["at_mean_25"] for v in cases.values()),
                   at_060=sum(v["summary"][k]["at_060"] for v in cases.values())) for k in keys}
    output(dest,dict(code=digest(Path(__file__)),curve_report=CURVES,curve_repeat=digest(CAL/"repeat.json"),
         curve_scorer=curves["scorer_sha256"],station_score_reports=RESULT_PINS,
         score_units="raw PCM16 per-reading extended STOI, stock mean of three continuous IID decodes",
         censored_rule="null percent with bracket [75,null] means below the 75% erasure control; never extrapolate",
         paired_reduction_rule="baseline minus corrected; positive means less equivalent erasure",
         scores_recomputed_using_stock_calibration_method=True,roadmap_counts=totals,cohorts=cases))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    main(parser.parse_args().output)
