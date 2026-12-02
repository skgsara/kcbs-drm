"""Score all cyclic reference assignments after matching the primary token and text hashes."""
import argparse
from pathlib import Path

import numpy as np

from readback_asr import HERE, WORK, lexical

REGISTRATION = 'fbc4b66e80a509f0099631d432642570c1b031ee5fda98eca79aef0839c3d556'


def run(work, primary_file):
    primary = lexical.read(primary_file)
    lexical.check(HERE/'rotation-control.md',REGISTRATION)
    items = lexical.read(work/'frozen.json')['utterances']
    tokens = lexical.read(lexical.check(work/'lexical-tokens.json',primary['token_seal_sha256']))
    starts = np.array([s['start_sample'] for s in items])
    bins = {k:lexical.assigned(tokens['arms'][k]['tokens'],starts,primary['samples']) for k in lexical.ARMS}
    lexical.check(lexical.OLD/'score.py',lexical.SCORER)
    from score import distance, hangul
    lookup = {}
    with lexical.check(work/'dev.tsv',lexical.SOURCE_TSV).open(encoding='utf-8') as f:
        for line in f:
            row = line.rstrip('\r\n').split('\t')
            if len(row)>=6:
                lookup[(row[0],row[1])] = row[3]
    refs = [[w for s in lookup[str(i['prompt_id']),i['filename']].split() if (w:=hangul(s))] for i in items]
    truth = primary['utterances']
    if len(refs)!=24 or any(t['reference_words_sha256']!=lexical.hashed_json(ref) for t,ref in zip(truth,refs,strict=True)):
        raise ValueError('ordered reference strings differ from the primary test')
    report = {}
    for arm,rows in bins.items():
        hyp = [[w for token in row if (w:=hangul(token))] for row in rows]
        if any(t['arms'][arm]['hypothesis_words_sha256']!=lexical.hashed_json(h) for t,h in zip(truth,hyp,strict=True)):
            raise ValueError('hypothesis segmentation differs from the primary test')
        rotations = []
        for shift in range(len(items)):
            paired = [lexical.compare(refs[(i+shift)%len(items)],h,distance) for i,h in enumerate(hyp)]
            rotations.append(dict(shift=shift,exact_words=sum(p['exact_ordered_words'] for p in paired),
                                  syllable_edits=sum(p['edits'] for p in paired)))
        for row,assignment in [(rotations[0],'matched'),(rotations[1],'rotated')]:
            t = primary['aggregate'][arm][assignment]
            if row['exact_words']!=t['exact_ordered_words'] or row['syllable_edits']!=t['edits']:
                raise ValueError('primary lexical comparison does not reproduce')
        good = rotations[0]
        rest = rotations[1:]
        report[arm] = dict(rotations=rotations,
               wrong_at_least_as_many_words=sum(r['exact_words']>=good['exact_words'] for r in rest),
               wrong_at_most_as_many_edits=sum(r['syllable_edits']<=good['syllable_edits'] for r in rest))
    return dict(registration_sha256=REGISTRATION,primary_file_sha256=lexical.digest(primary_file),
                unit='24 cyclic shifts of scored transcripts, keeping the complete frozen tracks fixed',arms=report)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',type=Path,default=WORK)
    parser.add_argument('--primary',type=Path,default=HERE/'lexical.json')
    parser.add_argument('--output',type=Path,default=HERE/'rotation.json')
    args = parser.parse_args()
    result = run(args.work,args.primary)
    lexical.save(args.output,result)
