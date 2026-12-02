"""Recognize each full Korean read-speech track blind, then score the sealed hypotheses."""
import argparse
from bisect import bisect_right
from decimal import Decimal
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
import multiprocessing
from pathlib import Path
import sys

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
OLD = HERE.parent/'open-korean-recognition'
sys.path.insert(0,str(OLD))
from recognize import ROOT, ZIP_SHA, Model, SetLogLevel, digest, model_check, recognize

PROTOCOL = 'fd3009d187cafa3aa25e2dd9d806afd7857f1f93194fc9404ad264b520d57fa7'
RECOGNIZER = 'f03e2a8166953c25ba274ce6481a762cfa33007ec1c70a68888f0f9f21697d68'
SOURCE_TSV = '6b236de107c6a1672233f6d710d26adfdb55570a3e6e35aca9dc4ff2be01cea4'
SCORER = 'b29e8a7eb229c6dfe764d2e87922bfdb7c39575c79a0c797fd8e5fd762acd7c9'
MODEL = ROOT/'work/dec02-spectrum/open-speech/vosk-model-small-ko-0.22'
ARMS = ('clean','stock','baseline','waveform')
RATE = 32000


def read(path):
    return json.loads(path.read_bytes())


def save(path, record):
    with path.open('x') as f:
        json.dump(record,f,indent=2,ensure_ascii=False,allow_nan=False)
        f.write('\n')


def check(path, expected):
    if digest(path)!=expected:
        raise ValueError(f'fingerprint differs: {path}')
    return path


def hashed_json(record):
    return sha256(json.dumps(record,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode('utf-8')).hexdigest()


def audio_inputs(work):
    check(HERE/'protocol.md',PROTOCOL)
    check(OLD/'recognize.py',RECOGNIZER)
    frozen=read(work/'frozen.json')
    if frozen['protocol_sha256']!=PROTOCOL or frozen['sample_rate']!=RATE:
        raise ValueError('different timeline protocol or rate')
    # No utterance boundaries, file IDs, transcripts or selected prompts are
    # passed to recognition. Only the entire four explicitly named tracks.
    paths={}
    for arm in ARMS:
        pin=frozen['files'][arm]
        path=check(work/pin['path'],pin['sha256'])
        info=sf.info(path)
        if (info.samplerate,info.frames,info.channels,info.subtype)!=(RATE,frozen['samples'],1,'PCM_16'):
            raise ValueError('different sealed WAV format or incomplete recording')
        paths[arm]=(path,pin['sha256'],info.frames)
    return paths


def listen(job):
    arm,path,digest_value,n=job
    SetLogLevel(-1)
    model=Model(str(MODEL))
    x,rate=sf.read(check(path,digest_value))
    if rate!=RATE or x.shape!=(n,):
        raise ValueError('source changed before recognition')
    timed=recognize(model,x,rate)
    return arm,dict(wav_sha256=digest_value,timed_tokens_sha256=hashed_json(timed),tokens=timed)


def freeze(work,output,workers):
    paths=audio_inputs(work)
    model_check(MODEL)
    jobs=[(arm,*paths[arm]) for arm in ARMS]
    with ProcessPoolExecutor(max_workers=workers,max_tasks_per_child=1,mp_context=multiprocessing.get_context('spawn')) as pool:
        arms={}
        for arm,timed in pool.map(listen,jobs):
            arms[arm]=timed
            print('Sealed full recognition',arm,flush=True)
    save(output,dict(protocol_sha256=PROTOCOL,waveform_seal_sha256=digest(work/'frozen.json'),
                     code_sha256=digest(Path(__file__)),recognizer_sha256=RECOGNIZER,
                     model_sha256=ZIP_SHA,arms=arms))


def compare(ref_words, hyp_words, distance):
    """Token LCS (exact words) and longest common *contiguous* syllable string."""
    target=''.join(ref_words)
    output=''.join(hyp_words)
    # The same occurrence cannot match twice; word order is preserved.
    previous=[0]*(len(ref_words)+1)
    for h in hyp_words:
        now=[0]
        for j,r in enumerate(ref_words,1):
            now.append(previous[j-1]+1 if r==h else max(previous[j],now[-1]))
        previous=now
    words=previous[-1]
    # Only matching contiguous suffixes extend. Word spaces disappear in
    # both character strings, as they do in the published Korean CER scorer.
    longest=0
    previous=[0]*(len(target)+1)
    for h in output:
        now=[0]*(len(target)+1)
        for j,r in enumerate(target,1):
            if r==h:
                now[j]=previous[j-1]+1
                longest=max(longest,now[j])
        previous=now
    return dict(reference_characters=len(target),hypothesis_characters=len(output),edits=distance(target,output),
                reference_words=len(ref_words),hypothesis_words=len(hyp_words),exact_ordered_words=words,
                longest_contiguous_syllables=longest,three_or_more=int(longest>=3))


def assigned(tokens, starts, samples):
    bins=[[] for _ in starts]
    cutoffs=starts.tolist()
    last=-1
    for a,b,word in tokens:
        if not np.isfinite([a,b]).all() or a<0 or b<a:
            raise ValueError('invalid recognizer timestamps')
        # Kaldi reports decimal seconds. Preserve exact equality with a
        # boundary even when the binary float midpoint rounds just below it.
        center=(Decimal(str(a))+Decimal(str(b)))*(RATE//2)
        if center<last or center>=samples:
            raise ValueError('invalid recognizer time or token order')
        # Integer sample origins retain the original codestream clock. The
        # last bin includes the final padding; intervening gaps stay left.
        j=bisect_right(cutoffs,center)-1
        if j<0:
            raise ValueError('token precedes first record')
        bins[j].append(word)
        last=center
    return bins


def aggregate(rows):
    totals={k:sum(r[k] for r in rows) for k in ('reference_characters','hypothesis_characters','edits','reference_words',
                                                 'hypothesis_words','exact_ordered_words','three_or_more')}
    totals.update(utterances=len(rows),nonempty_hypotheses=sum(r['hypothesis_characters']>0 for r in rows),
                  utterances_with_exact_word=sum(r['exact_ordered_words']>0 for r in rows),
                  maximum_contiguous_syllables=max(r['longest_contiguous_syllables'] for r in rows),
                  character_error_rate=totals['edits']/totals['reference_characters'],
                  exact_word_recall=totals['exact_ordered_words']/totals['reference_words'])
    return totals


def score(work, token_path, output):
    inputs=audio_inputs(work)
    frozen=read(work/'frozen.json')
    token=read(token_path)
    if (token['protocol_sha256']!=PROTOCOL or token['waveform_seal_sha256']!=digest(work/'frozen.json')
            or token['code_sha256']!=digest(Path(__file__)) or token['recognizer_sha256']!=RECOGNIZER
            or token['model_sha256']!=ZIP_SHA or set(token['arms'])!=set(ARMS)):
        raise ValueError('all four frozen recognition conditions are required')
    for arm,data in token['arms'].items():
        if data['wav_sha256']!=inputs[arm][1] or data['timed_tokens_sha256']!=hashed_json(data['tokens']):
            raise ValueError('substituted WAV or hypothesis')
    segments=frozen['utterances']
    starts=np.array([int(u['start_sample']) for u in segments])
    ends=np.array([int(u['end_sample']) for u in segments])
    if (len(segments)!=24 or len({s['prompt_id'] for s in segments})!=24 or
            len({s['filename'] for s in segments})!=24 or starts[0]!=0 or (ends<=starts).any() or
            (starts[1:]-ends[:-1]<int(.8*RATE)).any() or ends[-1]>frozen['samples']):
        raise ValueError('incomplete or overlapping enrolled utterance grid')
    per_arm={a:assigned(token['arms'][a]['tokens'],starts,frozen['samples']) for a in ARMS}
    # First access to manual reference text is deliberately after all four
    # frozen timed-token streams, counts, hashes and durations have passed.
    check(OLD/'score.py',SCORER)
    from score import distance,hangul
    lookup={s['filename']:i for i,s in enumerate(segments)}
    references={}
    with check(work/'dev.tsv',SOURCE_TSV).open(encoding='utf8') as f:
        for line in f:
            columns=line.rstrip('\n\r').split('\t')
            if len(columns)<6 or columns[1] not in lookup:
                continue
            i=lookup[columns[1]]
            if i in references or str(segments[i]['prompt_id'])!=columns[0]:
                raise ValueError('filename or prompt identifier does not map uniquely')
            words=[w for part in columns[3].split() if (w:=hangul(part))]
            if not words:
                raise ValueError('empty normalized reference')
            references[i]=words
    if len(references)!=24:
        raise ValueError('missing enrolled test prompt')
    rows=[]
    for i,segment in enumerate(segments):
        per_condition={}
        for arm in ARMS:
            hyp=[w for raw in per_arm[arm][i] if (w:=hangul(raw))]
            per_condition[arm]=dict(hypothesis_words_sha256=hashed_json(hyp),
                                    matched=compare(references[i],hyp,distance),
                                    rotated=compare(references[(i+1)%len(segments)],hyp,distance))
        rows.append(dict(utterance=i,source_filename_sha256=sha256(segment['filename'].encode()).hexdigest(),
                         reference_words_sha256=hashed_json(references[i]),rotated_reference_utterance=(i+1)%len(segments),
                         start_sample=int(starts[i]),end_source_sample=int(ends[i]),
                         end_scoring_bin_sample=int(starts[i+1]) if i+1<len(starts) else frozen['samples'],
                         arms=per_condition))
    total={}
    for arm in ARMS:
        by_pair={key:aggregate([r['arms'][arm][key] for r in rows]) for key in ('matched','rotated')}
        matched,rotated=by_pair['matched'],by_pair['rotated']
        if any(matched[k]!=rotated[k] for k in ('reference_characters','reference_words','hypothesis_characters','hypothesis_words')):
            raise ValueError('rotating a complete reference roster changed the denominator')
        by_pair.update(wav_sha256=inputs[arm][1],timed_tokens_sha256=token['arms'][arm]['timed_tokens_sha256'],
                       matched_edits_saved_vs_rotated=rotated['edits']-matched['edits'],
                       utterances_with_fewer_matched_edits=sum(r['arms'][arm]['matched']['edits']<r['arms'][arm]['rotated']['edits'] for r in rows))
        total[arm]=by_pair
    save(output,dict(protocol_sha256=PROTOCOL,waveform_seal_sha256=digest(work/'frozen.json'),
                     token_seal_sha256=digest(token_path),lexical_code_sha256=digest(Path(__file__)),
                     scorer_sha256=SCORER,recognizer_sha256=RECOGNIZER,asr_model_sha256=ZIP_SHA,metadata_sha256=SOURCE_TSV,
                     source_iq_sha256=frozen['iq_sha256'],samples=frozen['samples'],rate_hz=RATE,
                     aggregate=total,utterances=rows))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=('recognize','score'))
    p.add_argument('work',type=Path)
    p.add_argument('tokens',type=Path)
    p.add_argument('--output',type=Path)
    p.add_argument('--workers',type=int,choices=range(1,5),default=4)
    args=p.parse_args()
    if args.action=='recognize':
        freeze(args.work,args.tokens,args.workers)
    elif args.output is None:
        p.error('score requires --output')
    else:
        score(args.work,args.tokens,args.output)
