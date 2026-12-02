"""After blind recognition, compare the held-out Korean texts and fixed radio passages."""
from importlib.util import module_from_spec,spec_from_file_location
from pathlib import Path
import sys

import numpy as np

HERE=Path(__file__).resolve().parent


def load(name,file):
    definition=spec_from_file_location(name,file)
    module=module_from_spec(definition)
    definition.loader.exec_module(module)
    return module


engine=load('iq_ctc_engine',HERE/'recognize.py')
lex=load('iq_matching',HERE.parent/'korean-readback/lexical.py')
metric=load('iq_korean_distance',HERE.parent/'open-korean-recognition/score.py')
ARMS=('clean','stock','baseline','waveform')


def reference_rows(name,seal):
    segments=seal['utterances']
    if name=='kss':
        refs=engine.read(engine.checked(engine.FOLDERS[name]/'references.json','86186c04d5e3580ee53d578e4ae6f5481a9c0f292af83b6fac8ff99e4a62bc72'))
    else:
        table=engine.checked(engine.FIELD/'korean-readback/dev.tsv',lex.SOURCE_TSV)
        enrolled={r['filename']:r['prompt_id'] for r in segments}
        refs={}
        for line in table.read_text().splitlines():
            row=line.split('\t')
            if len(row)>=6 and row[1] in enrolled:
                if row[1] in refs or row[0]!=enrolled[row[1]]:
                    raise ValueError('duplicate or inconsistent selected reference')
                refs[row[1]]=row[3]
    if len(refs)!=len(segments):
        raise ValueError('incomplete reference cohort')
    return [[w for s in refs[row['filename']].split() if (w:=metric.hangul(s))] for row in segments]


def authored(name,hypotheses):
    folder=engine.FOLDERS[name]
    seal=engine.read(folder/'frozen.json')
    refs=reference_rows(name,seal)
    starts=np.array([s['start_sample'] for s in seal['utterances']])
    output={}
    for arm in ARMS:
        rec=hypotheses[f'{name}-{arm}']
        if rec['wav_sha256']!=seal['files'][arm]['sha256']:
            raise ValueError('scored arm differs from independent WAV')
        assigned=lex.assigned(rec['words'],starts,seal['samples'])
        norm=[[w for s in group if (w:=metric.hangul(s))] for group in assigned]
        rotated=[]
        for shift in range(len(refs)):
            scores=[lex.compare(refs[(i+shift)%len(refs)],hyp,metric.distance) for i,hyp in enumerate(norm)]
            if shift==0:
                matched=scores
            rotated.append(lex.aggregate(scores))
        true=rotated[0]
        incorrect=rotated[1:]
        words=[t['exact_ordered_words'] for t in incorrect]
        edits=[t['edits'] for t in incorrect]
        output[arm]=dict(matched=true,unknown_symbols=rec['unknown_characters'],per_utterance=matched,
                         wrong_word_range=[min(words),max(words)],wrong_edits_range=[min(edits),max(edits)],
                         wrong_equal_or_better_words=sum(w>=true['exact_ordered_words'] for w in words),
                         wrong_equal_or_better_edits=sum(e<=true['edits'] for e in edits),
                         passed_word_transfer=true['exact_word_recall']>=.05 and true['edits']<min(edits) and true['exact_ordered_words']>max(words),
                         rotations=[dict(shift=i+1,edits=t['edits'],words=t['exact_ordered_words']) for i,t in enumerate(incorrect)])
    return output


def normalized(row):
    return [((a+b)/2,w) for a,b,raw in row['words'] if (w:=metric.hangul(raw))]


def broadcast(hypotheses):
    rows={}
    for start,wrong in ((57,95),(95,57)):
        am=normalized(hypotheses[f'am-{start}'])
        received=normalized(hypotheses[f'drm-{start}'])
        displaced=sorted(((t+9.5)%19,w) for t,w in received)
        scores={}
        for k,(ref,hyp) in dict(matched=(am,received),other_passage=(normalized(hypotheses[f'am-{wrong}']),received),
                                half_rotation=(am,displaced)).items():
            r=lex.compare([w for _,w in ref],[w for _,w in hyp],metric.distance)
            r['time_matched_distinct_words']=len({w for t,w in ref if any(w==word and abs(t-at)<=1 for at,word in hyp)})
            scores[k]=r
        m=scores['matched']
        scores['passes']=m['time_matched_distinct_words']>=2 and all(m['exact_ordered_words']>scores[k]['exact_ordered_words'] and
                  m['edits']<scores[k]['edits'] for k in ('other_passage','half_rotation'))
        rows[str(start)]=scores
    return rows


if __name__=='__main__':
    seal=engine.read(engine.WORK/'tokens.json')
    if (seal['protocol_sha256']!=engine.PROTOCOL or seal['model_sha256']!=engine.MODEL or seal['vocabulary_sha256']!=engine.VOCAB or
        seal['predictor_sha256']!=engine.digest(HERE/'recognize.py')):
        raise ValueError('inconsistent recognizer seal')
    h=seal['sources']
    r={name:authored(name,h) for name in engine.FOLDERS}
    air=broadcast(h)
    engine.save(engine.WORK/'results.json',dict(protocol_sha256=engine.PROTOCOL,model_sha256=engine.MODEL,
              token_sha256=engine.digest(engine.WORK/'tokens.json'),scorer_sha256=engine.digest(Path(__file__)),
              authored=r,radio=air,radio_verified=all(v['passes'] for v in air.values())))
