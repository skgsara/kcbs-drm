"""Summarise a B0 run and apply the registered decision rules (protocol.md section 5).  Frozen with the protocol.

    python3 examples/dec01/b0-carousel/scripts/summarize_b0.py [--results DIR] [--out FILE]

Reads only results/b0_plan.json and results/b0_records.jsonl; no capture, key or corpus file.  Writes
results/b0_summary.json (refuses to overwrite) and prints the verdicts and the cell tables.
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
    'STOP': ('At least one recovered key disagrees with its truth (any arm, any run).  Track B stops: no '
             'session-M rebuild with v1, no new v1 labels, no v2 written on this evidence, and the user is told '
             'that the class-B sets v1 produced (pro-M-B, pro-E-B) need an audit caveat before any further use.  '
             'Each wrong key is diagnosed afterwards (label error, suspect group, or tool error) in addenda.md; a '
             'diagnosis can motivate a new registration (v1.1 or B0.1) but never reverses this stop.  The '
             'planted-edit verdict is reported but not used.'),
    'INCOMPLETE': ('A planned run is missing or failed (non-zero exit, timeout, no report, or a report showing '
                   'seeds or a holdout block), or a record is duplicated.  No verdict.  Fix the environment only (never the tool, the protocol or the inputs), '
                   'record the cause in addenda.md, move the partial results aside and repeat the whole registered '
                   'run once.  A second INCOMPLETE ends B0 without a verdict; the user decides.'),
    'FAIL_REPRO': ('0 wrong keys, but the frozen tool did not reproduce 623/623 and 365/365 under I1 or I2, or '
                   'the two hash seeds gave different keys.  v1 is not certified in this environment: no session-M '
                   'rebuild with v1 until an unregistered diagnosis (salvage outputs, Python/numpy versions, '
                   'corpus) explains the difference and a B0.1 is registered and passes.  The planted-edit verdict '
                   'is descriptive; the v2 decision is deferred to B0.1.'),
    'PASS': ('v1 reproduces its DEV result in this environment with 0 wrong keys, every labelled group held out '
             '(seedless), and makes 0 wrong keys on every planted-edit and split capture.  v1 may be used for the '
             'memo\'s session-M per-segment run once the user approves the rebuild (network access, multi-GB '
             'restore, Dream build); B0 itself does not schedule it.'),
}
EDIT_CONSEQUENCES = {
    'EDIT_HANDLED': ('v1 keeps at least half of its keys on both sides of every evaluable planted period change, '
                     'with 0 wrong.  The period-change explanation of session M\'s Edogawa 6140 shortfall loses '
                     'support: skip v2 (memo 4(3)).  Before any projection of B\'s gain, read the per-stream '
                     'denominators from the session-M seal manifests (user\'s OK).  If the session-M per-segment run '
                     'still confirms no period, do not write v2: take the memo\'s KILL route (template and '
                     'CRC-constrained record search).'),
    'EDIT_NOT_HANDLED': ('v1 loses keys across at least one evaluable planted period change.  v2 is not skipped.  '
                         'With the session-M signature (period unconfirmed because a control within +-3 carries at '
                         'least half the recurring records) in at least one cell, the period-change explanation '
                         'gains direct support on DEV: it is a sufficient mechanism, not a proof that it happened in '
                         'session M.  Without it, v1 fails differently from session M and the explanation is neither '
                         'supported nor refuted.  Either way the memo\'s order stands: the zero-code per-segment v1 '
                         'run on session M first (user\'s OK); if no segment confirms a period, write the one minimal '
                         'v2.  B0\'s planted-edit captures then become v2\'s development data and cannot be its test; '
                         'v2 needs fresh registered planted edits (new edit points) and session E.'),
    'EDIT_NOT_EVALUABLE': ('Too few evaluable cells (fewer than half, or a k with none).  The planted-edit question '
                           'is open; the v2 decision is left to the session-M per-segment run (memo 4(3)).'),
    'EDIT_WRONG': 'A wrong key in the planted-edit or split arm: the overall verdict is STOP.',
    'EDIT_INCOMPLETE': 'A planted-edit or split run failed or is missing: the overall verdict is INCOMPLETE.',
}


def load(results):
    plan = json.loads((results/'b0_plan.json').read_text(encoding='utf-8'))
    records = [json.loads(line) for line in (results/'b0_records.jsonl').read_text(encoding='utf-8').splitlines()
               if line.strip()]
    return plan, records


def ran(rec):
    return (rec is not None and rec.get('status') != 'not_built' and rec.get('run') is not None
            and rec['run'].get('returncode') == 0 and rec.get('score') is not None)


def reproduction(recs, shorts, expected_overlap):
    repro = {}
    for interp, arm in (('I1', 'R1'), ('I2', 'R2')):
        per, exact = {}, True
        for s in shorts:
            r = recs.get(f'{arm}-{s}')
            if not ran(r):
                per[s] = None
                exact = False
                continue
            sc, t = r['score'], r['tool']
            sub = sc.get('subset') or {}
            per[s] = dict(overlap=sc['in_truth'], agree=sc['agree'], wrong=sc['wrong'], keys=sc['keys'],
                          outside_labels=sc['outside_truth'], by_provenance=sc['by_provenance'],
                          outside_detail=r.get('outside'), period=t['period'], confirmed=t['confirmed'],
                          recurring_at_period=t['recurring_at_period'], controls=t['controls'],
                          xorlink_blocked=t['xorlink_blocked'], holdout_block=t['holdout_block'],
                          corpus_files=t['corpus_files'], expected_overlap=expected_overlap.get(s),
                          held_out_half=dict(sub, expected_groups=r.get('expected_holdout_groups')))
            exact &= (sc['wrong'] == 0 and sc['agree'] == sc['in_truth'] == expected_overlap.get(s))
        repro[interp] = dict(per_capture=per, reproduces=bool(exact))
    status = ('REPRODUCED_I1' if repro['I1']['reproduces'] else
              'REPRODUCED_I2' if repro['I2']['reproduces'] else 'NOT_REPRODUCED')
    return status, repro


def edit_table(plan, recs):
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
            row['class'], row['reason'] = 'ERROR', 'record missing'
        elif e.get('status') == 'not_built' or m.get('status') == 'not_built':
            row['class'], row['reason'] = 'NOT_EVALUABLE', e.get('reason') or m.get('reason')
        elif not (ran(e) and ran(m)):
            row['class'], row['reason'] = 'ERROR', 'run failed'
        else:
            cls, extra = B.classify_cell(e['score'], m['score'], construction=e['construction']['status'])
            row.update(extra)
            row['class'] = cls
            pc = e.get('planted_control') or {}
            row.update(P0=e['P0'], E=e['E'], planted_period=e['planted_period'], post_passes=e['post_passes'],
                       pre_passes=e['pre_passes'], construction=e['construction']['status'],
                       tool_period=e['tool']['period'], confirmed=e['tool']['confirmed'],
                       signature_m=e['tool']['signature_m'], recurring_at_period=e['tool']['recurring_at_period'],
                       best_control=e['tool']['best_control'], best_control_offset=e['tool']['best_control_offset'],
                       chose_planted=pc.get('chose_planted'), control_at_planted=pc.get('control_at_planted'),
                       xorlink_blocked=e['tool']['xorlink_blocked'],
                       null_period=m['tool']['period'], null_confirmed=m['tool']['confirmed'],
                       edit_pre=e['score']['by_side']['pre']['agree'],
                       edit_straddle=e['score']['by_side']['straddle']['agree'],
                       edit_post=e['score']['by_side']['post']['agree'],
                       null_pre=m['score']['by_side']['pre']['agree'],
                       null_straddle=m['score']['by_side']['straddle']['agree'],
                       null_post=m['score']['by_side']['post']['agree'],
                       edit_wrong=e['score']['wrong'], null_wrong=m['score']['wrong'])
        table.append(row)
    return table


def split_table(plan, recs, table):
    """Arm S (descriptive): oracle segmentation at the edit point, against the unsegmented matched null."""
    by_cell = {r['cell']: r for r in table}
    pre_rec = {p['short']: recs.get(p['run_id']) for p in plan['runs'] if p['arm'] == 'split_pre'}
    cells = {}
    for p in plan['runs']:
        if p['arm'] in ('split_edit', 'split_mnull'):
            cells.setdefault(p['cell'], dict(capture=p['short'], op=p['op'], k=p['k'], f=p['f']))[p['arm']] = \
                recs.get(p['run_id'])
    rows = []
    for cid, c in cells.items():
        se, sm, pre = c.get('split_edit'), c.get('split_mnull'), pre_rec.get(c['capture'])
        row = dict(cell=cid, capture=c['capture'], op=c['op'], k=c['k'], f=c['f'])
        base = by_cell.get(cid, {})
        if se is None or sm is None or pre is None:
            row['class'] = 'ERROR'
        elif 'not_built' in (se.get('status'), sm.get('status'), pre.get('status')):
            row['class'] = 'NOT_EVALUABLE'
        elif not (ran(se) and ran(sm) and ran(pre)):
            row['class'] = 'ERROR'
        else:
            n_pre, n_post = base.get('null_pre'), base.get('null_post')
            row.update(pre_agree=pre['score']['agree'], pre_period=pre['tool']['period'],
                       pre_confirmed=pre['tool']['confirmed'], post_edit_agree=se['score']['agree'],
                       post_edit_period=se['tool']['period'], post_edit_confirmed=se['tool']['confirmed'],
                       post_null_agree=sm['score']['agree'], post_null_period=sm['tool']['period'],
                       unsegmented_null_pre=n_pre, unsegmented_null_post=n_post,
                       wrong=pre['score']['wrong'] + se['score']['wrong'] + sm['score']['wrong'])
            if row['wrong']:
                row['class'] = 'WRONG'
            elif not n_pre or not n_post or n_pre < B.MIN_SIDE_KEYS or n_post < B.MIN_SIDE_KEYS:
                row['class'] = 'NOT_EVALUABLE'
            else:
                good = (row['pre_agree'] >= B.HANDLED_RATIO * n_pre) + (row['post_edit_agree'] >=
                                                                        B.HANDLED_RATIO * n_post)
                row['class'] = {2: 'SPLIT_HANDLED', 1: 'SPLIT_ONE_SIDED', 0: 'SPLIT_FAILED'}[good]
        rows.append(row)
    return rows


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

    r_status, repro = reproduction(recs, shorts, expected_overlap)
    determinism = {s: bool(ran(recs.get(f'R1-{s}')) and ran(recs.get(f'R1b-{s}')) and
                           recs[f'R1-{s}']['score']['content_sha256'] == recs[f'R1b-{s}']['score']['content_sha256'])
                   for s in shorts}
    holdout_seen = [i for i, r in recs.items() if ran(r) and r['tool'].get('holdout_block')]
    seeded = [i for i, r in recs.items() if ran(r) and r['tool'].get('seeds')]
    errors += [i for i in sorted(set(holdout_seen) | set(seeded)) if i not in errors]   # configuration error

    table = edit_table(plan, recs)
    classes = Counter(r['class'] for r in table)
    evaluable = [r for r in table if r['class'] in ('HANDLED', 'ONE_SIDED', 'FAILED')]
    per_k = {k: sum(1 for r in evaluable if r['k'] == k) for k in ks}
    split_rows = split_table(plan, recs, table)
    split_ids = [p['run_id'] for p in plan['runs'] if p['arm'].startswith('split')]
    split_bad = [i for i in split_ids if i in missing or i in errors]
    split_wrong = [i for i in split_ids if i in wrong]
    if classes.get('WRONG') or split_wrong or any(i in wrong for i in ('N-' + s for s in shorts)):
        e_status = 'EDIT_WRONG'
    elif classes.get('ERROR') or split_bad or any(f'N-{s}' in missing + errors for s in shorts):
        e_status = 'EDIT_INCOMPLETE'
    elif len(evaluable) < 0.5 * len(table) or any(v == 0 for v in per_k.values()):
        e_status = 'EDIT_NOT_EVALUABLE'
    elif all(r['class'] == 'HANDLED' for r in evaluable):
        e_status = 'EDIT_HANDLED'
    else:
        e_status = 'EDIT_NOT_HANDLED'
    sig_m = [r['cell'] for r in table if r.get('signature_m')]

    if wrong:
        overall = 'STOP'
    elif missing or errors or duplicates:
        overall = 'INCOMPLETE'
    elif r_status == 'NOT_REPRODUCED' or not all(determinism.values()):
        overall = 'FAIL_REPRO'
    else:
        overall = 'PASS'
    breakdown = {}
    for key in ('capture', 'op', 'k', 'f'):
        breakdown[key] = {str(v): dict(Counter(r['class'] for r in table if r[key] == v))
                          for v in sorted({r[key] for r in table})}
    return dict(
        overall=overall, overall_consequence=CONSEQUENCES[overall],
        reproduction=r_status, reproduction_detail=repro, determinism=determinism,
        edit=e_status, edit_binding_for_v2_decision=(overall == 'PASS'),
        edit_consequence=EDIT_CONSEQUENCES[e_status],
        edit_signature_m_cells=sig_m, edit_classes=dict(classes), edit_evaluable=len(evaluable),
        edit_cells=len(table), edit_evaluable_per_k=per_k, edit_breakdown=breakdown, edit_table=table,
        split_classes=dict(Counter(r['class'] for r in split_rows)), split_table=split_rows,
        wrong_keys=wrong, missing_runs=missing, failed_runs=errors, duplicate_records=duplicates,
        holdout_block_seen=holdout_seen, seeded_runs=seeded,
        null_runs={s: (dict(agree=recs[f'N-{s}']['score']['agree'], keys=recs[f'N-{s}']['score']['keys'],
                            period=recs[f'N-{s}']['tool']['period'], confirmed=recs[f'N-{s}']['tool']['confirmed'],
                            P0=recs[f'N-{s}'].get('P0'))
                       if ran(recs.get(f'N-{s}')) else None) for s in shorts})


def print_summary(s):
    print(f"overall: {s['overall']}   reproduction: {s['reproduction']}   determinism: {s['determinism']}")
    for interp, d in s['reproduction_detail'].items():
        for cap, v in d['per_capture'].items():
            if v:
                h = v['held_out_half']
                print(f"  {interp} {cap}: {v['agree']}/{v['overlap']} agree, {v['wrong']} wrong "
                      f"(expected {v['expected_overlap']}), keys {v['keys']}, period {v['period']} "
                      f"confirmed={v['confirmed']}; held-out half {h.get('agree')}/{h.get('groups')} "
                      f"(seeded receipt denominator {h.get('expected_groups')})")
    print(f"edit: {s['edit']} (binding for the v2 decision: {s['edit_binding_for_v2_decision']}); "
          f"classes {s['edit_classes']}; evaluable {s['edit_evaluable']}/{s['edit_cells']}; "
          f"signature-M cells {len(s['edit_signature_m_cells'])}")
    cols = ('cell', 'class', 'tool_period', 'planted_period', 'confirmed', 'signature_m', 'edit_pre', 'null_pre',
            'edit_post', 'null_post', 'construction')
    print('  ' + ' | '.join(cols))
    for r in s['edit_table']:
        print('  ' + ' | '.join(str(r.get(c)) for c in cols))
    print(f"split (descriptive): {s['split_classes']}")
    cols = ('cell', 'class', 'pre_agree', 'unsegmented_null_pre', 'post_edit_agree', 'post_null_agree',
            'unsegmented_null_post', 'post_edit_period')
    print('  ' + ' | '.join(cols))
    for r in s['split_table']:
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
    plan, records = load(a.results)
    s = summarize(plan, records)
    out.write_text(json.dumps(s, indent=1, ensure_ascii=False), encoding='utf-8')
    print_summary(s)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
