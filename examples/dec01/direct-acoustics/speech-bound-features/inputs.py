"""Read the frozen inputs for four A1 speech folds and four authored Seoul IQ tests."""
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ACOUSTICS = HERE.parent
ROOT = HERE.parents[3]
PRIOR = ACOUSTICS / 'intelligibility-training'
WORK = ROOT / 'work/dec02-spectrum/speech-bound-features'
CACHE = ROOT / 'work/dec02-spectrum/intelligibility-training'
A1_DIR = ROOT / 'work/dec01-iq/issue4-acelp/run1'
SEOUL_DIR = ROOT / 'work/dec01-iq/seoul-speech/prepared'
RADIO_DIR = ROOT / 'work/dec02-spectrum/korean-word-wave'
sys.path.append(str(ACOUSTICS / 'speech-generalization'))
from physical_features import DIRECT, physical_features
from prepare_korean import direct_words


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def check(path, expected):
    if digest(path) != expected:
        raise ValueError(f'published input digest differs: {path}')
    return path


def pinned_json(path, expected):
    return json.loads(check(path, expected).read_bytes())


TRAINING = pinned_json(PRIOR/'training.json', '87ab11fe3eaa5e9241f094578c11e4abbd3a342448ca963ac3abe52040cd6175')
RIDGE = pinned_json(CACHE/'ridge/manifest.json', TRAINING['ridge_manifest_sha256'])
EXTERNAL = pinned_json(CACHE/'external/manifest.json', TRAINING['external_cache_sha256'])
RF_REPORT = pinned_json(PRIOR/'seoul-waveform.json', '82fab0bea6e8c6366741bde19e9a72c3300e9429229aef9402bbb9da9f78f8a2')
A1 = tuple(r['name'] for r in RIDGE['A1'])
A1_PINS = {r['name']:r for r in RIDGE['A1']}
HELD_SEOUL = tuple(RIDGE['held_out_Seoul'])
SEOUL_DONORS = tuple(EXTERNAL)
SEOUL_IQ_PINS = {r['speaker']:r['iq_sha256'] for r in RF_REPORT['folds']}
if (HELD_SEOUL != ('s02','s11','s27','s36') or set(HELD_SEOUL) & set(SEOUL_DONORS)
        or set(HELD_SEOUL) | set(SEOUL_DONORS) != set(RIDGE['Seoul']) or len(SEOUL_DONORS) != 12
        or A1 != tuple(f['target'] for f in TRAINING['folds']) or len(A1) != 4):
    raise ValueError('previous training and test cohorts disagree')


def fold_sources(fold):
    """Return the correction donors and authorized test names for this fold, in frozen order."""
    if fold not in range(len(A1)):
        raise ValueError(f'unknown fold {fold}')
    donors = tuple(n for n in A1 if n != A1[fold]) + SEOUL_DONORS
    tests = (A1[fold],) + (HELD_SEOUL if fold == 0 else ())
    row = TRAINING['folds'][fold]
    if tuple(row['correction_donors']) != donors or tuple(row['predictions']) != tests:
        raise ValueError('fold assignment differs from the previous receiver')
    return donors, tests


def ridge_pin(fold, name):
    key = f'fold-{fold}/{name}.npy'
    pairs = [(fit,out) for fit in RIDGE['fits'] for out in fit['outputs'] if out['file'] == key]
    if len(pairs) != 1:
        raise ValueError(f'missing or non-unique source fit for {key}')
    fit, out = pairs[0]
    excluded = {A1[fold]} | ({name} if name in A1 else set())
    if (set(fit['excluded_A1']) != excluded or set(fit['training_A1']) != set(A1) - excluded):
        raise ValueError(f'Ridge is not source-disjoint for {key}')
    return fit, out


def read_seoul_iq(name):
    root = RADIO_DIR/name
    pin = RIDGE['Seoul'][name]
    check(root/'challenge.wav', SEOUL_IQ_PINS[name])
    check(root/'rx/native/signalling.json', pin['signalling_sha256'])
    path = check(root/'rx/native/direct-slots.npz', pin['projection_sha256'])
    with np.load(path, allow_pickle=False) as z:
        ticks = z['ticks'].astype(np.int64)
        ns = (ticks // 3) >> 16
        guards = (0x0f80, 0x0f81)
        use = ~np.isin(ns, guards)
        observed = z['direct_octet_mask'][use].reshape(-1, 33)
        words = z['direct_octets'][use].reshape(-1, 33)
        if (not all((ns == guard).any() for guard in guards) or not z['packet_ok'][use].all()
                or not np.array_equal(observed, np.broadcast_to(DIRECT, words.shape))):
            raise ValueError(f'{name}: missing guards or expected confirmed octets')
    ticks = ticks[use]
    if len(ticks) != 600 or ticks[0] % 3 or np.any(np.diff(ticks) != 1):
        raise ValueError(f'{name}: incomplete 240-second received word timeline')
    coords = (20 * ticks[:,None] + np.arange(20)).ravel()
    return coords, np.where(observed, words, np.uint8(0))


@lru_cache(maxsize=20)
def source_input(name):
    if name in HELD_SEOUL:
        coords, words = read_seoul_iq(name)
    else:
        pins, directory = (A1_PINS, A1_DIR) if name in A1 else (RIDGE['Seoul'], SEOUL_DIR)
        words = direct_words(check(directory/name/'speech.192', pins[name]['stream_sha256']))
        coords = np.arange(len(words), dtype=np.int64)
    if name not in A1:
        pin = RIDGE['Seoul'][name]
        direct_sha = hashlib.sha256(words[:,DIRECT].tobytes()).hexdigest()
        if len(words) != pin['complete_stream_frames'] or direct_sha != pin['direct_octets_sha256']:
            raise ValueError(f'{name}: full direct stream differs from published input')
        words, coords = words[:pin['retained_frames']], coords[:pin['retained_frames']]
    if words.dtype != np.uint8 or words.shape != (len(coords),33) or np.any(words[:,~DIRECT]):
        raise ValueError(f'{name}: invalid direct word or unknown-byte placeholder')
    observed = np.broadcast_to(DIRECT, words.shape)
    if name in SEOUL_DONORS:
        with np.load(check(CACHE/'external'/(name+'.npz'), EXTERNAL[name]), allow_pickle=False) as z:
            physical = z['physical']
    else:
        physical = physical_features(words, observed)
    if physical.dtype != np.float32 or physical.shape != (len(words),315) or not np.isfinite(physical).all():
        raise ValueError(f'{name}: unexpected established physical feature matrix')
    runs = np.array([[0,len(words)]], dtype=np.int64)
    for a in (words, observed, coords, runs, physical):
        a.flags.writeable = False
    return dict(words=words, observed=observed, coords=coords, runs=runs, physical=physical)


def load_input(fold, name, *, include_strong=False):
    """Open model inputs only. Strong bands are available solely for published held-out predictions."""
    donors, tests = fold_sources(fold)
    if name not in donors + tests or (include_strong and name not in tests):
        raise ValueError(f'{name} is outside the requested input role for fold {fold}')
    _, pin = ridge_pin(fold, name)
    ridge = np.load(check(CACHE/'ridge'/pin['file'], pin['sha256']), allow_pickle=False)
    result = dict(source_input(name), ridge=ridge)
    if include_strong:
        pred = TRAINING['folds'][fold]['predictions'][name]
        if pred['ridge_sha256'] != pin['sha256']:
            raise ValueError(f'{name}: strong baseline uses different initial bands')
        with np.load(check(CACHE/'models'/(name+'.npz'), pred['sha256']), allow_pickle=False) as z:
            result['strong'] = z['intelligibility']
    for key in ('ridge','strong') if include_strong else ('ridge',):
        arr = result[key]
        if arr.dtype != np.float32 or arr.shape != (len(result['coords']),32) or not np.isfinite(arr).all():
            raise ValueError(f'{name}: invalid {key} matrix')
        arr.flags.writeable = False
    return result


def donor_mel(fold, name):
    if name not in fold_sources(fold)[0]:
        raise ValueError(f'{name} is outside the training cohort of fold {fold}')
    from labels import load_mel
    n = ridge_pin(fold, name)[1]['shape'][0]
    return load_mel(name, n, evaluation=False)


def score_mel(fold, name):
    if name not in fold_sources(fold)[1]:
        raise ValueError(f'{name} is outside the evaluation cohort of fold {fold}')
    from labels import load_mel
    n = ridge_pin(fold, name)[1]['shape'][0]
    return load_mel(name, n, evaluation=True)


def audit():
    """Pin all received inputs and source roles without opening held-out reference audio."""
    sets, sources = [], {}
    for fold in range(4):
        donors, tests = fold_sources(fold)
        rows = []
        for name in donors + tests:
            test = name in tests
            data = load_input(fold, name, include_strong=test)
            fit, pin = ridge_pin(fold, name)
            row = dict(name=name, role='test' if test else 'donor', ridge_sha256=pin['sha256'],
                       ridge_training_A1=fit['training_A1'])
            if test:
                row['strong_npz_sha256'] = TRAINING['folds'][fold]['predictions'][name]['sha256']
            rows.append(row)
            if name not in sources:
                source = dict(A1_PINS[name] if name in A1 else RIDGE['Seoul'][name])
                source.update(frames=len(data['coords']), start=int(data['coords'][0]), stop=int(data['coords'][-1])+1,
                              retained_direct_octets_sha256=hashlib.sha256(data['words'][:,DIRECT].tobytes()).hexdigest(),
                              physical_float32_sha256=hashlib.sha256(data['physical'].tobytes()).hexdigest())
                if name in HELD_SEOUL:
                    source['iq_sha256'] = SEOUL_IQ_PINS[name]
                sources[name] = source
        sets.append(dict(fold=fold, target=A1[fold], cases=rows))
    output = dict(schema=1, sources=sources, folds=sets, heldout_reference_audio_opened=False,
                  ridge_manifest_sha256=TRAINING['ridge_manifest_sha256'], external_manifest_sha256=TRAINING['external_cache_sha256'],
                  visible_octets=np.flatnonzero(DIRECT).tolist(), hop_samples=640, rate_hz=32000,
                  files={str(p.relative_to(ROOT)):digest(p) for p in (
                      Path(__file__),HERE/'labels.py',PRIOR/'training.json',PRIOR/'seoul-waveform.json',
                      ACOUSTICS/'speech-generalization/prepare_korean.py',ACOUSTICS/'speech-generalization/physical_features.py')})
    WORK.mkdir(parents=True, exist_ok=True)
    (WORK/'inputs.json').write_text(json.dumps(output, indent=2, allow_nan=False)+'\n')


if __name__ == '__main__':
    audit()
