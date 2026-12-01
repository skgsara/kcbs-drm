"""Summarise a B0 run and apply the registered decision rules (protocol.md section 5).  Frozen with the protocol.

    python3 examples/dec01/b0-carousel/scripts/summarize_b0.py [--results DIR] [--out FILE]

Reads only results/b0_plan.json, results/b0_records.jsonl and results/b0_run.json; no capture, key or corpus file.
Writes results/b0_summary.json (refuses to overwrite) and prints the verdicts and the cell tables.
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

SEEDLESS_SCOPE = ('B0 certifies the seedless path of v1 only.  Sessions M and E ran v1 seeded from their own class-A '
                  'keys (seeds enter period detection, the seed audit and XOR-links from seeds); B0 never runs that '
                  'path, and the session-M run\'s own held-out-seed check is what covers it.')
CONSEQUENCES = {
    'HALT_SEALED_WINDOW': ('A registered key file has rows in the sealed TEST counter window 43,730,000-43,772,000.  '
                           'The driver stopped before reading any key byte of that file and nothing was run.  B0 stops '
                           'here with no verdict and is not retried with that file.  Track B is told that B0 cannot '
                           'run on the registered labels; the user decides how to proceed (for example a key file '
                           'cut to the DEV counters by someone with the owner\'s OK, under a new registration).  The '
                           'memo\'s session-M thresholds and the v2 decision are unchanged.'),
    'STOP': ('At least one recovered key disagrees with its truth (any arm, any run).  Track B stops: no session-M '
             'rebuild with v1, no new v1 labels, no v2 written on this evidence, and the user is told that the class-B '
             'sets v1 produced (pro-M-B, pro-E-B) need an audit caveat before any further use.  Each wrong key is '
             'diagnosed afterwards in addenda.md by the registered procedure (protocol section 5.7: bytes differing, '
             'and for a suspect group the role-0 gate evidence for both keys); a diagnosis can motivate a new '
             'registration (v1.1 or B0.1) but never reverses this stop, even when every wrong key lies on a suspect '
             'group.  The planted-edit verdict is reported but not used.'),
    'INCOMPLETE': ('A planned run has no record, a record is duplicated, a failed run lacks the registered retry, or a '
                   'report shows seeds or a holdout block (configuration error).  No verdict.  After an interruption, '
                   'resume with --resume (protocol section 3.5).  Otherwise record the cause in addenda.md, move '
                   'results/ and work/run/ aside as attempt-<n> and repeat the registered run once from the start; a '
                   'second INCOMPLETE ends B0 without a verdict and the user decides.'),
    'FAIL_REPRO': ('0 wrong keys, but the receipt\'s leave-one-capture-out result was not reproduced under I1 (the '
                   'other capture\'s items file), or R1 and R1b gave different keys, or an R1/R1b run failed twice '
                   '(a tool error on DEV input).  v1 is not certified in this environment: no session-M rebuild with '
                   'v1 until an unregistered diagnosis (starting from the registered diagnosis fields: held-out half '
                   'against 553/294, overlap against the candidate set) explains the difference and a B0.1 is '
                   'registered and passes.  When only I2 reproduces (REPRODUCED_I2_ONLY), the receipt\'s numbers came '
                   'from a corpus holding the target capture\'s own text: a receipt-description mismatch, and a '
                   'seedless certification under an own-text corpus only, which does not match session M (its '
                   'corpus held DEV text, not session-M text); B0.1 must say which reading it registers.  The '
                   'planted-edit verdict is descriptive; the v2 decision is deferred to B0.1.'),
    'PASS': ('v1 reproduces 623/623 and 365/365 seedless under I1 in this environment, R1 equals R1b, and no run made '
             'a wrong key.  ' + SEEDLESS_SCOPE + '  v1 may be used for the memo\'s session-M per-segment run once the '
             'user approves the rebuild (network access, multi-GB restore, Dream build); B0 itself does not schedule '
             'it.'),
}
EDIT_CONSEQUENCES = {
    'EDIT_HANDLED': ('In every evaluable decisive cell (at least two passes on each side) v1 kept at least 0.75 of the '
                     'matched null\'s keys on both sides, with 0 wrong.  v1\'s single-period design did not predict '
                     'this.  The period-change explanation of session M\'s Edogawa 6140 shortfall loses support: skip '
                     'v2 (memo 4(3)).  Before any projection of B\'s gain, read the per-stream denominators from the '
                     'session-M seal manifests (user\'s OK).  If the session-M per-segment run still confirms no '
                     'period, do not write v2: take the memo\'s KILL route (template and CRC-constrained record '
                     'search).'),
    'EDIT_NOT_HANDLED': ('v1 lost keys across at least one evaluable decisive planted period change, as its '
                         'single-period design predicts.  v2 is not skipped: B0 leaves the memo\'s default unchanged.  '
                         'With the session-M signature REPRODUCED or PARTIAL (period unconfirmed because a control '
                         'within +-3 carries at least half the recurring records) the period-change explanation gains '
                         'direct support on DEV at DEV pass counts: a sufficient mechanism, not proof that it happened '
                         'in session M, and B0 was seedless where session M was seeded.  With it ABSENT or '
                         'NOT_TESTABLE, v1 fails differently from session M and the explanation is neither supported '
                         'nor refuted.  Either way the memo\'s order stands: the zero-code per-segment v1 run on '
                         'session M first (user\'s OK); if no segment confirms a period, write the one minimal v2.  '
                         'B0\'s planted-edit captures then become v2\'s development data and cannot be its test; v2 '
                         'needs fresh registered planted edits (new edit points) and session E.'),
    'EDIT_NOT_EVALUABLE': ('Fewer than 4 evaluable decisive cells (cells with at least two passes on each side).  The '
                           'planted-edit question stays open and B0 leaves the memo\'s default (v2 not skipped) '
                           'unchanged; the v2 decision is left to the session-M per-segment run (memo 4(3)).'),
    'EDIT_WRONG': 'A wrong key in the planted-edit, null or split arm: the overall verdict is STOP.',
    'EDIT_INCOMPLETE': 'A planted-edit, null or split record is missing or unretried: the overall verdict is INCOMPLETE.',
    'EDIT_NONE': 'No planted-edit run took place (sealed-window halt).',
}


def load(results):
    plan = json.loads((results/'b0_plan.json').read_text(encoding='utf-8'))
    path = results/'b0_records.jsonl'
    records = ([json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]
               if path.exists() else [])
    rp = results/'b0_run.json'
    receipt = json.loads(rp.read_text(encoding='utf-8')) if rp.exists() else {}
    return plan, records, receipt


def failed_twice(rec):
    return bool(rec is not None and (rec.get('run') or {}).get('failed_reproducibly'))


def ran(rec):
    return (rec is not None and rec.get('status') != 'not_built' and rec.get('run') is not None
            and rec['run'].get('returncode') == 0 and rec.get('score') is not None and not failed_twice(rec))


def reproduction(recs, shorts, expected_overlap, expected_holdout):
    repro = {}
    for interp, arm in (('I1', 'R1'), ('I2', 'R2')):
        per, exact = {}, True
        for s in shorts:
            r = recs.get(f'{arm}-{s}')
            if not ran(r):
                per[s] = dict(missing=r is None, failed_twice=failed_twice(r),
                              failure_kind=(r or {}).get('run', {}).get('failure_kind') if r else None)
                exact = False
                continue
            sc, t = r['score'], r['tool']
            sub = sc.get('subset') or {}
            cand = r.get('score_candidates') or {}
            want_half = expected_holdout.get(s)
            per[s] = dict(overlap=sc['in_truth'], agree=sc['agree'], wrong=sc['wrong'], keys=sc['keys'],
                          outside_labels=sc['outside_truth'], by_provenance=sc['by_provenance'],
                          outside_detail=r.get('outside'), period=t['period'], confirmed=t['confirmed'],
                          recurring_at_period=t['recurring_at_period'], controls=t['controls'],
                          xorlink_blocked=t['xorlink_blocked'], holdout_block=t['holdout_block'],
                          corpus_files=t['corpus_files'], expected_overlap=expected_overlap.get(s),
                          held_out_half=dict(sub, expected_groups=want_half,
                                             size_matches=sub.get('groups') == want_half),
                          candidates=dict(overlap=cand.get('in_truth'), agree=cand.get('agree'),
                                          disagree=cand.get('wrong'), held_out_half=cand.get('subset')),
                          retried=len((r['run'].get('attempts') or [])) > 1)
            exact &= (sc['wrong'] == 0 and sc['agree'] == sc['in_truth'] == expected_overlap.get(s))
        repro[interp] = dict(per_capture=per, reproduces=bool(exact))
    status = ('REPRODUCED_I1' if repro['I1']['reproduces'] else
              'REPRODUCED_I2_ONLY' if repro['I2']['reproduces'] else 'NOT_REPRODUCED')
    return status, repro


def repro_diagnosis(repro):
    """Registered diagnosis fields for a FAIL_REPRO (protocol section 5.2), per capture under I1."""
    out = {}
    for s, v in repro['I1']['per_capture'].items():
        if 'agree' not in v:
            out[s] = dict(run='missing' if v.get('missing') else f'failed twice ({v.get("failure_kind")})')
            continue
        want = v['expected_overlap']
        half = v['held_out_half']
        label_set = ('L_confirmed' if half.get('size_matches') else
                     'label_set_difference_candidates_half_matches'
                     if (v['candidates'].get('held_out_half') or {}).get('groups') == half.get('expected_groups')
                     else 'label_set_difference')
        if v['wrong']:
            count = 'wrong_keys'
        elif v['agree'] == want:
            count = 'exact'
        elif v['candidates'].get('agree') == want and not v['candidates'].get('disagree'):
            count = 'candidate_set_count_matches'
        else:
            count = 'higher_zero_wrong' if v['agree'] > want else 'lower_zero_wrong'
        out[s] = dict(label_set=label_set, count=count, agree=v['agree'], expected=want,
                      held_out_half=half.get('groups'), expected_half=half.get('expected_groups'),
                      candidates_agree=v['candidates'].get('agree'))
    return out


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
        pred = (e or {}).get('prediction') or {}
        row.update(predicted_class=pred.get('predicted_class'), predicted_signature_m=pred.get('predicted_signature_m'),
                   predicted_period=pred.get('predicted_period'), decisive=bool(pred.get('decisive')),
                   pred_pre_passes=pred.get('pre_passes'), pred_post_passes=pred.get('post_passes'),
                   mechanical_pre_ratio_if_planted=pred.get('mechanical_pre_ratio_if_planted'))
        if e is None or m is None:
            row['class'], row['reason'] = 'ERROR', 'record missing'
        elif e.get('status') == 'not_built' or m.get('status') == 'not_built':
            row['class'], row['reason'] = 'NOT_EVALUABLE', e.get('reason') or m.get('reason')
        elif failed_twice(e) or failed_twice(m):
            kinds = [x['run'].get('failure_kind') for x in (e, m) if failed_twice(x)]
            row['class'], row['reason'] = 'NOT_EVALUABLE', f'tool run failed twice ({", ".join(kinds)})'
        elif not (ran(e) and ran(m)):
            row['class'], row['reason'] = 'ERROR', 'run failed without the registered retry'
        else:
            cls, extra = B.classify_cell(e['score'], m['score'], construction=e['construction']['status'])
            row.update(extra)
            row['class'] = cls
            if cls == 'NOT_EVALUABLE':
                row['reason'] = extra.get('reason')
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
            if cls in ('HANDLED', 'ONE_SIDED', 'FAILED'):
                row['beyond_design'] = B.beyond_design(extra)
                if row['mechanical_pre_ratio_if_planted'] is not None:
                    row['ratio_pre_minus_mechanical'] = extra['ratio_pre'] - row['mechanical_pre_ratio_if_planted']
                if row['predicted_class'] not in (None, 'UNCERTAIN'):
                    row['prediction_agrees'] = row['predicted_class'] == cls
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
        elif failed_twice(se) or failed_twice(sm) or failed_twice(pre):
            row['class'], row['reason'] = 'NOT_EVALUABLE', 'tool run failed twice'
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


def departures(receipt):
    out = []
    for i, st in enumerate(receipt.get('starts') or []):
        e1 = st.get('e1') or {}
        if e1.get('allow_beside_e1'):
            out.append(dict(start=i, at=st.get('at'), departure='--allow-beside-e1 given',
                            e1_pids=e1.get('e1_pids'), ran_beside_e1=e1.get('ran_beside_e1'),
                            e1_receipt_exists=e1.get('e1_receipt_exists'),
                            needs='the owner\'s explicit OK (protocol sections 7 and 10)'))
    return out


def signature_status(decisive):
    d3 = [r for r in decisive if r['k'] <= B.TOOL_CONTROL_SPAN]
    n = sum(1 for r in d3 if r.get('signature_m'))
    if not d3:
        return 'NOT_TESTABLE', d3, n
    if n >= 0.5 * len(d3):
        return 'REPRODUCED', d3, n
    return ('PARTIAL' if n else 'ABSENT'), d3, n


def summarize(plan, records, expected_overlap=None, ks=None, receipt=None, expected_holdout=None):
    expected_overlap = expected_overlap or dict(B.EXPECTED_OVERLAP)
    expected_holdout = expected_holdout or dict(B.EXPECTED_HOLDOUT_GROUPS)
    receipt = receipt or {}
    ks = list(ks or B.KS)
    recs, duplicates = {}, []
    for r in records:
        if r['run_id'] in recs:
            duplicates.append(r['run_id'])
        recs[r['run_id']] = r
    planned = [p['run_id'] for p in plan['runs']]
    missing = [i for i in planned if i not in recs]
    twice = [i for i in planned if failed_twice(recs.get(i))]
    errors = [i for i in planned if i in recs and recs[i].get('status') != 'not_built' and not ran(recs[i])
              and i not in twice]
    wrong = {i: dict(wrong=r['score']['wrong'], wrong_list=r['score']['wrong_list'])
             for i, r in recs.items() if r.get('score') and r['score']['wrong'] > 0}
    wrong_suspect = sum(1 for v in wrong.values() for w in v['wrong_list'] if w.get('suspect'))
    wrong_total = sum(v['wrong'] for v in wrong.values())
    shorts = sorted({p['short'] for p in plan['runs']})
    sealed = [h for h in receipt.get('halts') or [] if h.get('kind') == 'sealed_window']

    r_status, repro = reproduction(recs, shorts, expected_overlap, expected_holdout)
    determinism = {s: bool(ran(recs.get(f'R1-{s}')) and ran(recs.get(f'R1b-{s}')) and
                           recs[f'R1-{s}']['score']['content_sha256'] == recs[f'R1b-{s}']['score']['content_sha256'])
                   for s in shorts}
    holdout_seen = [i for i, r in recs.items() if ran(r) and r['tool'].get('holdout_block')]
    seeded = [i for i, r in recs.items() if ran(r) and r['tool'].get('seeds')]
    config_errors = sorted(set(holdout_seen) | set(seeded))
    r_failed = [i for i in twice if recs[i]['arm'] in ('R1', 'R1b')]

    table = edit_table(plan, recs)
    classes = Counter(r['class'] for r in table)
    evaluable = [r for r in table if r['class'] in ('HANDLED', 'ONE_SIDED', 'FAILED')]
    decisive = [r for r in evaluable if r['decisive']]
    per_k = {k: sum(1 for r in evaluable if r['k'] == k) for k in ks}
    split_rows = split_table(plan, recs, table)
    split_ids = [p['run_id'] for p in plan['runs'] if p['arm'].startswith('split')]
    split_bad = [i for i in split_ids if i in missing or i in errors]
    split_wrong = [i for i in split_ids if i in wrong]
    sig_status, d3, n_sig = signature_status(decisive)
    if sealed and not records:
        e_status = 'EDIT_NONE'
    elif classes.get('WRONG') or split_wrong or any(i in wrong for i in ('N-' + s for s in shorts)):
        e_status = 'EDIT_WRONG'
    elif classes.get('ERROR') or split_bad or any(f'N-{s}' in missing + errors for s in shorts):
        e_status = 'EDIT_INCOMPLETE'
    elif len(decisive) < B.MIN_DECISIVE_CELLS:
        e_status = 'EDIT_NOT_EVALUABLE'
    elif all(r['beyond_design'] for r in decisive):
        e_status = 'EDIT_HANDLED'
    else:
        e_status = 'EDIT_NOT_HANDLED'
    sig_m = [r['cell'] for r in table if r.get('signature_m')]
    agreeing = [r for r in table if 'prediction_agrees' in r]

    reasons = []
    if sealed:
        overall = 'HALT_SEALED_WINDOW'
    elif wrong:
        overall = 'STOP'
    elif missing or errors or duplicates or config_errors:
        overall = 'INCOMPLETE'
    else:
        if r_failed:
            reasons.append(f'R1/R1b failed twice: {r_failed}')
        if r_status != 'REPRODUCED_I1':
            reasons.append(r_status)
        if not all(determinism.values()):
            reasons.append('R1 and R1b differ')
        overall = 'FAIL_REPRO' if reasons else 'PASS'
    breakdown = {}
    for key in ('capture', 'op', 'k', 'f'):
        breakdown[key] = {str(v): dict(Counter(r['class'] for r in table if r[key] == v))
                          for v in sorted({r[key] for r in table})}
    return dict(
        overall=overall, overall_consequence=CONSEQUENCES[overall], fail_repro_reasons=reasons,
        seedless_scope=SEEDLESS_SCOPE,
        reproduction=r_status, reproduction_detail=repro, reproduction_diagnosis=repro_diagnosis(repro),
        determinism=determinism,
        edit=e_status, edit_binding_for_v2_decision=(overall == 'PASS'),
        edit_consequence=EDIT_CONSEQUENCES[e_status],
        edit_decisive_cells=[r['cell'] for r in decisive], edit_decisive_evaluable=len(decisive),
        edit_decisive_beyond_design=sum(1 for r in decisive if r['beyond_design']),
        signature_m_status=sig_status, signature_m_decisive_k_le_3=dict(cells=len(d3), with_signature=n_sig),
        edit_signature_m_cells=sig_m, edit_classes=dict(classes), edit_evaluable=len(evaluable),
        edit_cells=len(table), edit_evaluable_per_k=per_k, edit_breakdown=breakdown,
        prediction_agreement=dict(definite_and_evaluable=len(agreeing),
                                  agreeing=sum(1 for r in agreeing if r['prediction_agrees'])),
        edit_table=table,
        split_classes=dict(Counter(r['class'] for r in split_rows)), split_table=split_rows,
        wrong_keys=wrong, wrong_key_count=wrong_total, wrong_keys_on_suspect_groups=wrong_suspect,
        missing_runs=missing, failed_runs=errors, failed_twice_runs=twice, duplicate_records=duplicates,
        configuration_errors=config_errors, holdout_block_seen=holdout_seen, seeded_runs=seeded,
        retried_runs=[i for i, r in recs.items() if len(((r.get('run') or {}).get('attempts') or [])) > 1],
        halts=receipt.get('halts') or [], starts=len(receipt.get('starts') or []),
        resume_determinism=[(st.get('resume') or {}).get('determinism') for st in receipt.get('starts') or []
                            if st.get('resume')],
        departures_needing_owner_ok=departures(receipt),
        null_runs={s: (dict(agree=recs[f'N-{s}']['score']['agree'], keys=recs[f'N-{s}']['score']['keys'],
                            period=recs[f'N-{s}']['tool']['period'], confirmed=recs[f'N-{s}']['tool']['confirmed'],
                            P0=recs[f'N-{s}'].get('P0'))
                       if ran(recs.get(f'N-{s}')) else None) for s in shorts})


def print_summary(s):
    print(f"overall: {s['overall']}   reproduction: {s['reproduction']}   determinism: {s['determinism']}")
    if s['fail_repro_reasons']:
        print('  FAIL_REPRO reasons:', s['fail_repro_reasons'], ' diagnosis:', s['reproduction_diagnosis'])
    for interp, d in s['reproduction_detail'].items():
        for cap, v in d['per_capture'].items():
            if v and 'agree' in v:
                h = v['held_out_half']
                print(f"  {interp} {cap}: {v['agree']}/{v['overlap']} agree, {v['wrong']} wrong "
                      f"(expected {v['expected_overlap']}), keys {v['keys']}, period {v['period']} "
                      f"confirmed={v['confirmed']}; held-out half {h.get('agree')}/{h.get('groups')} "
                      f"(receipt denominator {h.get('expected_groups')}, size matches {h.get('size_matches')})")
    print(f"edit: {s['edit']} (binding for the v2 decision: {s['edit_binding_for_v2_decision']}); "
          f"decisive evaluable {s['edit_decisive_evaluable']}, beyond design {s['edit_decisive_beyond_design']}; "
          f"signature M: {s['signature_m_status']} {s['signature_m_decisive_k_le_3']}; classes {s['edit_classes']}; "
          f"predictions agreeing {s['prediction_agreement']}")
    cols = ('cell', 'class', 'decisive', 'predicted_class', 'tool_period', 'planted_period', 'confirmed',
            'signature_m', 'edit_pre', 'null_pre', 'edit_post', 'null_post', 'mechanical_pre_ratio_if_planted',
            'construction')
    print('  ' + ' | '.join(cols))
    for r in s['edit_table']:
        print('  ' + ' | '.join(str(r.get(c)) for c in cols))
    print(f"split (descriptive): {s['split_classes']}")
    cols = ('cell', 'class', 'pre_agree', 'unsegmented_null_pre', 'post_edit_agree', 'post_null_agree',
            'unsegmented_null_post', 'post_edit_period')
    print('  ' + ' | '.join(cols))
    for r in s['split_table']:
        print('  ' + ' | '.join(str(r.get(c)) for c in cols))
    if s['departures_needing_owner_ok']:
        print('DEPARTURES needing the owner\'s explicit OK:', s['departures_needing_owner_ok'])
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
    plan, records, receipt = load(a.results)
    s = summarize(plan, records, receipt=receipt)
    out.write_text(json.dumps(s, indent=1, ensure_ascii=False), encoding='utf-8')
    print_summary(s)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
