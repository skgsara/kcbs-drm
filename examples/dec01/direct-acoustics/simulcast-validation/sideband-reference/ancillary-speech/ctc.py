"""Seal clocked, opaque CTC hypotheses independently, then compare aggregate counts."""
import argparse
from functools import lru_cache
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import unicodedata

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
ACOUSTICS = HERE.parents[2]
spec = spec_from_file_location('pretrained_korean_ctc', ACOUSTICS / 'korean-ctc/recognize.py')
engine = module_from_spec(spec)
spec.loader.exec_module(engine)
FIELD = engine.FIELD / 'simulcast-validation'
OUT = FIELD / 'sideband-reference/ancillary-speech'
PROTOCOL = '80e2b31d2865ad19167916770b7d99a2b04c1289c58ddb7afd73f2802b5ee82a'
ENGINE = '95ebc41d739e78756511473587ad875aacce03c153682a03bce0ac67f4d13654'
SOURCE = 'b9ea54c7423a390d7a803ee7e3aeac2f595c9630ad0aa7b7b78dc6682efb00d4'
SOURCE_REPORT = '8fe6352615c7122d1972c786a6c7425a8c3fd38b31401eb6a63073fbfcb9c6a0'
RF = 'faf283bffc390ca6887381387c9bf78f42d0bd8b73ed7cc2a4ed558b8b0ad46d'
REFERENCE = '2ddf965b43aaa1eaa454e5e50a7c1bc1e44e455cfc589978f2c8492d2ef7907d'
# (target start, end, displaced reference start), all in seconds on the DRM clock.
WINDOWS = ((38, 51, 114), (54, 57, 152), (76, 95, 171))
DELTA = -5.26 - 326 / 12800


def header():
    engine.checked(HERE / 'protocol.md', PROTOCOL)
    engine.checked(ACOUSTICS / 'korean-ctc/recognize.py', ENGINE)
    if engine.ort.__version__ != '1.23.2':
        raise ValueError('Different CTC runtime')
    return dict(protocol_sha256=PROTOCOL, code_sha256=engine.digest(Path(__file__)),
                predictor_sha256=ENGINE, model_sha256=engine.MODEL, vocab_sha256=engine.VOCAB,
                runtime=engine.ort.__version__)


def recognizer():
    opts = engine.ort.SessionOptions()
    opts.intra_op_num_threads = opts.inter_op_num_threads = 1
    model = engine.checked(engine.WORK / 'model.onnx', engine.MODEL)
    session = engine.ort.InferenceSession(str(model), opts, providers=['CPUExecutionProvider'])
    vocabulary = engine.read(engine.checked(engine.WORK / 'vocab.json', engine.VOCAB))
    return session, {i: text for text, i in vocabulary.items()}


def hashed(text):
    return sha256(text.encode('utf-8')).hexdigest()


def decode(session, vocab, audio, rate):
    result = engine.recognize(session, vocab, audio, rate)
    tokens = []
    for begin, end, text in result.pop('words'):
        word = unicodedata.normalize('NFC', text)
        if word and all('\uac00' <= letter <= '\ud7a3' for letter in word):
            tokens.append(dict(begin=begin, end=end, mid=(begin+end)/2, sha256=hashed(word),
                               syllables=len(word), syllable_sha256=[hashed(c) for c in word]))
    return dict(**result, tokens=tokens)


def drm(out):
    meta = header()
    base = FIELD / 'receiver-waveform/estimated-speech'
    report = engine.read(engine.checked(base / 'report.json', SOURCE_REPORT))
    path = engine.checked(base / 'estimate-001.wav', SOURCE)
    file, = report['files']
    pcm, rate = sf.read(path, dtype='int16')
    if (file['sha256'] != SOURCE or file['received_ranges'] != [[0, 14840]]
            or rate != 32000 or pcm.shape != (14840*640,)):
        raise ValueError('Changed DRM sample grid or incomplete slot coverage')
    session, vocab = recognizer()
    rows = {}
    for start, end, _ in WINDOWS:
        cut = pcm[start*rate:end*rate]
        rows[str(start)] = dict(matched=dict(start_seconds=start, received_slots=(end-start)*50,
                                             pcm16le_sha256=sha256(cut.astype('<i2').tobytes()).hexdigest(),
                                             **decode(session, vocab, cut.astype(float)/32768, rate)))
    engine.save(out / 'ctc-drm.json', dict(**meta, wave_sha256=SOURCE, receiver_sha256=SOURCE_REPORT, passages=rows))


def read_drm(out):
    info = engine.read(out / 'ctc-drm.json')
    if (any(info.get(k) != v for k,v in header().items()) or info['wave_sha256'] != SOURCE
            or set(info['passages']) != {str(s) for s, _, _ in WINDOWS}):
        raise ValueError('Incomplete registered DRM freeze')
    return info


def am(out):
    read_drm(out)
    drm_sha = engine.digest(out / 'ctc-drm.json')
    parent = FIELD / 'sideband-reference'
    receipt = engine.read(engine.checked(parent / 'rf.json', RF))
    if (receipt['rate'], receipt['samples'], receipt['reference_sha256']) != (12000, 3600000, REFERENCE):
        raise ValueError('Different independent sideband reference')
    x = np.load(engine.checked(parent / 'reference.npy', REFERENCE), mmap_mode='r', allow_pickle=False)
    if x.dtype != np.dtype('<f8') or x.shape != (receipt['samples'],):
        raise ValueError('Unexpected AM sample grid')
    session, vocab = recognizer()
    rows = {}
    for start, end, wrong in WINDOWS:
        arms = {}
        for arm, origin in [('matched',start), ('wrong',wrong)]:
            positions = (origin+DELTA)*12000 + np.arange((end-start)*12000)
            lo, hi = int(np.floor(positions[0])), int(np.ceil(positions[-1]))+1
            cut = np.interp(positions, np.arange(lo,hi), x[lo:hi])
            arms[arm] = dict(drm_clock_origin_seconds=origin,
                             cut_f64le_sha256=sha256(cut.astype('<f8').tobytes()).hexdigest(),
                             **decode(session, vocab, cut, 12000))
        rows[str(start)] = arms
    engine.save(out / 'ctc-am.json', dict(**header(), drm_seal_sha256=drm_sha, rf_sha256=RF,
                reference_sha256=REFERENCE, am_minus_drm_seconds=DELTA, passages=rows))


def pairs(left, right, min_syllables=1, tolerance=None):
    """Maximum ordered one-to-one identical words; lexicographically earliest index pair breaks ties."""
    @lru_cache(None)
    def best(i, j):
        if i == len(left) or j == len(right):
            return ()
        choices = [best(i+1,j), best(i,j+1)]
        a,b = left[i],right[j]
        if (a['sha256'] == b['sha256'] and a['syllables'] >= min_syllables
                and (tolerance is None or abs(a['mid'] - b['mid']) <= tolerance)):
            choices.append(((i,j),) + best(i+1,j+1))
        return min(choices, key=lambda order:(-len(order), order))
    return best(0,0)


def syllable_scores(a, b):
    previous = list(range(len(b)+1))
    runs = [0]*(len(b)+1)
    longest = 0
    for i, x in enumerate(a, 1):
        row = [i]
        matches = [0]*(len(b)+1)
        for j,y in enumerate(b, 1):
            row.append(min(previous[j]+1, row[-1]+1, previous[j-1]+int(x!=y)))
            if x==y:
                matches[j] = 1+runs[j-1]
                longest = max(longest, matches[j])
        previous, runs = row, matches
    return previous[-1], longest


def compare(left, right):
    a,b = ([h for t in tokens for h in t['syllable_sha256']] for tokens in (left,right))
    edits, run = syllable_scores(a,b)
    timed = pairs(left,right,tolerance=.5)
    longer = pairs(left,right,min_syllables=2,tolerance=.5)
    return dict(drm_words=len(left), am_words=len(right), drm_syllables=len(a), am_syllables=len(b),
                ordered_words=len(pairs(left,right)), syllable_edits=edits, longest_contiguous_syllables=run,
                timed_words=len(timed), timed_distinct=len({left[i]['sha256'] for i,j in timed}),
                timed_ge2=len(longer), timed_ge2_distinct=len({left[i]['sha256'] for i,j in longer}))


def score(out):
    native = read_drm(out)
    amfile = out / 'ctc-am.json'
    ref = engine.read(amfile)
    drm_sha = engine.digest(out / 'ctc-drm.json')
    if (any(ref.get(k) != v for k,v in header().items()) or
            (ref['drm_seal_sha256'],ref['rf_sha256'],ref['reference_sha256']) != (drm_sha,RF,REFERENCE)):
        raise ValueError('Reference hypothesis seal differs')
    report = {}
    for start,end,_ in WINDOWS:
        length = end-start
        left = native['passages'][str(start)]['matched']['tokens']
        sides = ref['passages'][str(start)]
        right = sides['matched']['tokens']
        # The whole word moves with its midpoint; the test uses only midpoint differences.
        rotated = sorted(({**t, 'mid':(t['mid']+length/2)%length} for t in left), key=lambda t:t['mid'])
        good = compare(left,right)
        nulls = dict(wrong=compare(left,sides['wrong']['tokens']), half_rotation=compare(rotated,right))
        passed = good['timed_ge2'] >= 1 and all(good['timed_words'] > n['timed_words']
                    and good['timed_ge2'] > n['timed_ge2'] for n in nulls.values())
        report[str(start)] = dict(duration_seconds=length, matched=good, **nulls, criterion_passed=passed)
    engine.save(out / 'ctc-result.json', dict(**header(), drm_seal_sha256=drm_sha,
                am_seal_sha256=engine.digest(amfile), drm_wave_sha256=SOURCE, reference_sha256=REFERENCE, passages=report))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('drm','am','score'))
    parser.add_argument('--out', type=Path, default=OUT)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    with engine.threadpool_limits(limits=1):
        {'drm': drm, 'am': am, 'score': score}[args.action](args.out)
