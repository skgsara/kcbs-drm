"""Collect count-type controls with 95% Clopper-Pearson intervals into results/counts.json.

    python3 work/a3h2/tcx20-value/scripts/counts.py
"""
import json

from common import RESULTS, jdump
from scipy.stats import beta


def cp(k, n):
    lo = 0.0 if k == 0 else float(beta.ppf(0.025, k, n - k + 1))
    hi = 1.0 if k == n else float(beta.ppf(0.975, k + 1, n - k))
    return dict(k=int(k), n=int(n), rate=k / n if n else None, cp95=[round(lo, 5), round(hi, 5)])


def main():
    out = {}
    for split in ('tuning', 'eval'):
        P = json.loads((RESULTS / f'plan_{split}.json').read_text())['sources']
        tcx = sum(p['tcx_frames'] for p in P.values())
        out[f'{split}_totals'] = dict(groups=sum(p['groups'] for p in P.values()), frames=sum(p['frames'] for p in P.values()),
                                      hidden_frames=sum(p['hidden_frames'] for p in P.values()))
        out[f'{split}_pooled_hidden_tcx20_share'] = cp(sum(p['hidden_tcx'] for p in P.values()), sum(p['hidden_frames'] for p in P.values()))
        out[f'{split}_pooled_hidden_hq_share'] = cp(sum(p['hidden_hq'] for p in P.values()), sum(p['hidden_frames'] for p in P.values()))
        out[f'{split}_truth_gate_failures_tcx20_frames'] = cp(sum(p['tcx_frames_failing_truth_gate'] for p in P.values()), tcx)
        out[f'{split}_tcx_mode_vs_probe_kind_mismatching_sources'] = cp(
            sum(not p['control_tcx_mode_equals_probe_kind_spec'] for p in P.values()), len(P))
        for b, roles in (('j10', (1, 2)), ('j9', (1, 2, 3))):
            k = sum(p['gate_class'][f'{b}_role{r}']['pinned'] for p in P.values() for r in roles)
            n = sum(p['gate_class'][f'{b}_role{r}']['role_groups'] for p in P.values() for r in roles)
            out[f'{split}_{b}_pinned_role_groups_hidden_roles'] = cp(k, n)
            k = sum(round(p['gate_class'][f'{b}_role{r}']['random_value_passes_all_frames'] * p['gate_class'][f'{b}_role{r}']['role_groups'])
                    for p in P.values() for r in roles)
            out[f'{split}_{b}_random_value_passes_all_tcx20_frames_of_role'] = cp(k, n)
    B = json.loads((RESULTS / 'broadcast_prep.json').read_text())['captures']
    for c, v in B.items():
        out[f'bcast_{c}_truth_gate_failures_role0_tcx20'] = cp(v['role0_tcx20_failing_truth_gate'], v['role0_tcx20'])
        out[f'bcast_{c}_j9_pinned_role0'] = cp(v['gate_class']['j9_role0']['pinned'], v['gate_class']['j9_role0']['role_groups'])
        out[f'bcast_{c}_j10_pinned_role0'] = cp(v['gate_class']['j10_role0']['pinned'], v['gate_class']['j10_role0']['role_groups'])
    M = json.loads((RESULTS / 'main_eval.json').read_text())
    out['eval_all_exact_bit_identical_sources'] = cp(sum(M['controls']['all_exact_bit_identical'].values()),
                                                     len(M['controls']['all_exact_bit_identical']))
    jdump(out, RESULTS / 'counts.json')
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
