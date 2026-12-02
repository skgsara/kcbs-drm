"""Prospective stock-input experiment against radio-observed speech mode sequences."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy.signal import butter, sosfiltfilt

HERE = Path(__file__).resolve().parent
STATION = HERE.parent
ROOT = next(p for p in HERE.parents if (p / '.git').is_dir())
SURVEY = ROOT / 'examples/dec01/direct-acoustics/korean-readback/mode-survey'
sys.path[:0] = [str(STATION), str(SURVEY), str(ROOT / 'scripts')]
from screen import DAY, SPARSE, digest, pcm, save
from survey import decode_header, stock_signalling_table
from evs_direct_acoustics import generic_midframe_pitch, scaled_innovation_energy

PIN = '541eff38049b493c8e5725a7f4e944971a7656ace475d866eb703b02dbf01345'
ENCODER = ROOT / 'work/evs_gcc_independent/EVS_cod'
ARMS = ('untreated', 'minus6', 'plus6', 'level', 'lowpass4500', 'lowpass7500')
CAL = ((6, 12), (38, 51))
HELD = ((57, 76), (95, 114))
COLUMNS = np.arange(33) % 3 != 1
TABLE = stock_signalling_table()


def read(path):
    return json.loads(path.read_bytes())


def sha(a):
    return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()


def panel_name(interval):
    return '-'.join(map(str, interval))


def inventory():
    fit = read(STATION / 'training.json')
    assert digest(ENCODER) == fit['codec']['EVS_cod']
    seven = {r['source'] for r in fit['examples']}
    expanded = STATION / 'expanded-corpus'
    donors = read(expanded / 'training.json')['donors']
    held = [v['identity'] for v in read(expanded / 'station-seal.json')['items'].values()]
    groups = [[r for r in donors if r['source'] in seven], [r for r in donors if r['source'] not in seven], held]
    assert [len(g) for g in groups] == [7, 25, 9]
    assert len({r['source'] for g in groups for r in g}) == 41
    return groups


def adjust(raw, arm):
    x = raw.astype(float)
    if arm == 'minus6' or arm == 'plus6':
        x *= 10 ** ((-6 if arm == 'minus6' else 6) / 20)
    elif arm == 'level':
        size = 12800
        rms = np.sqrt(np.mean(x.reshape(-1, size) ** 2, axis=1))
        gains = np.clip(3276.8 / np.maximum(rms, 1), .5, 2)
        centres = (np.arange(len(gains)) + .5) * size - .5
        x *= np.interp(np.arange(len(x)), centres, gains)
    elif arm.startswith('lowpass'):
        sos = butter(6, int(arm[7:]), fs=32000, output='sos')
        x = sosfiltfilt(sos, x)
    else:
        assert arm == 'untreated'
    rounded = np.rint(x)
    clipped = np.count_nonzero((rounded < -32768) | (rounded > 32767))
    return np.clip(rounded, -32768, 32767).astype('<i2'), float(clipped / len(x))


def mode(octet):
    band, core, code, channel_aware = decode_header(int(octet), TABLE)
    return '/'.join([band, core, code if core == 'ACELP' else core] + (['CA'] if channel_aware else []))


LABELS = [mode(v) for v in range(256)]


def profile(words, mask, coords):
    known = mask[:, 0]
    words, mask, coords = words[known], mask[known], coords[known]
    assert len(coords) and (np.diff(coords) > 0).all()
    labels = [LABELS[v] for v in words[:, 0]]
    families, pairs, durations = Counter(labels), Counter(), Counter()
    start = 0
    for i in range(1, len(words)):
        adjacent = coords[i] == coords[i-1] + 1
        if adjacent:
            pairs[labels[i-1] + '>' + labels[i]] += 1
        if not adjacent or labels[i] != labels[i-1]:
            durations[(labels[i-1], i-start)] += 1
            start = i
    durations[(labels[-1], len(labels)-start)] += 1
    _, energy = scaled_innovation_energy(words, mask)
    _, _, pitch = generic_midframe_pitch(words, mask)
    fields = {}
    for name, values in [('generic_energy_db', energy[(words[:, 0] >> 2) == 0x14]),
                         ('voiced_energy_db', energy[(words[:, 0] >> 2) == 0x16]),
                         ('generic_pitch_hz', pitch)]:
        fields[name] = Counter(map(float, values[np.isfinite(values)]))
    return {'classes': families, 'pairs': pairs, 'duration': durations, **fields}


def rf(projection, origin, intervals):
    with np.load(projection, allow_pickle=False) as src:
        ticks, words, mask = (src[k] for k in ('ticks', 'direct_octets', 'direct_octet_mask'))
    assert not mask[..., ~COLUMNS].any()
    coords = (ticks.astype('i8')[:, None] * 20 + np.arange(20) - origin).ravel()
    words, mask = words.reshape(-1, 33), mask.reshape(-1, 33)
    out = {}
    for a, b in intervals:
        selected = (coords >= 50*a) & (coords < 50*b)
        out[panel_name((a, b))] = profile(words[selected], mask[selected], coords[selected])
    return out


def encode(raw, arm, folder, expected=None):
    samples, clipped = adjust(raw, arm)
    path = folder / 'input.s16le'
    stream = folder / 'encoded.192'
    samples.tofile(path)
    subprocess.run([ENCODER, '-q', '-max_band', 'SWB', '13200', '32', path, stream], check=True, capture_output=True)
    pin = digest(stream)
    if expected is not None and arm == 'untreated':
        assert pin == expected
    rows = np.fromfile(stream, '<u2').reshape(-1, 266)
    assert (rows[:, :2] == [0x6b21, 264]).all() and np.isin(rows[:, 2:], [0x7f, 0x81]).all() and len(rows) == 1200
    # Erase the same eleven columns as the broadcast before examining any payload fields.
    words = np.packbits(rows[50:, 2:] == 0x81, axis=1)
    words[:, ~COLUMNS] = 0
    stats = profile(words, np.broadcast_to(COLUMNS, words.shape), np.arange(50, 1200))
    return stats, {'g192_sha256': pin, 'rounded_overload_fraction': clipped}


def archive(row, arms):
    day, t = row['day'], row['t']
    src = DAY if day == 15 else next(SPARSE.glob(f'kcbs2.2026-11-{day}.*.m4a'))
    raw = pcm(src, t)
    assert sha(raw) == row['source']
    with TemporaryDirectory() as tmp:
        entries = {arm: encode(raw, arm, Path(tmp), row['encoded']) for arm in arms}
    return f'nov{day}-{t}', row['source'], entries


def cohort(rows, arms):
    with ThreadPoolExecutor(max_workers=2) as pool:
        return {name: (pin, entries) for name, pin, entries in pool.map(lambda row: archive(row, arms), rows)}


def total_variation(a, b):
    n, m = a.total(), b.total()
    return .5 * sum(abs(a[k]/n - b[k]/m) for k in sorted(a.keys() | b.keys()))


def distance(a, b):
    return np.array([total_variation(a[k], b[k]) for k in ('classes', 'pairs')])


def quantiles(counter, factor=1):
    if not counter:
        return {'n': 0, 'p10_median_p90': []}
    vals = np.array(sorted(counter))
    expanded = np.repeat(vals, [counter[v] for v in vals])
    return {'n': int(len(expanded)), 'p10_median_p90': (np.quantile(expanded, [.1, .5, .9])*factor).tolist()}


def compact(profiles):
    pooled = {k: sum((p[k] for p in profiles), Counter()) for k in profiles[0]}
    classes = pooled['classes']
    band, family = Counter(), Counter()
    for key, n in classes.items():
        bandwidth, core, coder, *_ = key.split('/')
        band[bandwidth] += n
        family[coder] += n
    runs, by_family = Counter(), {}
    for (key, length), n in pooled['duration'].items():
        runs[length] += n
        by_family.setdefault(key.split('/')[2], Counter())[length] += n
    return {'headers': classes.total(), 'adjacent_pairs': pooled['pairs'].total(),
            'class_changes': sum(n for key, n in pooled['pairs'].items() if len(set(key.split('>'))) > 1),
            'counts_by_bandwidth': dict(sorted(band.items())), 'counts_by_coder_or_transform': dict(sorted(family.items())),
            'counts_by_full_class': dict(sorted(classes.items())), 'observed_class_run_ms': quantiles(runs, 20),
            'observed_class_run_ms_by_family': {k: quantiles(c, 20) for k, c in sorted(by_family.items())},
            **{k: quantiles(pooled[k]) for k in ('generic_energy_db', 'voiced_energy_db', 'generic_pitch_hz')}}


def evidence(cohort_data):
    return {name: {'original_pcm_sha256': pin, 'encodings': {arm: entry[1] for arm, entry in data.items()}}
            for name, (pin, data) in cohort_data.items()}


def train(cohort_data, radio):
    results = {}
    for arm in ARMS:
        scores = [distance(data[arm][0], p) for _, data in cohort_data.values() for p in radio.values()]
        means = np.mean(scores, axis=0)
        clipping = np.mean([data[arm][1]['rounded_overload_fraction'] for _, data in cohort_data.values()])
        results[arm] = dict(mode_tv=float(means[0]), pair_tv=float(means[1]), composite=float(means.mean()),
                            overload_fraction=float(clipping), admissible=bool(clipping <= .01))
    selected = min((a for a in ARMS if results[a]['admissible']), key=lambda a: results[a]['composite'])
    return selected, results


def test(cohort_data, radio, chosen):
    result, passing = {}, []
    for panel, target in radio.items():
        before = np.array([distance(data['untreated'][0], target) for _, data in cohort_data.values()])
        after = np.array([distance(data[chosen][0], target) for _, data in cohort_data.values()])
        change = (before-after).mean(axis=1)
        rng = np.random.default_rng(2951)
        ci = np.quantile(rng.choice(change, (2000, len(change))).mean(axis=1), [.025, .975]).tolist()
        gain, relative = float(change.mean()), float(change.mean() / before.mean())
        pass_group = bool(gain >= .05 and relative >= .2 and ci[0] > 0)
        per_clip = {name: float(delta) for name, delta in zip(cohort_data, change, strict=True)}
        distinct = {name: delta for name, delta in per_clip.items() if name.startswith(('nov19-', 'nov20-'))}
        pass_dates = all(g > 0 for g in distinct.values())
        passing += [pass_group, pass_dates]
        result[panel] = dict(baseline_mode_pair_tv=before.mean(axis=0).tolist(), chosen_mode_pair_tv=after.mean(axis=0).tolist(),
                   baseline=float(before.mean()), chosen=float(after.mean()), absolute_gain=gain, relative_gain=relative,
                   paired_95_percent=ci, gains_by_clip=per_clip, cross_date_gains=distinct, group_gate=pass_group, date_gate=pass_dates)
    return result, all(passing)


def main():
    assert digest(HERE / 'protocol.md') == PIN
    seven, held25, held9 = inventory()
    origin = read(STATION.parent / 'estimator/forecasts.json')['files']['nov28']
    direct = ROOT / origin['direct']['path']
    assert digest(direct) == origin['direct']['sha256']
    training_rf = rf(direct, origin['first'], CAL)
    training = cohort(seven, ARMS)
    chosen, selection = train(training, training_rf)
    train_paper = dict(protocol_sha256=PIN, chosen=chosen, calibration=selection, source_receipts=evidence(training))
    save(HERE / 'selection.json', train_paper)
    print('Sealed selection', chosen, selection, flush=True)
    held_rf = rf(direct, origin['first'], HELD)
    evaluated = list(dict.fromkeys(['untreated', chosen]))
    cohorts = {'calibration7': training, 'held25': cohort(held25, evaluated), 'held9': cohort(held9, evaluated)}
    results, passed = {}, []
    for group in ('held25', 'held9'):
        results[group], ok = test(cohorts[group], held_rf, chosen)
        passed.append(ok)
    zero = np.zeros(24*32000, dtype='<i2')
    noise = np.random.default_rng(2951).normal(size=len(zero))
    noise = np.clip(np.rint(noise*3276.8/np.sqrt(np.mean(noise**2))), -32768, 32767).astype('<i2')
    controls = {}
    with TemporaryDirectory() as tmp:
        for name, samples in [('silence', zero), ('noise', noise)]:
            p, rec = encode(samples, 'untreated', Path(tmp))
            controls[name] = dict(source_sha256=sha(samples), **rec, profile=compact([p]),
                                  composite_by_panel={k: float(distance(p, v).mean()) for k, v in (training_rf | held_rf).items()})
    output = dict(protocol_sha256=PIN, selection_sha256=digest(HERE / 'selection.json'), code_sha256=digest(Path(__file__)),
                  helper_sha256={str(f.relative_to(ROOT)): digest(f) for f in [SURVEY/'survey.py', ROOT/'scripts/evs_direct_acoustics.py', STATION/'screen.py']},
                  encoder_sha256=digest(ENCODER), selected_arm=chosen, passed=all(passed), results=results, controls=controls,
                  radio_source=origin['direct'], first_native_word=origin['first'],
                  radio={k: compact([p]) for k, p in (training_rf | held_rf).items()},
                  comparison={g: {a: compact([d[a][0] for _, d in c.values()]) for a in evaluated} for g, c in cohorts.items()},
                  held_source_receipts={g: evidence(cohorts[g]) for g in ('held25', 'held9')})
    save(HERE / 'results.json', output)
    print('Held gate', output['passed'], flush=True)


if __name__ == '__main__':
    main()
