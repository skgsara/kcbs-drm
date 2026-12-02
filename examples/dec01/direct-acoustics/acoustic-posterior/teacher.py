"""Compute native 20 ms stock-only Korean CTC family probabilities for Seoul donors."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import file_digest, sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import monotonic

import numpy as np
from scipy.special import logsumexp, softmax
from threadpoolctl import threadpool_limits


HERE = Path(__file__).resolve().parent
AC = HERE.parent
ROOT = AC.parents[2]
WORK = ROOT / 'work/dec02-spectrum'
DONORS = WORK / 'acoustic-posterior/donors'
OUT = WORK / 'acoustic-posterior/teacher'
PROTOCOL = '23320420feda04932207ac27d5f008f1791e313dc6b9231ad22a5b0568ca52a1'
CTC_SOURCE = AC / 'korean-ctc/recognize.py'
PREVIOUS = AC / 'korean-ctc/phonetic/predict.py'
REGISTRY = AC / 'speaker-diversity/training-sources.json'
REG_SHA = '288e742a8673a174ce1e2db246faeff359104555c1f8b4d05c7f3aa6f96b75b2'
CTC_SHA = '95ebc41d739e78756511473587ad875aacce03c153682a03bce0ac67f4d13654'
PRIOR_SHA = 'd924bf4e500d964bf5134ec795c7576e6c7ee988747f508440397010506d7cb0'
CLOCK = 32000
WORD = 640
FAMILIES = (19, 21, 28)


def digest(path):
    with path.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


def checked(path, pin):
    if digest(path) != pin:
        raise ValueError(f'File changed: {path}')
    return path


def module(path, pin, name):
    spec = spec_from_file_location(name, checked(path, pin))
    loaded = module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


ctc = module(CTC_SOURCE, CTC_SHA, 'donor_ctc_reference')


def registry():
    rows = json.loads(checked(REGISTRY, REG_SHA).read_bytes())
    donors = {r['speaker']: r for r in rows['donors']}
    if len(donors) != 16 or rows['source_seconds'] != [240, 480]:
        raise ValueError('Different original enrollment')
    return donors


def grouped_vocabulary(vocabulary):
    letters = sorted((i, ord(s) - 0xac00) for s, i in vocabulary.items()
                     if len(s) == 1 and 0xac00 <= ord(s) <= 0xd7a3)
    ids, offsets = np.asarray(letters).T
    families = (offsets // 588, offsets // 28 % 21, offsets % 28)
    groups = [np.flatnonzero(fam == class_id) for size, fam in zip(FAMILIES, families, strict=True)
              for class_id in range(size)]
    other = np.setdiff1d(np.arange(len(vocabulary)), ids)
    return ids, groups, other


def aggregate(logits, label_map):
    ids, groups, other = label_map
    selected = logits[:, ids].astype(float)
    prob = softmax(selected, axis=1)
    # Group the complete Hangul token probabilities directly. Empty categories
    # have probability zero, including jamo combinations absent in the vocabulary.
    marginals = np.stack([prob[:, group].sum(axis=1) for group in groups], axis=1)
    odds = np.clip(logsumexp(selected, axis=1) - logsumexp(logits[:, other].astype(float), axis=1), -12, 12)
    return marginals.astype('f4'), odds.astype('f4')


def initialize():
    global session, vocab, labels
    vocab = ctc.read(checked(ctc.WORK / 'vocab.json', ctc.VOCAB))
    labels = grouped_vocabulary(vocab)
    cfg = ctc.ort.SessionOptions()
    cfg.intra_op_num_threads = cfg.inter_op_num_threads = 1
    session = ctc.ort.InferenceSession(str(checked(ctc.WORK / 'model.onnx', ctc.MODEL)), cfg,
                                       providers=['CPUExecutionProvider'])


def native(pcm):
    if pcm.ndim != 1 or pcm.dtype != np.dtype('<i2') or len(pcm) % WORD:
        raise ValueError('Expected complete 32 kHz signed PCM16 words')
    sound = ctc.prepared(pcm.astype(float)/32768., CLOCK)
    count = 1 + (len(sound)-ctc.RECEPTIVE)//ctc.HOP
    if count != len(pcm)//WORD-1 or count <= 0:
        raise ValueError('Content is not on the expected native grid')
    output = np.empty((count, sum(FAMILIES)), dtype='f4')
    activation = np.empty(count, dtype='f4')
    for start in range(0, count, 600):
        end = min(count, start+600)
        lo, hi = max(0, start-100), min(count, end+100)
        stop_sample = (hi-1)*ctc.HOP+ctc.RECEPTIVE if hi<count else len(sound)
        part = sound[lo*ctc.HOP:stop_sample]
        standardized = (part-part.mean())/np.sqrt(part.var()+1e-7)
        logits, = session.run(['logits'], {'input_values':standardized[None]})
        if logits.shape != (1, hi-lo, len(vocab)) or not np.isfinite(logits).all():
            raise ValueError('Unexpected model output')
        output[start:end], activation[start:end] = aggregate(logits[0, start-lo:end-lo], labels)
    for family in np.split(output, (19,40), axis=1):
        if np.any(family<0) or np.max(family)>1 or not np.allclose(family.sum(axis=1), 1, atol=4e-7):
            raise ValueError('Incorrect marginal class normalization')
    return output, activation


def save_json(path, value):
    path.parent.mkdir(exist_ok=True, parents=True)
    with NamedTemporaryFile(mode='w', dir=path.parent, delete=False) as tmp:
        json.dump(value, tmp, indent=2, allow_nan=False)
        tmp.write('\n')
    os.replace(tmp.name, path)


def source(speaker, part):
    prior = registry()[speaker]
    if part == 'part-1':
        pin = prior['files']['stock.pcm']
        pcm = checked(WORK / 'speaker-diversity/donors' / speaker / 'stock.pcm', pin)
    else:
        folder = DONORS / speaker / 'part-0'
        receipt = json.loads((folder / 'manifest.json').read_bytes())
        if receipt['files']['stock']['name'] != 'stock.pcm':
            raise ValueError('Different donor stock file name')
        pin = receipt['files']['stock']['sha256']
        pcm = checked(folder / 'stock.pcm', pin)
    if pcm.stat().st_size != 2*240*CLOCK:
        raise ValueError('Different donor part duration')
    return pcm, pin


def extract(speaker, part):
    path, pin = source(speaker, part)
    out = OUT / speaker / (part+'.npz')
    receipt = out.with_suffix('.json')
    if receipt.exists():
        row = json.loads(receipt.read_bytes())
        if (row['stock_file_sha256'] != pin or row['teacher_sha256'] != digest(Path(__file__))
                or row['posterior_file_sha256'] != digest(out) or row['part'] != part):
            raise ValueError('Stale teacher data')
        return row
    pcm = np.memmap(path, '<i2', mode='r')
    if part == 'small':
        pcm = pcm[:60*CLOCK]
    if part == 'part-1':
        left, left_odds = native(pcm[:210*CLOCK])
        right, right_odds = native(pcm[210*CLOCK:])
        post = np.concatenate((left, left[-1:], right))
        odds = np.concatenate((left_odds, left_odds[-1:], right_odds))
        resets = [0, 210]
    else:
        post, odds = native(pcm)
        resets = [0]
    if len(post) != len(pcm)//WORD-1:
        raise ValueError('Reset boundary grid changed')
    out.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=out.parent, delete=False) as tmp:
        np.savez_compressed(tmp, posterior=post, activity=odds)
    os.replace(tmp.name, out)
    record = dict(protocol_sha256=PROTOCOL, speaker=speaker, part=part, source_path=str(path.relative_to(ROOT)),
                  stock_file_sha256=pin, stock_segment_sha256=sha256(pcm).hexdigest(),
                  stock_samples=len(pcm), reset_seconds=resets, native_words=len(pcm)//WORD,
                  output_rows=len(post), hop_samples=WORD, first_receptive_center_sample=399,
                  class_sizes=FAMILIES, posterior_path=str(out.relative_to(ROOT)),
                  posterior_file_sha256=digest(out), posterior_sha256=sha256(post).hexdigest(),
                  activity_sha256=sha256(odds).hexdigest(), model_sha256=ctc.MODEL,
                  vocabulary_sha256=ctc.VOCAB, teacher_sha256=digest(Path(__file__)))
    save_json(receipt, record)
    print(f'{speaker} {part} finished', flush=True)
    return record


def benchmark():
    initialize()
    path, pin = source('s01', 'part-1')
    pcm = np.fromfile(path, '<i2', count=30*CLOCK)
    start = monotonic()
    posterior, odds = native(pcm)
    elapsed = monotonic()-start
    previous = module(PREVIOUS, PRIOR_SHA, 'published_phonetic_posterior')
    averages, _ = previous.series(session, vocab, pcm.astype(float)/32768., CLOCK)
    n = len(averages)
    computed = np.column_stack((odds[:5*n].reshape(n, 5).mean(axis=1, dtype=float),
                                posterior[:5*n].reshape(n, 5, -1).mean(axis=1, dtype=float)))
    error = float(np.max(np.abs(averages[:,1:]-computed)))
    probe = np.full((1, len(vocab)), -20., dtype=float)
    ids, groups, _ = labels
    chosen = len(ids)//2
    probe[0,ids[chosen]] = 20.
    sharp, activity = aggregate(probe, labels)
    positive = np.asarray([chosen in group for group in groups])
    if (error > 2e-6 or len(posterior) != 1499 or positive.sum()!=3 or len(averages)!=299
            or np.min(sharp[0,positive]) < .999999 or activity[0] != 12.):
        raise ValueError('Prior five-frame mean, native clock or synthetic category check failed')
    row = dict(stock_file_sha256=pin, stock_30s_sha256=sha256(pcm).hexdigest(), speaker='s01',
               model_sha256=ctc.MODEL, vocab_sha256=ctc.VOCAB, historical_scorer_sha256=PRIOR_SHA,
               teacher_sha256=digest(Path(__file__)), native_rows=len(posterior), published_bins=n,
               maximum_100ms_difference=error, high_logit_family_probability=float(sharp[0,positive].min()),
               input_seconds=30., measured_wall_seconds=elapsed,
               single_worker_audio_seconds_per_second=30./elapsed)
    save_json(OUT/'benchmark.json', row)
    print(json.dumps(row), flush=True)


def worker(job):
    with threadpool_limits(limits=1):
        return extract(*job)


def run(part, workers):
    jobs = [(s, part) for s in sorted(registry())]
    with ProcessPoolExecutor(workers, initializer=initialize) as pool:
        list(pool.map(worker, jobs))


def seal():
    participants = {}
    for speaker in sorted(registry()):
        entries = {}
        for part in ('part-0', 'part-1', 'small'):
            row = json.loads((OUT/speaker/(part+'.json')).read_bytes())
            block = 'part-0' if part == 'small' else part
            manifest = DONORS/speaker/block/'manifest.json'
            donor = json.loads(manifest.read_bytes())
            expected_rows = (60 if part == 'small' else 240)*50-1
            if (row['stock_file_sha256'] != donor['files']['stock']['sha256']
                    or row['teacher_sha256'] != digest(Path(__file__)) or row['output_rows'] != expected_rows):
                raise ValueError('Different donor source, algorithm or clock')
            checked(ROOT/row['posterior_path'], row['posterior_file_sha256'])
            entries[part] = dict(**row, donor_manifest_sha256=digest(manifest))
        participants[speaker] = entries
    save_json(OUT/'manifest.json', dict(protocol_sha256=PROTOCOL, registry_sha256=REG_SHA,
              teacher_sha256=digest(Path(__file__)), model_sha256=ctc.MODEL,
              vocabulary_sha256=ctc.VOCAB, speakers=participants))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action', choices=('benchmark', 'part-0', 'part-1', 'small', 'seal'))
    p.add_argument('--workers', type=int, choices=(1,2), default=2)
    a = p.parse_args()
    checked(HERE/'protocol.md', PROTOCOL)
    with threadpool_limits(limits=1):
        if a.action == 'benchmark':
            benchmark()
        elif a.action == 'seal':
            seal()
        else:
            run(a.action, a.workers)
