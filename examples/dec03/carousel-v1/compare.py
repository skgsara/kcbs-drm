#!/usr/bin/env python3
"""Compare carousel tool v1 (scripts/recover_carousel_keys.py, seedless) with the per-group text solver
(scripts/keyed_listen.py keys.npz) on one recording segment, and summarise an arm.

    python compare.py segment LABEL KEYED_DIR V1_DIR OUT.json
    python compare.py summarize OUT.json ROW.json [ROW.json ...]

Both tools label the same 16 text-tail key bytes ks[0..15] of a group. Per segment:
  received groups   counters with at least one phase in KEYED_DIR/keys.npz `present`
  complete groups   all three phases present
  solver keys       `accepted` (complete groups only: the solver needs three phases)
  v1 keys           V1_DIR/keys.npz (empty when v1 confirms no period)
  agree / conflict  counters keyed by both, with equal / different ks[0..15]
  v1 new            v1 keys on counters the solver did not accept
  controls clean    v1 confirmed a period, XOR-linking was not blocked, and every strict2|filtered
                    P+-1..3 control of the final control panel has 0 links (a segment with no
                    confirmed period has no links and counts as clean)
The arm decision (summarize; registered in protocol.md) uses the prospective arm only:
  ADOPT_COMPLEMENT  0 conflicts, every segment's controls clean, and v1 new keys >= 5% of received groups;
  CLOSE_B           otherwise: the per-group solver supersedes the carousel tool for coverage.
"""
import json
from pathlib import Path
import sys

import numpy as np

NEW_SHARE = 0.05


def segment(label, keyed, v1):
    keyed, v1 = Path(keyed), Path(v1)
    with np.load(keyed/'keys.npz') as z:
        counters = z['counters'].astype(np.int64)
        ks, accepted, present = z['ks'], z['accepted'].astype(bool), z['present'].astype(bool)
    received = present.any(1)
    complete = present.all(1)
    solver = {int(c): ks[i] for i, c in enumerate(counters) if accepted[i]}
    best = {int(c): ks[i] for i, c in enumerate(counters)}
    report = json.loads((v1/'report.json').read_text())
    with np.load(v1/'keys.npz') as z:
        vc = z['counters'].astype(np.int64)
        vk = z['ks']
        prov = z['provenance']
    v1keys = {int(c): vk[i] for i, c in enumerate(vc)}
    both = sorted(set(v1keys) & set(solver))
    conflicts = [c for c in both if not np.array_equal(v1keys[c], solver[c])]
    new = sorted(set(v1keys) - set(solver))
    new_complete = [c for c in new if c in best and complete[np.searchsorted(counters, c)]]
    new_agree_unaccepted = [c for c in new if c in best and np.array_equal(v1keys[c], best[c])]
    period = report.get('period', {})
    panel = report.get('control_panel') or {}
    strict = panel.get('strict2|filtered', {}).get('controls', {})
    blocked = bool((report.get('xorlink') or {}).get('blocked'))
    confirmed = bool(period.get('confirmed'))
    clean = (not confirmed) or (not blocked and all(v == 0 for v in strict.values()))
    union = set(solver) | set(v1keys)
    rcv = int(received.sum())
    row = dict(label=label, keyed=str(keyed), v1=str(v1), v1_status=report.get('status'),
               period=period.get('period'), period_confirmed=confirmed,
               gate_a_recurring=(period.get('gate_a_recurring_records') or {}).get(str(period.get('period'))),
               gate_a_controls=period.get('gate_a_controls'), xorlink_blocked=blocked,
               strict2_filtered_controls=strict, controls_clean=bool(clean),
               received_groups=rcv, complete_groups=int(complete.sum()), solver_keys=len(solver),
               v1_keys=len(v1keys), v1_by_provenance={str(k): int((prov == k).sum()) for k in np.unique(prov)},
               both=len(both), agree=len(both) - len(conflicts), conflicts=len(conflicts),
               conflict_counters=conflicts[:50], v1_new=len(new), v1_new_complete=len(new_complete),
               v1_new_equal_to_unaccepted_solver_pick=len(new_agree_unaccepted),
               solver_share_of_received=round(len(solver)/rcv, 4) if rcv else None,
               union_share_of_received=round(len(union & set(int(c) for c in counters[received]))/rcv, 4)
               if rcv else None)
    return row


def summarize(rows):
    rcv = sum(r['received_groups'] for r in rows)
    out = dict(segments=len(rows), received_groups=rcv,
               complete_groups=sum(r['complete_groups'] for r in rows),
               solver_keys=sum(r['solver_keys'] for r in rows), v1_keys=sum(r['v1_keys'] for r in rows),
               periods_confirmed=sum(r['period_confirmed'] for r in rows),
               agree=sum(r['agree'] for r in rows), conflicts=sum(r['conflicts'] for r in rows),
               v1_new=sum(r['v1_new'] for r in rows), controls_clean_all=all(r['controls_clean'] for r in rows))
    out['v1_new_share_of_received'] = round(out['v1_new']/rcv, 4) if rcv else None
    adopt = (out['conflicts'] == 0 and out['controls_clean_all'] and rcv > 0
             and out['v1_new'] >= NEW_SHARE*rcv)
    out['decision'] = 'ADOPT_COMPLEMENT' if adopt else 'CLOSE_B'
    return out


def main():
    if sys.argv[1] == 'segment':
        _, _, label, keyed, v1, out = sys.argv
        row = segment(label, keyed, v1)
        Path(out).write_text(json.dumps(row, indent=1) + '\n')
        print(json.dumps({k: row[k] for k in ('label', 'v1_status', 'period', 'period_confirmed', 'controls_clean',
                                              'received_groups', 'solver_keys', 'v1_keys', 'agree', 'conflicts',
                                              'v1_new')}))
    elif sys.argv[1] == 'summarize':
        rows = [json.loads(Path(p).read_text()) for p in sys.argv[3:]]
        res = dict(summary=summarize(rows), rows=rows)
        Path(sys.argv[2]).write_text(json.dumps(res, indent=1) + '\n')
        print(json.dumps(res['summary']))
    else:
        raise SystemExit(__doc__)


if __name__ == '__main__':
    main()
