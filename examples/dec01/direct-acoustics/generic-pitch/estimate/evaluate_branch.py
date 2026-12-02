"""Compare the acoustic branch estimator with stock traces and independent waveform periodicity."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from threadpoolctl import threadpool_limits

from select_branch import best_choices, prepare, ROOT

HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("physical_generic_pitch",HERE.parent/"evaluate.py")
physical=importlib.util.module_from_spec(spec)
spec.loader.exec_module(physical)
reference=physical.reference
digest=physical.fingerprint


def fingerprint(a, dtype):
    return hashlib.sha256(np.ascontiguousarray(a,dtype=dtype).tobytes()).hexdigest()


def predict(bitstream, ordinal):
    words,mask=physical.read_words(bitstream)
    evidence=prepare(words,mask)
    rows=np.flatnonzero(evidence.ambiguous)
    ordered=best_choices(evidence)
    controls=np.stack([best_choices(evidence,[20261224,ordinal,i])[rows] for i in range(31)])
    if not len(rows) or min(ordered[rows].min(),controls.min())<0:
        raise ValueError("unsupported or absent ambiguous A1 words")
    return rows,evidence.pairs[rows],ordered[rows],controls,len(words),int(evidence.generic.sum())


def score(choice,pairs,actual,stock,yin):
    estimated=pairs[np.arange(len(choice)),choice]
    return dict(extended_choices=int((choice==0).sum()), restrained_choices=int((choice==1).sum()),
                exact_branch_accuracy=float(np.mean(choice==actual)),
                stock=reference.scores(estimated,stock),yin=reference.scores(estimated,yin))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--a1",type=Path,default=ROOT/"work/dec01-iq/issue4-acelp/run1")
    p.add_argument("--output",type=Path,default=HERE/"receipt.json")
    args=p.parse_args()
    refs=HERE.parents[1]/"issue4-acelp/result.json"
    sources=json.loads(refs.read_text())["sources"]
    results=[]
    with TemporaryDirectory() as tmp,threadpool_limits(limits=1):
        temp=Path(tmp)
        probe=reference.parent.stock_probe(temp)
        for ordinal,source in enumerate(sources):
            home=args.a1/source["name"]
            stream,pcm=home/"speech.192",home/"clean.pcm"
            if digest(stream)!=source["stream_sha256"] or digest(pcm)!=source["clean_sha256"]:
                raise ValueError("development source provenance mismatch")
            rows,pairs,ordered,shuffles,n,supported=predict(stream,ordinal)
            # All decisions are fixed before either source of validation labels is inspected.
            truth=reference.ground_truth(rows,stream,pcm,probe,temp)
            stock,yin=truth["stock"][:,2:],truth["yin"][:,2:]
            matches=(pairs==stock[:,None,:]).all(axis=-1)
            if not (matches.sum(axis=1)==1).all():
                raise ValueError("ambiguous word does not have one stock-matching joint pair")
            actual=matches.argmax(axis=1)
            if not np.array_equal(actual, np.floor(truth["stock"][:,1])>=50):
                raise ValueError("stock selection violates sf1 branch threshold")
            restrained=np.ones(len(rows),np.int8)
            outcomes={key:score(c,pairs,actual,stock,yin) for key,c in
                      (("ordered",ordered),("always_restrained",restrained))}
            controls=[score(c,pairs,actual,stock,yin) for c in shuffles]
            outcomes["shuffled"]={
                "mean_extended_choices":float(np.mean([a["extended_choices"] for a in controls])),
                "exact_branch_accuracy":float(np.mean([a["exact_branch_accuracy"] for a in controls])),
                **{target:{m:float(np.mean([a[target][m] for a in controls])) for m in
                           ("within_one_semitone","median_absolute_semitones")} for target in ("stock","yin")}}
            confusion=np.zeros((2,2),int)
            np.add.at(confusion,(actual,ordered),1)
            results.append(dict(source=source["name"],stream_sha256=digest(stream),stock_pcm_sha256=digest(pcm),
                                total_words=n, generic_words_with_late_evidence=supported,ambiguous_words=len(rows),
                                distinct_subframes=int((pairs[:,0]!=pairs[:,1]).sum()),
                                stock_subframes=stock.size,yin_periodic_subframes=int(np.isfinite(yin).sum()),
                                ordered_confusion_actual_rows_estimated_columns=confusion.tolist(),
                                stock_extended_words=int((actual==0).sum()),stock_restrained_words=int((actual==1).sum()),
                                ambiguous_frame_sha256=fingerprint(rows,"<i8"),ordered_choice_sha256=fingerprint(ordered,"i1"),
                                shuffled_choice_sha256=fingerprint(shuffles,"i1"),outcomes=outcomes,
                                shuffled_accuracy_draws=[a["exact_branch_accuracy"] for a in controls]))
            print(source["name"],len(rows),outcomes["ordered"]["exact_branch_accuracy"],flush=True)
    means={}
    gains={}
    for label,path in (("exact_branch_accuracy",("exact_branch_accuracy",)),
                       ("stock_within_one_semitone",("stock","within_one_semitone")),
                       ("yin_within_one_semitone",("yin","within_one_semitone"))):
        matrix=[]
        for r in results:
            values=[]
            for arm in ("ordered","always_restrained","shuffled"):
                v=r["outcomes"][arm]
                for field in path:
                    v=v[field]
                values.append(v)
            matrix.append(values)
        matrix=np.array(matrix)
        means[label]=dict(zip(("ordered","always_restrained","shuffled"),matrix.mean(axis=0).tolist(),strict=True))
        gains[label]=dict(over_restrained=float(np.mean(matrix[:,0]-matrix[:,1])),
                          over_shuffle=float(np.mean(matrix[:,0]-matrix[:,2])),
                          positive_over_both_on_all_sources=bool(np.all(matrix[:,:1]>matrix[:,1:])))
    branch=gains["exact_branch_accuracy"]
    yin=gains["yin_within_one_semitone"]
    passes=(branch["over_restrained"]>=.02 and branch["over_shuffle"]>=.01 and
            branch["positive_over_both_on_all_sources"] and min(yin["over_restrained"],yin["over_shuffle"])>0)
    files=[Path(__file__),HERE/"select_branch.py",HERE/"protocol.md",HERE.parent/"evaluate.py",
           HERE.parents[1]/"voiced-pitch/trajectory/evaluate.py",HERE.parents[1]/"voiced-pitch/check.py",
           ROOT/"scripts/evs_generic_pitch.py",ROOT/"scripts/evs_pitch_trajectory.py",
           ROOT/"scripts/evs_voiced_pitch_bounds.py",ROOT/"scripts/evs_direct_subframe_pitch.py",refs]
    result=dict(measurement="Acoustic branch estimates restricted to words with two distinct late GENERIC pairs",
                folds=results,unweighted_source_means=means,paired_gains=gains,material_improvement=bool(passes),
                hashes={str(f.relative_to(ROOT)):digest(f) for f in files})
    args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
