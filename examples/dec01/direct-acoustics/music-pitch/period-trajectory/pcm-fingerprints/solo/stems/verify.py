"""Independent scalar source and clock recount, with correlation-matrix partials."""
from collections import Counter
import hashlib
import json
import subprocess
from math import isfinite, log2
from pathlib import Path

import numpy as np
from scipy.signal import periodogram, resample_poly

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[7] / 'work/dec02-spectrum/music-period-trajectory/pcm-fingerprints/solo/stems'
SHIFTS = {'match': (0, 0), 'early': (-100, 0), 'late': (100, 0),
          'octave_minus': (0, -1200), 'octave_plus': (0, 1200), 'folded': (0, 0)}


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def recount(q, target):
    counts = Counter()
    for i, val in enumerate(q):
        if not isfinite(val):
            continue
        eligible = all(isfinite(target[(i + s) % len(q)]) for s in [-100, 0, 100])
        for name, (shift, delta) in SHIFTS.items():
            ref = target[(i+shift) % len(q)]
            if not isfinite(ref):
                continue
            cents = 1200*log2(float(val)/float(ref)) + delta
            if name == 'folded':
                cents -= 1200*round(cents/1200)
            hit = abs(cents) <= 100
            counts[name, 'n'] += 1
            counts[name, 'hit'] += hit
            if eligible and name in ('match', 'early', 'late'):
                counts['common-'+name, 'n'] += 1
                counts['common-'+name, 'hit'] += hit
    return counts


def distinct(q, voice, bass):
    counts = Counter()
    for val, v, b in zip(q, voice, bass):
        if all(map(isfinite, [val, v, b])) and abs(1200*log2(float(v)/b)) > 200:
            counts['n'] += 1
            counts['voice'] += abs(1200*log2(float(val)/v)) <= 100
            counts['bass'] += abs(1200*log2(float(val)/b)) <= 100
    return counts


def partial(x, y, z):
    corr = np.corrcoef(np.stack([x, y, z]))
    a, b, c = corr[0, 1], corr[0, 2], corr[1, 2]
    return (a-b*c)/np.sqrt((1-b*b)*(1-c*c))


def verify_energy(sets, result):
    """Reconstruct every dB bin with a standard one-sided power spectrum."""
    native = OUT/'native.npz'
    stems = OUT/'separated.npz'
    assert digest(native) == result['native']['native_sha256']
    assert digest(stems) == result['reference']['stem_sha256']
    with np.load(native, allow_pickle=False) as a, np.load(stems, allow_pickle=False) as b:
        mixed = resample_poly(a['mixed'].astype(float)/32768, 1, 2).astype('f4')
        voice = resample_poly(b['voice'], 160, 441).astype('f4')
        residual = resample_poly(b['mix'], 160, 441).astype('f4') - voice
    total = 0
    for name, (q, r) in sets.items():
        n = len(q['observed'])
        row = result['coverage'][name]
        base = row['elapsed_start']
        ref = row['archive_start'] - result['reference']['crop'][0]
        for source, start, saved in ((mixed, base, q['mixed_db']), (voice, ref, r['voice_db']),
                                     (residual, ref, r['accompaniment_db'])):
            pos = round(start*16000)
            frames = source[pos:pos+n*320].reshape(n, 320).astype(float)
            win = np.hanning(320)
            hz, psd = periodogram(frames, 16000, window=win, detrend=False, scaling='spectrum')
            power = psd[:, (hz >= 300) & (hz <= 3000)].sum(axis=1)*sum(win)**2/2
            db = 10*np.log10(np.maximum(1e-20, power.reshape(-1, 10).mean(axis=1)))
            np.testing.assert_allclose(db, saved, atol=1e-9, rtol=0)
            total += len(db)
    return total


def edge(points, end, size):
    if end < size or not (isfinite(points[end]) and isfinite(points[end-size])):
        return None
    value = 1200*log2(float(points[end])/points[end-size])
    return 1 if value >= 25 else (-1 if value <= -25 else 0)


def direction_counts(sets, keys, arm, role, lag):
    counts = Counter()
    for k in keys:
        q, r = sets[k]
        qf, rf = q[arm], r[role]
        for i in range(lag, len(qf)):
            if not q['observed'][i-lag:i+1].all():
                continue
            candidate = edge(qf, i, lag)
            if candidate is None:
                continue
            tests = {s:edge(rf, (i+o) % len(rf), lag)
                     for s, o in [('match', 0), ('early', -100), ('late', 100)]}
            common = candidate != 0 and all(t not in (None, 0) for t in tests.values())
            for s, truth in tests.items():
                if truth is None:
                    continue
                counts[s, 'finite'] += 1
                if truth and candidate:
                    counts[s, truth, candidate] += 1
                    if common:
                        counts[s, 'common', truth, candidate] += 1
    return counts


def verify_direction(sets):
    nchecks = 0
    for lag, prefix in [(1, 'direction'), (25, 'note-interval')]:
        result = json.loads((HERE/f'{prefix}.json').read_text())
        assert digest(HERE/f'{prefix}-protocol.md') == result['protocol']
        assert digest(HERE/f'{prefix}-controls.json') == result['calibration_sha256']
        assert digest(HERE/'results.json') == result['absolute_pitch_sha256']
        assert digest(HERE/'direction.py') == result['code_sha256']
        for arm in result['results']['primary']:
            for role in ['voice', 'bass']:
                sections = {k:direction_counts(sets, [k], arm, role, lag) for k in sets}
                for panel, vals in result['results'].items():
                    c = sections[panel] if panel != 'primary' else sections['first-half']+sections['second-half']
                    row = vals[arm][role]
                    for shift in ('match', 'early', 'late'):
                        m = row['by_placement'][shift]
                        assert m['finite_pairs'] == c[shift, 'finite']
                        for tag, named in [((), 'by_placement'), (('common',), 'common_denominator')]:
                            matrix = [[c[(shift, *tag, a, b)] for b in (-1, 1)] for a in (-1, 1)]
                            assert matrix == row[named][shift]['rows_reference_cols_native_fall_rise']
                            nchecks += 1
    return nchecks


def check_excerpt(result):
    path = HERE/'mothers-voice-repeat-rate-0-110s.flac'
    native = OUT/'native.npz'
    assert digest(native) == result['native']['native_sha256']
    with np.load(native, allow_pickle=False) as source:
        samples = source['oscillator'][:110*32000].astype('<i2')
    audio = subprocess.check_output(['ffmpeg', '-nostdin', '-v', 'error', '-i', str(path),
                                     '-map', '0:a:0', '-f', 's16le', '-'])
    assert len(samples) == 3520000 and audio == samples.tobytes()
    return dict(file=path.name, flac_sha256=digest(path), native_signed_pcm_sha256=hashlib.sha256(audio).hexdigest(),
                samples=len(samples), full_signed_wav_sha256=result['native']['oscillator_sha256'])


def main():
    result = json.loads((HERE/'results.json').read_text())
    assert digest(HERE/'protocol.md') == result['protocol']
    assert digest(HERE/'run.py') == result['code']
    assert digest(OUT/'results.json') == digest(HERE/'results.json')
    sets = {}
    counts = {}
    contrasts = {}
    checks = Counter()
    for key in ('first-half', 'second-half', 'adjacent'):
        qfile, rfile = OUT/f'query-{key}.npz', OUT/f'target-{key}.npz'
        assert digest(qfile) == result['query']['rows'][key]
        assert digest(rfile) == result['targets']['rows'][key]
        with np.load(qfile, allow_pickle=False) as a, np.load(rfile, allow_pickle=False) as b:
            q, r = dict(a), dict(b)
        sets[key] = q, r
        for arm in result['pitch_results'][key]:
            contrasts[key, arm] = distinct(q[arm], r['voice'], r['bass'])
            for role in ('voice', 'bass'):
                counts[key, arm, role] = recount(q[arm], r[role])
    for name, metrics in result['pitch_results'].items():
        keys = ['first-half', 'second-half'] if name == 'primary' else [name]
        for arm, vals in metrics.items():
            distinct_counts = sum((contrasts[k, arm] for k in keys), Counter())
            for role, other in [('voice', 'bass'), ('bass', 'voice')]:
                count = sum((counts[k, arm, role] for k in keys), Counter())
                def pct(test):
                    return count[test, 'hit']/count[test, 'n'] if count[test, 'n'] else 0
                for test in SHIFTS:
                    stored = vals[role]['results'][test]
                    assert count[test, 'n'] == stored['joint_words'] and count[test, 'hit'] == stored['hits']
                    checks['pitch_hit_denominator'] += 1
                for test in ('match', 'early', 'late'):
                    stored = vals[role]['results']['same_denominator_wrong_time'][test]
                    assert count['common-'+test, 'n'] == stored['joint_words']
                    assert count['common-'+test, 'hit'] == stored['hits']
                    checks['common_denominator'] += 1
                role_stats = vals['distinct_roles'][role]
                assert distinct_counts['n'] == role_stats['joint_words']
                assert distinct_counts[role] == role_stats['hits']
                checks['distinct_role_hit_denominator'] += 1
                has_data = all(counts[k, arm, role]['match', 'n'] > 0 for k in keys)
                credible = (has_data and count['match', 'n'] >= 75 and pct('match') >= .30 and
                            pct('match') - max(pct('early'), pct('late')) >= .10 and
                            pct('match') > max(pct('octave_plus'), pct('octave_minus')))
                assert credible == vals[role]['passed_time_pitch']
                declared = credible and distinct_counts['n'] >= 25 and (
                    (distinct_counts[role]-distinct_counts[other])/distinct_counts['n'] >= .15)
                assert declared == vals[role]['source_attributable']
                checks['pitch_and_attribution_decisions'] += 2
        for role, other in [('voice_db', 'accompaniment_db'), ('accompaniment_db', 'voice_db')]:
            for trial, index in [('match', 0), ('early', -10), ('late', 10)]:
                triples = []
                for k in keys:
                    q, r = sets[k]
                    for i in range(len(q['mixed_db'])):
                        if q['observed'][10*i:10*i+10].all():
                            j = (i+index) % len(r[role])
                            triples.append([q['mixed_db'][i], r[role][j], r[other][j]])
                value = partial(*np.asarray(triples).T)
                assert abs(value-result['energy_results'][name]['partial_pearson'][role][trial]) < 1e-12
                checks['partial_correlations'] += 1
    checks['envelope_power_bins'] = verify_energy(sets, result)
    checks['direction_tables'] = verify_direction(sets)
    receipt = dict(results_sha256=digest(HERE/'results.json'), verifier_sha256=digest(Path(__file__)),
                   checked=dict(checks), total=sum(checks.values()), oscillator_excerpt=check_excerpt(result))
    (HERE/'verification.json').write_text(json.dumps(receipt, indent=2)+'\n')


if __name__ == '__main__':
    main()
