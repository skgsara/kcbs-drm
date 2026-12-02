"""Open the independent references after both prospective treatment seals exist."""
from pathlib import Path
import sys
from unittest.mock import patch

import numpy as np

from recognize import ACOUSTICS, CORPORA, HERE, OUT, REG, SEALS, WINDOWS, WORK, prior, raw, strong
from baseline import PIN as BASELINE_PROTOCOL
from audit_words import corroborated, displaced, time_streams
from verify_continuous import independent_am

AM_SEAL = '1754a54f0f390240c6d33e1988d10ffea19c23b497a08e706a2532f8676a161c'
METHODS = ('ctc','vosk')
NEW = ((38,51),(54,57),(76,95))


def decode_row(wordtimes, seconds, normalize):
    out = {}
    for method, tokens in wordtimes['tokens'].items():
        seq = []
        for start, stop, token in tokens:
            word = normalize(token)
            t = (start+stop)/2
            if len(word)>=2 and 0<=t<seconds:
                seq.append((word,t))
        out[method] = seq
    return out


def count(items):
    return dict(occurrences=len(items),distinct=len({w for w,_ in items}))


def positives(treatment, corpus):
    results = {}
    for name,(folder,pin) in CORPORA.items():
        index = strong.read(raw.checked(raw.FIELD/folder/'frozen.json',pin))
        reference = corpus.reference_rows(name,index)
        records = treatment['positive_controls'][name]
        if records['stock_waveform']!=index['files']['stock']['sha256']:
            raise ValueError('Wrong stock cohort')
        rows = records['utterances']
        refs, observations, shared = [], [], []
        per_clip = {}
        for i, row in rows.items():
            reference_words = [w for w in reference[int(i)] if len(w)>=2]
            tokens = decode_row(row,row['samples']/16000,corpus.metric.hangul)
            agreement = set(w for w,_ in corroborated(tokens['ctc'],tokens['vosk'])) & set(reference_words)
            refs.append(reference_words)
            observations.append({m:[w for w,t in tokens[m]] for m in METHODS})
            shared.append(agreement)
            per_clip[i] = dict(reference_words=len(reference_words),shared_with_text=len(agreement),
                               contains_known_stock_word={m:'퍼센트가' in observations[-1][m] for m in METHODS})
        recovery = {}
        for m in METHODS:
            counts = [sum(corpus.lex.compare(refs[(i+k)%len(refs)],hyp[m],corpus.metric.distance)['exact_ordered_words']
                          for i,hyp in enumerate(observations)) for k in range(len(refs))]
            recovery[m] = dict(matched=counts[0],maximum_wrong=max(counts[1:]))
        results[name] = dict(utterances=per_clip,reference_words=sum(map(len,refs)),
                            distinct_agreed_by_both_and_text=len(set().union(*shared)),ordered_matches=recovery)
    return results


def run():
    raw.checked(HERE/'protocol.md',REG)
    docs, digests = {}, {}
    for name, (_,source) in SEALS.items():
        path = WORK/f'{name}-hypotheses.json'
        digests[name] = raw.digest(path)
        docs[name] = strong.read(path)
        if docs[name]['protocol']!=REG or docs[name]['source_manifest']!=source or docs[name]['code']!=raw.digest(HERE/'recognize.py'):
            raise ValueError('Unregistered treatment or recognition')
    if docs['selected']['previous_treatment']!=digests['voiced'] or docs['voiced']['models']!=docs['selected']['models']:
        raise ValueError('Treatment chronology or models changed')
    baseline_path = WORK/'baseline-hypotheses.json'
    baseline = strong.read(baseline_path)
    if (baseline['protocol']!=BASELINE_PROTOCOL or baseline['source']!=strong.SOURCE or
            baseline['models']!=docs['voiced']['models'] or baseline['code']!=raw.digest(HERE/'baseline.py')):
        raise ValueError('Previous-waveform control changed')
    # The archived corpus scorer imports its adjacent Vosk receiver as `recognize`.
    vosk_commands = prior.module('stock_vosk_commands', ACOUSTICS/'open-korean-recognition/recognize.py')
    with patch.dict(sys.modules, {'recognize':vosk_commands}):
        corpus = prior.module('registered_authored_references', ACOUSTICS/'korean-ctc/score.py')
    controls = positives(docs['voiced'],corpus)
    reference = strong.read(raw.checked(OUT/'am/hypotheses.json',AM_SEAL))
    secondary, pins = independent_am(reference)
    if pins['ctc']!=docs['voiced']['models']['ctc'] or pins['vosk']!=docs['voiced']['models']['vosk']:
        raise ValueError('Wrong control models')
    validated, baseline_counts, baseline_strict = {}, {}, set()
    reference_scores = {'matched':{key:set() for key in (*METHODS,'both','either')},
                        'shifted':[{key:set() for key in (*METHODS,'both','either')} for _ in range(199)]}
    rng = np.random.default_rng(20261204)
    clocks = {a:rng.uniform(2,b-a-2,199) for a,b in WINDOWS}
    for name,doc in docs.items():
        summary = {}
        nuls = [set() for _ in range(199)]
        real, wrong, new = set(), set(), set()
        for a,b in WINDOWS:
            label = str(a)
            ref = time_streams(reference,OUT/'am',f'am-{a}')
            witness = secondary[a]['ctc']+secondary[a]['vosk']
            def compare(hyp):
                simple={m:corroborated(ref['ko'],hyp[m]) for m in METHODS}
                single={m:corroborated(ref['ko'],ref['auto'],hyp[m],witness) for m in METHODS}
                strict=corroborated(ref['ko'],ref['auto'],hyp['ctc'],hyp['vosk'],witness)
                return simple,single,strict
            if name=='voiced':
                old = decode_row(baseline['panels'][label],b-a,corpus.metric.hangul)
                simple,single,strict = compare(old)
                baseline_counts[label] = dict(am_whisper_matches={m:count(v) for m,v in simple.items()},
                        am_corroborated_matches={m:count(v) for m,v in single.items()},strict=count(strict))
                baseline_strict.update(w for w,t in strict)
            panel = {}
            for arm, file in doc['arms'].items():
                row = file['panels'][label]
                if row['samples'] != (b-a)*16000:
                    raise ValueError('Unexpected receiver interval')
                hyp = decode_row(row,b-a,corpus.metric.hangul)
                simple,single,strict = compare(hyp)
                added = lambda v:[(w,t) for w,t in v if any(lo<=a+t<hi for lo,hi in NEW)]
                panel[arm] = dict(receiver_words={m:count(v) for m,v in hyp.items()},
                            am_whisper_matches={m:count(v) for m,v in simple.items()},
                            matched_outside_previous_44s={m:count(added(v)) for m,v in simple.items()},
                            am_corroborated_matches={m:count(v) for m,v in single.items()},
                            strict=count(strict),strict_outside_previous_44s=count(added(strict)))
                if arm=='received':
                    real.update(w for w,t in strict)
                    new.update(w for w,t in added(strict))
                    for i, offset in enumerate(clocks[a]):
                        shifted = {m:displaced(v,b-a,offset) for m,v in hyp.items()}
                        nuls[i].update(w for w,t in compare(shifted)[2])
                elif arm=='rotated':
                    wrong.update(w for w,t in strict)
                else:
                    raise ValueError('Unexpected synthesis arm')
            if name=='voiced':
                def am_control(hyp):
                    return {m:corroborated(ref['ko'],ref['auto'],*v) for m,v in {
                        'ctc':[hyp['ctc']], 'vosk':[hyp['vosk']], 'both':[hyp['ctc'],hyp['vosk']],
                        'either':[hyp['ctc']+hyp['vosk']]}.items()}
                for m,v in am_control(secondary[a]).items():
                    reference_scores['matched'][m].update(w for w,t in v)
                for i,offset in enumerate(clocks[a]):
                    shifted={m:displaced(v,b-a,offset) for m,v in secondary[a].items()}
                    for m,v in am_control(shifted).items():
                        reference_scores['shifted'][i][m].update(w for w,t in v)
            summary[label] = panel
        maximum=max(map(len,nuls))
        separated=len(real)>max(maximum,len(wrong))
        verified=sorted(real-set.union(wrong,*nuls)) if separated else []
        validated[name]=dict(panels=summary,distinct_strict=len(real),distinct_strict_new_35=len(new),
                        rotated_pitch_distinct=len(wrong),maximum_199_wrong_clocks=maximum,
                        wrong_clocks_at_or_above_observed=sum(len(v)>=len(real) for v in nuls),verified_words=verified,
                        verified_words_absent_from_previous_waveform=sorted(set(verified)-baseline_strict))
    am_controls={m:dict(matched=len(v),maximum_199_displaced=max(len(row[m]) for row in reference_scores['shifted']))
                 for m,v in reference_scores['matched'].items()}
    strong.save(WORK/'results.json',dict(protocol=REG,code=raw.digest(Path(__file__)),hypotheses=digests,
                  am_hypotheses=AM_SEAL,total_seconds=79,new_seconds=35,earlier_seconds=44,
                  stock_controls=controls,am_controls=am_controls,treatments=validated,
                  previous_waveform=dict(hypotheses=raw.digest(baseline_path),protocol=BASELINE_PROTOCOL,
                                         matched=baseline_counts,distinct_strict=len(baseline_strict))))


if __name__=='__main__':
    run()
