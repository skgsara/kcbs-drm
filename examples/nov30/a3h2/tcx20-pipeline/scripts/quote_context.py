"""Copy the prior-study numbers this README quotes for context into results/context_quoted.json, read
programmatically from their receipts (read-only).

    python3 work/a3h2/tcx20-pipeline/scripts/quote_context.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
OUT = Path(__file__).resolve().parent.parent/'results'/'context_quoted.json'


def main():
    l2 = json.loads((ROOT/'work/a3h/tcx20/results/l2_test.json').read_text())
    seq = json.loads((ROOT/'work/a3h/tcx20/verify/seq_role1.json').read_text())
    st4 = json.loads((ROOT/'work/a3h/tcx20/results/stage4_tcx.json').read_text())
    lt = json.loads((ROOT/'work/a3h/tcx20/results/layout_termination.json').read_text())
    j10 = json.loads((ROOT/'work/a3h/tcx20/verify/j10_absx.json').read_text())
    out = dict(
        l2_role1_det_top1={('j%d' % j): l2['summary']['j%d' % j]['1']['det']['top1'] for j in range(5, 9)},
        l2_role1_items_per_byte=l2['summary']['j5']['1']['items'],
        l2_source='work/a3h/tcx20/results/l2_test.json (summary.jN.1.det.top1); L2 = true earlier bytes (oracle)',
        verifier_seq_role1=dict(cases=seq['cases'], beam_width=seq['beam_width'],
                                beam_top1_all_j5_j8=seq['beam_top1_all_j5_j8'],
                                beam_contains_truth=seq['beam_contains_truth'],
                                greedy_all_j5_j8=seq['greedy_all_j5_j8'],
                                source='work/a3h/tcx20/verify/seq_role1.json (no gate in the loop)'),
        stage4_tcx_oracle_j8j9=dict(survivors_strict=st4['summary_A']['survivors_strict'],
                                    distinct_false_survivors=st4['summary_A']['distinct_false_survivors'],
                                    source='work/a3h/tcx20/results/stage4_tcx.json (true bytes elsewhere: oracle)'),
        gate_single_wrong_byte_pass_rate_strict={
            b: dict(hm=lt['negative']['B_single_' + b]['strict']['all']['hm']['pass_rate'],
                    no_hm=lt['negative']['B_single_' + b]['strict']['all']['no_hm']['pass_rate'])
            for b in ('j4', 'j5', 'j6', 'j7', 'j8', 'j9', 'j10')},
        j10_changes_absx_share=dict(syn_dev_music=j10['syn_dev_music']['share'],
                                    broadcast_dev_role0=j10['broadcast_dev_role0']['share'],
                                    source='work/a3h/tcx20/verify/j10_absx.json (share of frames where some j10 value '
                                           'changes |x|; other bytes true)'),
        gate_source='work/a3h/tcx20/results/layout_termination.json negative.B_single_jN.strict.all.{hm,no_hm}.pass_rate '
                    '(one wrong byte, all other bytes true; pooled syn-dev + DEV broadcast frames)',
    )
    OUT.write_text(json.dumps(out, indent=1, default=str))
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
