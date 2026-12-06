"""Shared builders and oracles of the step-4b tests (ANALYSIS-SPEC section 5 and the checks of 7). Not a test module.

Everything here constructs inputs or computes an expected value by a plain loop, an exact rational computation or a float formula
written from the spec text; nothing is taken from the drift or checks modules under test (they appear only where a test calls them)."""
import datetime as dt
import random
import sys
from fractions import Fraction
from math import comb
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
M1 = HERE.parent
for _p in (str(M1), str(HERE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import step4a_support as S  # noqa: E402

# 5.2 and 5.3, written out here again so a test does not read them from the module under test
EDGES = [1, 2, 3, 4, 5, 7.5, 10, 15, 20, 30, 40, 50, 60]
REF_HIST5 = [19, 8, 8, 2, 9, 24, 19, 88, 75, 69, 32, 137, 60, 2]
CLASS_NAMES = ['ACELP', 'HQ', 'TCX20', 'other']
LABELS = ['speech', 'music-TCX-heavy', 'music-HQ-heavy', 'music-mixed', 'too-few-words']


# ------------------------------------------------------------------------------------------------ oracles of 5.2 and 5.4

def naive_bin(v):
    """The bin of a value by counting the edges at or below it (a value on an edge goes to the bin above it)."""
    return sum(1 for e in EDGES if e <= v)


def f32(x):
    return float(np.float32(x))


def exact_two_sided_p(x, n, num, den):
    """The two-sided exact binomial p-value of x successes in n trials with probability num/den, as an exact rational: the sum of the
    probabilities of all outcomes whose probability does not exceed that of x (scipy's definition, with its relative tolerance 1e-7)."""
    w = [comb(n, i) * num ** i * (den - num) ** (n - i) for i in range(n + 1)]
    bound = w[x] * Fraction(10000001, 10000000)
    return Fraction(sum(v for v in w if v <= bound), den ** n)


def naive_pool(hist, n):
    """The pooling of 5.4 on exact expected counts, written as a list of [observed, expected, alive] cells."""
    q = [Fraction(2 * h + 1, 2 * 559) for h in REF_HIST5]
    cells = [[int(o), n * q[i], True] for i, o in enumerate(hist)]
    for i in range(13, 0, -1):
        if cells[i][1] < 5:
            cells[i - 1][0] += cells[i][0]
            cells[i - 1][1] += cells[i][1]
            cells[i] = [0, Fraction(0), False]
    alive = [i for i, c in enumerate(cells) if c[2]]
    if len(alive) > 1 and cells[0][1] < 5:
        j = alive[1]
        cells[j][0] += cells[0][0]
        cells[j][1] += cells[0][1]
        cells[0] = [0, Fraction(0), False]
    return cells


def naive_chi2(hist, n):
    """(statistic as a float, df) of the pooled Pearson chi-square, exact rationals until the last division."""
    cells = [c for c in naive_pool(hist, n) if c[2]]
    stat = sum(Fraction((c[0] - c[1]) ** 2) / c[1] for c in cells)
    return float(stat), len(cells) - 1


# ------------------------------------------------------------------------------------------------ a synthetic block with truth

LABEL_ROWS = {
    'speech': dict(words=10000, acelp=9300, hq=500, tcx20=200, other=0),
    'music-TCX-heavy': dict(words=8000, acelp=2500, hq=500, tcx20=5000, other=0),
    'music-HQ-heavy': dict(words=8000, acelp=2500, hq=5000, tcx20=500, other=0),
    'music-mixed': dict(words=8000, acelp=2500, hq=3000, tcx20=2500, other=0),
    'too-few-words': dict(words=1500, acelp=1500, hq=0, tcx20=0, other=0),
}


def utc_text_ms(ms):
    return dt.datetime.fromtimestamp(ms // 1000, dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def _role_rows(rng, per_role):
    """A (4, 4) [role][class] matrix whose every role row sums to per_role."""
    rows = []
    for _r in range(4):
        cuts = sorted(rng.randint(0, per_role) for _ in range(3))
        rows.append([cuts[0], cuts[1] - cuts[0], cuts[2] - cuts[1], per_role - cuts[2]])
    return np.array(rows, dtype=np.int64)


def random_block(seed, b0_ms, b1_ms, label_of=None, p=None):
    """A random classified block over [b0_ms, b1_ms): returns a dict with windows (clock.Window list), block (taxonomy.ClassifiedBlock),
    facts ({counter: KeyFacts}), truth (a list of dicts, one per counter on air: window, counter, status, facts), label_rows and accounts
    (coverage.window_accounts). Every group of a window takes the window's label; label_of(i, window) -> label picks it."""
    from m1lib import clock as clk, coverage as cv, taxonomy as tx
    rng = random.Random(seed)
    p = p or {'S1': 0.50, 'S2': 0.10, 'S3': 0.03, 'S4': 0.03, 'S5': 0.14, 'S6': 0.12, 'S7': 0.08}
    windows = clk.block_windows(b0_ms, b1_ms)
    by_window, facts, truth, label_rows = {}, {}, [], []
    for i, w in enumerate(windows):
        label = label_of(i, w) if label_of else rng.choices(LABELS, weights=[6, 1, 1, 1, 1])[0]
        row = dict(LABEL_ROWS[label])
        row.update(start_epoch=w.start_ms // 1000, start_utc=utc_text_ms(w.start_ms), label=label, edge=bool(w.edge),
                   transform_share=None, tcx_share_of_transform=None, hq_share_of_transform=None, hidden_music_words=0)
        label_rows.append(row)
        classes = []
        for c in S.window_counters_naive(w.index):
            status = rng.choices(list(p), weights=list(p.values()))[0]
            if status in ('S1', 'S2'):
                d = S.random_facts(rng, c)
                # a text group's accept flag must follow the rule; the S1/S2 draw above only sets the target mix
                f = tx.make_facts(c, d['accepted'], d['choice'], d['alt_choice'], d['rescue'], d['margin5'], d['margin8'], d['prov'],
                                  rng.random() < 0.75)
                facts[c] = f
                st = 'S1' if f.accepted else 'S2'
                g = tx.GroupClass(
                    counter=c, window=w.index, status=st, stratum=tx.margin8_stratum(f) if st == 'S1' else None,
                    s2_kind=None if st == 'S1' else ('audit_fail' if f.choice == -1 else 'margin_fail'),
                    rescue=int(f.rescue) if st == 'S2' else 0, mixed_rx=int(rng.random() < 0.1), covered=True, held_units=3,
                    in_time_units=3, site_complete={'jl1edu': rng.random() < 0.5, 'edo': rng.random() < 0.5}, late_accepted=None,
                    matrix=_role_rows(rng, 15), e8f7=rng.randint(0, 3))
                if st == 'S1' and f.prov != 'idle' and f.rescue:
                    raise AssertionError('an accepted group has no rescue')
            elif status in ('S3', 'S4'):
                f = None
                g = tx.GroupClass(counter=c, window=w.index, status=status, stratum=None, s2_kind=None, rescue=0, mixed_rx=0,
                                  covered=True, held_units=3, in_time_units=2, site_complete={'jl1edu': False, 'edo': False},
                                  late_accepted=status == 'S3', matrix=_role_rows(rng, 15), e8f7=0)
            elif status == 'S5':
                f = None
                h = rng.choice([1, 2])
                g = tx.GroupClass(counter=c, window=w.index, status='S5', stratum=None, s2_kind=None, rescue=0, mixed_rx=0,
                                  covered=True, held_units=h, in_time_units=h, site_complete={'jl1edu': False, 'edo': False},
                                  late_accepted=None, matrix=_role_rows(rng, 5 * h), e8f7=0)
            else:
                f = None
                g = tx.GroupClass(counter=c, window=w.index, status=status, stratum=None, s2_kind=None, rescue=0, mixed_rx=0,
                                  covered=status == 'S6', held_units=0, in_time_units=0, site_complete={'jl1edu': False, 'edo': False},
                                  late_accepted=None, matrix=np.zeros((4, 4), np.int64), e8f7=0)
            classes.append(g)
            truth.append(dict(window=w.index, counter=c, status=g.status, facts=f, cls=g, label=label, edge=bool(w.edge)))
        by_window[w.index] = classes
    block = tx.ClassifiedBlock(list(windows), by_window, {}, [])
    accounts = cv.window_accounts(block)
    return dict(windows=windows, block=block, facts=facts, truth=truth, label_rows=label_rows, accounts=accounts)


def naive_counts(groups):
    """The drift counts of a list of truth entries (complete_in groups only count), by plain loops from the spec text."""
    out = dict(n=0, accepted=0, hist5=[0] * 14, hist8=[0] * 14, share20=0, audit_fail=0, alt_pass=0, rescue=0, margin_fail=0, idle=0,
               prev_used=0, mixed_receiver=0, S1_m8hi=0, S1_idle=0, choice_hist=[0] * 7)
    for t in groups:
        f = t['facts']
        if t['status'] not in ('S1', 'S2'):
            continue
        idle = f.prov == 'idle'
        m5 = float('inf') if idle else f32(f.margin5)
        m8 = float('inf') if idle else f32(f.margin8)
        out['n'] += 1
        out['accepted'] += int(t['status'] == 'S1')
        out['hist5'][naive_bin(m5)] += 1
        out['hist8'][naive_bin(m8)] += 1
        out['share20'] += int(m8 >= 20)
        if f.choice == -1:
            out['audit_fail'] += 1
            out['alt_pass'] += int(f.alt_choice >= 1)
            out['rescue'] += int(f.choice == -1 and f.alt_choice >= 1 and m5 >= 5.0)
        elif t['status'] == 'S2':
            out['margin_fail'] += 1
        out['idle'] += int(idle)
        out['prev_used'] += int(bool(f.prev_used))
        out['mixed_receiver'] += int(t['cls'].mixed_rx)
        if t['status'] == 'S1':
            out['S1_idle'] += int(idle)
            out['S1_m8hi'] += int((not idle) and m8 >= 5.0)
        if f.choice == 0:
            out['choice_hist'][0] += 1
        elif 1 <= f.alt_choice <= 5:
            out['choice_hist'][f.alt_choice] += 1
        else:
            out['choice_hist'][6] += 1
    return out


def naive_words(groups):
    """Wrx, Wkeyed, Waf, Wmf per class of the S1/S2 groups of the list (a plain loop over the group matrices)."""
    out = {k: [0] * 4 for k in ('Wrx', 'Wkeyed', 'Waf', 'Wmf')}
    for t in groups:
        if t['status'] not in ('S1', 'S2'):
            continue
        m = t['cls'].matrix
        for k in range(4):
            col = int(sum(int(m[r][k]) for r in range(4)))
            out['Wrx'][k] += col
            if t['status'] == 'S1':
                out['Wkeyed'][k] += col
            elif t['cls'].s2_kind == 'audit_fail':
                out['Waf'][k] += col
            else:
                out['Wmf'][k] += col
    return out


# ------------------------------------------------------------------------------------------------ K sets for check C1

def trimodal_k(n, kd_ns=3700000000, off_ns=26650000):
    """K_ns of n E-based units in time order with the trimodal structure of the Dec-4 cells (fixture c1_spread.json: min and max deviation
    +-0.0267 s, spread 0.0395 s): 60 percent of the units at kd -+ off, 40 percent at kd, the pattern repeating every 10 units."""
    pattern = [-1, 1, 0, -1, 1, 0, -1, 1, 0, 0]
    return np.array([kd_ns + off_ns * pattern[i % 10] for i in range(n)], dtype=np.int64)


def naive_spread_s(k):
    """1.4826 x the lower median of abs(K - Kd), by sorting Python ints (written again here, from 7 / fixture c1_spread.json rule)."""
    ks = sorted(int(v) for v in k)
    kd = ks[(len(ks) - 1) // 2]
    dev = sorted(abs(v - kd) for v in ks)
    return 1.4826 * dev[(len(dev) - 1) // 2] / 1e9


def inject_step(k, share, step_s):
    """The step of fixture c1_spread.json: the last round(share * n) units (in time order) shifted by step_s (reproduced exactly on the
    five Dec-4 cells by test_T22_devdata_step_cases_reproduce_the_fixture)."""
    k = np.array(k, dtype=np.int64)
    m = int(round(share * len(k)))
    if m:
        k[len(k) - m:] += int(round(step_s * 1e9))
    return k


def inject_ramp(k, total_s):
    """The ramp of fixture c1_spread.json: K + round(total * rank / (n - 1)) with rank the position in air-time order."""
    k = np.array(k, dtype=np.int64)
    n = len(k)
    rank = np.arange(n)
    return k + np.round(rank / max(n - 1, 1) * total_s * 1e9).astype(np.int64)


def normal_quantile_k(n, sigma_s, kd_ns=3700000000):
    """A deterministic sample with standard deviation sigma_s: the normal quantiles at (i + 0.5) / n, interleaved so that no order is
    implied (no random numbers)."""
    from scipy.stats import norm
    z = norm.ppf((np.arange(n) + 0.5) / n)
    order = np.argsort(np.arange(n) * 7919 % n)
    return kd_ns + np.round(z[order] * sigma_s * 1e9).astype(np.int64)


# ------------------------------------------------------------------------------------------------ cells, sources, keys

def cell_arrival(stem, site, rows, kd_ns=3700000000, khz=6140, **over):
    """An arrival.CellArrival from rows [(counter, phase, t_a_ns, du bytes or int seed, tier)] in file order."""
    import helpers as H
    from m1lib import arrival as ar
    s = H.Src(stem, site, rows)
    fields = dict(stem=stem, site=site, khz=khz, counters=s.counters, phases=s.phases, du=s.du, t_a=s.t_a, tier=s.tier, kd_ns=int(kd_ns),
                  kd_source='own', kd_flags=[], own_kd_ns=int(kd_ns), n_e_units=int((s.tier != 3).sum()), e_valid=True, e_reasons=[],
                  n_outlier=0, n_multi_record=0, multi_dump=False, multi_row_keys=[], implausible=[], n_units_in_file=len(rows))
    fields.update(over)
    return ar.CellArrival(**fields)


def model_ns(c, p, kd_ns):
    """The counter-clock model arrival (T(c) + 400 p) * 10^6 + Kd, an integer."""
    return S.counter_time_ns(c) + 400 * p * 1000000 + int(kd_ns)


def group_key(counter, *, ks=None, accepted=True, choice=0, alt_choice=-1, rescue=0, margin5=30.0, margin8=25.0, margin5_f64=None,
              prov='text', prev_used=True, t_complete_ns=0):
    """A keys.GroupKey for the C9 tests."""
    from m1lib import keys as keymod
    ks = bytes([counter % 251] * 16) if ks is None else bytes(ks)
    return keymod.GroupKey(counter=counter, ks=ks, accepted=bool(accepted), choice=choice, alt_choice=alt_choice, rescue=rescue,
                           margin5=np.float32(margin5), margin8=np.float32(margin8),
                           margin5_f64=float(np.float32(margin5)) if margin5_f64 is None else float(margin5_f64), prov=prov,
                           prev_used=bool(prev_used), t_complete_ns=t_complete_ns, flags=(), ncands=1)


# ----------------------------------------------------------------------------------------------------------- real Dream, prefix runs

def dream_prefix_runner(repo, wav, rx_dir, workdir):
    """run_dream(n_pairs) for check C5's prefix spot check on development data: writes the first n_pairs sample pairs of the 16-bit
    stereo wav (a 44-byte PCM header, 4 bytes per pair, header sizes rewritten) under workdir, runs the Dream of the timing pass
    (command of 2.2 without strace, Dream.ini of the cell's cold pass) there and returns the number of 732-byte records in the dump.
    The driver of step 5 wires its own runner; this one only serves the development-data tests. Nothing is written outside workdir."""
    import os
    import shutil
    import struct
    import subprocess
    workdir = os.path.abspath(workdir)
    os.makedirs(workdir, exist_ok=True)
    shutil.copyfile(os.path.join(rx_dir, 'rf', 'Dream.ini'), os.path.join(workdir, 'Dream.ini'))

    def run(n_pairs):
        n_pairs = int(n_pairs)
        with open(wav, 'rb') as fh:
            head = bytearray(fh.read(44))
            nbytes = 4 * n_pairs
            body = fh.read(nbytes)
        if len(body) != nbytes or head[36:40] != b'data':
            raise ValueError('wav prefix of %d pairs is not available' % n_pairs)
        head[4:8] = struct.pack('<I', 36 + nbytes)
        head[40:44] = struct.pack('<I', nbytes)
        prefix = os.path.join(workdir, 'prefix.wav')
        dump = os.path.join(workdir, 'msc.bin')
        for path in (dump, prefix):
            if os.path.exists(path):
                os.remove(path)
        with open(prefix, 'wb') as fh:
            fh.write(bytes(head) + body)
        env = dict(os.environ, QT_QPA_PLATFORM='offscreen', KCBS_DUMP_MSC=dump, DREAM_FILE_OFFLINE='1')
        cmd = ['nice', '-n', '19', '%s/build/dream-src/dream' % repo, '-c', '6', '--sigsrate', '48000', '-m', '1', '-f', prefix,
               '--mlciter', '1']
        with open(os.path.join(workdir, 'dream.out'), 'wb') as out, open(os.path.join(workdir, 'dream.err'), 'wb') as err:
            rc = subprocess.call(cmd, cwd=workdir, env=env, stdout=out, stderr=err)
        if rc != 0:
            raise RuntimeError('dream exit code %d on a prefix of %d pairs' % (rc, n_pairs))
        size = os.path.getsize(dump) if os.path.exists(dump) else 0
        os.remove(prefix)
        return size // 732
    return run
