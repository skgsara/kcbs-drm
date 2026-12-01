"""Summarize the A3.S-fill study and apply its registered decision rules (protocol.md sections 6-7).

    python3 examples/dec01/a3s-fill/scripts/summarize_fill.py --registered [--out results/summary.json]
                                                              [--allow-beside-e1]
        refuses unless (1) the driver's E1 gate passes: no E1 driver process is running AND E1's completion
        receipt examples/dec01/a3t-v2-e1/results/dev_summary.json exists (existence only; --allow-beside-e1
        bypasses both and is departure 13, needing the owner's explicit OK), (2) the driver's registration gate
        passes: MANIFEST.sha256 and every pinned tracked file (this script, fill_lib.py, the driver, ...) committed
        in git and unmodified, and the strict hash preflight passing, and (3) every registered file recorded exactly
        the current protocol and manifest (by SHA-256).  Reads results/registered/<source>.json for all nine
        registered sources (each must have a result or a FAILED record), computes equivalent erasure exactly as A1
        (and on the dense calibration grid), runs controls C1-C4, applies the decision rules, writes the summary
        with its own gate receipts (registration_gate, preflight included; summary_e1_gate), the driver's gate
        receipts copied from the records, FAILED files and run_log.jsonl start lines (driver_gate_receipts: each
        distinct registration-gate receipt, preflight included, and each distinct E1-gate receipt: E1 driver
        processes found, whether E1's completion receipt existed, whether --allow-beside-e1 was given), the
        recorded versions and a digest of run_log.jsonl (protocol section 9).  If any source has
        results/registered/<source>.FAILED.json (pre-decode checks failed, stream hash mismatch, error on the last
        attempt, or not completed after 3 attempts), the summary is written with both outcomes INVALID (protocol
        sections 5 and 8).
    python3 examples/dec01/a3s-fill/scripts/summarize_fill.py --codecheck FILE [FILE ...] --out results/codecheck_X.json
        the same computations on code-check files (labelled CODECHECK; no decision is a result).

Reads no stream and decodes nothing.  Every figure in the study's results must come from this script's output; any
other figure is labelled exploratory.
"""
import argparse
import copy
import json
import math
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

RAW = ('esr_db', 'segsnr', 'over_p95', 'over_max', 'lsd_lo', 'lsd_hi', 'estoi', 'estoi_6s_median')
EQ = ('eq_erasure_esr_db', 'eq_erasure_lsd_lo', 'eq_erasure_lsd_hi', 'eq_erasure_segsnr', 'eq_erasure_estoi')
C1_TOL = 1e-6                     # absolute, on every raw metric and A1-grid equivalent erasure (protocol C1)
SHIP_MUSIC_POINTS = 3.0           # memo thresholds, kept as registered (operator decision)
SHIP_SPEECH_ESTOI = 0.48
STAGE2_ESTOI = 0.60
FILL_BETTER_ESTOI = 0.03          # flag: wrong-mask rest beats the donor fill by this much
FILL_SUFFICES_EXTRA = 0.10        # flag under FILL_SUFFICES: a small class adds this much over the fill alone
MUSIC_GUARD_POINTS = 3.0
BOOT_N, BOOT_SEED = 10000, 20261201
# Part (ii) gate: the memo's five small classes (section 3 step 4), in order of exact bits per role.  The union class
# j2hi_inab1 is measured and reported but cannot select the Stage 2 target (report-only; protocol section 7).
GATE_CLASS_ORDER = ('ina_b1', 'j2hi', 'j0hi_j2hi', 'j2', 'j0j2')
REPORT_ONLY_CLASSES = ('j2hi_inab1',)
assert tuple(c for c in fl.SMALL_CLASS_ORDER if c not in REPORT_ONLY_CLASSES) == GATE_CLASS_ORDER

CONSEQUENCES = {
    'SHIP': 'Recommend replacing role1_donor with the mode-aware fill. role1_donor is the fill this study compares: '
            'A1\'s r1_donor, and the receiver\'s fill when a run has more than 60 keyed groups in total '
            '(len(counters) > 60). The change is justified on near-pure content only (music role 1 is 94-99.5% '
            'MDCT, speech role 1 is 95.5-99.3% ACELP-core); broadcast mixes were not tested. role1_smooth, the '
            'receiver\'s default for runs of 60 keyed groups or fewer, was not compared: replacing it, or a '
            'mode-aware role1_smooth, needs its own check. The receiver change is a separate, reviewed change, not '
            'made by this study. In A1\'s harness the mode-aware fill becomes the no-recovery baseline for A3 value '
            'comparisons, in speech and music.',
    'NO_SHIP_MUSIC': 'The receiver keeps its current fills (role1_smooth for runs of 60 keyed groups or fewer, '
                     'role1_donor above that). The no-recovery baselines stay as in A1 (role-1 neighbour fill for '
                     'speech, concealment for music). Dm is reported with its reading.',
    'NO_SHIP_SPEECH': 'Not shipped: concealing role-1 MDCT frames costs speech intelligibility below 0.48. The '
                      'receiver keeps its current fills, and the speech cost is reported. A content-switched policy '
                      'needs its own registration.',
    'INCONCLUSIVE_CAL': 'No ship decision: the music LSD calibration is non-monotone in 2 or more music sources. '
                        'The receiver keeps its current fills; a denser-calibration repeat may be registered.',
    'FILL_SUFFICES': 'The receiver-buildable donor fill alone reaches eSTOI 0.60 on role-2/3 ACELP frames: no '
                     'hidden-byte recovery is needed for the 0.60 line. Stage 2 is not run under this registration '
                     '(a small class adding 0.10 or more over the fill is flagged; a later registration may still '
                     'propose Stage 2). The roles-2/3 ACELP fill becomes a receiver candidate for its own registered '
                     'test.',
    'STAGE2_PILOT': 'The named class (the first of the memo\'s small classes to reach 0.60 with the donor fill) is '
                    'the Stage 2 target. Next: a separately registered syn-dev pilot in the true geometry testing '
                    'whether that class can be told apart from receiver-available evidence. Stage 2 runs only if '
                    'that pilot passes (memo section 4).',
    'DROP_J0TO4_ONLY': 'No memo small class reaches 0.60 with the donor fill; only full j0..j4 does: drop speech '
                       'hidden-byte recovery (memo kill). A3.S closes; speech stays at the no-recovery baseline. '
                       'Reopening it (for example with a random-mask fill or the report-only union class) needs a '
                       'new registration.',
    'DROP_NONE': 'Not even exact j0..j4 with the donor fill reaches 0.60: drop speech hidden-byte recovery. A3.S '
                 'closes; the contrast with A1\'s oracle-donor (0.758) and random-late (0.717) rows is reported. '
                 'Reopening it needs a new registration.',
    'INVALID': 'No decision is drawn from this run: a validity control failed (C1 or C4), or a source has a FAILED '
               'record (pre-decode checks, stream hash mismatch, an error on its last attempt, or not completed '
               'after 3 attempts). The receiver keeps its current fills. The failure is investigated; a repeat needs '
               'an amended registration.',
}


def fdiff(a, b):
    """a - b in equivalent-erasure points; both infinite (beyond the 75% point) counts as 0."""
    if math.isinf(a) and math.isinf(b) and a == b:
        return 0.0
    return a - b


def med(xs):
    xs = [x for x in xs if x is not None]
    return float(np.median(xs)) if xs else None


def boot_median_ci(xs, seed=BOOT_SEED, n=BOOT_N):
    """95% percentile interval of the median, resampling sources (coarse with 4-5 sources; finite values only)."""
    xs = np.array([x for x in xs if x is not None and np.isfinite(x)], float)
    if len(xs) < 2:
        return None
    rng = np.random.default_rng(seed)
    meds = np.median(xs[rng.integers(0, len(xs), (n, len(xs)))], axis=1)
    return [float(np.percentile(meds, 2.5)), float(np.percentile(meds, 97.5))]


def with_eq(rows, grid):
    """Copy of rows restricted to the calibration grid, with A1's equivalent_erasure applied."""
    keep = []
    for r in rows:
        if r['strategy'].startswith('erasure_') and int(r['strategy'].split('_')[1]) not in grid:
            continue
        keep.append(copy.deepcopy(r))
    checks = fl.equivalent_erasure(keep)
    return keep, checks


def table(rows):
    """tab[source][strategy] = metrics averaged over draws (raw and eq_erasure_*)."""
    acc = {}
    for r in rows:
        acc.setdefault(r['source'], {}).setdefault(r['strategy'], []).append(r)
    tab = {}
    for src, st in acc.items():
        tab[src] = {}
        for s, rs in st.items():
            v = {}
            for k in RAW + EQ:
                vals = [x[k] for x in rs if x.get(k) is not None]
                if vals:
                    v[k] = float(np.mean(vals))
            v['draws'] = len(rs)
            tab[src][s] = v
    return tab


def control_c1(rows_a1grid, a1_receipt):
    """A1 reproduction: every A1 strategy row and A1 calibration row equals steady.json within C1_TOL."""
    ref = {(r['source'], r['strategy'], r['draw']): r for r in a1_receipt['rows']}
    compared, worst, missing = 0, 0.0, []
    worst_at = None
    for r in rows_a1grid:
        s = r['strategy']
        if not (s in fl.A1_STRATEGIES or (s.startswith('erasure_') and int(s.split('_')[1]) in fl.ERASURE)):
            continue
        a = ref.get((r['source'], s, r['draw']))
        if a is None:
            missing.append([r['source'], s, r['draw']])
            continue
        for k in RAW + EQ:
            if k not in a and k not in r:
                continue
            x, y = r.get(k), a.get(k)
            if x is None or y is None:
                if x != y:
                    worst, worst_at = float('inf'), [r['source'], s, r['draw'], k]
                continue
            if math.isinf(x) or math.isinf(y):
                dev = 0.0 if x == y else float('inf')
            else:
                dev = abs(x - y)
            compared += 1
            if dev > worst:
                worst, worst_at = dev, [r['source'], s, r['draw'], k]
    return dict(compared_values=compared, max_abs_deviation=worst, worst_at=worst_at, missing_rows=missing,
                tolerance=C1_TOL, ok=bool(compared > 0 and not missing and worst <= C1_TOL))


def control_c4(rows):
    """Zero-change control: every erasure_0 decode is sample-identical to the reference (stored clean decode)."""
    vals = {r['source'] + '/%d' % r['draw']: bool(r.get('identical_to_ref')) for r in rows if r['strategy'] == 'erasure_0'}
    return dict(erasure0_identical=vals, ok=bool(vals) and all(vals.values()))


def decide_fill(tab, cal_ok, speech, music):
    """Part (i), protocol section 6: outcome plus headline flags (robustness flags never change the outcome)."""
    valid = [s for s in music if cal_ok.get('%s:lsd_lo' % s, False)]
    per = {s: dict(mode_blind=tab[s]['r1_donor']['eq_erasure_lsd_lo'], mode_aware=tab[s]['r1_mode']['eq_erasure_lsd_lo'],
                   conceal=tab[s]['conceal']['eq_erasure_lsd_lo']) for s in music}
    for s, v in per.items():
        v['blind_minus_aware'] = fdiff(v['mode_blind'], v['mode_aware'])
        v['conceal_minus_aware'] = fdiff(v['conceal'], v['mode_aware'])
        v['calibration_ok'] = s in valid
    sp = {s: dict(estoi_mode_aware=tab[s]['r1_mode']['estoi'], estoi_mode_blind=tab[s]['r1_donor']['estoi'],
                  estoi_conceal=tab[s]['conceal']['estoi']) for s in speech}
    for v in sp.values():
        v['aware_minus_blind'] = v['estoi_mode_aware'] - v['estoi_mode_blind']
    Sa = med([v['estoi_mode_aware'] for v in sp.values()])
    out = dict(music_per_source=per, speech_per_source=sp, music_sources_used=valid, speech_estoi_mode_aware=Sa,
               speech_estoi_mode_blind=med([v['estoi_mode_blind'] for v in sp.values()]),
               speech_estoi_aware_minus_blind_median=med([v['aware_minus_blind'] for v in sp.values()]))
    if not valid or len(valid) < len(music) - 1 or Sa is None:
        out.update(Dm=None, outcome='INCONCLUSIVE_CAL', flags=[], robustness=None)
        return out
    d = [per[s]['blind_minus_aware'] for s in valid]
    Dm = med(d)
    ci = boot_median_ci(d)
    n_pos = int(sum(x > 0 for x in d))
    out.update(Dm=Dm, Dm_bootstrap_ci=ci,
               Cm=med([per[s]['conceal_minus_aware'] for s in valid]),
               difference_of_medians_A1_style=fdiff(med([per[s]['mode_blind'] for s in valid]),
                                                    med([per[s]['mode_aware'] for s in valid])),
               music_sources_aware_better=n_pos)
    if Dm >= SHIP_MUSIC_POINTS and Sa >= SHIP_SPEECH_ESTOI:
        out['outcome'] = 'SHIP'
    elif Dm >= SHIP_MUSIC_POINTS:
        out['outcome'] = 'NO_SHIP_SPEECH'
    else:
        out['outcome'] = 'NO_SHIP_MUSIC'
        out['Dm_reading'] = 'small gain, below threshold' if Dm > 0 else 'no gain'
    flags = []
    # Robustness headline flags (operator decision: reported with the verdict, not co-criteria).
    rob = dict(music_sources_used=len(d), music_sources_aware_better=n_pos,
               fewer_than_all_but_one_better=n_pos < len(d) - 1, Dm_bootstrap_ci=ci,
               ci_includes_0=bool(ci is not None and ci[0] <= 0 <= ci[1]),
               ci_includes_3=bool(ci is not None and ci[0] <= SHIP_MUSIC_POINTS <= ci[1]),
               ci_not_computable=ci is None)
    out['robustness'] = rob
    if rob['fewer_than_all_but_one_better']:
        flags.append('ROBUSTNESS: only %d of %d music sources have a positive paired difference (fewer than %d)'
                     % (n_pos, len(d), len(d) - 1))
    if rob['ci_not_computable']:
        flags.append('ROBUSTNESS: the bootstrap 95%% interval of Dm is not computable (%d finite paired differences)'
                     % sum(1 for x in d if np.isfinite(x)))
    elif rob['ci_includes_0'] or rob['ci_includes_3']:
        flags.append('ROBUSTNESS: the bootstrap 95%% interval of Dm [%.2f, %.2f] includes %s'
                     % (ci[0], ci[1], ' and '.join(k for k, v in (('0', rob['ci_includes_0']),
                                                                  ('3', rob['ci_includes_3'])) if v)))
    if out['Cm'] is not None and out['Cm'] <= -SHIP_MUSIC_POINTS:
        flags.append('mode-aware fill is worse than all-conceal on music by >= 3 points')
    a1s = out['difference_of_medians_A1_style']
    if (a1s >= SHIP_MUSIC_POINTS) != (Dm >= SHIP_MUSIC_POINTS):
        flags.append('A1-style difference of medians falls on the other side of 3 points')
    out['flags'] = flags
    return out


def decide_stage1(tab, speech, music):
    """Part (ii), protocol section 7.  Only the memo's donor fill (a3s_) counts for the gate; the wrong-mask rest
    (a3sr_) and the report-only union class are reported and flagged, never decisive."""
    E = {c: med([tab[s]['a3s_' + c]['estoi'] for s in speech]) for c in fl.CLASSES}
    Er = {c: med([tab[s]['a3sr_' + c]['estoi'] for s in speech]) for c in fl.CLASSES if c != 'acelp_exact'}
    base = med([tab[s]['r1_mode']['estoi'] for s in speech])
    per = {c: {s: tab[s]['a3s_' + c]['estoi'] for s in speech} for c in fl.CLASSES}
    gain = {c: {s: tab[s]['a3s_' + c]['estoi'] - tab[s]['r1_mode']['estoi'] for s in speech} for c in fl.CLASSES}
    gain_r = {c: {s: tab[s]['a3sr_' + c]['estoi'] - tab[s]['r1_mode']['estoi'] for s in speech}
              for c in fl.CLASSES if c != 'acelp_exact'}
    out = dict(speech_estoi_median=E, speech_estoi_median_wrongmask_rest=Er, speech_estoi_base_r1_mode=base,
               speech_estoi_per_source=per,
               speech_estoi_per_source_wrongmask_rest={c: {s: tab[s]['a3sr_' + c]['estoi'] for s in speech} for c in Er},
               speech_estoi_gain_vs_r1_mode_per_source=gain,
               speech_estoi_gain_vs_r1_mode_median={c: med(list(v.values())) for c, v in gain.items()},
               speech_estoi_gain_vs_r1_mode_per_source_wrongmask_rest=gain_r,
               speech_estoi_gain_vs_r1_mode_median_wrongmask_rest={c: med(list(v.values())) for c, v in gain_r.items()},
               speech_estoi_median_gain_over_fill0={c: E[c] - E['fill0'] for c in fl.CLASSES},
               # wrong-mask rest: the same quantity within that fill kind (a3sr_<c> against a3sr_fill0)
               speech_estoi_median_gain_over_fill0_wrongmask_rest={c: Er[c] - Er['fill0'] for c in Er},
               class_exact_bits_per_role=fl.CLASS_BITS, gate_class_order=list(GATE_CLASS_ORDER),
               report_only_classes=list(REPORT_ONLY_CLASSES),
               reaching_060=[c for c in fl.CLASSES if E[c] >= STAGE2_ESTOI],
               reaching_060_wrongmask_rest=[c for c in Er if Er[c] >= STAGE2_ESTOI])
    gate_hit = [c for c in GATE_CLASS_ORDER if E[c] >= STAGE2_ESTOI]
    if E['fill0'] >= STAGE2_ESTOI:
        out.update(outcome='FILL_SUFFICES', target=None)
    elif gate_hit:
        out.update(outcome='STAGE2_PILOT', target=gate_hit[0])
    elif E['j0to4'] >= STAGE2_ESTOI:
        out.update(outcome='DROP_J0TO4_ONLY', target=None)
    else:
        out.update(outcome='DROP_NONE', target=None)
    flags = []
    small = GATE_CLASS_ORDER + REPORT_ONLY_CLASSES
    for c in Er:
        if Er[c] - E[c] >= FILL_BETTER_ESTOI:
            flags.append('class %s: wrong-mask rest beats the donor fill by %.3f eSTOI; a Stage 2 pilot, if any, must '
                         'compare both fills' % (c, Er[c] - E[c]))
        if c in small and Er[c] >= STAGE2_ESTOI and E[c] < STAGE2_ESTOI:
            flags.append('class %s reaches 0.60 only with the wrong-mask rest. Only the memo\'s donor fill counts for '
                         'the gate, so this does not meet it; the outcome stands (under DROP_*, A3.S closes unless a '
                         'new registration adopts a random-mask fill)' % c)
    for c in REPORT_ONLY_CLASSES:
        if E[c] >= STAGE2_ESTOI and not gate_hit and out['outcome'] != 'FILL_SUFFICES':
            flags.append('report-only class %s reaches 0.60 although no memo small class does; it is not part of the '
                         'gate, the outcome stands, and testing it needs a new registration' % c)
    if out['outcome'] == 'FILL_SUFFICES':
        for c in small:
            if E[c] - E['fill0'] >= FILL_SUFFICES_EXTRA:
                flags.append('under FILL_SUFFICES, class %s adds %.3f eSTOI over the fill alone: Stage 2 is not run '
                             'here but is not excluded from a later registration' % (c, E[c] - E['fill0']))
    music_delta = {c: med([fdiff(tab[s]['a3s_' + c]['eq_erasure_lsd_lo'], tab[s]['r1_mode']['eq_erasure_lsd_lo'])
                           for s in music]) for c in fl.CLASSES} if music else {}
    out['music_eq_lsd_lo_delta_vs_r1_mode'] = music_delta
    out['music_eq_lsd_lo_delta_vs_r1_mode_wrongmask_rest'] = {      # descriptive; never decisive
        c: med([fdiff(tab[s]['a3sr_' + c]['eq_erasure_lsd_lo'], tab[s]['r1_mode']['eq_erasure_lsd_lo']) for s in music])
        for c in Er} if music else {}
    if out['target'] and music_delta and music_delta[out['target']] >= MUSIC_GUARD_POINTS:
        flags.append('target class worsens music by >= 3 points: the pilot registration must include a music guard')
    out['flags'] = flags
    return out


def strategy_table(tab, speech, music):
    names = sorted({s for src in tab.values() for s in src if not s.startswith('erasure_')})
    out = {}
    for s in names:
        row = {}
        for k in ('estoi', 'estoi_6s_median', 'eq_erasure_estoi', 'eq_erasure_lsd_lo'):
            row['speech_' + k] = med([tab[x][s].get(k) for x in speech if s in tab[x]])
        for k in ('eq_erasure_lsd_lo', 'eq_erasure_esr_db', 'lsd_lo'):
            row['music_' + k] = med([tab[x][s].get(k) for x in music if s in tab[x]])
        out[s] = row
    return out


def role1_counts(describe):
    """Role-1 frames the mode-aware fill fills (ACELP-core, INA included) and conceals (MDCT, unknown)."""
    if not describe:
        return None
    c = describe['census']['role1']
    return dict(role1_frames=int(sum(c.values())), role1_acelp_filled=int(c['acelp'] + c['ina']),
                role1_mdct_concealed=int(c['mdct'] + c['unknown']),
                role1_acelp_with_mdct_donor=describe.get('role1_acelp_with_mdct_donor'))


def construction_digest(rec):
    """C3 per source: every strategy's pre-decode check result, the failing properties of any failing strategy, and
    the leak-test positive control."""
    rep = rec.get('construction') or {}
    return dict(construction_ok=rec.get('construction_ok'),
                leak_positive_control_ok=rec.get('leak_positive_control_ok'), strategies_checked=len(rep),
                strategy_ok={k: bool(v.get('ok')) for k, v in rep.items()},
                failing={k: sorted(p for p, x in v.items() if x is False) for k, v in rep.items() if not v.get('ok')})


def distinct_receipts(items, key):
    """The distinct values of item[key] over items, each with the sources that recorded it (in first-seen order)."""
    seen = {}
    for r in items:
        val = r.get(key)
        if val is None:
            continue
        k = json.dumps(val, sort_keys=True, default=str)
        seen.setdefault(k, dict(receipt=val, sources=[]))['sources'].append(r.get('source'))
    return list(seen.values())


def summarize(recs, label, speech, music, a1_receipt=None):
    rows = [r for rec in recs for r in rec['rows']]
    rows_a1, cal_a1 = with_eq(rows, fl.ERASURE)
    rows_dense, cal_dense = with_eq(rows, fl.ERASURE + fl.ERASURE_DENSE)
    tab, tab_dense = table(rows_a1), table(rows_dense)
    if label == 'REGISTERED' and a1_receipt is None:
        a1_receipt = json.loads((fl.ROOT / 'examples/nov30/byte-sensitivity/steady.json').read_text())
    c1 = control_c1(rows_a1, a1_receipt) if label == 'REGISTERED' else None
    c3 = dict(construction_ok=all(r['construction_ok'] for r in recs),
              leak_positive_control_ok=all(r['leak_positive_control_ok'] for r in recs))
    c3['ok'] = c3['construction_ok'] and c3['leak_positive_control_ok']
    c3['per_source'] = {r['source']: construction_digest(r) for r in recs}      # per-strategy results (section 9)
    c4 = control_c4(rows) if label == 'REGISTERED' else None
    controls = dict(C1_a1_reproduction=c1, C2_calibration_monotone=cal_a1,
                    C2_failures=[k for k, v in cal_a1.items() if not v], C3_construction=c3, C4_zero_change=c4)
    valid = c3['ok'] and (label != 'REGISTERED' or (c1['ok'] and c4['ok']))
    out = dict(label=label, sources=[r['source'] for r in recs], controls=controls, valid=valid)
    if label == 'REGISTERED':
        out['registration'] = dict(manifest_sha256=recs[0]['registration']['manifest_sha256'],
                                   protocol_sha256=recs[0]['registration']['protocol_sha256'],
                                   git_heads=sorted({r['registration']['git_head'] for r in recs}))
    fill = decide_fill(tab, cal_a1, speech, music)
    fill_dense = decide_fill(tab_dense, cal_dense, speech, music)
    st1 = decide_stage1(tab, speech, music)
    counts = {r['source']: role1_counts(r.get('describe')) for r in recs}
    for s in music:                      # filled role-1 ACELP frames next to Dm (finding: near-pure content)
        fill['music_per_source'][s]['role1_counts'] = counts.get(s)
    for s in speech:
        fill['speech_per_source'][s]['role1_counts'] = counts.get(s)
    fill['music_role1_acelp_frames_filled'] = {s: (counts.get(s) or {}).get('role1_acelp_filled') for s in music}
    fill['speech_role1_mdct_frames_concealed'] = {s: (counts.get(s) or {}).get('role1_mdct_concealed') for s in speech}
    if not valid:
        fill['outcome_if_valid'], fill['outcome'] = fill['outcome'], 'INVALID'
        st1['outcome_if_valid'], st1['outcome'] = st1['outcome'], 'INVALID'
    fill['consequence'] = CONSEQUENCES[fill['outcome']]
    st1['consequence'] = CONSEQUENCES[st1['outcome']]
    out['part_i_mode_aware_fill'] = fill
    out['part_i_dense_calibration_sensitivity'] = dict(Dm=fill_dense.get('Dm'), outcome=fill_dense['outcome'],
                                                       same_outcome=fill_dense['outcome'] == fill.get('outcome_if_valid', fill['outcome']))
    if not out['part_i_dense_calibration_sensitivity']['same_outcome']:
        fill['flags'].append('the dense calibration grid gives a different outcome (%s) from A1\'s grid'
                             % fill_dense['outcome'])
    out['part_ii_stage1'] = st1
    out['headline'] = dict(part_i=fill['outcome'], part_i_Dm=fill.get('Dm'), part_i_Sa=fill['speech_estoi_mode_aware'],
                           part_i_flags=fill['flags'],
                           part_i_music_role1_acelp_frames_filled=fill['music_role1_acelp_frames_filled'],
                           part_ii=st1['outcome'], part_ii_target=st1['target'], part_ii_flags=st1['flags'])
    out['strategy_medians'] = strategy_table(tab, speech, music)
    out['strategy_medians_dense_calibration'] = strategy_table(tab_dense, speech, music)
    out['per_source'] = tab
    out['decode_seconds'] = {r['source']: {'%s/%d' % (x['strategy'], x['draw']): x.get('seconds') for x in r['rows']}
                             for r in recs}
    out['describe'] = {r['source']: r.get('describe') for r in recs}
    out['versions'] = distinct_receipts(recs, 'versions')
    return out


def load_registered(reg_dir):
    """(records, failed, missing) for the nine registered sources in reg_dir.  failed: sources with a
    <source>.FAILED.json (never completed: see run_fill.one_source).  missing: neither file exists."""
    recs, failed, missing = [], {}, []
    for s in fl.SOURCES:
        p, pf = Path(reg_dir) / ('%s.json' % s), Path(reg_dir) / ('%s.FAILED.json' % s)
        if pf.exists():
            failed[s] = json.loads(pf.read_text())
        elif p.exists():
            recs.append(json.loads(p.read_text()))
        else:
            missing.append(s)
    return recs, failed, missing


def last_line(text):
    """The last line of a logged traceback (at most 300 characters)."""
    lines = (text or '').strip().splitlines()
    return lines[-1][:300] if lines else ''


def invalid_summary(failed, recs):
    """Summary when a source has a FAILED record (protocol sections 5 and 8): both outcomes INVALID."""
    why = {s: dict(failure_reason=r.get('failure_reason', 'construction'), detail=r.get('detail'),
                   attempt=r.get('attempt'), errors_logged=len(r.get('errors') or []),
                   errors_last_line=[last_line(e) for e in (r.get('errors') or [])],
                   construction_ok=r.get('construction_ok'), leak_positive_control_ok=r.get('leak_positive_control_ok'),
                   failing=sorted(k for k, v in (r.get('construction') or {}).items() if not v.get('ok', True)))
           for s, r in failed.items()}
    part = dict(outcome='INVALID', consequence=CONSEQUENCES['INVALID'])
    return dict(label='REGISTERED', valid=False, failed_sources=why, decoded_sources=[r['source'] for r in recs],
                part_i_mode_aware_fill=dict(part, speech_estoi_mode_aware=None, Dm=None, flags=[]),
                part_i_dense_calibration_sensitivity=dict(Dm=None, outcome='INVALID', same_outcome=True),
                part_ii_stage1=dict(part, target=None, speech_estoi_median=None, flags=[]),
                headline=dict(part_i='INVALID', part_ii='INVALID', failed_sources=why))


def run_log_digest(reg_dir):
    """Invocations, attempts, errors and departures recorded in run_log.jsonl (reported in every write-up)."""
    import run_fill
    lines = run_fill.read_log(reg_dir)
    starts = [e for e in lines if e.get('event') == 'start']
    attempts = {}
    for e in lines:
        if e.get('event') == 'attempt':
            attempts[e['source']] = attempts.get(e['source'], 0) + 1
    errors = {}
    for e in lines:
        if e.get('event') == 'attempt_error':
            errors.setdefault(e['source'], []).append(e.get('attempt'))
    return dict(invocations=len(starts), ends=sum(1 for e in lines if e.get('event') == 'end'),
                restarts_or_reruns=max(0, len(starts) - 1), attempts_per_source=attempts, errors_per_source=errors,
                unreadable_lines=sum(1 for e in lines if e.get('event') == 'unreadable_line'),
                invocations_with_allow_beside_e1=[e.get('utc') for e in starts if e.get('allow_beside_e1')])


def run_departures(recs_and_failed, digest, summary_e1_gate):
    """Departures that happened in the run and need the owner's explicit OK (protocol section 10)."""
    out = []
    used = sorted({r['registration'].get('e1_gate', {}).get('checked_utc', '?') for r in recs_and_failed
                   if r.get('registration', {}).get('e1_gate', {}).get('allow_beside_e1')})
    if used or digest['invocations_with_allow_beside_e1']:
        out.append('the driver ran with --allow-beside-e1 (invocations at %s): it may have overlapped E1, beyond the '
                   'memo\'s 3-worker cap; needs the owner\'s explicit OK'
                   % ', '.join(sorted(set(used) | set(digest['invocations_with_allow_beside_e1']))))
    if summary_e1_gate and summary_e1_gate.get('allow_beside_e1'):
        out.append('the summarizer ran with --allow-beside-e1; needs the owner\'s explicit OK')
    return out


def driver_gate_receipts(recs_and_failed, log_lines):
    """The driver's gate receipts (protocol section 9), copied into the summary from every registered record and
    FAILED file and from the start lines of run_log.jsonl:
      registration_gate: each distinct registration-gate receipt of the driver (run_fill.registered_gate: the
                         committed-and-unmodified check and the strict preflight receipt), with the sources that
                         recorded it;
      e1_gate:           each distinct E1-gate receipt of the driver (run_fill.e1_gate: the E1 driver processes found,
                         whether E1's completion receipt existed, whether --allow-beside-e1 was given), with the
                         sources and the run-log start lines (by utc) that recorded it;
      run_log_starts:    per start line, its time, workers, sources and the recorded hashes and git HEAD."""
    regs, e1s = [], {}
    for r in recs_and_failed:
        reg = dict(r.get('registration') or {})
        e1 = reg.pop('e1_gate', None)
        regs.append(dict(source=r.get('source'), registration=reg))
        if e1 is not None:
            k = json.dumps(e1, sort_keys=True, default=str)
            e1s.setdefault(k, dict(receipt=e1, sources=[], run_log_start_utc=[]))['sources'].append(r.get('source'))
    starts = []
    for e in log_lines:
        if e.get('event') != 'start':
            continue
        starts.append(dict(utc=e.get('utc'), workers=e.get('workers'), sources=e.get('sources'),
                           git_head=e.get('git_head'), manifest_sha256=e.get('manifest_sha256'),
                           protocol_sha256=e.get('protocol_sha256'), allow_beside_e1=e.get('allow_beside_e1')))
        if e.get('e1_gate') is not None:
            k = json.dumps(e['e1_gate'], sort_keys=True, default=str)
            e1s.setdefault(k, dict(receipt=e['e1_gate'], sources=[], run_log_start_utc=[]))[
                'run_log_start_utc'].append(e.get('utc'))
    return dict(registration_gate=distinct_receipts(regs, 'registration'), e1_gate=list(e1s.values()),
                run_log_starts=starts)


def registered_provenance(recs_and_failed, gate=None):
    """Refuse unless the registration gate passes now (run_fill.registered_gate: manifest and every pinned tracked
    file committed and unmodified, strict preflight), and every registered file recorded exactly the current
    protocol and manifest (by SHA-256).  Returns the provenance dict."""
    import run_fill
    if gate is None:
        gate = run_fill.registered_gate()
    now = dict(protocol_sha256=gate['protocol_sha256'], manifest_sha256=gate['manifest_sha256'])
    for key, val in now.items():
        seen = {r['registration'][key] for r in recs_and_failed}
        if seen != {val}:
            sys.exit('registered summary refused: %s recorded %s, current %s' % (key, sorted(seen), val))
    now['git_head_at_summary'] = gate['git_head']
    return now


def registered_summary(reg_dir, gate, e1, a1_receipt=None):
    """The registered summary of the files in reg_dir, given the summarizer's own registration-gate receipt (gate,
    from run_fill.registered_gate) and E1-gate receipt (e1, from run_fill.e1_gate).  Refuses (exits) if a source has
    neither a result nor a FAILED file, or if a file recorded another protocol or manifest hash than the gate's.  The
    summary carries both of the summarizer's receipts beside the driver's (driver_gate_receipts), the recorded
    versions, the run-log digest and the departures (protocol section 9)."""
    import run_fill
    recs, failed, missing = load_registered(reg_dir)
    if missing:
        sys.exit('the registered run is incomplete; missing: %s. Rerun the driver: a source that cannot complete '
                 'in %d attempts gets a FAILED record (protocol section 5).' % (', '.join(missing),
                                                                                run_fill.MAX_ATTEMPTS))
    allrec = recs + list(failed.values())
    now = registered_provenance(allrec, gate)
    if failed:
        out = invalid_summary(failed, recs)
        out['registration'] = dict(now, git_heads=sorted({str((r.get('registration') or {}).get('git_head'))
                                                          for r in allrec}))
    else:
        out = summarize(recs, 'REGISTERED', list(fl.SPEECH_SOURCES), list(fl.MUSIC_SOURCES), a1_receipt=a1_receipt)
        out['registration'].update(now)
    digest = run_log_digest(reg_dir)
    out.update(registration_gate=gate, summary_e1_gate=e1,
               driver_gate_receipts=driver_gate_receipts(allrec, run_fill.read_log(reg_dir)),
               versions=distinct_receipts(allrec, 'versions'), run_log=digest,
               run_departures=run_departures(allrec, digest, e1))
    out['headline']['run_departures'] = out['run_departures']
    out['headline']['restarts_or_reruns'] = digest['restarts_or_reruns']
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--registered', action='store_true')
    ap.add_argument('--codecheck', nargs='*', default=None)
    ap.add_argument('--out', default='')
    ap.add_argument('--allow-beside-e1', action='store_true')
    a = ap.parse_args()
    if a.registered == (a.codecheck is not None):
        sys.exit('choose --registered or --codecheck FILE ...')
    if a.registered:
        import run_fill
        e1 = run_fill.e1_gate(a.allow_beside_e1, 1, run_fill.e1_processes(), run_fill.e1_receipt_exists())
        gate = run_fill.registered_gate()
        out = registered_summary(run_fill.REG_DIR, gate, e1)
        dest = Path(a.out) if a.out else fl.STUDY / 'results/summary.json'
    else:
        if a.allow_beside_e1:
            sys.exit('--allow-beside-e1 applies to --registered only')
        recs = [json.loads(Path(p).read_text()) for p in a.codecheck]
        if any(r.get('mode') != 'codecheck' or r.get('pool') != 'prior' for r in recs):
            sys.exit('--codecheck takes prior-pool code-check files only')
        speech = [r['source'] for r in recs if r['source'].startswith(fl.SPEECH)]
        music = [r['source'] for r in recs if not r['source'].startswith(fl.SPEECH)]
        out = summarize(recs, 'CODECHECK', speech, music)
        if not a.out:
            sys.exit('--codecheck needs --out')
        dest = Path(a.out)
    if dest.exists():
        sys.exit('%s exists; refusing to overwrite' % dest)
    tmp = dest.with_suffix(dest.suffix + '.partial')
    tmp.write_text(json.dumps(out, indent=1, default=lambda o: o.tolist() if hasattr(o, 'tolist') else str(o)))
    os.replace(tmp, dest)
    print(json.dumps(dict(label=out['label'], valid=out['valid'], headline=out['headline'],
                          part_i_dense=out['part_i_dense_calibration_sensitivity']), indent=1))


if __name__ == '__main__':
    main()
