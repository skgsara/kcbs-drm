"""Check two language modes, independent Korean AM recognition and wrong clocks."""
from pathlib import Path
import re

import numpy as np
from scipy.io import wavfile
import onnxruntime as ort

from read_continuous import HERE, OUT, REG, WINDOWS, raw, strong
import score as prior
import verify as time_check


def words_from_trials(seal, directory):
    words = {}
    for name, entry in seal["files"].items():
        modes = {}
        for lang, trial in entry["trials"].items():
            path = raw.checked(directory/trial["file"], trial["sha256"])
            timed = prior.clean_seconds(raw.timed_words(prior.read_raw(path)), entry["seconds"])
            independent = time_check.parsed(path, entry["seconds"])
            if timed != independent:
                raise ValueError("Timed word parsers disagree")
            modes[lang] = timed
        words[name] = modes
    return words


def independent_am(seal):
    study = HERE.parents[2]
    ctc = prior.module("independent_korean_ctc", study/"korean-ctc/recognize.py")
    vosk = prior.module("independent_korean_vosk", study/"open-korean-recognition/recognize.py")
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = opts.inter_op_num_threads = 1
    session = ort.InferenceSession(str(raw.checked(ctc.WORK/"model.onnx", ctc.MODEL)), opts, providers=["CPUExecutionProvider"])
    vocab = {i: k for k, i in strong.read(raw.checked(ctc.WORK/"vocab.json", ctc.VOCAB)).items()}
    model_dir = raw.FIELD/"open-speech/vosk-model-small-ko-0.22"
    vosk.model_check(model_dir)
    vosk.SetLogLevel(-1)
    model = vosk.Model(str(model_dir))
    result = {}
    for a,b in WINDOWS:
        key = f"am-{a}"
        sr, pcm = wavfile.read(raw.checked(OUT/"am"/(key+".wav"), seal["files"][key]["wav_sha256"]))
        if sr!=16000 or len(pcm)!=sr*(b-a):
            raise ValueError("Wrong independent AM clock")
        wave = pcm.astype(float)/32768
        methods = {"ctc": ctc.recognize(session,vocab,wave,sr)["words"], "vosk": vosk.recognize(model,wave,sr)}
        result[a] = {k:[(w,(start+end)/2) for start,end,w in tokens
                        if re.fullmatch("[가-힣]+",w) and 0<=(start+end)/2<b-a] for k,tokens in methods.items()}
    return result, {"ctc":ctc.MODEL, "vosk":vosk.ZIP_SHA}


def summarize(words):
    return dict(occurrences=len(words), distinct_multisyllabic=len({w for w,_ in words if len(w)>=2}))


def check():
    drm_file, am_file = OUT/"drm/hypotheses.json", OUT/"am/hypotheses.json"
    drm, am = strong.read(drm_file), strong.read(am_file)
    if (am["sealed_drm_hypotheses"]!=raw.digest(drm_file) or am["protocol"]!=REG or drm["protocol"]!=REG
        or drm["model"]!=strong.MODEL or am["model"]!=strong.MODEL):
        raise ValueError("Changed prior radio recognition")
    dw, aw = words_from_trials(drm,drm_file.parent), words_from_trials(am,am_file.parent)
    independent, models = independent_am(am)
    control = prior.read_raw(raw.checked(strong.OUT/"hypotheses.json","f36b1bf696056afac0d990b5193f32aadb5a5862600c7400b0f789c649a2d7e8"))
    positive = {}
    for lang, rec in control["files"]["control-stock"].items():
        tokens = raw.timed_words(prior.read_raw(raw.checked(strong.OUT/rec["file"],rec["sha256"])))
        positive[lang] = any(w=="퍼센트가" for w,_ in tokens)
    if not all(positive.values()):
        raise ValueError("Failed stock control")
    rng = np.random.default_rng(20261202)
    panels, durations = {}, {}
    observed_all, reverse_all, wrong_all = [], [], [[] for _ in range(199)]
    for a,b in WINDOWS:
        seconds=b-a
        d=dw[f"drm-{a}"]; reverse=dw[f"drm-{a}-reverse"]; ref=aw[f"am-{a}"]
        votes=independent[a]["ctc"]+independent[a]["vosk"]
        def joint(hyp):
            return [(w,t) for w,t in prior.common(ref["ko"],ref["auto"],hyp["ko"],hyp["auto"],votes) if len(w)>=2]
        true = joint(d)
        rev = joint(reverse)
        observed_all.extend(true)
        reverse_all.extend(rev)
        simple = {k:prior.common(ref[k],d[k]) for k in ("ko","auto")}
        new = lambda t: 38<=a+t<51 or 54<=a+t<57 or 76<=a+t<95
        agreements = {m:summarize(prior.common(ref["ko"],w)) for m,w in independent[a].items()}
        panels[str(a)] = dict(seconds=seconds, drm_auto_language=drm["files"][f"drm-{a}"]["trials"]["auto"]["language"],
            am_auto_language=am["files"][f"am-{a}"]["trials"]["auto"]["language"],
            am_words={k:len(w) for k,w in ref.items()}, drm_words={k:len(w) for k,w in d.items()},
            matched={k:summarize(w) for k,w in simple.items()}, new_35s_matches={k:summarize([(x,t) for x,t in w if new(t)]) for k,w in simple.items()},
            independent_am_agreement=agreements, strict_candidates=true, reversed=summarize(rev))
        shifts=rng.uniform(2,seconds-2,199)
        durations[str(a)]=list(map(float,shifts))
        scores=[]
        for i,offset in enumerate(shifts):
            displaced={k:[(w,(t+offset)%seconds) for w,t in items] for k,items in d.items()}
            wrong=joint(displaced); wrong_all[i].extend(wrong)
            scores.append(summarize(wrong)["distinct_multisyllabic"])
        panels[str(a)]["maximum_panel_rotated"]=max(scores)
    count=lambda w:summarize(w)["distinct_multisyllabic"]
    best_wrong=max(map(count,wrong_all))
    strong.save(OUT/"results.json",dict(protocol=REG, drm_hypotheses=raw.digest(drm_file), am_hypotheses=raw.digest(am_file),
                independent_am=models, total_seconds=79, outside_prior_primary_seconds=35,
                known_stock_control=positive, counts=panels, strict_distinct=count(observed_all),
                reversed_distinct=count(reverse_all), maximum_199_displaced_distinct=best_wrong,
                number_of_displacements_with_at_least_observed=sum(count(row)>=count(observed_all) for row in wrong_all),
                exceeds_all_controls=count(observed_all)>max(best_wrong,count(reverse_all)), verifier=raw.digest(Path(__file__))))


if __name__ == "__main__":
    check()
