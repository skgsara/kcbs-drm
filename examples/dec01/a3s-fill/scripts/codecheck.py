"""Code checks for the A3.S-fill study (before the freeze).  Never a registered measurement.

    python3 examples/dec01/a3s-fill/scripts/codecheck.py static --out results/codecheck_static.json
        1. the copied A1 code and the copied mode table match their originals (ast) and behave identically;
        2. construction checks and the leak-test positive control on two whole PRIOR-pool streams (no decoding);
        3. mutation tests: deliberately broken builders must be caught by the construction checks;
        4. decision-rule self-test on synthetic tables: every outcome branch of both decisions is reached, every
           headline flag fires, and summarize() itself gives INVALID on a C1 or a C4 failure and flags a dense-grid
           outcome change (fully synthetic records and a synthetic A1 receipt); the wrong-mask (a3sr_) quantities
           take values that the donor fill's values cannot give; registered_summary() on a temporary folder carries
           the summarizer's gate receipts beside the driver's (from records, FAILED files and run-log start lines)
           and every key protocol section 9 lists;
        5. the incomplete-run rule: FAILED records for 3 unfinished attempts, a stream hash mismatch and an error on
           the third attempt (dummy stand-in files in a temporary folder; no eval stream is opened), and the
           INVALID summary they give;
        6. refusals: the registered driver's and summarizer's gates refuse before the freeze; the E1 gate refuses
           unless no E1 driver process runs AND E1's completion receipt exists (synthetic argument lists, a synthetic
           process table, synthetic receipt paths, and live), and --allow-beside-e1 bypasses both with 1 worker
           only; preflight --write refuses an existing manifest.
    python3 examples/dec01/a3s-fill/scripts/codecheck.py a1repro FILE [FILE ...] --out results/codecheck_a1repro.json
        control C1 on run_fill.py --codecheck --pool eval --a1-only files: A1's published rows reproduced.
"""
import argparse
import ast
import inspect
import json
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
import os
for _v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[_v] = '1'      # one CPU per process (budget and determinism); set before numpy loads
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402
import fill_lib as fl  # noqa: E402
import summarize_fill as sf  # noqa: E402

STEADY = fl.ROOT / 'examples/nov30/byte-sensitivity/steady.py'
BENCH = fl.ROOT / 'scripts/build_mask_benchmark.py'
PRIOR = ('librivox-ko-hyun-02', 'wjs-01-happy-country')


def fn_dump(tree, name, rename=None):
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == name:
            if rename:
                node = ast.parse(ast.unparse(node).replace('def %s(' % name, 'def %s(' % rename, 1)).body[0]
            return ast.dump(node, include_attributes=False)
    raise KeyError(name)


def own_dump(fn):
    return ast.dump(ast.parse(inspect.getsource(fn)).body[0], include_attributes=False)


def assign_value(tree, name):
    for node in tree.body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], 'id', None) == name:
            return node.value
    raise KeyError(name)


def check_copies():
    out = {}
    st = ast.parse(STEADY.read_text())
    out['a1_strategy_frames_ast_equal'] = fn_dump(st, 'strategy_frames', 'a1_strategy_frames') == own_dump(fl.a1_strategy_frames)
    for f in ('decode', 'metrics', 'equivalent_erasure'):
        out['%s_ast_equal' % f] = fn_dump(st, f) == own_dump(getattr(fl, f))
    consts = {}
    for c in ('RATE', 'KEYED', 'SPEECH', 'HIDDEN', 'ERASURE'):
        consts[c] = ast.dump(assign_value(st, c)) == ast.dump(ast.parse(
            [line for line in inspect.getsource(fl).splitlines() if line.startswith(c + ' = ')][0]).body[0].value)
    out['constants_ast_equal'] = consts
    out['L_equal'] = fl.L == fl.RATE // 50 == 640
    out['evs_dec_path_equal'] = fl.EVS_DEC.resolve() == (STEADY.resolve().parents[3] / 'work/evs_gcc_independent/EVS_dec').resolve()
    import evs_candidates
    out['write_g192_same_object'] = fl.write_g192 is evs_candidates.write_g192
    bt = ast.parse(BENCH.read_text())
    names = ast.literal_eval(assign_value(bt, 'MODE_NAMES'))
    out['mode_names_equal'] = names == fl.MODE_NAMES
    out['mode_family_ast_equal'] = fn_dump(bt, 'mode_family') == own_dump(fl.mode_family)
    ns = {'MODE_NAMES': names}
    exec(compile(ast.Module(body=[n for n in bt.body if isinstance(n, ast.FunctionDef) and n.name == 'mode_family'],
                            type_ignores=[]), str(BENCH), 'exec'), ns)
    out['mode_family_all_256_equal'] = all(ns['mode_family'](m) == fl.mode_family(m) for m in range(256))
    mc = fl.mode_class(np.arange(256))
    out['mode_class_counts'] = {k: int((mc == k).sum()) for k in ('acelp', 'ina', 'mdct', 'unknown')}
    out['is_acelp_consistent'] = bool(np.array_equal(fl.is_acelp(np.arange(256)), np.isin(mc, ['acelp', 'ina'])))
    out['ok'] = all(v if isinstance(v, bool) else all(v.values()) for k, v in out.items() if k != 'mode_class_counts')
    return out


def load_prior(name):
    p = fl.STREAMS_PRIOR / ('%s.npz' % name)
    import preflight
    assert preflight.sha256(p) == fl.CODECHECK_PRIOR_SHA256[name], p
    return np.load(p)['frames']


def check_construction_prior():
    sys.path.insert(0, str(STEADY.parent))
    import steady                                      # original A1 harness (no bytecode is written)
    out = {}
    extra_a1 = [('r1_random', 0), ('early_late_rand', 0), ('early_late_donor', 0), ('all_random', 1), ('prefix_6', 0)]
    for name in PRIOR:
        fr = load_prior(name)
        ok, rep = fl.check_construction(fr, name, fl.plan(name), a1_builder=steady.strategy_frames)
        # A1's other strategies, compared with the original function only (they are not part of the plan)
        same = {}
        for s, d in extra_a1:
            fa, ga = fl.a1_strategy_frames(fr, s, fl.strategy_rng(name, s, d))
            fo, go = steady.strategy_frames(fr, s, fl.strategy_rng(name, s, d))
            same['%s/%d' % (s, d)] = bool(np.array_equal(fa, fo) and np.array_equal(ga, go))
        out[name] = dict(ok=ok, strategies=len(rep), failures={k: v for k, v in rep.items() if not v['ok']},
                         a1_identical_all=all(v.get('a1_copy_identical', True) for v in rep.values()),
                         a1_other_strategies_identical=same, leak_positive_control=fl.leak_positive_control(fr, name),
                         describe=fl.describe(fr))
    out['ok'] = all(v['ok'] and v['a1_identical_all'] and all(v['a1_other_strategies_identical'].values())
                    and v['leak_positive_control'] for k, v in out.items() if k in PRIOR)
    return out


def check_mutations():
    """Each mutant must make check_construction fail on the named property."""
    fr = load_prior(PRIOR[0])
    name = PRIOR[0]
    plan = [('r1_mode', 0), ('a3s_j2hi', 0), ('a3s_fill0', 0), ('a3sr_j0j2', 0)]
    res = {}
    orig_donor, orig_build = fl.donor_rows, fl.build

    def donor_hidden(rows, r, j, n):              # role 2 late bytes from the role-1 frame (hidden positions)
        if r == 2 and j >= 5:
            return rows - 1
        return orig_donor(rows, r, j, n)

    def build_truth_leak(frames, s, rng, rx):     # role-3 j1 copied from the truth (an oracle donor)
        f, g = orig_build(frames, s, rng, rx)
        if s.startswith('a3s'):
            n = len(frames) // 60 * 60
            rows = np.arange(3, n, 4)
            f[rows, 1 + fl.KEYED[1]] = frames[rows, 1 + fl.KEYED[1]]
        return f, g

    def build_no_mdct_erase(frames, s, rng, rx):  # forgets to conceal role-1 MDCT frames
        f, g = orig_build(frames, s, rng, rx)
        n = len(frames) // 60 * 60
        g[np.arange(1, n, 4)] = True
        return f, g

    def build_class_wrong(frames, s, rng, rx):    # class bits taken from the donor instead of the truth
        f, g = orig_build(frames, s, rng, rx)
        if s == 'a3s_j2hi':
            n = len(frames) // 60 * 60
            rows = np.arange(2, n, 4)
            c = 1 + fl.KEYED[2]
            f[rows, c] = rx[rows - 1, c]
        return f, g
    mutants = (('rx_leak', 'no_rx_leak', donor_hidden, None), ('truth_leak', 'no_truth_leak', None, build_truth_leak),
               ('no_mdct_erase', 'erase_set', None, build_no_mdct_erase),
               ('class_wrong', 'class_exact', None, build_class_wrong))
    for label, prop, dfn, bfn in mutants:
        try:
            if dfn:
                fl.donor_rows = dfn
            if bfn:
                fl.build = bfn
            ok, rep = fl.check_construction(fr, name, plan)
            caught = [k for k, v in rep.items() if not v['ok'] and v.get(prop) is False]
            res[label] = dict(check_failed=not ok, caught_by=prop, strategies_flagged=caught, caught=bool(caught))
        finally:
            fl.donor_rows, fl.build = orig_donor, orig_build
    res['ok'] = all(v['caught'] for v in res.values())
    return res


def synth_tab(music_blind, music_aware, music_conceal, speech_aware, stage_estoi, speech_blind=0.49,
              stage_estoi_r=None, stage_music=None):
    """stage_music: {class: points} added to the a3s_<class> music equivalent erasure (worse by that much than
    r1_mode); default 0."""
    sp, mu = list(fl.SPEECH_SOURCES), list(fl.MUSIC_SOURCES)
    tab = {}
    for i, s in enumerate(mu):
        tab[s] = {'r1_donor': {'eq_erasure_lsd_lo': music_blind[i]}, 'r1_mode': {'eq_erasure_lsd_lo': music_aware[i]},
                  'conceal': {'eq_erasure_lsd_lo': music_conceal[i]}}
        for c in fl.CLASSES:
            tab[s]['a3s_' + c] = {'eq_erasure_lsd_lo': music_aware[i] + (stage_music or {}).get(c, 0.0)}
            tab[s]['a3sr_' + c] = {'eq_erasure_lsd_lo': music_aware[i]}
    for s in sp:
        tab[s] = {'r1_donor': {'estoi': speech_blind}, 'r1_mode': {'estoi': speech_aware}, 'conceal': {'estoi': 0.32}}
        for c in fl.CLASSES:
            tab[s]['a3s_' + c] = {'estoi': stage_estoi.get(c, 0.5)}
            tab[s]['a3sr_' + c] = {'estoi': (stage_estoi_r or {}).get(c, stage_estoi.get(c, 0.5) - 0.01)}
    return tab, sp, mu


def check_decisions():
    """Every outcome of both decision rules is reached on synthetic tables, at and around the thresholds, and every
    headline flag fires where it should (and not where it should not)."""
    cal_ok = {'%s:lsd_lo' % s: True for s in fl.MUSIC_SOURCES}
    cal_bad = dict(cal_ok, **{'librosa-brahms:lsd_lo': False, 'librosa-fishin:lsd_lo': False})
    cal_one = dict(cal_ok, **{'librosa-brahms:lsd_lo': False})
    b = [68.0, 64.0, 62.0, 69.0, 71.0]
    rob_d = [5.0, 5.0, 3.0, -1.0, -1.0]               # median 3 (SHIP) but only 3 of 5 positive: robustness flags
    # (want outcome, kwargs, calibration, flags that must appear (prefixes), flags that must not appear)
    cases = [
        ('SHIP', dict(music_blind=b, music_aware=[x - 3.0 for x in b], music_conceal=b, speech_aware=0.48), cal_ok,
         ['ROBUSTNESS: the bootstrap 95% interval of Dm [3.00, 3.00] includes 3'], ['ROBUSTNESS: only']),
        ('NO_SHIP_MUSIC', dict(music_blind=b, music_aware=[x - 2.99 for x in b], music_conceal=b, speech_aware=0.6),
         cal_ok, [], ['ROBUSTNESS']),
        ('NO_SHIP_SPEECH', dict(music_blind=b, music_aware=[x - 5 for x in b], music_conceal=b, speech_aware=0.4799),
         cal_ok, [], []),
        ('INCONCLUSIVE_CAL', dict(music_blind=b, music_aware=[x - 5 for x in b], music_conceal=b, speech_aware=0.5),
         cal_bad, [], []),
        ('SHIP', dict(music_blind=b, music_aware=[x - 5 for x in b], music_conceal=b, speech_aware=0.5), cal_one,
         [], ['ROBUSTNESS']),
        ('SHIP', dict(music_blind=[float('inf')] + b[1:], music_aware=[70.0] + [x - 4 for x in b[1:]],
                      music_conceal=b, speech_aware=0.5), cal_ok, [], ['ROBUSTNESS: only']),
        ('SHIP', dict(music_blind=b, music_aware=[x - d for x, d in zip(b, rob_d)], music_conceal=b, speech_aware=0.5),
         cal_ok, ['ROBUSTNESS: only 3 of 5', 'ROBUSTNESS: the bootstrap'], []),
        ('NO_SHIP_MUSIC', dict(music_blind=b, music_aware=[x + 1 for x in b], music_conceal=[x - 4 for x in b],
                               speech_aware=0.5), cal_ok,
         ['ROBUSTNESS: only 0 of 5', 'mode-aware fill is worse than all-conceal'], []),
        ('NO_SHIP_MUSIC', dict(music_blind=[68.0, 64.0, 62.0, 69.0, 71.0], music_aware=[58.0, 54.0, 62.0, 68.0, 70.0],
                               music_conceal=b, speech_aware=0.5), cal_ok,
         ['A1-style difference of medians'], []),
        # four infinite paired differences (mode-blind beyond the 75% point on four sources): one finite difference
        # is left, so the bootstrap interval cannot be computed and the interval flag says so
        ('SHIP', dict(music_blind=[float('inf')] * 4 + [68.0], music_aware=[60.0, 56.0, 54.0, 61.0, 65.0],
                      music_conceal=b, speech_aware=0.5), cal_ok,
         ['ROBUSTNESS: the bootstrap 95% interval of Dm is not computable (1 finite'],
         ['ROBUSTNESS: only', 'ROBUSTNESS: the bootstrap 95% interval of Dm [']),
    ]
    res, ok = [], True
    for want, kw, cal, must, mustnot in cases:
        tab, sp, mu = synth_tab(stage_estoi={}, **kw)
        got = sf.decide_fill(tab, cal, sp, mu)
        fl_ = got.get('flags', [])
        f_ok = all(any(f.startswith(m) for f in fl_) for m in must) and \
            not any(f.startswith(m) for f in fl_ for m in mustnot)
        res.append(dict(rule='fill', want=want, got=got['outcome'], Dm=got.get('Dm'), reading=got.get('Dm_reading'),
                        flags=fl_, flags_ok=f_ok))
        ok &= got['outcome'] == want and f_ok
    base = dict(music_blind=b, music_aware=b, music_conceal=b, speech_aware=0.5)
    st_cases = [
        ('FILL_SUFFICES', None, {'fill0': 0.60, 'j2': 0.72}, None, ['under FILL_SUFFICES, class j2 adds'], []),
        ('FILL_SUFFICES', None, {'fill0': 0.60, 'j2': 0.65}, None, [], ['under FILL_SUFFICES']),
        ('STAGE2_PILOT', 'ina_b1', {'fill0': 0.55, 'ina_b1': 0.60, 'j2hi': 0.61, 'j0to4': 0.7}, None, [],
         ['target class worsens music']),
        ('STAGE2_PILOT', 'j2', {'fill0': 0.5, 'j2': 0.61, 'j0j2': 0.65, 'j0to4': 0.7}, None, [], []),
        ('STAGE2_PILOT', 'j0j2', {'fill0': 0.5, 'j2': 0.5999, 'j0j2': 0.62, 'j0to4': 0.7}, None, [], []),
        # the report-only union class never becomes the target
        ('STAGE2_PILOT', 'j0hi_j2hi', {'fill0': 0.5, 'j2hi_inab1': 0.61, 'j0hi_j2hi': 0.62, 'j0to4': 0.7}, None,
         [], ['report-only']),
        ('DROP_J0TO4_ONLY', None, {'fill0': 0.5, 'j2hi_inab1': 0.61, 'j0to4': 0.7}, None,
         ['report-only class j2hi_inab1 reaches 0.60'], []),
        ('DROP_J0TO4_ONLY', None, {'fill0': 0.5, 'j0j2': 0.5999, 'j0to4': 0.60, 'acelp_exact': 0.8}, None, [], []),
        ('DROP_NONE', None, {'fill0': 0.5, 'j0to4': 0.5999, 'acelp_exact': 0.8}, None, [], []),
        # the wrong-mask rest reaches 0.60 for j2: flagged, the outcome stands
        ('DROP_NONE', None, {'fill0': 0.5, 'j2': 0.58, 'j0to4': 0.59}, {'j2': 0.62},
         ['class j2: wrong-mask rest beats', 'class j2 reaches 0.60 only with the wrong-mask rest'], []),
    ]
    # the music guard: the target's donor fill worsens music by 4 points against r1_mode (flagged; outcome stands)
    st_cases = [c + ({},) for c in st_cases] + [
        ('STAGE2_PILOT', 'j2hi', {'fill0': 0.5, 'j2hi': 0.61, 'j0to4': 0.7}, None,
         ['target class worsens music by >= 3 points'], [], {'j2hi': 4.0})]
    for want, target, est, est_r, must, mustnot, mus in st_cases:
        tab, sp, mu = synth_tab(stage_estoi=est, stage_estoi_r=est_r, stage_music=mus, **base)
        got = sf.decide_stage1(tab, sp, mu)
        fl_ = got['flags']
        f_ok = all(any(f.startswith(m) for f in fl_) for m in must) and \
            not any(f.startswith(m) for f in fl_ for m in mustnot)
        res.append(dict(rule='stage1', want=want, want_target=target, got=got['outcome'], got_target=got['target'],
                        music_delta_target=got['music_eq_lsd_lo_delta_vs_r1_mode'].get(target) if target else None,
                        flags=fl_, flags_ok=f_ok))
        ok &= got['outcome'] == want and got['target'] == target and f_ok
    covered_fill = {r['got'] for r in res if r['rule'] == 'fill'}
    covered_st = {r['got'] for r in res if r['rule'] == 'stage1'}
    cover = covered_fill == {'SHIP', 'NO_SHIP_MUSIC', 'NO_SHIP_SPEECH', 'INCONCLUSIVE_CAL'} and \
        covered_st == {'FILL_SUFFICES', 'STAGE2_PILOT', 'DROP_J0TO4_ONLY', 'DROP_NONE'}
    every_outcome_has_consequence = all(k in sf.CONSEQUENCES for k in covered_fill | covered_st | {'INVALID'})
    readings = {r['reading'] for r in res if r['rule'] == 'fill' and r['got'] == 'NO_SHIP_MUSIC'}
    readings_ok = readings == {'small gain, below threshold', 'no gain'}
    return dict(cases=res, all_branches_reached=cover, consequences_defined=every_outcome_has_consequence,
                no_ship_music_readings=sorted(readings), no_ship_music_readings_ok=readings_ok,
                ok=bool(ok and cover and every_outcome_has_consequence and readings_ok))


SYN_LSD_CAL = {0: 1.0, 2: 1.2, 5: 1.5, 10: 2.0, 25: 3.5, 50: 6.0, 60: 6.2, 65: 6.4, 70: 6.6, 75: 8.5}
SYN_ESTOI = dict(fill0=0.40, ina_b1=0.41, j2hi=0.45, j2hi_inab1=0.46, j0hi_j2hi=0.50, j2=0.48, j0j2=0.55, j0to4=0.65,
                 acelp_exact=0.77)
# a3sr_<c> differs from a3s_<c> by class, in speech eSTOI and in lsd_lo, so that the wrong-mask quantities take
# values the donor fill's values cannot give (offsets below 0.03, so no wrong-mask flag fires)
SYN_SR_ESTOI_OFFSET = dict(fill0=-0.010, ina_b1=0.005, j2hi=-0.020, j2hi_inab1=0.015, j0hi_j2hi=-0.025, j2=0.020,
                           j0j2=-0.005, j0to4=0.010)
SYN_SR_LSD_DELTA = dict(fill0=0.05, ina_b1=0.10, j2hi=-0.05, j2hi_inab1=0.15, j0hi_j2hi=0.20, j2=-0.10, j0j2=0.25,
                        j0to4=0.30)


def synth_records():
    """Fully synthetic registered records for all nine sources (every plan row) and a synthetic A1 receipt that
    they reproduce exactly.  Calibration: linear on A1's grid, flatter at the dense points 60-70 (so the dense grid
    moves music equivalent erasure).  Music: r1_donor lsd_lo 6.6 (A1 grid 56.0, dense 70.0), r1_mode 6.4 (54.0,
    65.0): Dm 2.0 -> NO_SHIP_MUSIC on A1's grid, 5.0 -> SHIP on the dense grid.  Speech: r1_mode eSTOI 0.485;
    Stage 1 classes below 0.60 except j0to4 -> DROP_J0TO4_ONLY.  a3s_<c>: eSTOI SYN_ESTOI[c], lsd_lo 6.4 (as
    r1_mode).  a3sr_<c>: eSTOI SYN_ESTOI[c] + SYN_SR_ESTOI_OFFSET[c], lsd_lo 6.4 + SYN_SR_LSD_DELTA[c]."""
    lsd_cal, st_estoi = SYN_LSD_CAL, SYN_ESTOI
    recs = []
    for src in fl.SOURCES:
        speech = src.startswith(fl.SPEECH)
        rows = []
        for s, d in fl.plan(src):
            if s.startswith('erasure_'):
                q = int(s.split('_')[1])
                m = dict(esr_db=-40 + 0.5 * q, segsnr=30 - 0.3 * q, over_p95=1.0, over_max=2.0, lsd_lo=lsd_cal[q],
                         lsd_hi=2 + q / 10)
                if speech:
                    m.update(estoi=0.95 - 0.008 * q, estoi_6s_median=0.95 - 0.008 * q)
            else:
                lo = dict(r1_donor=6.6, r1_mode=6.4, conceal=6.3, r1_exact=6.0).get(s, 6.4)
                if s.startswith('a3sr_'):
                    lo += SYN_SR_LSD_DELTA[s.split('_', 1)[1]]
                m = dict(esr_db=-10.0, segsnr=5.0, over_p95=1.0, over_max=2.0, lsd_lo=lo, lsd_hi=8.0)
                if speech:
                    e = dict(r1_donor=0.49, r1_mode=0.485, conceal=0.32, r1_exact=0.60).get(s)
                    if e is None:
                        c = s.split('_', 1)[1]
                        e = st_estoi[c] + (SYN_SR_ESTOI_OFFSET[c] if s.startswith('a3sr_') else 0.0)
                    m.update(estoi=e, estoi_6s_median=e)
            rows.append(dict(source=src, strategy=s, draw=d, seconds=0.0, identical_to_ref=(s == 'erasure_0'), **m))
        recs.append(dict(source=src, rows=rows, construction_ok=True, leak_positive_control_ok=True,
                         registration=dict(manifest_sha256='m', protocol_sha256='p', git_head='h'),
                         describe=dict(census={'role1': dict(acelp=10, ina=2, mdct=100, unknown=0)},
                                       role1_acelp_with_mdct_donor=1)))
    a1_rows, _ = sf.with_eq([r for rec in recs for r in rec['rows']], fl.ERASURE)
    receipt = dict(rows=[r for r in a1_rows if r['strategy'] in fl.A1_STRATEGIES or r['strategy'].startswith('erasure_')])
    return recs, receipt


WRONGMASK_MUTANTS = {   # summarize_fill source edits that take a wrong-mask (a3sr_) quantity from the donor fill (a3s_)
    'estoi_median_from_donor': ("Er = {c: med([tab[s]['a3sr_' + c]['estoi']",
                                "Er = {c: med([tab[s]['a3s_' + c]['estoi']"),
    'gain_vs_r1_mode_from_donor': ("gain_r = {c: {s: tab[s]['a3sr_' + c]['estoi']",
                                   "gain_r = {c: {s: tab[s]['a3s_' + c]['estoi']"),
    'gain_over_fill0_from_donor': ("_wrongmask_rest={c: Er[c] - Er['fill0'] for c in Er}",
                                   "_wrongmask_rest={c: E[c] - E['fill0'] for c in Er}"),
    'music_delta_from_donor': ("c: med([fdiff(tab[s]['a3sr_' + c]['eq_erasure_lsd_lo']",
                               "c: med([fdiff(tab[s]['a3s_' + c]['eq_erasure_lsd_lo']"),
}


def check_summarize_synthetic(S=None):
    """summarize() end to end on synthetic records: a valid baseline (with the dense-grid flag and the wrong-mask
    quantities at their expected values), a C1 failure and a C4 failure (both must relabel both outcomes INVALID).
    S: a summarize_fill module (default: the real one).  With the real one, each of WRONGMASK_MUTANTS (a copy of
    summarize_fill's source with one wrong-mask quantity taken from the donor fill, executed in memory) must fail."""
    import copy as _copy
    import types
    mutate = S is None
    S = S or sf
    sp, mu = list(fl.SPEECH_SOURCES), list(fl.MUSIC_SOURCES)
    recs, receipt = synth_records()
    out = {}
    base = S.summarize(_copy.deepcopy(recs), 'REGISTERED', sp, mu, a1_receipt=receipt)
    f, st = base['part_i_mode_aware_fill'], base['part_ii_stage1']
    g0r = st['speech_estoi_median_gain_over_fill0_wrongmask_rest']
    mdr = st['music_eq_lsd_lo_delta_vs_r1_mode_wrongmask_rest']
    out['baseline'] = dict(valid=base['valid'], part_i=f['outcome'], Dm=f['Dm'], reading=f.get('Dm_reading'),
                           dense=base['part_i_dense_calibration_sensitivity'], flags=f['flags'],
                           part_ii=st['outcome'], c1=base['controls']['C1_a1_reproduction']['max_abs_deviation'],
                           acelp_filled=f['music_role1_acelp_frames_filled'],
                           gain_over_fill0_wrongmask_rest=g0r, music_delta_wrongmask_rest=mdr)
    # a3sr_ quantities.  The synthetic a3sr_ values differ from a3s_ by class (SYN_SR_*), so the expected values,
    # computed here from the synthetic construction (eSTOI offsets; lsd_lo through the synthetic A1-grid calibration,
    # linear interpolation), differ from what the donor fill's values give: code that used a3s_ values would fail.
    wm = [c for c in fl.CLASSES if c != 'acelp_exact']
    ee = lambda x: float(np.interp(x, [SYN_LSD_CAL[q] for q in fl.ERASURE], fl.ERASURE))   # noqa: E731
    exp_e = {c: SYN_ESTOI[c] + SYN_SR_ESTOI_OFFSET[c] for c in wm}
    exp_g0 = {c: exp_e[c] - exp_e['fill0'] for c in wm}
    exp_gb = {c: exp_e[c] - 0.485 for c in wm}
    exp_md = {c: ee(6.4 + SYN_SR_LSD_DELTA[c]) - ee(6.4) for c in wm}
    don_g0, don_md = st['speech_estoi_median_gain_over_fill0'], st['music_eq_lsd_lo_delta_vs_r1_mode']
    er, gbr = st['speech_estoi_median_wrongmask_rest'], st['speech_estoi_gain_vs_r1_mode_median_wrongmask_rest']
    gbr_src = st['speech_estoi_gain_vs_r1_mode_per_source_wrongmask_rest']
    sr = dict(classes=set(g0r) == set(mdr) == set(er) == set(gbr) == set(gbr_src) == set(wm),
              estoi_expected=all(abs(er[c] - exp_e[c]) < 1e-9 for c in wm),
              gain_over_fill0_expected=all(abs(g0r[c] - exp_g0[c]) < 1e-9 for c in wm),
              gain_vs_r1_mode_expected=all(abs(gbr[c] - exp_gb[c]) < 1e-9 and
                                           all(abs(v - exp_gb[c]) < 1e-9 for v in gbr_src[c].values()) and
                                           set(gbr_src[c]) == set(sp) for c in wm),
              music_delta_expected=all(abs(mdr[c] - exp_md[c]) < 1e-9 for c in wm),
              discriminating=(all(abs(exp_e[c] - SYN_ESTOI[c]) > 1e-3 for c in wm) and
                              all(abs(exp_g0[c] - don_g0[c]) > 1e-3 for c in wm if c != 'fill0') and
                              all(abs(exp_md[c] - don_md[c]) > 1e-3 for c in wm)),
              no_wrongmask_flag=not any('wrong-mask' in x for x in st['flags']))
    sr_ok = all(sr.values())
    out['wrongmask_quantities'] = dict(sr, expected_music_delta=exp_md, expected_gain_over_fill0=exp_g0)
    base_ok = (base['valid'] and f['outcome'] == 'NO_SHIP_MUSIC' and abs(f['Dm'] - 2.0) < 1e-9
               and base['part_i_dense_calibration_sensitivity']['outcome'] == 'SHIP'
               and any(x.startswith('the dense calibration grid gives a different outcome') for x in f['flags'])
               and st['outcome'] == 'DROP_J0TO4_ONLY' and base['controls']['C1_a1_reproduction']['ok']
               and base['controls']['C4_zero_change']['ok']
               and set(f['music_role1_acelp_frames_filled'].values()) == {12} and sr_ok)
    r1 = _copy.deepcopy(recs)                          # C1: one A1 row of one source perturbed by 1e-5
    next(r for r in r1[0]['rows'] if r['strategy'] == 'r1_donor')['lsd_lo'] += 1e-5
    s1 = S.summarize(r1, 'REGISTERED', sp, mu, a1_receipt=receipt)
    out['c1_failure'] = dict(valid=s1['valid'], c1_ok=s1['controls']['C1_a1_reproduction']['ok'],
                             part_i=s1['part_i_mode_aware_fill']['outcome'], part_ii=s1['part_ii_stage1']['outcome'],
                             part_i_if_valid=s1['part_i_mode_aware_fill'].get('outcome_if_valid'))
    r4 = _copy.deepcopy(recs)                          # C4: one erasure_0 decode not identical to the clean decode
    next(r for r in r4[-1]['rows'] if r['strategy'] == 'erasure_0')['identical_to_ref'] = False
    s4 = S.summarize(r4, 'REGISTERED', sp, mu, a1_receipt=receipt)
    out['c4_failure'] = dict(valid=s4['valid'], c4_ok=s4['controls']['C4_zero_change']['ok'],
                             part_i=s4['part_i_mode_aware_fill']['outcome'], part_ii=s4['part_ii_stage1']['outcome'])
    out['ok'] = bool(base_ok and
                     out['c1_failure']['valid'] is False and out['c1_failure']['c1_ok'] is False and
                     out['c1_failure']['part_i'] == out['c1_failure']['part_ii'] == 'INVALID' and
                     out['c1_failure']['part_i_if_valid'] == 'NO_SHIP_MUSIC' and
                     out['c4_failure']['valid'] is False and out['c4_failure']['c4_ok'] is False and
                     out['c4_failure']['part_i'] == out['c4_failure']['part_ii'] == 'INVALID')
    out['baseline_ok'] = bool(base_ok)
    if mutate:
        src, caught = Path(sf.__file__).read_text(), {}
        for label, (old, new) in WRONGMASK_MUTANTS.items():
            if src.count(old) != 1:
                caught[label] = dict(applied=False, caught=False)
                continue
            m = types.ModuleType('summarize_fill_mutant')
            m.__file__ = sf.__file__
            exec(compile(src.replace(old, new), 'summarize_fill_mutant', 'exec'), m.__dict__)
            r = check_summarize_synthetic(m)
            caught[label] = dict(applied=True, caught=not r['ok'],
                                 failed=sorted(k for k, v in r['wrongmask_quantities'].items() if v is False))
        out['wrongmask_mutants'] = dict(cases=caught, ok=all(v['caught'] for v in caught.values()))
        out['ok'] = bool(out['ok'] and out['wrongmask_mutants']['ok'])
    return out


def check_registered_summary():
    """summarize_fill.registered_summary end to end on a temporary registered folder (system temporary directory)
    with fully synthetic records, a synthetic run log and synthetic gate receipts (no gate, preflight or E1 check is
    run here).  The summary must carry the summarizer's own receipts beside the driver's, copied from the records,
    FAILED files and run-log start lines: each distinct registration-gate receipt with its preflight, and each
    distinct E1-gate receipt (E1 driver processes found, receipt existed, --allow-beside-e1); plus every other key
    section 9 lists.  A FAILED file, a hash mismatch and a missing source are tested too."""
    import copy as _copy
    import tempfile
    import run_fill
    recs, receipt = synth_records()
    pre = dict(frozen=True, manifest_sha256='m', entries=24, mismatches={}, entries_not_in_manifest=[],
               manifest_entries_not_frozen=[])
    fake_e1 = [dict(pid=4242, interpreter='python3', script='examples/dec01/a3t-v2-e1/scripts/e1_adapter.py')]

    def driver_reg(utc, allow, procs, rcpt, head):
        e1 = run_fill.e1_gate(allow, 1, procs, rcpt)          # the real receipt builder (it passes for these inputs)
        e1['checked_utc'] = utc
        return dict(protocol=run_fill.PROTOCOL, protocol_sha256='p', manifest_sha256='m', git_head=head,
                    committed_unmodified_checked=[run_fill.PROTOCOL], preflight=dict(pre), e1_gate=e1)
    inv = dict(A=driver_reg('2026-12-02T10:00:00Z', False, [], True, 'h1'),
               B=driver_reg('2026-12-02T11:00:00Z', True, fake_e1, False, 'h2'),   # --allow-beside-e1, E1 running
               C=driver_reg('2026-12-02T12:00:00Z', False, [], True, 'h2'))         # a rerun with nothing left to do
    srcs = list(fl.SOURCES)
    who = {s: ('A' if i < 6 else 'B') for i, s in enumerate(srcs)}
    vers = dict(python='3.x', numpy='n', scipy='s', pystoi='p', evs_dec_sha256='e')
    for r in recs:
        r['registration'] = _copy.deepcopy(inv[who[r['source']]])
        r['versions'] = dict(vers)
        r['construction'] = {'%s/%d' % sd: dict(determinism=True, ok=True) for sd in fl.plan(r['source'])}
    gate = dict(protocol=run_fill.PROTOCOL, protocol_sha256='p', manifest_sha256='m', git_head='h3',
                committed_unmodified_checked=[run_fill.PROTOCOL], preflight=dict(pre))
    e1_sum = run_fill.e1_gate(False, 1, [], True)
    e1_sum['checked_utc'] = '2026-12-02T13:00:00Z'
    out = {}

    def write_dir(d, records, failed=None):
        d.mkdir()
        for r in records:
            (d / ('%s.json' % r['source'])).write_text(json.dumps(r))
        for name, f in (failed or {}).items():
            (d / ('%s.FAILED.json' % name)).write_text(json.dumps(f))
        with open(d / 'run_log.jsonl', 'w') as fh:
            for k, names in (('A', srcs[:6]), ('B', srcs[6:]), ('C', srcs)):
                g = inv[k]
                fh.write(json.dumps(dict(event='start', utc=g['e1_gate']['checked_utc'], pid=1, sources=names,
                                         workers=1, git_head=g['git_head'], manifest_sha256='m', protocol_sha256='p',
                                         allow_beside_e1=g['e1_gate']['allow_beside_e1'], e1_gate=g['e1_gate'])) + '\n')
                fh.write(json.dumps(dict(event='end', utc=g['e1_gate']['checked_utc'], pid=1, status={})) + '\n')

    def refused(d):
        try:
            sf.registered_summary(d, gate, e1_sum, a1_receipt=receipt)
            return None
        except SystemExit as x:
            return str(x.code)[:200]
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        write_dir(td / 'ok', recs)
        s = sf.registered_summary(td / 'ok', gate, e1_sum, a1_receipt=receipt)
        dg = s['driver_gate_receipts']
        regs = {x['receipt']['git_head']: x for x in dg['registration_gate']}
        e1s = {x['receipt']['checked_utc'][11:13]: x for x in dg['e1_gate']}
        tA, tB, tC = (inv[k]['e1_gate']['checked_utc'] for k in 'ABC')
        drv = dict(
            summarizer_receipts=s['registration_gate'] == gate and s['summary_e1_gate'] == e1_sum,
            registration_gate_distinct=sorted(regs) == ['h1', 'h2'] and regs['h1']['sources'] == srcs[:6] and
            regs['h2']['sources'] == srcs[6:],
            registration_gate_preflight=all(x['receipt']['preflight'] == pre and 'e1_gate' not in x['receipt']
                                            for x in regs.values()),
            e1_gate_distinct=sorted(e1s) == ['10', '11', '12'] and
            e1s['10']['sources'] == srcs[:6] and e1s['10']['run_log_start_utc'] == [tA] and
            e1s['11']['sources'] == srcs[6:] and e1s['11']['run_log_start_utc'] == [tB] and
            e1s['12']['sources'] == [] and e1s['12']['run_log_start_utc'] == [tC],
            e1_gate_fields=(e1s['11']['receipt']['e1_processes'] == fake_e1 and
                            e1s['11']['receipt']['e1_receipt_exists'] is False and
                            e1s['11']['receipt']['allow_beside_e1'] is True and
                            e1s['10']['receipt']['e1_processes'] == [] and
                            e1s['10']['receipt']['e1_receipt_exists'] is True and
                            e1s['10']['receipt']['allow_beside_e1'] is False),
            run_log_starts=[x['utc'] for x in dg['run_log_starts']] == [tA, tB, tC],
            departure=len(s['run_departures']) == 1 and tB in s['run_departures'][0] and
            s['headline']['run_departures'] == s['run_departures'],
            reruns=s['run_log']['invocations'] == 3 and s['headline']['restarts_or_reruns'] == 2,
            registration=s['registration']['git_heads'] == ['h1', 'h2'] and
            s['registration']['git_head_at_summary'] == 'h3',
            versions=s['versions'] == [dict(receipt=vers, sources=srcs)],
            decode_seconds=all(len(s['decode_seconds'][x]) == len(fl.plan(x)) for x in srcs),
            c3_per_strategy=all(v['strategies_checked'] == len(fl.plan(x)) and v['failing'] == {} and
                                all(v['strategy_ok'].values())
                                for x, v in s['controls']['C3_construction']['per_source'].items()),
            outcomes=s['valid'] and s['headline']['part_i'] == 'NO_SHIP_MUSIC' and
            s['headline']['part_ii'] == 'DROP_J0TO4_ONLY')
        # every key section 9 lists
        p1, p2 = s['part_i_mode_aware_fill'], s['part_ii_stage1']
        need = dict(
            top=('headline', 'controls', 'part_i_mode_aware_fill', 'part_i_dense_calibration_sensitivity',
                 'part_ii_stage1', 'strategy_medians', 'strategy_medians_dense_calibration', 'per_source', 'describe',
                 'decode_seconds', 'registration', 'versions', 'registration_gate', 'summary_e1_gate',
                 'driver_gate_receipts', 'run_log', 'run_departures'),
            headline=('part_i', 'part_ii', 'part_i_Dm', 'part_i_Sa', 'part_i_flags', 'part_ii_flags',
                      'part_i_music_role1_acelp_frames_filled', 'part_ii_target', 'run_departures',
                      'restarts_or_reruns'),
            controls=('C1_a1_reproduction', 'C2_calibration_monotone', 'C3_construction', 'C4_zero_change'),
            part_i=('outcome', 'consequence', 'Dm', 'speech_estoi_mode_aware', 'Cm', 'difference_of_medians_A1_style',
                    'music_sources_aware_better', 'speech_estoi_aware_minus_blind_median', 'Dm_bootstrap_ci',
                    'robustness', 'music_role1_acelp_frames_filled', 'speech_role1_mdct_frames_concealed',
                    'music_per_source', 'speech_per_source', 'flags', 'Dm_reading'),
            part_ii=('outcome', 'target', 'gate_class_order', 'report_only_classes', 'reaching_060',
                     'reaching_060_wrongmask_rest', 'speech_estoi_median', 'speech_estoi_median_wrongmask_rest',
                     'speech_estoi_per_source', 'speech_estoi_per_source_wrongmask_rest', 'speech_estoi_base_r1_mode',
                     'speech_estoi_gain_vs_r1_mode_per_source',
                     'speech_estoi_gain_vs_r1_mode_per_source_wrongmask_rest',
                     'speech_estoi_gain_vs_r1_mode_median', 'speech_estoi_gain_vs_r1_mode_median_wrongmask_rest',
                     'speech_estoi_median_gain_over_fill0', 'speech_estoi_median_gain_over_fill0_wrongmask_rest',
                     'music_eq_lsd_lo_delta_vs_r1_mode', 'music_eq_lsd_lo_delta_vs_r1_mode_wrongmask_rest', 'flags'),
            registration=('manifest_sha256', 'protocol_sha256', 'git_heads', 'git_head_at_summary'),
            describe=('census', 'role1_acelp_with_mdct_donor'))
        where = dict(top=s, headline=s['headline'], controls=s['controls'], part_i=p1, part_ii=p2,
                     registration=s['registration'], describe=s['describe'][srcs[0]])
        absent = {k: [x for x in keys if x not in where[k]] for k, keys in need.items()}
        drv['section9_keys'] = not any(absent.values())
        # a FAILED file (an error on the third attempt, written by invocation B): the INVALID summary carries the
        # same receipts, and the FAILED file's driver receipts are copied too
        tb = 'Traceback (most recent call last):\n  ...\nRuntimeError: synthetic decoder crash'
        fname = srcs[-1]
        failed = dict(study='a3s-fill', mode='registered', source=fname, failure_reason='error', detail='x',
                      attempt=3, errors=[tb], registration=_copy.deepcopy(inv['B']), versions=dict(vers))
        write_dir(td / 'failed', recs[:-1], {fname: failed})
        sfail = sf.registered_summary(td / 'failed', gate, e1_sum, a1_receipt=receipt)
        e1f = {x['receipt']['checked_utc'][11:13]: x for x in sfail['driver_gate_receipts']['e1_gate']}
        drv['failed_file'] = (sfail['headline']['part_i'] == sfail['headline']['part_ii'] == 'INVALID' and
                              sfail['failed_sources'][fname]['errors_last_line'] ==
                              ['RuntimeError: synthetic decoder crash'] and
                              sfail['registration_gate'] == gate and sfail['summary_e1_gate'] == e1_sum and
                              fname in e1f['11']['sources'] and len(sfail['run_departures']) == 1 and
                              sfail['versions'] == [dict(receipt=vers, sources=srcs)] and
                              sfail['registration'] == dict(protocol_sha256='p', manifest_sha256='m',
                                                            git_head_at_summary='h3', git_heads=['h1', 'h2']) and
                              all(k in sfail for k in ('headline', 'failed_sources', 'registration',
                                                       'registration_gate', 'summary_e1_gate', 'driver_gate_receipts',
                                                       'versions', 'run_log', 'run_departures')) and
                              all(k in sfail['headline'] for k in ('run_departures', 'restarts_or_reruns')))
        # refusals: a file that recorded another protocol hash; a source with neither file
        bad = _copy.deepcopy(recs)
        bad[0]['registration']['protocol_sha256'] = 'p-other'
        write_dir(td / 'mismatch', bad)
        write_dir(td / 'missing', recs[1:])
        ref = dict(mismatch=refused(td / 'mismatch'), missing=refused(td / 'missing'))
        drv['refusals'] = bool(ref['mismatch'] and 'protocol_sha256' in ref['mismatch'] and ref['missing'] and
                               'incomplete' in ref['missing'])
    out = dict(checks=drv, section9_keys_absent=absent, refusal_messages=ref,
               driver_gate_receipts_example=dict(registration_gate=len(dg['registration_gate']),
                                                 e1_gate=len(dg['e1_gate']), run_log_starts=len(dg['run_log_starts'])))
    out['ok'] = all(drv.values())
    return out


def check_incomplete_rule():
    """The incomplete-run rule of protocol section 5, on run_fill.one_source with a temporary registered folder and
    dummy stand-in stream files (fill_lib's stream folder and hash table are patched for the test and restored; no
    eval stream is opened).  Also the INVALID summary from FAILED records and the run-log digest."""
    import tempfile
    import preflight
    import run_fill
    name = fl.SOURCES[0]
    reg = dict(manifest_sha256='m', protocol_sha256='p', git_head='h')
    saved_dir, saved_sha = fl.STREAMS_EVAL, dict(fl.SOURCE_SHA256)
    out = {}
    with tempfile.TemporaryDirectory(dir=fl.STUDY / 'results') as td:
        td = Path(td)
        streams = td / 'streams'
        streams.mkdir()
        try:
            fl.STREAMS_EVAL = streams
            # (1) three attempts already logged (e.g. killed by container restarts): FAILED 'incomplete', nothing read
            d1 = td / 'r1'
            d1.mkdir()
            for k in (1, 2, 3):
                run_fill.log_event(d1, 'attempt', source=name, attempt=k)
            st1 = run_fill.one_source((name, reg, None, str(d1)))
            f1 = json.loads((d1 / ('%s.FAILED.json' % name)).read_text())
            out['three_attempts'] = dict(status=st1[1], failure_reason=f1['failure_reason'], detail=f1['detail'])
            # (2) stream hash mismatch (a dummy file): FAILED 'sha256_mismatch' at once
            dummy = streams / ('%s.npz' % name)
            dummy.write_bytes(b'not a stream')
            d2 = td / 'r2'
            d2.mkdir()
            st2 = run_fill.one_source((name, reg, None, str(d2)))
            f2 = json.loads((d2 / ('%s.FAILED.json' % name)).read_text())
            out['hash_mismatch'] = dict(status=st2[1], failure_reason=f2['failure_reason'])
            # (3) an error (the dummy's hash registered, so loading it raises): attempts 1 and 2 log the traceback and
            #     write no FAILED; attempt 3 writes FAILED 'error' with all three tracebacks; a 4th call reports it
            fl.SOURCE_SHA256[name] = preflight.sha256(dummy)
            d3 = td / 'r3'
            d3.mkdir()
            st3 = []
            for _ in range(3):
                st3.append(run_fill.one_source((name, reg, None, str(d3)))[1])
                st3.append((d3 / ('%s.FAILED.json' % name)).exists())
            st3.append(run_fill.one_source((name, reg, None, str(d3)))[1])
            f3 = json.loads((d3 / ('%s.FAILED.json' % name)).read_text())
            with open(d3 / 'run_log.jsonl', 'a') as fh:
                fh.write('{"event": "attempt", "sou')          # a line cut by a kill
            dig = sf.run_log_digest(d3)
            out['error_path'] = dict(statuses=st3, failure_reason=f3['failure_reason'], errors=len(f3['errors']),
                                     digest=dig)
            # (4) the INVALID summary: the other eight sources have (dummy) results
            for s in fl.SOURCES[1:]:
                (d1 / ('%s.json' % s)).write_text(json.dumps(dict(source=s, registration={})))
            recs, failed, missing = sf.load_registered(d1)
            inv = sf.invalid_summary(failed, recs)
            out['invalid_summary'] = dict(failed=sorted(failed), missing=missing,
                                          part_i=inv['part_i_mode_aware_fill']['outcome'],
                                          part_ii=inv['part_ii_stage1']['outcome'],
                                          reason=inv['failed_sources'][name]['failure_reason'])
            (d1 / ('%s.json' % fl.SOURCES[1])).unlink()
            out['missing_after_unlink'] = sf.load_registered(d1)[2]
        finally:
            fl.STREAMS_EVAL = saved_dir
            fl.SOURCE_SHA256.clear()
            fl.SOURCE_SHA256.update(saved_sha)
    out['restored'] = fl.STREAMS_EVAL == saved_dir and fl.SOURCE_SHA256 == saved_sha
    e = out['error_path']
    out['ok'] = bool(
        out['three_attempts']['failure_reason'] == 'incomplete' and
        out['hash_mismatch']['failure_reason'] == 'sha256_mismatch' and
        e['statuses'][0].startswith('error on attempt 1 of 3') and e['statuses'][1] is False and
        e['statuses'][2].startswith('error on attempt 2 of 3') and e['statuses'][3] is False and
        e['statuses'][4].startswith('FAILED (error)') and e['statuses'][5] is True and
        e['statuses'][6].startswith('failed earlier') and e['failure_reason'] == 'error' and e['errors'] == 3 and
        e['digest']['attempts_per_source'] == {name: 3} and e['digest']['errors_per_source'] == {name: [1, 2, 3]} and
        e['digest']['unreadable_lines'] == 1 and
        out['invalid_summary']['failed'] == [name] and not out['invalid_summary']['missing'] and
        out['invalid_summary']['part_i'] == out['invalid_summary']['part_ii'] == 'INVALID' and
        out['invalid_summary']['reason'] == 'incomplete' and out['missing_after_unlink'] == [fl.SOURCES[1]] and
        out['restored'])
    return out


def check_e1_gate():
    """The E1 gate (protocol section 5): refuse unless (a) no E1 driver process runs AND (b) E1's completion receipt
    exists; --allow-beside-e1 bypasses both with 1 worker only.  Tested on synthetic argument lists, a synthetic
    process table, synthetic receipt paths (temporary folder), every combination of the two conditions, and live
    (the live receipt check is existence only, as in the registered commands)."""
    import tempfile
    import run_fill
    out = {}
    # (1) which processes count as the E1 driver: only python running e1_adapter.py
    E1 = 'examples/dec01/a3t-v2-e1/scripts/e1_adapter.py'
    argvs = (
        ('driver', ['python3', E1, '--workers', '3'], True),
        ('driver_abs_python_u', ['/usr/bin/python3.11', '-u', '/abs/path/' + E1], True),
        ('driver_plain_python', ['python', 'e1_adapter.py'], True),
        ('launcher_shell', ['bash', '-c', 'cd /x && python3 %s --workers 3 > e1.log 2>&1' % E1], False),
        ('tail_of_log', ['tail', '-f', 'e1_adapter.log'], False),
        ('pgrep_wait_loop', ['bash', '-c', 'until ! pgrep -f e1_adapter; do sleep 60; done'], False),
        ('python_wait_loop', ['python3', '-c', 'import subprocess; subprocess.run(["pgrep", "-f", "e1_adapter.py"])'],
         False),
        ('e1_summarizer', ['python3', 'examples/dec01/a3t-v2-e1/scripts/e1_summarize.py', '--name', 'x'], False),
        ('other_script', ['python3', 'e1_adapter.py.bak'], False),
        ('timeout_wrapper', ['timeout', '600', 'python3', E1], False),
        ('empty', [], False))
    m = {k: dict(match=bool(run_fill.e1_driver_script(a)), ok=bool(run_fill.e1_driver_script(a)) == want)
         for k, a, want in argvs}
    out['argv_match'] = dict(cases=m, ok=all(v['ok'] for v in m.values()))
    # (2) the process table: a synthetic /proc; this process and its parent are excluded even if they match
    with tempfile.TemporaryDirectory() as td:
        proc = Path(td) / 'proc'
        table = {os.getpid(): ['python3', 'codecheck.py'], os.getppid(): ['python3', E1],
                 101: ['bash', '-c', 'python3 %s' % E1], 102: ['python3', E1, '--workers', '3'],
                 103: ['tail', '-f', 'e1_adapter.log'], 104: ['bash', '-c', 'until ! pgrep -f e1_adapter; do :; done'],
                 105: ['/usr/bin/python3.11', '-u', E1], 106: ['sleep', '60']}
        for pid, argv in table.items():
            (proc / str(pid)).mkdir(parents=True)
            (proc / str(pid) / 'cmdline').write_bytes(b''.join(a.encode() + b'\0' for a in argv))
        (proc / 'self').mkdir()
        got = run_fill.e1_processes(proc)
        (proc / str(os.getpid()) / 'cmdline').unlink()
        (proc / str(os.getpid())).rmdir()
        without_self = run_fill.e1_processes(proc)
        missing = run_fill.e1_processes(Path(td) / 'no-such-proc')
    out['process_table'] = dict(found=[p['pid'] for p in got], without_own_pid=without_self, missing_dir=missing,
                                ok=[p['pid'] for p in got] == [102, 105] and without_self is None and missing is None)
    # (3) the receipt: existence only, on synthetic paths
    with tempfile.TemporaryDirectory() as td:
        rp = Path(td) / 'results' / 'dev_summary.json'
        r = dict(absent_folder=run_fill.e1_receipt_exists(rp))
        rp.parent.mkdir()
        r['absent'] = run_fill.e1_receipt_exists(rp)
        rp.mkdir()
        r['directory'] = run_fill.e1_receipt_exists(rp)
        rp.rmdir()
        rp.write_text('{}')
        r['present'] = run_fill.e1_receipt_exists(rp)
        r['under_a_file'] = run_fill.e1_receipt_exists(rp / 'x')
        gate = {}
        for label, path in (('absent', Path(td) / 'results' / 'other.json'), ('present', rp)):
            try:
                rec = run_fill.e1_gate(False, 1, [], run_fill.e1_receipt_exists(path))
                gate[label] = dict(refused=False, receipt=rec['e1_receipt_exists'])
            except SystemExit as x:
                gate[label] = dict(refused=True, message=str(x.code)[:300])
    r['gate_on_paths'] = gate
    r['ok'] = (r['absent_folder'] is False and r['absent'] is False and r['directory'] is False and
               r['present'] is True and r['under_a_file'] is False and gate['absent']['refused'] and
               not gate['present']['refused'])
    out['receipt'] = r
    # (4) every combination: (allow, workers, processes, receipt) -> refuse?
    fake = [dict(pid=999999, interpreter='python3', script=E1)]
    combos = {}
    for label, allow, workers, procs, receipt, want_refuse in (
            ('e1_running_receipt_absent', False, 1, fake, False, True),
            ('e1_running_receipt_present', False, 1, fake, True, True),
            ('killed_by_restart', False, 1, [], False, True),        # no E1 process and no receipt: E1 not finished
            ('processes_unknown', False, 1, None, True, True),
            ('receipt_unknown', False, 1, [], None, True),
            ('finished', False, 1, [], True, False),
            ('finished_two_workers', False, 2, [], True, False),
            ('allow_two_workers', True, 2, fake, False, True),
            ('allow_one_worker_e1_running', True, 1, fake, False, False),
            ('allow_one_worker_killed', True, 1, [], False, False)):
        try:
            rec = run_fill.e1_gate(allow, workers, procs, receipt)
            combos[label] = dict(refused=False, departure=rec['departure'], ok=not want_refuse)
        except SystemExit as x:
            combos[label] = dict(refused=True, message=str(x.code)[:300], ok=want_refuse)
    combos_ok = all(v['ok'] for v in combos.values())
    dep_ok = (combos['allow_one_worker_e1_running'].get('departure') is True and
              combos['allow_one_worker_killed'].get('departure') is True and
              combos['finished'].get('departure') is False)
    out['combinations'] = dict(cases=combos, departure_recorded_with_allow=dep_ok, ok=combos_ok and dep_ok)
    # (5) live: the process table and E1's receipt (existence only); the gate must agree with them
    live_p, live_r = run_fill.e1_processes(), run_fill.e1_receipt_exists()
    try:
        run_fill.e1_gate(False, 1, live_p, live_r)
        live_refused = False
    except SystemExit:
        live_refused = True
    out['live'] = dict(e1_processes=live_p, e1_receipt_exists=live_r, refused=live_refused,
                       consistent=live_refused == bool(live_p is None or live_p or not live_r))
    out['refused'] = bool(out['argv_match']['ok'] and out['process_table']['ok'] and r['ok'] and
                          out['combinations']['ok'] and out['live']['consistent'])
    out['ok'] = out['refused']
    return out


def check_refusals():
    """The registered gates must refuse before the freeze.  The gates are called in-process and no run is ever
    started from here, so this check is safe to repeat after the freeze (where the freeze gates report refused:
    false).  The registered summarizer is run as a subprocess; it must refuse, and it can write nothing because its
    --out points into a directory that does not exist."""
    import os
    import tempfile
    import preflight
    import run_fill
    out = {}
    try:
        reg = run_fill.registered_gate()
        out['run_fill_registered_gate'] = dict(refused=False, message='gate passed: %s' % reg.get('manifest_sha256'))
    except SystemExit as e:
        out['run_fill_registered_gate'] = dict(refused=True, message=str(e.code)[:400])
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
    p = subprocess.run([sys.executable, str(HERE / 'summarize_fill.py'), '--registered', '--out',
                        '/nonexistent/should-not-be-written.json'], capture_output=True, text=True, env=env,
                       cwd=str(fl.ROOT), timeout=300)
    msg = (p.stderr or p.stdout).strip().splitlines()[-1:] or ['']
    out['summarize_registered'] = dict(returncode=p.returncode, message=msg[0][:400], refused=p.returncode != 0)
    # The registered summarizer's gate (run_fill.registered_gate: manifest, every pinned tracked file, strict
    # preflight) refuses on its own, before the freeze, even given records.
    try:
        sf.registered_provenance([dict(registration=dict(protocol_sha256='x', manifest_sha256='y'))])
        out['summarize_provenance_gate'] = dict(refused=False, message='provenance gate passed')
    except SystemExit as e:
        out['summarize_provenance_gate'] = dict(refused=True, message=str(e.code)[:400])
    out['e1_gate'] = check_e1_gate()
    # preflight --write refuses an existing manifest (tested on a temporary stand-in; the real path is restored)
    saved = preflight.MANIFEST
    with tempfile.TemporaryDirectory(dir=fl.STUDY / 'results') as td:
        stand_in = Path(td) / 'MANIFEST.sha256'
        stand_in.write_text('existing\n')
        try:
            preflight.MANIFEST = stand_in
            preflight.write(force=False)
            w = dict(refused=False)
        except SystemExit as x:
            w = dict(refused=True, message=str(x.code)[:300])
        finally:
            preflight.MANIFEST = saved
        w['stand_in_unchanged'] = stand_in.read_text() == 'existing\n'
    w['refused'] = w['refused'] and w['stand_in_unchanged']
    out['preflight_write_existing'] = w
    out['manifest_absent'] = not preflight.MANIFEST.exists()
    out['registered_dir_absent'] = not (fl.STUDY / 'results/registered').exists()
    out['ok'] = all(v['refused'] for k, v in out.items() if isinstance(v, dict)) and out['registered_dir_absent']
    return out


def a1repro(files):
    a1 = json.loads((fl.ROOT / 'examples/nov30/byte-sensitivity/steady.json').read_text())
    out = {}
    for p in files:
        rec = json.loads(Path(p).read_text())
        if rec.get('mode') != 'codecheck' or rec.get('pool') != 'eval':
            sys.exit('%s: not an eval-pool A1 code-check file' % p)
        if {r['strategy'] for r in rec['rows']} - set(fl.A1_STRATEGIES) - {'erasure_%d' % q for q in fl.ERASURE}:
            sys.exit('%s: holds a strategy that is not A1-published' % p)
        rows, cal = sf.with_eq(rec['rows'], fl.ERASURE)
        c1 = sf.control_c1(rows, a1)
        c4 = sf.control_c4(rec['rows'])
        out[rec['source']] = dict(file=str(Path(p).resolve().relative_to(fl.ROOT)), rows=len(rows), C1=c1, C4=c4,
                                  calibration_monotone=cal, construction_ok=rec['construction_ok'],
                                  seconds=rec['seconds'])
    out['ok'] = all(v['C1']['ok'] and v['C4']['ok'] and v['construction_ok'] for v in out.values())
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('what', choices=('static', 'a1repro'))
    ap.add_argument('files', nargs='*')
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    dest = Path(a.out)
    if dest.exists():
        sys.exit('%s exists; refusing to overwrite' % dest)
    if a.what == 'static':
        import preflight
        res = dict(copies=check_copies(), construction_prior=check_construction_prior(), mutations=check_mutations(),
                   decisions=check_decisions(), summarize_synthetic=check_summarize_synthetic(),
                   registered_summary=check_registered_summary(),
                   incomplete_rule=check_incomplete_rule(), refusals=check_refusals(),
                   preflight=preflight.check(strict=False))
        res['ok'] = all(res[k]['ok'] for k in ('copies', 'construction_prior', 'mutations', 'decisions',
                                               'summarize_synthetic', 'registered_summary', 'incomplete_rule',
                                               'refusals'))
    else:
        res = a1repro(a.files)
    tmp = dest.with_suffix(dest.suffix + '.partial')
    tmp.write_text(json.dumps(res, indent=1, default=lambda o: o.tolist() if hasattr(o, 'tolist') else str(o)))
    os.replace(tmp, dest)
    print(json.dumps({k: (v['ok'] if isinstance(v, dict) and 'ok' in v else v) for k, v in res.items()}, indent=1))


if __name__ == '__main__':
    main()
