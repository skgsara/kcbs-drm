"""Summarize the A3.S-fill study and apply its registered decision rules (protocol.md sections 6-7).

    python3 examples/dec01/a3s-fill/scripts/summarize_fill.py --registered [--out results/summary.json]
        refuses unless protocol.md and MANIFEST.sha256 are committed in git, unmodified, and equal (by SHA-256) to the
        protocol and manifest recorded in every registered file.  Reads results/registered/<source>.json for all nine
        registered sources (all must exist and share one manifest and one protocol hash), computes equivalent erasure
        exactly as A1 (and on the dense calibration grid), runs controls C1-C4, applies the decision rules, writes the
        summary.  If any source has results/registered/<source>.FAILED.json (its pre-decode checks failed, so it was
        never decoded), the summary is written with both outcomes INVALID (protocol sections 5 and 8).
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
SHIP_MUSIC_POINTS = 3.0
SHIP_SPEECH_ESTOI = 0.48
STAGE2_ESTOI = 0.60
FILL_BETTER_ESTOI = 0.03          # secondary flag: wrong-mask rest beats the donor fill by this much
MUSIC_GUARD_POINTS = 3.0
BOOT_N, BOOT_SEED = 10000, 20261201

CONSEQUENCES = {
    'SHIP': 'Recommend the mode-aware fill as the receiver default (a separate, reviewed change to the receiver; '
            'not made by this study). It replaces the mode-blind fill as the no-recovery baseline for A3 value '
            'comparisons, in speech and music.',
    'NO_SHIP_MUSIC': 'The receiver keeps the mode-blind fill; the no-recovery baselines stay as in A1 (role-1 '
                     'neighbour fill for speech, concealment for music). The music difference is reported.',
    'NO_SHIP_SPEECH': 'Not shipped: concealing role-1 MDCT frames costs speech intelligibility below 0.48. The '
                      'receiver keeps the mode-blind fill; a content-switched policy would need its own '
                      'registration.',
    'INCONCLUSIVE_CAL': 'No ship decision: the music LSD calibration is non-monotone in 2 or more music sources. '
                        'The receiver keeps the mode-blind fill; a denser-calibration repeat may be registered.',
    'FILL_SUFFICES': 'The receiver-buildable fill alone reaches eSTOI 0.60 on role-2/3 ACELP frames: no hidden-byte '
                     'recovery is needed for the 0.60 line. Stage 2 is not run; the roles-2/3 ACELP fill becomes a '
                     'receiver candidate for its own registered test.',
    'STAGE2_PILOT': 'The named class is the Stage 2 target. Next: a separately registered syn-dev pilot in the true '
                    'geometry testing whether that class can be told apart from receiver-available evidence. '
                    'Stage 2 runs only if that pilot passes (memo section 4).',
    'DROP_J0TO4_ONLY': 'Only full j0..j4 reaches 0.60: drop speech hidden-byte recovery (memo kill). A3.S closes; '
                       'speech stays at the no-recovery baseline.',
    'DROP_NONE': 'Not even exact j0..j4 with the buildable fill reaches 0.60: drop speech hidden-byte recovery. '
                 'A3.S closes; the contrast with A1\'s oracle-donor (0.758) and random-late (0.717) rows is '
                 'reported.',
    'INVALID': 'A validity control failed: no decision is drawn from this run. The failure is investigated and the '
               'run repeated under an amended registration.',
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
    """95% percentile interval of the median, resampling sources (descriptive; coarse with 4-5 sources)."""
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
    """Part (i), protocol section 6."""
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
        out.update(Dm=None, outcome='INCONCLUSIVE_CAL', flags=[])
        return out
    d = [per[s]['blind_minus_aware'] for s in valid]
    Dm = med(d)
    out.update(Dm=Dm, Dm_bootstrap_ci=boot_median_ci(d),
               Cm=med([per[s]['conceal_minus_aware'] for s in valid]),
               difference_of_medians_A1_style=fdiff(med([per[s]['mode_blind'] for s in valid]),
                                                    med([per[s]['mode_aware'] for s in valid])),
               music_sources_aware_better=int(sum(x > 0 for x in d)))
    if Dm >= SHIP_MUSIC_POINTS and Sa >= SHIP_SPEECH_ESTOI:
        out['outcome'] = 'SHIP'
    elif Dm >= SHIP_MUSIC_POINTS:
        out['outcome'] = 'NO_SHIP_SPEECH'
    else:
        out['outcome'] = 'NO_SHIP_MUSIC'
    out['flags'] = []
    if out['Cm'] is not None and out['Cm'] <= -SHIP_MUSIC_POINTS:
        out['flags'].append('mode-aware fill is worse than all-conceal on music by >= 3 points')
    a1s = out['difference_of_medians_A1_style']
    if (a1s >= SHIP_MUSIC_POINTS) != (Dm >= SHIP_MUSIC_POINTS):
        out['flags'].append('A1-style difference of medians falls on the other side of 3 points')
    return out


def decide_stage1(tab, speech, music):
    """Part (ii), protocol section 7."""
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
               speech_estoi_gain_vs_r1_mode_median_wrongmask_rest={c: med(list(v.values())) for c, v in gain_r.items()},
               class_exact_bits_per_role=fl.CLASS_BITS,
               small_class_order=list(fl.SMALL_CLASS_ORDER), reaching_060=[c for c in fl.CLASSES if E[c] >= STAGE2_ESTOI])
    if E['fill0'] >= STAGE2_ESTOI:
        out.update(outcome='FILL_SUFFICES', target=None)
    else:
        hit = [c for c in fl.SMALL_CLASS_ORDER if E[c] >= STAGE2_ESTOI]
        if hit:
            out.update(outcome='STAGE2_PILOT', target=hit[0])
        elif E['j0to4'] >= STAGE2_ESTOI:
            out.update(outcome='DROP_J0TO4_ONLY', target=None)
        else:
            out.update(outcome='DROP_NONE', target=None)
    flags = []
    for c in Er:
        if Er[c] - E[c] >= FILL_BETTER_ESTOI:
            flags.append('class %s: wrong-mask rest beats the donor fill by %.3f eSTOI' % (c, Er[c] - E[c]))
        if c in fl.SMALL_CLASS_ORDER and Er[c] >= STAGE2_ESTOI and E[c] < STAGE2_ESTOI:
            flags.append('class %s reaches 0.60 only with the wrong-mask rest; the registered gate is not met' % c)
    music_delta = {c: med([fdiff(tab[s]['a3s_' + c]['eq_erasure_lsd_lo'], tab[s]['r1_mode']['eq_erasure_lsd_lo'])
                           for s in music]) for c in fl.CLASSES} if music else {}
    out['music_eq_lsd_lo_delta_vs_r1_mode'] = music_delta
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


def summarize(recs, label, speech, music):
    rows = [r for rec in recs for r in rec['rows']]
    rows_a1, cal_a1 = with_eq(rows, fl.ERASURE)
    rows_dense, cal_dense = with_eq(rows, fl.ERASURE + fl.ERASURE_DENSE)
    tab, tab_dense = table(rows_a1), table(rows_dense)
    a1_receipt = json.loads((fl.ROOT / 'examples/nov30/byte-sensitivity/steady.json').read_text())
    c1 = control_c1(rows_a1, a1_receipt) if label == 'REGISTERED' else None
    c3 = dict(construction_ok=all(r['construction_ok'] for r in recs),
              leak_positive_control_ok=all(r['leak_positive_control_ok'] for r in recs))
    c3['ok'] = c3['construction_ok'] and c3['leak_positive_control_ok']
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
    out['strategy_medians'] = strategy_table(tab, speech, music)
    out['strategy_medians_dense_calibration'] = strategy_table(tab_dense, speech, music)
    out['per_source'] = tab
    out['describe'] = {r['source']: r.get('describe') for r in recs}
    return out


def load_registered(reg_dir):
    """(records, failed, missing) for the nine registered sources in reg_dir.  failed: sources with a
    <source>.FAILED.json (pre-decode checks failed; never decoded).  missing: neither file exists."""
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


def invalid_summary(failed, recs):
    """Summary when a source failed its pre-decode checks (protocol sections 5 and 8): both outcomes INVALID."""
    why = {s: dict(construction_ok=r.get('construction_ok'), leak_positive_control_ok=r.get('leak_positive_control_ok'),
                   failing=sorted(k for k, v in (r.get('construction') or {}).items() if not v.get('ok', True)))
           for s, r in failed.items()}
    part = dict(outcome='INVALID', consequence=CONSEQUENCES['INVALID'])
    return dict(label='REGISTERED', valid=False, failed_sources=why, decoded_sources=[r['source'] for r in recs],
                part_i_mode_aware_fill=dict(part, speech_estoi_mode_aware=None, Dm=None),
                part_i_dense_calibration_sensitivity=dict(Dm=None, outcome='INVALID', same_outcome=True),
                part_ii_stage1=dict(part, target=None, speech_estoi_median=None))


def registered_provenance(recs_and_failed):
    """Refuse unless protocol.md and MANIFEST.sha256 are committed and unmodified now, and every registered file
    recorded exactly these two files (by SHA-256)."""
    import preflight
    import run_fill
    for rel in (run_fill.PROTOCOL, run_fill.MANIFEST_REL):
        if not run_fill.committed_unmodified(rel):
            sys.exit('registered summary refused: %s is not committed in git or is modified since HEAD' % rel)
    now = dict(protocol_sha256=preflight.sha256(fl.ROOT / run_fill.PROTOCOL),
               manifest_sha256=preflight.sha256(fl.ROOT / run_fill.MANIFEST_REL))
    for key, val in now.items():
        seen = {r['registration'][key] for r in recs_and_failed}
        if seen != {val}:
            sys.exit('registered summary refused: %s recorded %s, current %s' % (key, sorted(seen), val))
    return now


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--registered', action='store_true')
    ap.add_argument('--codecheck', nargs='*', default=None)
    ap.add_argument('--out', default='')
    a = ap.parse_args()
    if a.registered == (a.codecheck is not None):
        sys.exit('choose --registered or --codecheck FILE ...')
    if a.registered:
        recs, failed, missing = load_registered(fl.STUDY / 'results/registered')
        if missing:
            sys.exit('the registered run is incomplete; missing: %s' % ', '.join(missing))
        now = registered_provenance(recs + list(failed.values()))
        if failed:
            out = invalid_summary(failed, recs)
            out['registration'] = now
        else:
            out = summarize(recs, 'REGISTERED', list(fl.SPEECH_SOURCES), list(fl.MUSIC_SOURCES))
        dest = Path(a.out) if a.out else fl.STUDY / 'results/summary.json'
    else:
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
    dest.write_text(json.dumps(out, indent=1, default=lambda o: o.tolist() if hasattr(o, 'tolist') else str(o)))
    f, s = out['part_i_mode_aware_fill'], out['part_ii_stage1']
    print(json.dumps(dict(label=out['label'], valid=out['valid'],
                          part_i=dict(outcome=f['outcome'], Dm=f.get('Dm'), speech_estoi=f['speech_estoi_mode_aware']),
                          part_i_dense=out['part_i_dense_calibration_sensitivity'],
                          part_ii=dict(outcome=s['outcome'], target=s['target'], estoi=s['speech_estoi_median'])),
                     indent=1))


if __name__ == '__main__':
    main()
