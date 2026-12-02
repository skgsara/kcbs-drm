"""Independent studio holdout recount and absolute pitch measurement of the signed audition."""
from collections import Counter
from hashlib import file_digest, sha256
import json
from math import isfinite, log2
from pathlib import Path
import wave
from zipfile import ZipFile

import numpy as np
from scipy.optimize import minimize_scalar

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
WORK = ROOT/'work/dec02-spectrum/lead-singing'
ZIP = ROOT/'work/dec02-spectrum/music-period-trajectory/performance-stems/controls.zip'
ARCHIVE = '365f66acffc57282e474a4c24b32afec3678258c50b8d45646ac849b0a287df3'
SHIFTS = (-100, -50, 50, 100)


def load(path):
    return json.loads(path.read_text())


def checked(path, expected=None):
    with path.open('rb') as stream:
        hashed = file_digest(stream, 'sha256').hexdigest()
    if expected is not None and hashed != expected:
        raise ValueError(f'Hash mismatch for {path}')
    return hashed


def validate_forecasts():
    seal = load(HERE/'forecasts.json')
    checked(HERE/'protocol.md', seal['protocol'])
    checked(HERE/'corpus.py', seal['corpus'])
    checked(HERE/'model.py', seal['forecaster'])
    checked(WORK/'inventory.json', seal['inputs'])
    checked(WORK/'model.npz', seal['trained_parameters'])
    assert len(seal['test_forecasts']) == 50
    for key, pin in seal['test_forecasts'].items():
        checked(WORK/f'{key}-forecast.npz', pin)
    if seal['audition_key'] is not None:
        checked(HERE/'studio-holdout-forecast.wav', seal['oscillator_sha256'])
    return seal


def archive_check(seal):
    """Independently exclude shared artists and compare the complete media member bytes."""
    checked(ZIP, ARCHIVE)
    artist = lambda n: Path(n).name.partition(' - ')[0].strip().casefold()
    with ZipFile(ZIP) as source:
        records = [m for m in source.infolist() if m.filename.endswith('.stem.mp4')]
        tests = {m.filename for m in records if m.filename.split('/')[0] == 'test'}
        test_artists = {artist(n) for n in tests}
        train_all = {m.filename for m in records if m.filename.split('/')[0] == 'train'}
        train = {n for n in train_all if artist(n) not in test_artists}
        names = load(WORK/'inventory.json')
        track_id = lambda n: sha256(n.encode()).hexdigest()[:16]
        assert names == {track_id(n):n for n in tests|train}
        assert set(seal['test_forecasts']) == {track_id(n) for n in tests}
        assert not {artist(n) for n in train}&test_artists
        earlier = {v['member']:v['sha256'] for v in load(ZIP.parent/'control-key.json').values()}
        assert len(earlier) == 8 and set(earlier) <= tests
        train_hashes, test_hashes = set(), set()
        for m in records:
            if m.filename in train|tests:
                with source.open(m) as stream:
                    h = file_digest(stream, 'sha256').hexdigest()
                (train_hashes if m.filename in train else test_hashes).add(h)
                if m.filename in earlier:
                    assert h == earlier[m.filename]
    assert not train_hashes&test_hashes
    assert len(test_hashes) == len(tests) == 50 and len(train_hashes) == len(train)
    return dict(archive_sha256=ARCHIVE, original_train=len(train_all), eligible_train=len(train), held_out=len(tests),
                filtered_train=len(train_all-train), train_artists=len({artist(n) for n in train}),
                test_artists=len(test_artists), shared_artists=0, duplicate_media_members_across_splits=0,
                prior_stem_calibration_test_members=sorted(earlier), others_outside_prior_calibration=len(tests)-len(earlier))


def projection_check(seal, overlap):
    """Check supervised sources, augmentation assignment and missing word bytes across the full inventory."""
    total = Counter()
    masked = np.arange(1, 33, 3)
    assert len(masked) == 11
    training = load(WORK/'training.json')
    assert training['model_sha256'] == seal['trained_parameters'] and training['inventory_sha256'] == seal['inputs']
    assert training['implementation'] == seal['forecaster'] and training['corpus'] == seal['corpus']
    assert training['studio_archive_sha256'] == overlap['archive_sha256'] and len(training['epochs']) == 30
    assert training['trained_tracks'] == overlap['eligible_train']
    for key, track in load(WORK/'inventory.json').items():
        is_train = track.startswith('train/')
        for shift in (-2, 0, 2) if is_train else (0,):
            with np.load(WORK/f'{key}_{shift}.npz', allow_pickle=False) as z:
                assert set(z.files) == ({'x', 'words', 'y'} if is_train else {'x', 'words'})
                words = z['words']
                assert words.dtype == np.uint8 and words.shape[1] == 33
                assert not np.any(words[:, masked]) and np.any(words[:, 0]) and np.isfinite(z['x']).all()
                assert z['x'].shape[0] == len(words)
                if is_train:
                    assert z['y'].shape == (2, len(words))
                    total['training_words_after_edge_trim'] += len(words)-10
                total['training_sequences' if is_train else 'unlabelled_test_sequences'] += 1
                total['total_words_checked'] += len(words)
    assert total['training_words_after_edge_trim'] == training['word_examples']
    assert total['training_sequences'] == training['sequences']
    return dict(total, zeroed_untransmitted_octets=masked.tolist())


def basis(t, freq):
    phi = (2*np.pi/16000)*freq*t
    return np.column_stack([np.sin(phi), np.cos(phi), np.sin(2*phi), np.cos(2*phi)])


def audition(seal):
    """Fit frequencies from the signed samples without model frequencies or phase as fit inputs."""
    candidates = []
    for key in sorted(seal['test_forecasts'], key=load(WORK/'inventory.json').get):
        with np.load(WORK/f'{key}-forecast.npz', allow_pickle=False) as z:
            if np.isfinite(z['voice']).sum() >= 25:
                candidates.append(key)
    assert (candidates[0] if candidates else None) == seal['audition_key']
    if not candidates:
        assert seal['oscillator_sha256'] is None
        return dict(voiced_audition=False)
    archive = WORK/f'{candidates[0]}-forecast.npz'
    with np.load(archive, allow_pickle=False) as z:
        expected = z['voice']
    with wave.open(str(HERE/'studio-holdout-forecast.wav')) as wav:
        assert (wav.getnchannels(), wav.getsampwidth(), wav.getframerate()) == (1, 2, 16000)
        assert wav.getnframes() == len(expected)*320
        pcm = np.frombuffer(wav.readframes(wav.getnframes()), '<i2').reshape(-1, 320)
    t = np.arange(192)
    midi = np.arange(40, 96)
    notes = 440*2**((midi-69)/12)
    designs = [np.linalg.qr(basis(t, f), mode='reduced')[0] for f in notes]
    phase = 0.
    u = np.arange(1, 321)
    fade = np.sin(np.linspace(0, np.pi/2, 64))**2
    mismatch, max_lsb = 0, 0
    errors, residuals, segments = [], [], []
    for i, word in enumerate(pcm):
        f = expected[i]
        if not isfinite(f):
            assert np.all(word == 0)
            phase = 0.
            continue
        # Start/postfix ramps never touch interior samples 64–255.
        y = word[64:256].astype(float)
        measure = lambda q: np.sum((y-q@(q.T@y))**2)
        index = np.argmin([measure(q) for q in designs])
        center = notes[index]
        def energy(freq):
            x = basis(t, freq)
            fit = np.linalg.lstsq(x, y, rcond=None)[0]
            return float(np.sum((y-x@fit)**2))
        optimum = minimize_scalar(energy, bounds=(center/2**(1/24), center*2**(1/24)),
                                  method='bounded', options={'xatol':1e-8})
        assert optimum.success
        diff = abs(1200*log2(optimum.x/f))
        assert abs(1200*log2(center/f)) < .001 and diff < 1.0
        errors.append(diff)
        residuals.append(float(np.sqrt(optimum.fun/len(y))))
        segments.append([i, float(f), float(optimum.x)])
        # Separate phasor synthesis verifies continuity, fades and integer quantization of every output sample.
        cycles = phase + (f/16000)*u
        carrier = np.exp((2j*np.pi)*cycles)
        predicted = 5600*(carrier + .16*carrier*carrier).imag
        if i == 0 or not isfinite(expected[i-1]):
            predicted[:len(fade)] *= fade
        if i+1 == len(expected) or not isfinite(expected[i+1]):
            predicted[-len(fade):] *= fade[::-1]
        errs = np.abs(np.rint(predicted).astype(int)-word)
        mismatch += int(np.count_nonzero(errs))
        max_lsb = max(max_lsb, int(errs.max()))
        phase = cycles[-1]%1.
    assert max_lsb <= 1 and max(residuals) < .5
    return dict(file='studio-holdout-forecast.wav', sha256=seal['oscillator_sha256'], audition_key=candidates[0],
                source=load(WORK/'inventory.json')[candidates[0]], frames=len(pcm), samples=pcm.size,
                predicted_periodic_words=len(errors), silent_words=len(pcm)-len(errors), sample_rate=16000,
                max_absolute_f0_error_cents=max(errors), max_pcm_fit_rms_lsb=max(residuals),
                different_signed_samples=mismatch, maximum_absolute_signed_sample_error=max_lsb,
                per_voiced_word_index_forecast_hz_fit_hz=segments)


def hit(a, b):
    return isfinite(a) and isfinite(b) and abs(1200*log2(float(a)/float(b))) <= 50


def recount(voice, bass, query, previous):
    n = len(voice)
    counts = dict.fromkeys(['words', 'ref', 'estimate', 'joint', 'raw', 'chroma', 'baseline',
                            'distinct', 'distinct_vocal', 'distinct_bass', *[f'shift_{s}' for s in SHIFTS]], 0)
    for t in range(n):
        v, b, q = voice[t], bass[t], query[t]
        counts['words'] += 1
        counts['ref'] += isfinite(v)
        counts['estimate'] += isfinite(q)
        counts['joint'] += isfinite(v) and isfinite(q)
        counts['raw'] += hit(q, v)
        counts['baseline'] += hit(previous[t], v)
        if isfinite(q) and isfinite(v):
            cents = 1200*log2(float(q)/float(v))
            counts['chroma'] += abs(cents-1200*round(cents/1200)) <= 50
        if isfinite(v) and isfinite(b) and abs(1200*log2(float(v)/float(b))) >= 200:
            counts['distinct'] += 1
            counts['distinct_vocal'] += hit(q, v)
            counts['distinct_bass'] += hit(q, b)
        for s in SHIFTS:
            counts[f'shift_{s}'] += hit(query[(t-s)%n], v)
    return counts


def metrics(c):
    best = max(c[f'shift_{s}'] for s in SHIFTS)
    specs = {'raw_pitch':(c['raw'],'ref'), 'raw_chroma':(c['chroma'],'ref'),
             'joint_pitch':(c['raw'],'joint'), 'voiced_precision':(c['joint'],'estimate'),
             'voiced_recall':(c['joint'],'ref'), 'predicted_coverage':(c['estimate'],'words'),
             'reference_coverage':(c['ref'],'words'), 'previous_pitch':(c['baseline'],'ref'),
             'best_shift_pitch':(best,'ref'), 'above_best_shift':(c['raw']-best,'ref'),
             'above_previous':(c['raw']-c['baseline'],'ref'),
             'distinct_vocal_advan':(c['distinct_vocal']-c['distinct_bass'],'distinct')}
    return {k:a/c[b] if c[b] else None for k,(a,b) in specs.items()}


def audit():
    # Confirm all inputs and the signed audition before opening any held-out test-truth arrays.
    seal = validate_forecasts()
    scored = load(HERE/'results.json')
    assert scored['forecasts_sha256'] == checked(HERE/'forecasts.json') and scored['held_out_tracks'] == 50
    overlap = archive_check(seal)
    corpus = projection_check(seal, overlap)
    sound = audition(seal)
    forecast_time = (HERE/'forecasts.json').stat().st_mtime_ns
    rows = {r['source']:r for r in scored['per_track']}
    assert set(rows) == set(seal['test_forecasts'])
    assert len(list(WORK.glob('*-test-truth.npz'))) == len(rows)
    recomputed = {}
    truth_pins = {}
    for key, row in rows.items():
        truth = WORK/f'{key}-test-truth.npz'
        assert truth.stat().st_mtime_ns >= forecast_time
        truth_pins[key] = checked(truth)
        with np.load(truth, allow_pickle=False) as z, np.load(WORK/f'{key}-forecast.npz', allow_pickle=False) as p:
            v, b = z['f0']
            q, base = p['voice'], p['previous']
            assert len(v) == len(q) == len(b) == len(base)
            assert not np.any(np.isfinite(q)&(p['voicing']<.25))
            c = recount(v[5:-5], b[5:-5], q[5:-5], base[5:-5])
        assert c == row['counts'] and metrics(c) == row['metrics']
        recomputed[key] = c
    pooled = {metric:sum(x[metric] for x in recomputed.values()) for metric in scored['counts']}
    assert pooled == scored['counts'] and metrics(pooled) == scored['metrics']
    # Resample entire songs in the original frozen prediction ordering; redo per-resample maximum and differences.
    tick = np.random.default_rng(1447)
    values = list(recomputed.values())
    bootpoints = []
    for _ in range(2000):
        indices = Counter(tick.integers(0, len(values), len(values)).tolist())
        sample = {k:sum(times*values[i][k] for i,times in indices.items()) for k in pooled}
        bootpoints.append(metrics(sample))
    intervals = {k:np.nanpercentile([np.nan if r[k] is None else r[k] for r in bootpoints], [2.5,97.5]).tolist()
                 for k in scored['metrics']}
    for k, quantiles in intervals.items():
        np.testing.assert_allclose(quantiles, scored['song_bootstrap95'][k], rtol=0, atol=1e-12)
    m = metrics(pooled)
    passed = (m['raw_pitch']>=.20 and m['voiced_precision']>.60 and
              all(intervals[k][0]>0 for k in ('above_previous', 'above_best_shift', 'distinct_vocal_advan')))
    assert passed == scored['passes']
    prior = set(overlap['prior_stem_calibration_test_members'])
    new_keys = [k for k, r in rows.items() if r['name'] not in prior]
    remaining = {k:sum(recomputed[i][k] for i in new_keys) for k in pooled}
    receipt = dict(archive=overlap, direct_word_inputs=corpus, signed_waveform=sound,
                   outside_prior_eight=dict(tracks=len(new_keys), counts=remaining, measures=metrics(remaining)), forecasts_sha256=checked(HERE/'forecasts.json'),
                   results_sha256=checked(HERE/'results.json'), auditor_sha256=checked(Path(__file__)),
                   test_target_sha256=truth_pins, totals=pooled, measures=m, lower_and_upper_song_bootstrap=intervals,
                   checked_tracks=len(rows), checked_per_track_counts=len(pooled)*len(rows),
                   checked_per_track_ratios=len(m)*len(rows), checked_bootstrap_intervals=len(intervals),
                   held_out_gate=passed)
    (HERE/'audit.json').write_text(json.dumps(receipt, indent=2, allow_nan=False)+'\n')


if __name__ == '__main__':
    audit()
