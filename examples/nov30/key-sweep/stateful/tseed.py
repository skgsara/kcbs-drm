"""Stateful family, part 3: per-group time seeds wider than 32 bits (driver for tscan.c).

    python tseed.py run [--threads 1]     all scan runs (resumable; one json per run in work/key-sweep/stateful/tseed/)
    python tseed.py negative              displaced-window negative (1M unix-ms seeds per generator, 30 days later)
    python tseed.py summary               -> work/key-sweep/stateful/tseed.json

Group time: T(c) = EPOCH + 1200 c ms (common.counter_epoch). Seed encodings:
  ms   unix / ntp (1900) / gps (1980-01-06, +18 leap s) / counter epoch, in ms: union of +/-2 h windows around every
       March group (15.5M seeds each)
  s    the same four epochs in whole seconds: union of +/-1 day windows
  s256 Unix time * 256 (Python 2 random.seed() default, long(time.time()*256)): union of +/-2 h windows
  c    the counter itself in 1.2 s units (counter-epoch seconds / 1.2): +/-1 day (+/-72000)
Generators: java_random, mt19937_64, python_mt, numpy_pcg64, numpy_mt19937 (see tscan.c); 32-bit generators use the
streams low8/top8/le32/be32 (+py_randrange for Python, +jlong_le/jlong_be for Java), 64-bit generators
low8_64/top8_64/le64/be64/h_low8/h_top8/low32_le; strides 1, 2, 3; offsets 0..64.
Targets: the 865 March keys, plain, complemented and bit-reversed (2595), plus 2 keys planted per run by that run's
generator and encoding at real March counters (positive control inside every run).
"""
import hashlib
import json
import subprocess
import sys
import time
from math import exp, log10

import numpy as np

from common import ENCODINGS_MS, OUT, REV8, derangement, dump, group_unix_ms, march_rows, match

TSCAN = OUT / 'tscan'
D = OUT / 'tseed'
GENS = ['java_random', 'numpy_pcg64', 'numpy_mt19937', 'mt19937_64', 'python_mt']
S32 = {'java_random': ['low8', 'top8', 'le32', 'be32', 'jlong_le', 'jlong_be'],
       'python_mt': ['low8', 'top8', 'le32', 'be32', 'py_randrange'],
       'numpy_mt19937': ['low8', 'top8', 'le32', 'be32']}
S64 = ['low8_64', 'top8_64', 'le64', 'be64', 'h_low8', 'h_top8', 'low32_le']
H2 = 2 * 3600 * 1000
DAY_S = 86400


def targets():
    counters, K, _ = march_rows()
    T = np.concatenate([K, 255 - K, REV8[K]])
    return counters, K, T


def runs():
    """(gen, encoding label, unit, lo, hi, seed_of(t_unix_ms) for planting, delta range)."""
    counters, _, _ = targets()
    t = group_unix_ms(counters)
    t0, t1 = int(t.min()), int(t.max())
    out = []
    for g in GENS:
        out.append((g, 'counter_units', int(counters.min()) - 72000, int(counters.max()) + 72001, 'c'))
        for e, f in ENCODINGS_MS.items():
            out.append((g, f'{e}_s', (f(t0) - DAY_S * 1000) // 1000, (f(t1) + DAY_S * 1000) // 1000 + 1, 's'))
        out.append((g, 'unix_s256', (t0 - H2) * 256 // 1000, (t1 + H2) * 256 // 1000 + 1, 's256'))
    for e, f in ENCODINGS_MS.items():
        for g in GENS:
            out.append((g, f'{e}_ms', f(t0) - H2, f(t1) + H2 + 1, 'ms'))
    return out


def seed_of(enc, unit, t_ms, counter):
    if unit == 'c':
        return int(counter)
    f = ENCODINGS_MS[enc.split('_')[0]]
    if unit == 'ms':
        return int(f(t_ms))
    if unit == 's':
        return int(f(t_ms) // 1000)
    if unit == 's256':
        return int(t_ms * 256 // 1000)
    raise ValueError(unit)


def plant(g, enc, unit, lo, hi, counters):
    """Two keys of generator g seeded with the encoded time of two real March groups plus one common offset."""
    h = hashlib.sha256(f'{g}|{enc}'.encode()).digest()
    rows = [h[0] * len(counters) // 256, (h[1] * len(counters) // 256 + 7) % len(counters)]
    span = {'c': 72000, 's': DAY_S, 's256': 2 * 3600 * 256, 'ms': H2}[unit]
    delta = int.from_bytes(h[2:6], 'little') % (2 * span) - span
    streams = S32.get(g, S64)
    st = streams[h[6] % len(streams)]
    stride = 1 + h[7] % 3
    off = h[8] % (20 if st == 'py_randrange' else 49)
    keys = []
    for r in rows:
        c = int(counters[r])
        s = seed_of(enc, unit, int(group_unix_ms(c)), c) + delta
        s = min(max(s, lo), hi - 1)
        out = subprocess.run([str(TSCAN), 'plant', g, str(s), st, str(off), str(stride)], capture_output=True, text=True)
        if out.returncode:  # stream too short for this offset/stride
            off, stride = 0, 1
            out = subprocess.run([str(TSCAN), 'plant', g, str(s), st, str(off), str(stride)], capture_output=True, text=True, check=True)
        keys.append(dict(row=int(r), counter=c, seed=s, stream=st, offset=off, stride=stride, hex=out.stdout.strip()))
    return keys


def parse(text, nreal):
    M, H = [], []
    for line in text.splitlines():
        p = line.split()
        if p[0] == 'M':
            M.append(dict(gen=p[1], enc=p[2], stream=p[3], stride=int(p[4][1:]), offset=int(p[5]), seed=int(p[6]),
                          target=int(p[7]), length=int(p[8]), real=int(p[7]) < nreal))
        elif p[0] == 'H':
            H.append(dict(stream=p[3], stride=int(p[4][1:]), lookups=int(p[6]), hist=[int(x) for x in p[7:]]))
    return M, H


def do_run(g, enc, lo, hi, unit, threads, counters, T, tag=''):
    D.mkdir(parents=True, exist_ok=True)
    name = f'{g}__{enc}{tag}'
    js = D / f'{name}.json'
    if js.exists():
        return json.loads(js.read_text())
    pk = plant(g, enc, unit, lo, hi, counters) if not tag else []
    tb = D / f'{name}.targets.bin'
    allt = np.concatenate([T] + ([np.array([list(bytes.fromhex(p['hex'])) for p in pk], np.uint8)] if pk else []))
    allt.astype(np.uint8).tofile(tb)
    t0 = time.time()
    r = subprocess.run(['nice', '-n', '5', str(TSCAN), 'run', g, str(threads), enc, str(lo), str(hi), str(tb), '6'],
                       capture_output=True, text=True)
    (D / f'{name}.txt').write_text(r.stdout)
    M, H = parse(r.stdout, len(T))
    found = []
    for i, p in enumerate(pk):
        ti = len(T) + i
        found.append(any(m['target'] == ti and m['length'] == 16 and m['seed'] == p['seed'] for m in M))
    lookups = sum(h['lookups'] for h in H)
    ge4 = sum(sum(h['hist']) for h in H)
    res = dict(gen=g, enc=enc, unit=unit, lo=lo, hi=hi, seeds=hi - lo, seconds=round(time.time() - t0, 1), rc=r.returncode,
               targets_real=len(T), planted=pk, planted_found=found, lookups=lookups, ge4_observed=ge4,
               ge4_expected=round(lookups * allt.shape[0] / 2**32, 1),
               real_matches=[m for m in M if m['real']], exact_real=[m for m in M if m['real'] and m['length'] == 16],
               max_real_length=max([m['length'] for m in M if m['real']], default=None), hist=H)
    js.write_text(json.dumps(res))
    print(name, 'seeds', hi - lo, 's', res['seconds'], 'planted', found, 'ge4', ge4, '/', res['ge4_expected'],
          'max_real', res['max_real_length'], flush=True)
    return res


def cmd_run(threads):
    counters, K, T = targets()
    for g, enc, lo, hi, unit in runs():
        do_run(g, enc, lo, hi, unit, threads, counters, T)


def cmd_negative(threads):
    """Displaced window: 1M unix-ms seeds starting 30 days after the last March group. No planted key lies there."""
    counters, K, T = targets()
    t1 = int(group_unix_ms(counters).max()) + 30 * 86400 * 1000
    for g in GENS:
        do_run(g, 'unix_ms', t1, t1 + 1_000_000, 'ms', threads, counters, T, tag='__displaced30d')


def association(matches, counters, permute=None):
    """Group consistency of real candidates: the implied offset seed - seed_of(T(c)) must repeat across >= 2 distinct
    groups for a construction seeded per group. With permute, the targets' counters are deranged."""
    n = len(counters)
    cnt = {}
    for m in matches:
        row = m['target'] % n
        c = counters[permute[row]] if permute is not None else counters[row]
        unit = 'c' if m['enc'] == 'counter_units' else m['enc'].split('_')[-1]
        base = seed_of(m['enc'], unit, int(group_unix_ms(int(c))), int(c))
        key = (m['gen'], m['enc'], m['stream'], m['stride'], m['offset'], m['seed'] - base)
        cnt.setdefault(key, set()).add(row)
    rep = {k: len(v) for k, v in cnt.items() if len(v) >= 2}
    return rep


def cmd_summary():
    counters, K, T = targets()
    res = [json.loads(p.read_text()) for p in sorted(D.glob('*.json'))]
    names = sorted(D.glob('*.json'))
    neg = [r for p, r in zip(names, res) if p.name.endswith('__displaced30d.json')]
    main = [r for p, r in zip(names, res) if not p.name.endswith('__displaced30d.json')]
    n_lookups = sum(r['lookups'] for r in main)
    tuples = n_lookups  # (generator, seed, stream, stride, offset) window positions, each compared with all targets
    planted_ok = all(all(r['planted_found']) and len(r['planted_found']) == 2 for r in main)
    exact = [m for r in main for m in r['exact_real']]
    rows_exact = {m['target'] % len(K) for m in exact}
    allm = [m for r in main for m in r['real_matches']]
    best = max(allm, key=lambda m: m['length'], default=None)
    # chance of any >= L-byte match over every comparison made (Bonferroni over all windows x targets)
    comps = n_lookups * len(T)
    p_best = None
    if best:
        lam = comps * 256.0 ** (-best['length'])
        p_best = 1 - exp(-lam)
    ge4_obs = sum(r['ge4_observed'] for r in main)
    ge4_exp = sum(r['ge4_expected'] for r in main)
    assoc = association(allm, counters)
    rng = np.random.default_rng(7)
    assoc_neg = association(allm, counters, derangement(len(counters), rng))
    # match.score for the strongest near miss: predictions for every March row under its (gen, enc, stream, stride,
    # offset, delta), scored against the true keys with the whole part-3 hypothesis count as family size
    near = None
    if best:
        unit = 'c' if best['enc'] == 'counter_units' else best['enc'].split('_')[-1]
        c_b = int(counters[best['target'] % len(K)])
        delta = best['seed'] - seed_of(best['enc'], unit, int(group_unix_ms(c_b)), c_b)
        pred = []
        for c in counters:
            s = seed_of(best['enc'], unit, int(group_unix_ms(int(c))), int(c)) + delta
            o = subprocess.run([str(TSCAN), 'plant', best['gen'], str(s), best['stream'], str(best['offset']), str(best['stride'])],
                               capture_output=True, text=True, check=True).stdout.strip()
            pred.append(list(bytes.fromhex(o)))
        form = best['target'] // len(K)
        true = [K, 255 - K, REV8[K]][form]
        near = dict(candidate=best, delta=delta, score=match.score(np.array(pred, np.uint8), true, max(1, tuples)))
    negr = dict(runs=len(neg), exact=sum(len(r['exact_real']) for r in neg),
                ge4_observed=sum(r['ge4_observed'] for r in neg), ge4_expected=round(sum(r['ge4_expected'] for r in neg), 1),
                max_length=max([r['max_real_length'] or 0 for r in neg], default=0))
    out = dict(runs=len(main), seeds_scanned=sum(r['seeds'] for r in main), window_positions=n_lookups,
               targets=len(T), comparisons=comps, tuples_tested=tuples, planted_found_all=planted_ok,
               ge4_observed=ge4_obs, ge4_expected=round(ge4_exp, 1),
               exact_real_matches=exact, march_groups_with_exact=len(rows_exact), hit=len(rows_exact) >= 2,
               strongest=dict(candidate=best, p_bonferroni=p_best, log10_lambda=None if not best else log10(comps) - best['length'] * log10(256)),
               near_miss_match_score=near, association_repeats=assoc, association_repeats_deranged=assoc_neg,
               negative_displaced=negr,
               per_run=[dict(gen=r['gen'], enc=r['enc'], seeds=r['seeds'], lo=r['lo'], hi=r['hi'], planted_found=r['planted_found'],
                             ge4=r['ge4_observed'], ge4_expected=r['ge4_expected'], max_real=r['max_real_length'],
                             seconds=r['seconds']) for r in main])
    dump('tseed.json', out)
    print(json.dumps({k: v for k, v in out.items() if k != 'per_run'}, indent=1, default=str))


if __name__ == '__main__':
    th = int(sys.argv[sys.argv.index('--threads') + 1]) if '--threads' in sys.argv else 1
    {'run': lambda: cmd_run(th), 'negative': lambda: cmd_negative(th), 'summary': cmd_summary}[sys.argv[1]]()
