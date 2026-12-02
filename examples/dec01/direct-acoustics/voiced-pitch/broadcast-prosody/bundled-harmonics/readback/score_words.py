"""Check sealed receiver words against independent reference clocks and listeners."""
import sys
from unittest.mock import patch

import numpy as np

from decode import AC, HERE, WINDOWS, models, raw, strong
from compare import AM_SEAL, METHODS, OUT, count, decode_row, positives, prior
from audit_words import all_pairs, corroborated, displaced, time_streams
from verify_continuous import independent_am


INTERVALS = ((6,12),(38,51),(54,57),(57,76),(76,95),(95,114))


def metrics(ref, secondary, hyp):
    witness = secondary["ctc"] + secondary["vosk"]
    return {
        "am_reference": corroborated(ref["ko"],ref["auto"],witness),
        "am_reference_both": corroborated(ref["ko"],ref["auto"],secondary["ctc"],secondary["vosk"]),
        "iq_reader_overlap": corroborated(hyp["ctc"],hyp["vosk"]),
        "strict": corroborated(ref["ko"],ref["auto"],witness,hyp["ctc"],hyp["vosk"]),
        **{m+"_words":hyp[m] for m in METHODS},
        **{m+"_with_am":corroborated(ref["ko"],hyp[m]) for m in METHODS},
        **{m+"_with_corroborated_am":corroborated(ref["ko"],ref["auto"],witness,hyp[m]) for m in METHODS},
    }


def summarize(streams):
    return {k:count(v) for k,v in streams.items()}


def confirm_sidebands(candidates):
    if not candidates:
        return {}
    listen = prior.module('bundled_independent_sidebands', AC/'simulcast-validation/sideband-reference/listening/compare.py')
    branches = listen.sidebands()
    recognize,_ = models()
    output = {}
    for a,b in WINDOWS:
        window = [(w,t) for w,t in candidates if a<=t<b]
        if not window:
            continue
        results = {}
        for arm in ["lower","upper"]:
            segment = listen.aligned(branches[arm],a,(b-a)*32000)
            words = recognize(segment)["tokens"]
            streams = [[(w,t) for s,e,w in seq if 0<=(t:=(s+e)/2)<b-a] for seq in words.values()]
            results[arm] = [(w,a+t) for w,t in corroborated([(w,t-a) for w,t in window], *streams)]
        output[a] = results
    return output


def main():
    data = strong.read(HERE/"hypotheses.json")
    raw.checked(HERE/"protocol.md",data["protocol"])
    raw.checked(HERE/"decode.py",data["code"])
    raw.checked(HERE.parent/"isolated.json",data["normal_command"])
    forecasts = strong.read(raw.checked(HERE.parent/"forecasts.json",data["manifest"]))
    manifest = forecasts["sources"]["nov28"]
    expected = {k:v["sha256"] for k,v in manifest["arms"].items()}
    expected.update(noise=expected["received"], bare=manifest["baseline"]["sha256"])
    if expected != {k:v["waveform"] for k,v in data["arms"].items()}:
        raise ValueError("Waveform seal changed")
    refseal = strong.read(raw.checked(OUT/"am/hypotheses.json",AM_SEAL))
    secondary,pins = independent_am(refseal)
    if any(data["models"][k] != v for k,v in pins.items()):
        raise ValueError("Changed recognition models")
    vosk = prior.module("bundled_decoded_stock",AC/"open-korean-recognition/recognize.py")
    with patch.dict(sys.modules, {"recognize":vosk}):
        corp = prior.module("bundled_stock_text",AC/"korean-ctc/score.py")
    stock = positives(data,corp)
    rng = np.random.default_rng(20261204)
    shifts = {a:rng.uniform(2,b-a-2,199) for a,b in WINDOWS}
    controls = [set() for _ in range(199)]
    null_am = [set() for _ in range(199)]
    arms = {}
    broad_hits = {}
    for arm, row in data["arms"].items():
        aggregate = {}
        for a,b in WINDOWS:
            ref = time_streams(refseal,OUT/"am",f"am-{a}")
            entry = row["panels"][str(a)]
            if entry["samples"] != (b-a)*16000:
                raise ValueError("Changed receiver interval clock")
            hyp = decode_row(entry,b-a,corp.metric.hangul)
            report = metrics(ref,secondary[a],hyp)
            for method in METHODS:
                mono = []
                for begin,end,text in entry["tokens"][method]:
                    token = corp.metric.hangul(text)
                    t = (begin+end)/2
                    if len(token)==1 and 0<=t<b-a:
                        mono.append((token,t))
                report[method+"_monosyllables"] = mono
                report[method+"_monosyllabic_am_pairs"] = all_pairs(ref["ko"],mono)
            for k,seq in report.items():
                aggregate.setdefault(k,[]).extend((w,float(a+t)) for w,t in seq)
            if arm != "received":
                continue
            for i, shift in enumerate(shifts[a]):
                joint = {k:displaced(v,b-a,shift) for k,v in hyp.items()}
                moved_am = {k:displaced(v,b-a,shift) for k,v in secondary[a].items()}
                votes = secondary[a]["ctc"] + secondary[a]["vosk"]
                controls[i].update(w for w,_ in corroborated(ref["ko"],ref["auto"],votes,joint["ctc"],joint["vosk"]))
                null_am[i].update(w for w,_ in corroborated(ref["ko"],ref["auto"],moved_am["ctc"]+moved_am["vosk"]))
        intervals = {}
        for a,b in INTERVALS:
            intervals[f"{a}-{b}"] = summarize({k:[(w,t) for w,t in v if a<=t<b] for k,v in aggregate.items()})
        arms[arm] = dict(total=summarize(aggregate), intervals=intervals,
                         same_time={k:v for k,v in aggregate.items() if k in {
                             'strict','iq_reader_overlap','ctc_with_am','vosk_with_am',
                             'ctc_with_corroborated_am','vosk_with_corroborated_am'}})
        broad_hits[arm] = aggregate["strict"]
    distinct = lambda words:{w for w,t in words}
    observed = distinct(broad_hits["received"])
    controls.extend(distinct(broad_hits[k]) for k in ("rotated","noise","bare"))
    maximum = max(len(x) for x in controls)
    candidates = observed-set.union(*controls) if len(observed)>maximum else set()
    sides = confirm_sidebands([(w,t) for w,t in broad_hits["received"] if w in candidates])
    verified = sorted({w for row in sides.values() for w,t in row["lower"] if (w,t) in row["upper"]})
    strong.save(HERE/"results.json", dict(protocol=data["protocol"], hypotheses=raw.digest(HERE/"hypotheses.json"),
                verifier=raw.digest(HERE/"score_words.py"), am_hypotheses=AM_SEAL, models=data["models"],
                recognized_seconds=sum(b-a for a,b in WINDOWS), arm_counts=arms,
                maximum_199_displaced=max(len(x) for x in controls[:199]),
                displacements_at_or_above=sum(len(x)>=len(observed) for x in controls[:199]),
                am_maximum_199_displaced=len(max(null_am,key=len)), stock_controls=stock,
                candidates_before_sideband_confirmation=sorted(candidates), sideband_checks=sides, verified=verified))


if __name__ == "__main__":
    main()
