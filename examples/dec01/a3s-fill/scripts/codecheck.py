"""Code checks for the A3.S-fill study (before the freeze).  Never a registered measurement.

    python3 examples/dec01/a3s-fill/scripts/codecheck.py static --out results/codecheck_static.json
        1. the copied A1 code and the copied mode table match their originals (ast) and behave identically;
        2. construction checks and the leak-test positive control on two whole PRIOR-pool streams (no decoding);
        3. mutation tests: deliberately broken builders must be caught by the construction checks;
        4. decision-rule self-test on synthetic tables: every outcome branch of both decisions is reached;
        5. the registered driver and the registered summarizer refuse to run before the freeze.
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


def synth_tab(music_blind, music_aware, music_conceal, speech_aware, stage_estoi, speech_blind=0.49):
    sp, mu = list(fl.SPEECH_SOURCES), list(fl.MUSIC_SOURCES)
    tab = {}
    for i, s in enumerate(mu):
        tab[s] = {'r1_donor': {'eq_erasure_lsd_lo': music_blind[i]}, 'r1_mode': {'eq_erasure_lsd_lo': music_aware[i]},
                  'conceal': {'eq_erasure_lsd_lo': music_conceal[i]}}
        for c in fl.CLASSES:
            tab[s]['a3s_' + c] = {'eq_erasure_lsd_lo': music_aware[i]}
            tab[s]['a3sr_' + c] = {'eq_erasure_lsd_lo': music_aware[i]}
    for s in sp:
        tab[s] = {'r1_donor': {'estoi': speech_blind}, 'r1_mode': {'estoi': speech_aware}, 'conceal': {'estoi': 0.32}}
        for c in fl.CLASSES:
            tab[s]['a3s_' + c] = {'estoi': stage_estoi.get(c, 0.5)}
            tab[s]['a3sr_' + c] = {'estoi': stage_estoi.get(c, 0.5) - 0.01}
    return tab, sp, mu


def check_decisions():
    """Every outcome of both decision rules is reached on synthetic tables, at and around the thresholds."""
    cal_ok = {'%s:lsd_lo' % s: True for s in fl.MUSIC_SOURCES}
    cal_bad = dict(cal_ok, **{'librosa-brahms:lsd_lo': False, 'librosa-fishin:lsd_lo': False})
    cal_one = dict(cal_ok, **{'librosa-brahms:lsd_lo': False})
    b = [68.0, 64.0, 62.0, 69.0, 71.0]
    cases = [
        ('SHIP', dict(music_blind=b, music_aware=[x - 3.0 for x in b], music_conceal=b, speech_aware=0.48), cal_ok),
        ('NO_SHIP_MUSIC', dict(music_blind=b, music_aware=[x - 2.99 for x in b], music_conceal=b, speech_aware=0.6), cal_ok),
        ('NO_SHIP_SPEECH', dict(music_blind=b, music_aware=[x - 5 for x in b], music_conceal=b, speech_aware=0.4799), cal_ok),
        ('INCONCLUSIVE_CAL', dict(music_blind=b, music_aware=[x - 5 for x in b], music_conceal=b, speech_aware=0.5), cal_bad),
        ('SHIP', dict(music_blind=b, music_aware=[x - 5 for x in b], music_conceal=b, speech_aware=0.5), cal_one),
        ('SHIP', dict(music_blind=[float('inf')] + b[1:], music_aware=[70.0] + [x - 4 for x in b[1:]],
                      music_conceal=b, speech_aware=0.5), cal_ok),
    ]
    res, ok = [], True
    for want, kw, cal in cases:
        tab, sp, mu = synth_tab(stage_estoi={}, **kw)
        got = sf.decide_fill(tab, cal, sp, mu)
        res.append(dict(rule='fill', want=want, got=got['outcome'], Dm=got.get('Dm')))
        ok &= got['outcome'] == want
    base = dict(music_blind=b, music_aware=b, music_conceal=b, speech_aware=0.5)
    st_cases = [
        ('FILL_SUFFICES', None, {'fill0': 0.60, 'j2': 0.7}),
        ('STAGE2_PILOT', 'ina_b1', {'fill0': 0.55, 'ina_b1': 0.60, 'j2hi': 0.61, 'j0to4': 0.7}),
        ('STAGE2_PILOT', 'j2', {'fill0': 0.5, 'j2': 0.61, 'j0j2': 0.65, 'j0to4': 0.7}),
        ('STAGE2_PILOT', 'j0j2', {'fill0': 0.5, 'j2': 0.5999, 'j0j2': 0.62, 'j0to4': 0.7}),
        ('DROP_J0TO4_ONLY', None, {'fill0': 0.5, 'j0j2': 0.5999, 'j0to4': 0.60, 'acelp_exact': 0.8}),
        ('DROP_NONE', None, {'fill0': 0.5, 'j0to4': 0.5999, 'acelp_exact': 0.8}),
    ]
    for want, target, est in st_cases:
        tab, sp, mu = synth_tab(stage_estoi=est, **base)
        got = sf.decide_stage1(tab, sp, mu)
        res.append(dict(rule='stage1', want=want, want_target=target, got=got['outcome'], got_target=got['target']))
        ok &= got['outcome'] == want and got['target'] == target
    covered_fill = {r['got'] for r in res if r['rule'] == 'fill'}
    covered_st = {r['got'] for r in res if r['rule'] == 'stage1'}
    cover = covered_fill == {'SHIP', 'NO_SHIP_MUSIC', 'NO_SHIP_SPEECH', 'INCONCLUSIVE_CAL'} and \
        covered_st == {'FILL_SUFFICES', 'STAGE2_PILOT', 'DROP_J0TO4_ONLY', 'DROP_NONE'}
    every_outcome_has_consequence = all(k in sf.CONSEQUENCES for k in covered_fill | covered_st | {'INVALID'})
    # INVALID paths: (a) a validity control fails -> summarize() relabels both outcomes; (b) a source failed its
    # pre-decode checks -> load_registered() reports it and invalid_summary() gives INVALID for both parts.
    import tempfile
    with tempfile.TemporaryDirectory(dir=fl.STUDY / 'results') as td:
        reg = Path(td)
        for s in fl.SOURCES[:-1]:
            (reg / ('%s.json' % s)).write_text(json.dumps(dict(source=s, registration={})))
        bad = fl.SOURCES[-1]
        (reg / ('%s.FAILED.json' % bad)).write_text(json.dumps(dict(
            source=bad, construction_ok=False, leak_positive_control_ok=True, registration={},
            construction={'a3s_j2/0': dict(ok=False, no_truth_leak=False)})))
        recs, failed, missing = sf.load_registered(reg)
        inv = sf.invalid_summary(failed, recs)
        (reg / ('%s.json' % fl.SOURCES[0])).unlink()
        _, _, missing2 = sf.load_registered(reg)
    invalid_path = dict(failed=sorted(failed), missing=missing, part_i=inv['part_i_mode_aware_fill']['outcome'],
                        part_ii=inv['part_ii_stage1']['outcome'], failing=inv['failed_sources'][bad]['failing'],
                        missing_after_unlink=missing2)
    invalid_ok = (sorted(failed) == [bad] and not missing and inv['valid'] is False
                  and invalid_path['part_i'] == invalid_path['part_ii'] == 'INVALID'
                  and invalid_path['failing'] == ['a3s_j2/0'] and missing2 == [fl.SOURCES[0]])
    return dict(cases=res, all_branches_reached=cover, consequences_defined=every_outcome_has_consequence,
                invalid_failed_source_path=invalid_path, invalid_failed_source_path_ok=bool(invalid_ok),
                ok=bool(ok and cover and every_outcome_has_consequence and invalid_ok))


def check_refusals():
    """The registered gate must refuse before the freeze.  The gate is called in-process and no run is ever started
    from here, so this check is safe to repeat after the freeze (where it reports refused: false).  The registered
    summarizer is run as a subprocess; with no registered files it must refuse, and it can write nothing because
    its --out points into a directory that does not exist."""
    import os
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
    # The registered summarizer's provenance check refuses on its own, before the freeze, even given records.
    import summarize_fill
    try:
        summarize_fill.registered_provenance([dict(registration=dict(protocol_sha256='x', manifest_sha256='y'))])
        out['summarize_provenance_gate'] = dict(refused=False, message='provenance gate passed')
    except SystemExit as e:
        out['summarize_provenance_gate'] = dict(refused=True, message=str(e.code)[:400])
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
                   decisions=check_decisions(), refusals=check_refusals(), preflight=preflight.check(strict=False))
        res['ok'] = all(res[k]['ok'] for k in ('copies', 'construction_prior', 'mutations', 'decisions', 'refusals'))
    else:
        res = a1repro(a.files)
    dest.write_text(json.dumps(res, indent=1, default=lambda o: o.tolist() if hasattr(o, 'tolist') else str(o)))
    print(json.dumps({k: (v['ok'] if isinstance(v, dict) and 'ok' in v else v) for k, v in res.items()}, indent=1))


if __name__ == '__main__':
    main()
