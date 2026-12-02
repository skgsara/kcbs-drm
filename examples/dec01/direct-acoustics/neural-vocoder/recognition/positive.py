"""Check the same vocoder on complete stock-decoded speech after the IQ render seal."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import multiprocessing
from pathlib import Path

import numpy as np

import kss
from kss import HERE, LABELLED, NEW, RECEIPT, REFS, WORK, lexical

PROTOCOL = 'b1cc4a0bcf7777ed8097dfb1f8063a0179bfb449b3b76abb17c16cd6654fa3a8'


def inputs(delivery, stock):
    lexical.check(HERE/'positive.md',PROTOCOL)
    kss.delivered(delivery)
    enrolled,old = kss.old_control()
    row = lexical.read(stock)
    if row['rate']!=32000 or set(row['files'])!=set(('source',*NEW)):
        raise ValueError('positive control track set differs from the registration')
    files = {}
    for arm,item in row['files'].items():
        n = item['samples']
        if n!=enrolled['samples']:
            raise ValueError('different positive-control duration')
        files[arm] = (kss.check_audio(kss.ROOT/item['path'],item['sha256'],n),item['sha256'],n)
    if files['source'][1]!=old['stock']['wav_sha256']:
        raise ValueError('positive control starts from a different stock decode')
    shared = dict(protocol_sha256=PROTOCOL,code_sha256=lexical.digest(Path(__file__)),
                  delivery_sha256=lexical.digest(delivery),stock_delivery_sha256=lexical.digest(stock))
    return files,enrolled,old['stock'],shared


def recognize(delivery,stock,output):
    files,_,_,shared = inputs(delivery,stock)
    lexical.model_check(lexical.MODEL)
    with ProcessPoolExecutor(max_workers=2,max_tasks_per_child=1,mp_context=multiprocessing.get_context('spawn')) as pool:
        new = dict(pool.map(lexical.listen,[(arm,*files[arm]) for arm in NEW]))
    lexical.save(output,dict(**shared,model_sha256=lexical.ZIP_SHA,arms=new))


def score(delivery,stock,token_path,main_score):
    files,enrolled,raw,shared = inputs(delivery,stock)
    primary = lexical.read(main_score)
    token = lexical.read(token_path)
    if primary['delivery_sha256']!=shared['delivery_sha256'] or any(token.get(k)!=v for k,v in shared.items()):
        raise ValueError('different wave or positive protocol')
    if token['model_sha256']!=lexical.ZIP_SHA or set(token['arms'])!=set(NEW):
        raise ValueError('different ASR or arms')
    for arm,row in token['arms'].items():
        if row['wav_sha256']!=files[arm][1] or row['timed_tokens_sha256']!=lexical.hashed_json(row['tokens']):
            raise ValueError('different raw hypothesis or WAV')
    prompts = lexical.read(lexical.check(LABELLED/'references.json',REFS))
    metric = kss.published_scorer().lexical_metric()
    def normalize(words):
        return [word for s in words if (word:=metric.hangul(s))]
    items = enrolled['utterances']
    refs = [normalize(prompts[r['filename']].split()) for r in items]
    starts = np.array([r['start_sample'] for r in items])
    report = {}
    for arm,row in dict(source=raw,**token['arms']).items():
        hyps = [normalize(h) for h in lexical.assigned(row['tokens'],starts,enrolled['samples'])]
        shifts = []
        details = []
        for shift in range(32):
            paired = [lexical.compare(refs[(i+shift)%32],h,metric.distance) for i,h in enumerate(hyps)]
            shifts.append(dict(shift=shift,**lexical.aggregate(paired)))
            if shift==0:
                details = paired
        report[arm] = dict(rotations=shifts,matched_utterances=details,wav_sha256=row['wav_sha256'],
                           timed_tokens_sha256=row['timed_tokens_sha256'])
    if report['source']['rotations']!=primary['arms']['stock']['rotations']:
        raise ValueError('untreated stock control does not reproduce all rotations')
    return dict(**shared,token_sha256=lexical.digest(token_path),main_result_sha256=lexical.digest(main_score),
                references_sha256=REFS,arms=report)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=('recognize','score'))
    p.add_argument('--delivery',type=Path,default=RECEIPT)
    p.add_argument('--stock',type=Path,default=RECEIPT.parent/'stock.json')
    p.add_argument('--tokens',type=Path,default=WORK/'positive-tokens.json')
    p.add_argument('--main-result',type=Path,default=HERE/'kss-result.json')
    p.add_argument('--output',type=Path,default=HERE/'positive-result.json')
    a = p.parse_args()
    if a.action=='recognize':
        recognize(a.delivery,a.stock,a.tokens)
    else:
        lexical.save(a.output,score(a.delivery,a.stock,a.tokens,a.main_result))
