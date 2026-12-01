"""Summarise a B0 run and apply the registered decision rules (protocol.md section 5).  Frozen with the protocol.

    python3 examples/dec01/b0-carousel/scripts/summarize_b0.py [--results DIR] [--out FILE]

Reads only results/b0_plan.json and results/b0_records.jsonl (and b0_run.json if present); no capture, key or
corpus file.  Writes results/b0_summary.json (refuses to overwrite) and prints the verdict and the cell table.
"""
import argparse
from collections import Counter
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True

import b0lib as B  # noqa: E402

CONSEQUENCES = {
    'STOP': ('At least one recovered key disagrees with its truth.  Track B stops: no session-M rebuild with v1, '
             'no new v1 labels, and the user is asked to attach an audit caveat to the class-B sets v1 produced '
             '(pro-M-B, pro-E-B) before any further use.  Each wrong key may be diagnosed afterwards (label error '
             'or tool error); a diagnosis can motivate a new registration (v1.1 or B0.1) but never reverses this '
             'stop.  The planted-edit verdict is reported but not used.'),
    'INCOMPLETE': ('A planned run is missing or failed (non-zero exit, timeout, no report).  No verdict.  Fix the '
                   'environment only (never the tool, the protocol or the inputs), record the cause in addenda.md, '
                   'move the partial results aside and repeat the whole registered run once.'),
    'FAIL_REPRO': ('0 wrong keys, but the frozen tool did not reproduce 623/623 and 365/365 under I1 or I2, or two '
                   'hash seeds gave different keys.  v1 is not certified in this environment: no session-M rebuild '
                   'until an unregistered diagnosis (salvage outputs, Python/numpy versions, corpus) explains the '
                   'difference and a B0.1 is registered and passes.  The planted-edit verdict is descriptive; the '
                   'v2 decision is deferred to B0.1.'),
    'PASS': ('v1 reproduces its DEV result in this environment with 0 wrong keys, every labelled group held out '
             '(seedless).  v1 may be used for the memo\'s session-M per-segment run once the user approves the '
             'rebuild (network access, multi-GB restore, Dream build); B0 itself does not schedule it.'),
}
EDIT_CONSEQUENCES = {
    'EDIT_HANDLED': ('v1 keeps at least half of its keys on both sides of every evaluable planted period change, '
                     'with 0 wrong.  The period-change explanation of session M\'s Edogawa 6140 shortfall loses '
                     'support: skip v2.  Before any projection of B\'s gain, read the per-stream denominators from '
                     'the session-M seal manifests (user\'s OK).  If the session-M per-segment run still confirms no '
                     'period, do not write v2: take the memo\'s KILL route (template and CRC-constrained record '
                     'search).'),
    'EDIT_NOT_HANDLED': ('v1 loses keys across at least one evaluable planted period change.  v2 is not skipped. '
                         'With the session-M signature (period unconfirmed because a control within +-3 carries at '
                         'least half the recurring records) the period-change explanation gains direct support on '
                         'DEV; without it, v1 fails differently from session M and the explanation is neither '
                         'supported nor refuted.  Either way the memo\'s order stands: the zero-code per-segment v1 '
                         'run on session M first (user\'s OK); if no segment confirms a period, write the one '
                         'minimal v2.  B0\'s planted-edit captures then become v2\'s development data and cannot be '
                         'its test; v2 needs fresh registered planted edits (new positions) and session E.'),
    'EDIT_NOT_EVALUABLE': ('Too few evaluable cells (fewer than half, or a k with none).  The planted-edit question '
                           'is open; the v2 decision is left to the session-M per-segment run (memo 4(3)).'),
    'EDIT_WRONG': 'A wrong key in the planted-edit arm: the overall verdict is STOP.',
    'EDIT_INCOMPLETE': 'A planted-edit run failed: the overall verdict is INCOMPLETE.',
}


def load(results):
    plan = json.loads((results/'b0_plan.json').read_text(encoding='utf-8'))
    records = [json.loads(line) for line in (results/'b0_records.jsonl').read_text(encoding='utf-8').splitlines()
               if line.strip()]
    run = None
    if (results/'b0_run.json').exists():
        run = json.loads((results/'b0_run.json').read_text(encoding='utf-8'))
    return plan, records, run


def ran(rec):
    return (rec is not None and rec.get('status') != 'not_built' and rec.get('run') is not None
            and rec['run'].get('returncode') == 0 and rec.get('score') is not None)


def summarize(plan, records, expected_overlap=None, ks=None):
    expected_overlap = expected_overlap or dict(B.EXPECTED_OVERLAP)
    ks = list(ks or B.KS)
    recs, duplicates = {}, []
    for r in records:
        if r['run_id'] in recs:
            duplicates.append(r['run_id'])
        recs[r['run_id']] = r
    planned = [p['run_id'] for p in plan['runs']]
    missing = [i for i in planned if i not in recs]
    errors = [i for i in planned if i in recs and recs[i].get('status') != 'not_built' and not ran(recs[i])]
    wrong = {i: dict(wrong=r['score']['wrong'], wrong_list=r['score']['wrong_list'])
             for i, r in recs.items() if r.get('score') and r['score']['wrong'] > 0}
    shorts = sorted({p['short'] for p in plan['runs']})

    # ---- arm R
    repro = {}
    for interp, arm in (('I1', 'R1'), ('I2', 'R2')):
        per, clean = {}, {}
        for s in shorts:
            r = recs.get(f'{arm}-{s}')
            if not ran(r):
                per[s], clean[s] = None, None
                continue
            sc, t = r['score'], r['tool']
            per[s] = dict(overlap=sc['in_truth'], agree=sc['agree'], wrong=sc['wrong'], keys=sc['keys'],
                          outside_labels=sc['outside_truth'], by_provenance=sc['by_provenance'],
                          outside_detail=r.get('outside'), period=t['period'], confirmed=t['confirmed'],
                          recurring_at_period=t['recurring_at_period'], controls=t['controls'],
                          xorlink_blocked=t['xorlink_blocked'], holdout_block=t['holdout_block'],
                          corpus_files=t['corpus_files'], expected_overlap=expected_overlap.get(s))
            clean[s] = sc['in_truth'] if (sc['wrong'] == 0 and sc['agree'] == sc['in_truth']) else None
        exact = all(clean[s] is not None and clean[s] == expected_overlap.get(s) for s in shorts)
        swapped = (not exact and len(shorts) == 2 and all(clean[s] is not None for s in shorts)
                   and sorted(clean.values()) == sorted(expected_overlap[s] for s in shorts)
                   and clean[shorts[0]] != clean[shorts[1]])
        repro[interp] = dict(per_capture=per, exact=exact, swapped=swapped, reproduces=bool(exact or swapped))
    if repro['I1']['reproduces']:
        r_status = 'REPRODUCED_I1'
    elif repro['I2']['reproduces']:
        r_status = 'REPRODUCED_I2'
    else:
        r_status = 'NOT_REPRODUCED'
    determinism = {}
    for s in shorts:
        a, b = recs.get(f'R1-{s}'), recs.get(f'R1b-{s}')
        determinism[s] = (ran(a) and ran(b) and a['score']['content_sha256'] == b['score']['content_sha256'])
    holdout_seen = [i for i, r in recs.items() if ran(r) and r['tool'].get('holdout_block')]
    seeded = [i for i, r in recs.items() if ran(r) and r['tool'].get('seeds')]

    # ---- arm E
    cells = {}
    for p in plan['runs']:
        if p['arm'] in ('edit', 'mnull'):
            cells.setdefault(p['cell'], dict(capture=p['short'], op=p['op'], k=p['k'], f=p['f']))[p['arm']] = \
                recs.get(p['run_id'])
    table = []
    for cid, c in cells.items():
        e, m = c.get('edit'), c.get('mnull')
        row = dict(cell=cid, capture=c['capture'], op=c['op'], k=c['k'], f=c['f'])
        if e is None or m is None:
            row['class'] = 'ERROR'
            row['reason'] = 'record missing'
        elif e.get('status') == 'not_built' or m.get('status') == 'not_built':
            row['class'], row['reason'] = 'NOT_EVALUABLE', e.get('reason') or m.get('reason')
        elif not (ran(e) and ran(m)):
            row['class'], row['reason'] = 'ERROR', 'run failed'
        else:
            cls, extra = B.classify_cell(e['score'], m['score'], construction=e['construction']['status'])
            row.update(extra)
            row['class'] = cls
            row.update(P0=e['P0'], E=e['E'], planted_period=e['planted_period'], post_passes=e['post_passes'],
                       pre_passes=e['pre_passes'], construction=e['construction']['status'],
                       tool_period=e['tool']['period'], confirmed=e['tool']['confirmed'],
                       signature_m=e['tool']['signature_m'], recurring_at_period=e['tool']['recurring_at_period'],
                       best_control=e['tool']['best_control'], xorlink_blocked=e['tool']['xorlink_blocked'],
                       null_period=m['tool']['period'], null_confirmed=m['tool']['confirmed'],
                       edit_pre=e['score']['by_side']['pre']['agree'],
                       edit_post=e['score']['by_side']['post']['agree'],
                       null_pre=m['score']['by_side']['pre']['agree'],
                       null_post=m['score']['by_side']['post']['agree'],
                       edit_wrong=e['score']['wrong'], null_wrong=m['score']['wrong'])
        table.append(row)
    classes = Counter(r['class'] for r in table)
    evaluable = [r for r in table if r['class'] in ('HANDLED', 'ONE_SIDED', 'FAILED')]
    per_k = {k: sum(1 for r in evaluable if r['k'] == k) for k in ks}
    if classes.get('WRONG'):
        e_status = 'EDIT_WRONG'
    elif classes.get('ERROR'):
        e_status = 'EDIT_INCOMPLETE'
    elif len(evaluable) < 0.5 * len(table) or any(v == 0 for v in per_k.values()):
        e_status = 'EDIT_NOT_EVALUABLE'
    elif all(r['class'] == 'HANDLED' for r in evaluable):
        e_status = 'EDIT_HANDLED'
    else:
        e_status = 'EDIT_NOT_HANDLED'
    sig_m = [r['cell'] for r in table if r.get('signature_m')]

    # ---- overall
    if wrong:
        overall = 'STOP'
    elif missing or errors or duplicates:
        overall = 'INCOMPLETE'
    elif r_status == 'NOT_REPRODUCED' or not all(determinism.values()):
        overall = 'FAIL_REPRO'
    else:
        overall = 'PASS'
    edit_binding = overall == 'PASS'
    breakdown = {}
    for key in ('capture', 'op', 'k', 'f'):
        breakdown[key] = {str(v): dict(Counter(r['class'] for r in table if r[key] == v))
                          for v in sorted({r[key] for r in table})}
    return dict(
        overall=overall, overall_consequence=CONSEQUENCES[overall],
        reproduction=r_status, reproduction_detail=repro, determinism=determinism,
        edit=e_status, edit_binding_for_v2_decision=edit_binding, edit_consequence=EDIT_CONSEQUENCES[e_status],
        edit_signature_m_cells=sig_m, edit_classes=dict(classes), edit_evaluable=len(evaluable),
        edit_cells=len(table), edit_evaluable_per_k=per_k, edit_breakdown=breakdown, edit_table=table,
        wrong_keys=wrong, missing_runs=missing, failed_runs=errors, duplicate_records=duplicates,
        holdout_block_seen=holdout_seen, seeded_runs=seeded,
        null_runs={s: (dict(agree=recs[f'N-{s}']['score']['agree'], keys=recs[f'N-{s}']['score']['keys'],
                            period=recs[f'N-{s}']['tool']['period'], P0=recs[f'N-{s}'].get('P0'))
                       if ran(recs.get(f'N-{s}')) else None) for s in shorts})


def print_summary(s):
    print(f"overall: {s['overall']}   reproduction: {s['reproduction']}   determinism: {s['determinism']}")
    for interp, d in s['reproduction_detail'].items():
        for cap, v in d['per_capture'].items():
            if v:
                print(f"  {interp} {cap}: {v['agree']}/{v['overlap']} agree, {v['wrong']} wrong "
                      f"(expected {v['expected_overlap']}), keys {v['keys']}, period {v['period']} "
                      f"confirmed={v['confirmed']}")
    print(f"edit: {s['edit']} (binding for the v2 decision: {s['edit_binding_for_v2_decision']}); "
          f"classes {s['edit_classes']}; evaluable {s['edit_evaluable']}/{s['edit_cells']}; "
          f"signature-M cells {len(s['edit_signature_m_cells'])}")
    cols = ('cell', 'class', 'tool_period', 'confirmed', 'signature_m', 'edit_pre', 'null_pre', 'edit_post',
            'null_post', 'construction')
    print('  ' + ' | '.join(cols))
    for r in s['edit_table']:
        print('  ' + ' | '.join(str(r.get(c)) for c in cols))
    print('consequence:', s['overall_consequence'])
    print('edit consequence:', s['edit_consequence'])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--results', type=Path, default=B.STUDY/'results')
    ap.add_argument('--out', type=Path, default=None, help='default: <results>/b0_summary.json')
    a = ap.parse_args(argv)
    out = a.out or a.results/'b0_summary.json'
    if out.exists():
        sys.exit(f'{out} exists; refusing to overwrite')
    plan, records, _ = load(a.results)
    s = summarize(plan, records)
    out.write_text(json.dumps(s, indent=1, ensure_ascii=False), encoding='utf-8')
    print_summary(s)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
