"""Verifier summary: combine the verifier's receipts into verify/results/summary.json and audit the file accesses
of the verifier's decoding runs (strace logs).

    PYTHONDONTWRITEBYTECODE=1 python3 work/a3h2/hq-stage2/verify/summarize.py <strace_log> [<strace_log> ...]
"""
import json
import os
import re
import sys
from pathlib import Path

from scipy.stats import beta

assert os.environ.get('PYTHONDONTWRITEBYTECODE') == '1'
HERE = Path(__file__).resolve().parent
V = HERE/'results'
STUDY = HERE.parent
Ns = (1, 2, 4, 8, 16, 32, 64, 128, 256)


def surv(r):
    return [sum(1 for x in r if x is not None and x <= n) for n in Ns]


def cp2(k, n):
    return [float(beta.ppf(0.025, k, n - k + 1)) if k else 0.0, float(beta.ppf(0.975, k + 1, n - k)) if k < n else 1.0]


def main():
    out = {}
    # ---------------- baseline control on the study's 14 evaluation roles (verifier run) vs the study's d2 ranks
    base = {json.loads(l)['id']: json.loads(l) for l in open(V/'rerun_base.jsonl')}
    ev = {json.loads(l)['id']: json.loads(l) for l in open(STUDY/'results/e2e_evaluation.jsonl')}
    ids = list(ev)
    out['evaluation_baseline_control'] = dict(
        ids=ids,
        base_rank=[base[i]['base_rank'] for i in ids],
        d2_rank_study=[ev[i]['stage2_truth_rank'] for i in ids],
        survival_N=list(Ns),
        base_survival=surv([base[i]['base_rank'] for i in ids]),
        d2_survival_study=surv([ev[i]['stage2_truth_rank'] for i in ids]),
        rank56_S176_reproduced=sum(base[i]['rank56_S176'] == ev[i]['stage2_defer_truth_rank']['rank56_S176'] for i in ids),
        n=len(ids))
    # ---------------- new evaluation roles (verifier run, new seeds)
    new = [json.loads(l) for l in open(V/'rerun_new.jsonl')]
    seen, rows = set(), []
    for d in new:
        if d['id'] not in seen:
            seen.add(d['id']); rows.append(d)
    t = {}
    for key in ('all_floor', 'all_nofloor', 'top100_floor', 'top100_nofloor'):
        m = dict(exact=0, wrong_accept=0, abstain=0)
        rm = dict(exact=0, wrong_accept=0, abstain=0)
        for d in rows:
            m[d['outcomes']['main'][key]] += 1
            if d['outcomes']['removed']:
                rm[d['outcomes']['removed'][key]] += 1
        t[key] = dict(main=m, removed=rm)
    ho = [d for d in rows if d['truth_prefix_handed_on']]
    out['new_roles'] = dict(
        ids=[d['id'] for d in rows], sources=[d['source'] for d in rows], n_lr=[d['n_lr'] for d in rows],
        tie_seed_offset=104729, selection_seed=9091,
        d2_rank=[d['stage2']['d2_rank'] for d in rows], base_rank=[d['stage2']['base_rank'] for d in rows],
        rank56_S176=[d['stage2']['rank56_S176'] for d in rows], rank56_maxS200=[d['stage2']['rank56_maxS200'] for d in rows],
        d2_survival=surv([d['stage2']['d2_rank'] for d in rows]), base_survival=surv([d['stage2']['base_rank'] for d in rows]),
        handed_on=len(ho), handed_on_cp95=cp2(len(ho), len(rows)), n=len(rows),
        outcomes=t,
        n_classes=[d['decisions']['main']['all_nofloor']['n_classes'] for d in rows],
        selected_prev=[round(d['decisions']['main']['all_nofloor'].get('selected_prev', float('nan')), 4) for d in rows],
        truth_prev_rank=[d['decisions']['main']['all_nofloor'].get('truth_prev_rank') for d in rows],
        truth_self_rank=[d['decisions']['main']['all_nofloor'].get('truth_self_rank') for d in rows],
        removed_selected_self_rank_all=[d['decisions']['removed']['all_nofloor'].get('selected_self_rank_all')
                                        if d['decisions']['removed'] else None for d in rows],
        removed_n_classes=[d['decisions']['removed']['all_nofloor'].get('n_classes') if d['decisions']['removed'] else None
                           for d in rows],
        class_member_dev_max=max((d['class_member_dev'] or 0.0) for d in rows),
        stage4_seconds_range=[min(min(d['stage4_seconds']) for d in rows), max(max(d['stage4_seconds']) for d in rows)],
        seconds_total=round(sum(d['seconds'] for d in rows), 1))
    # pooled evaluation-source Stage-2 hand-on (study 14 + verifier new)
    k = sum(1 for i in ids if ev[i]['truth_prefix_handed_on']) + len(ho)
    n = len(ids) + len(rows)
    brahms = [i for i in ids if ev[i]['source'] == 'eval/librosa-brahms'] + [d['id'] for d in rows if d['source'] == 'eval/librosa-brahms']
    brahms_ho = sum(1 for i in ids if ev[i]['source'] == 'eval/librosa-brahms' and ev[i]['truth_prefix_handed_on']) + \
        sum(1 for d in rows if d['source'] == 'eval/librosa-brahms' and d['truth_prefix_handed_on'])
    out['pooled_evaluation_handon'] = dict(k=k, n=n, cp95=cp2(k, n), librosa_brahms=dict(ids=brahms, handed_on=brahms_ho),
                                           non_brahms=dict(k=k - brahms_ho, n=n - len(brahms)))
    # pooled end-to-end outcomes, study's 14 evaluation roles (as recorded) + verifier's new roles
    pooled = {}
    for key, skey in (('all_floor', 'outcome'), ('all_nofloor', 'outcome_nofloor')):
        m = dict(exact=0, wrong_accept=0, abstain=0)
        for i in ids:
            m[ev[i][skey]] += 1
        for d in rows:
            m[d['outcomes']['main'][key]] += 1
        m['n'] = len(ids) + len(rows)
        m['wrong_cp95_upper'] = float(beta.ppf(0.975 if m['wrong_accept'] else 0.95, m['wrong_accept'] + 1, m['n'] - m['wrong_accept']))
        pooled[key] = m
    out['pooled_evaluation_outcomes'] = pooled
    # ---------------- validation slice
    vs = V/'validate_slice.json'
    if vs.exists():
        out['validate_slice'] = json.loads(vs.read_text())
    # ---------------- file-access audit of the verifier's decoding runs
    pat = re.compile(r'contrib/kcbsdrm/(reference|keys)|work/benchmark|syn-test|sf_20\d\d|keys_20\d\d|signon|transfer|build_mask')
    audit = dict(logs=[], hits=[])
    for p in sys.argv[1:]:
        lines = open(p, errors='replace').read().splitlines()
        hits = [l for l in lines if pat.search(l)]
        contrib = sorted({m for l in lines for m in re.findall(r'"([^"]*contrib[^"]*)"', l)})
        audit['logs'].append(dict(log=Path(p).name, syscall_lines=len(lines), sealed_or_capture_hits=len(hits), contrib_paths=contrib))
        audit['hits'] += hits[:20]
    audit['note'] = ('strace -f --seccomp-bpf -e trace=%file over the verifier runs (rerun base/new, validate_slice); '
                     'contrib paths touched are code only (contrib/kcbsdrm/scripts, imported by '
                     'work/handoff-check/role0-labelled/common.py via a3hlib)')
    out['data_access_audit'] = audit
    (V/'summary.json').write_text(json.dumps(out, indent=1))
    print(json.dumps({k: v for k, v in out.items() if k != 'validate_slice'}, indent=1)[:6000])


if __name__ == '__main__':
    main()
