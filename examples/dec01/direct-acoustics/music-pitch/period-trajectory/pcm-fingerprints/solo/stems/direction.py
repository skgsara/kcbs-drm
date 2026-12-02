"""Registered adjacent-change test with same-time, displaced and distinct-role controls."""
import numpy as np

from run import ARMS, BASE, CAL, HERE, OUT, PREVIOUS, ROLES, SECTIONS, checked, read, save, sha

PROTOCOL = '364dc64777847845270bfa4a10ece839c67ee8021f5bc417bf0f0728df6716f6'
CALIBRATION = '44109d4de3ad0f393c0fe6b9089553db6285796955ba44ed00033ebb4bba20a7'
INTERVAL = 'd2a707b29048541d213a79473fd31d949bc2fc7894d8631b213aa21cc092532a'
SHIFTS = {'match': 0, 'early': 100, 'late': -100}


def slopes(hz, lag=1, observed=None):
    delta = np.r_[np.full(lag, np.nan), 1200*np.log2(hz[lag:]/hz[:-lag])]
    if observed is not None:
        missing = np.r_[0, np.cumsum(~observed)]
        forbidden = missing[lag+1:] != missing[:-lag-1]
        delta[lag:] = np.where(forbidden, np.nan, delta[lag:])
    return np.where(np.isnan(delta), np.nan, (delta >= 25).astype(int) - (delta <= -25).astype(int))


def statistic(q, t, allowed):
    finite = np.isfinite(q) & np.isfinite(t) & allowed
    active = finite & (q != 0) & (t != 0)
    mat = np.zeros((2, 2), dtype='i8')
    np.add.at(mat, ((t[active] > 0).astype(int), (q[active] > 0).astype(int)), 1)
    n = int(mat.sum())
    by_direction = mat.sum(axis=1)
    recalls = [int(mat[i, i])/int(v) for i, v in enumerate(by_direction) if v]
    return dict(finite_pairs=int(finite.sum()), ties=int(finite.sum())-n, eligible=n,
                rows_reference_cols_native_fall_rise=mat.tolist(),
                agreement=int(np.trace(mat))/n if n else None,
                balanced_accuracy=sum(recalls)/2 if len(recalls) == 2 else None)


def score(keys, series, required_sections=None):
    if required_sections is None:
        required_sections = len(keys)
    obs, targets, eligibility = [], {k:[] for k in SHIFTS}, []
    for key in keys:
        q, r = series[key]
        obs.append(q)
        eligibility.append({})
        for name, shift in SHIFTS.items():
            t = np.roll(r, shift)
            targets[name].append(t)
            eligibility[-1][name] = np.isfinite(q) & np.isfinite(t) & (q != 0) & (t != 0)
    available = {k:int(m['match'].sum()) for k, m in zip(keys, eligibility)}
    common = np.concatenate([a['match'] & a['early'] & a['late'] for a in eligibility])
    q = np.concatenate(obs)
    all_rows = {}
    comparable = {}
    for name in SHIFTS:
        r = np.concatenate(targets[name])
        all_rows[name] = statistic(q, r, np.ones(len(r), bool))
        comparable[name] = statistic(q, r, common)
    m = all_rows['match']
    downs, ups = map(sum, m['rows_reference_cols_native_fall_rise'])
    a = m['balanced_accuracy']
    wrong = [all_rows[k]['balanced_accuracy'] for k in ('early', 'late')]
    passed = (a is not None and all(w is not None for w in wrong) and m['eligible'] >= 75 and
              min(downs, ups) >= 10 and sum(n > 0 for n in available.values()) >= required_sections and
              a >= .60 and a - max(wrong) >= .10)
    return dict(by_placement=all_rows, common_denominator=comparable, section_correct_pairs=available,
                direction_supported=bool(passed))


def calibration(lag=1):
    checked(HERE/'direction-calibration.md', CALIBRATION)
    previous = read(checked(BASE/'results.json', PREVIOUS))
    seals = previous['seals']
    probes = read(checked(CAL/'probe-seal.json', seals['probe']))['rows']
    target = read(checked(CAL/'controls-target-seal.json', seals['controls-target']))['rows']
    pairs = read(CAL/'probe-key.json')
    values = {}
    for probe, pair in pairs.items():
        role, song = pair['role'], pair['song']
        q = probes[probe]
        truth = target[song]
        fixed = slopes(np.load(checked(CAL/q['file'], q['sha256']), allow_pickle=False), lag)
        with np.load(checked(CAL/truth['file'], truth['sha256']), allow_pickle=False) as r:
            for stem in ROLES:
                values.setdefault((role, stem), {})[song] = fixed, slopes(r[stem], lag)
    result = {role:{stem:score(list(values[role, stem]), values[role, stem], 3)
                           for stem in ROLES} for role in ROLES}
    name = 'direction' if lag == 1 else 'note-interval'
    save(HERE/f'{name}-controls.json', dict(protocol=CALIBRATION if lag == 1 else INTERVAL,
            parent_seals=seals, lag_words=lag, controls=result))
    return result


def evaluate(lag):
    checked(HERE/'direction-protocol.md', PROTOCOL)
    checked(HERE/'note-interval-protocol.md', INTERVAL)
    name_prefix = 'direction' if lag == 1 else 'note-interval'
    cal = calibration(lag)
    src = read(HERE/'results.json')
    values = {}
    for k in SECTIONS:
        with np.load(checked(OUT/f'query-{k}.npz', src['query']['rows'][k]), allow_pickle=False) as q, \
             np.load(checked(OUT/f'target-{k}.npz', src['targets']['rows'][k]), allow_pickle=False) as r:
            for arm in ARMS:
                for role in ROLES:
                    values.setdefault((arm, role), {})[k] = slopes(q[arm], lag, q['observed']), slopes(r[role], lag)
    results = {}
    for name, pitch in src['pitch_results'].items():
        keys = ['first-half', 'second-half'] if name == 'primary' else [name]
        results[name] = {}
        for arm in ARMS:
            results[name][arm] = {}
            for role in ROLES:
                row = score(keys, values[arm, role])
                simple_role = (pitch[arm][role]['source_attributable'] and
                               pitch[arm]['distinct_roles'][role]['joint_words'] >= 75)
                row['source_attributable_75_distinct_words_without_direction'] = simple_role
                row['strict_source_direction_attributable'] = bool(simple_role and row['direction_supported'] and
                    cal[role][role]['direction_supported'])
                results[name][arm][role] = row
    data = dict(protocol=PROTOCOL if lag == 1 else INTERVAL, lag_words=lag, absolute_pitch_sha256=sha(HERE/'results.json'), code_sha256=sha(__file__),
                calibration_sha256=sha(HERE/f'{name_prefix}-controls.json'), results=results)
    save(HERE/f'{name_prefix}.json', data)
    save(OUT/f'{name_prefix}.json', data)


if __name__ == '__main__':
    for lag in (1, 25):
        evaluate(lag)
