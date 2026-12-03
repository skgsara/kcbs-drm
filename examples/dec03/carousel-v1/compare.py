#!/usr/bin/env python3
"""Compare carousel tool v1 (scripts/recover_carousel_keys.py, seedless) with the per-group text solver
(scripts/keyed_listen.py keys.npz) on one recording segment, and summarise an arm.

    python compare.py segment LABEL KEYED_DIR V1_DIR OUT.json
    python compare.py summarize ARM ELIGIBLE.json OUT.json [ROW.json ...]

Both tools label the same 16 text-tail key bytes ks[0..15] of a group. Per segment:
  received groups   counters with at least one phase present in KEYED_DIR/keys.npz
  complete groups   all three phases present
  solver keys       `accepted` (complete groups only: the solver needs three phases)
  v1 keys           V1_DIR/keys.npz (empty when v1 confirms no period)
  agree / conflict  counters keyed by both, with equal / different ks[0..15]
  v1 new            v1 keys on received counters the solver did not accept
  role-0 audit      every v1 key is decoded on its group's present role-0 words with the traced stock
                    decoder (group_key_audit.role0_flags, the solver's own EVS audit; it checks ks[0..10]
                    only). Wrong-key control: the same keys rolled by n//2 among the v1 keys.
  v1 new flagged    v1 new keys with at least one flagged role-0 word. On November 28 (development data)
                    correct keys almost never flag, while about half of rolled wrong keys do, so a
                    flagged share above 0.10 points to roughly 20% or more wrong new keys.
  controls clean    no confirmed period, or a confirmed period with XOR-linking not blocked and 0 links
                    at every strict2|filtered P+-1..3 control of the final control panel
summarize: ELIGIBLE.json lists every eligible segment of the arm. A segment with no row (its solver or
v1 failed, after one v1 retry) counts as failed. For arm P only (registered in protocol.md):
  ADOPT_COMPLEMENT  no failed segment; at least 100 agreements and 0 conflicts; every segment's controls
                    clean; at most 0.10 of v1 new keys flagged; v1 new keys >= 5% of received groups;
  CLOSE_B           otherwise.
Arm M decides nothing.
"""
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts'))
from keyed_listen import load_transport  # noqa: E402

NEW_SHARE = 0.05
MIN_AGREE = 100
MAX_NEW_FLAGGED = 0.10


def audit(du, present, items):
    from group_key_audit import role0_flags
    if not items:
        return np.zeros(0, int)
    return role0_flags([(du[i], k, present[i]) for i, k in items])


def segment(label, keyed, v1):
    keyed, v1 = Path(keyed), Path(v1)
    with np.load(keyed/'keys.npz') as z:
        counters = z['counters'].astype(np.int64)
        ks, accepted, present = z['ks'], z['accepted'].astype(bool), z['present'].astype(bool)
    tc, du, tpresent = load_transport(keyed/'rx'/'transport')
    if not np.array_equal(tc, counters) or not np.array_equal(tpresent, present):
        raise SystemExit(f'{keyed}: keys.npz and transport disagree')
    index = {int(c): i for i, c in enumerate(counters)}
    received = present.any(1)
    complete = present.all(1)
    solver = {int(c): ks[i] for i, c in enumerate(counters) if accepted[i]}
    report = json.loads((v1/'report.json').read_text())
    with np.load(v1/'keys.npz') as z:
        vc, vk, prov = z['counters'].astype(np.int64), z['ks'], z['provenance']
    v1keys = {int(c): vk[i] for i, c in enumerate(vc)}
    both = sorted(set(v1keys) & set(solver))
    conflicts = [c for c in both if not np.array_equal(v1keys[c], solver[c])]
    on_received = sorted(c for c in v1keys if c in index and received[index[c]])
    new = [c for c in on_received if c not in solver]
    flags = dict(zip(on_received, audit(du, present, [(index[c], v1keys[c]) for c in on_received]).tolist()))
    n = len(on_received)
    rolled = [(index[c], v1keys[on_received[(j + n//2) % n]]) for j, c in enumerate(on_received)] if n >= 2 else []
    control = audit(du, present, rolled)
    new_clean = [c for c in new if flags[c] == 0]
    period = report.get('period') or {}
    panel = report.get('control_panel') or {}
    strict = (panel.get('strict2|filtered') or {}).get('controls', {})
    blocked = bool((report.get('xorlink') or {}).get('blocked'))
    confirmed = bool(period.get('confirmed'))
    clean = (not confirmed) or (not blocked and all(v == 0 for v in strict.values()))
    rcv = int(received.sum())
    union = set(solver) | set(on_received)
    return dict(label=label, keyed=str(keyed), v1=str(v1), v1_status=report.get('status'),
                period=period.get('period'), period_confirmed=confirmed,
                gate_a_recurring=(period.get('gate_a_recurring_records') or {}).get(str(period.get('period'))),
                gate_a_controls=period.get('gate_a_controls'), xorlink_blocked=blocked,
                strict2_filtered_controls=strict, controls_clean=bool(clean),
                received_groups=rcv, complete_groups=int(complete.sum()), solver_keys=len(solver),
                v1_keys=len(v1keys), v1_keys_on_received=n,
                v1_by_provenance={str(k): int((prov == k).sum()) for k in np.unique(prov)},
                both=len(both), agree=len(both) - len(conflicts), conflicts=len(conflicts),
                conflict_counters=conflicts[:50],
                conflict_role0_flags={str(c): [int(flags.get(c, -1)), int(audit(du, present, [(index[c], solver[c])])[0])]
                                      for c in conflicts[:50]},
                v1_new=len(new), v1_new_complete=sum(bool(complete[index[c]]) for c in new),
                v1_new_clean=len(new_clean), v1_new_flagged=len(new) - len(new_clean),
                v1_flagged=sum(f > 0 for f in flags.values()),
                control_keys=len(rolled), control_clean=int((control == 0).sum()),
                solver_share_of_received=round(len(solver)/rcv, 4) if rcv else None,
                union_share_of_received=round(len(union)/rcv, 4) if rcv else None)


def summarize(arm, eligible, rows):
    have = {r['label'] for r in rows}
    failed = [e['label'] for e in eligible if e['eligible'] and e['label'] not in have]
    rcv = sum(r['received_groups'] for r in rows)
    ctl_n = sum(r['control_keys'] for r in rows)
    out = dict(arm=arm, eligible_segments=sum(e['eligible'] for e in eligible), segments_with_rows=len(rows),
               failed_segments=failed, received_groups=rcv,
               complete_groups=sum(r['complete_groups'] for r in rows),
               solver_keys=sum(r['solver_keys'] for r in rows), v1_keys=sum(r['v1_keys'] for r in rows),
               periods_confirmed=sum(r['period_confirmed'] for r in rows),
               agree=sum(r['agree'] for r in rows), conflicts=sum(r['conflicts'] for r in rows),
               v1_new=sum(r['v1_new'] for r in rows), v1_new_clean=sum(r['v1_new_clean'] for r in rows),
               v1_new_flagged=sum(r['v1_new_flagged'] for r in rows),
               control_keys=ctl_n, control_clean=sum(r['control_clean'] for r in rows),
               controls_clean_all=all(r['controls_clean'] for r in rows))
    out['control_flagged_fraction'] = round(1 - out['control_clean']/ctl_n, 4) if ctl_n else None
    out['v1_new_flagged_fraction'] = round(out['v1_new_flagged']/out['v1_new'], 4) if out['v1_new'] else None
    out['v1_new_share_of_received'] = round(out['v1_new']/rcv, 4) if rcv else None
    if arm != 'P':
        out['decision'] = None
        out['note'] = 'arm M: development evidence, reported per segment, decides nothing (protocol.md)'
        return out
    adopt = bool(not failed and rows and out['agree'] >= MIN_AGREE and out['conflicts'] == 0
                 and out['controls_clean_all'] and out['v1_new'] > 0
                 and out['v1_new_flagged'] <= MAX_NEW_FLAGGED*out['v1_new'] and out['v1_new'] >= NEW_SHARE*rcv)
    out['decision'] = 'ADOPT_COMPLEMENT' if adopt else 'CLOSE_B'
    return out


def main():
    if len(sys.argv) > 1 and sys.argv[1] == 'segment' and len(sys.argv) == 6:
        _, _, label, keyed, v1, out = sys.argv
        row = segment(label, keyed, v1)
        Path(out).write_text(json.dumps(row, indent=1) + '\n')
        print(json.dumps({k: row[k] for k in ('label', 'v1_status', 'period', 'period_confirmed', 'controls_clean',
                                              'received_groups', 'solver_keys', 'v1_keys', 'agree', 'conflicts',
                                              'v1_new', 'v1_new_flagged', 'control_keys', 'control_clean')}))
    elif len(sys.argv) > 4 and sys.argv[1] == 'summarize':
        arm, eligible = sys.argv[2], json.loads(Path(sys.argv[3]).read_text())
        rows = [json.loads(Path(p).read_text()) for p in sys.argv[5:]]
        res = dict(summary=summarize(arm, eligible, rows), rows=rows)
        Path(sys.argv[4]).write_text(json.dumps(res, indent=1) + '\n')
        print(json.dumps(res['summary']))
    else:
        raise SystemExit(__doc__)


if __name__ == '__main__':
    main()
