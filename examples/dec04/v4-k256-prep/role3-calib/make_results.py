#!/usr/bin/env python3
"""Assemble line C's results JSON (examples/dec04/v4-k256-prep/role3-calib/results.json) from the job outputs.
Light (reads JSON files only).

    python3 make_results.py

Contents: the C6 report (calibration, usability rule, guards, power inputs, eSTOI), the regression checks of C0-C2
(check.json), C3's apply.json checks and fixups, C4's self-check and tie summary, and each job's wall and CPU time from
calib/jobs.jsonl. Every figure is copied from those files, not recomputed.
"""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
PC = ROOT/'work/v4-k256-prep/role3-calib'


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as fh:
        for b in iter(lambda: fh.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def j(p):
    return json.loads(Path(p).read_text()) if Path(p).exists() else None


def main():
    rep = j(PC/'calib/report.json')
    ap = j(PC/'calib/apply.json')
    ties = j(PC/'ties/syn.json')
    jobs = [json.loads(x) for x in (PC/'calib/jobs.jsonl').read_text().splitlines() if x.strip()]
    out = dict(
        status='DRAFT: not frozen, not registered; needs the owner\'s go-ahead. Development data only.',
        plan='examples/dec04/v4-k256-prep/PLAN.md (commit 19e222b), section 6 (prerequisite 3)',
        summary=rep['summary'] if rep else None,
        decision_rules=dict(
            usability=dict(U1=rep['usability']['U1'], U2=rep['usability']['U2'], usable=rep['usability']['usable'],
                           delta_r1=rep['usability']['delta_r1'], delta_3=rep['usability']['delta_3'],
                           delta_r1_minus_delta_3=rep['delta_r1_minus_delta_3']) if rep else None,
            guards={k: rep['guards'][k]['pass_'] for k in ('G1', 'G2', 'G3', 'G4')} if rep else None),
        power_inputs=rep['power_inputs'] if rep else None,
        report=rep,
        checks=dict(c0=j(PC/'smoke/check.json'), c1=j(PC/'synr1/vb05/check.json'), c2=j(PC/'synr1/am02/check.json'),
                    c3=dict(checks=ap['checks'], approx_remaining=ap['approx_remaining'], fixup_list=ap['fixup_list'],
                            densities_vs_v3=ap['densities_vs_v3'], exact_check={k: v for k, v in ap['exact_check'].items() if k != 'rows'}, exact_list=ap['exact_list'], picks_sha256=ap['picks_sha256'], listen_joints_sha256=ap['listen'], model=ap['model'], model_sha256=ap['model_sha256'],
                            model_w=ap['model_w'], v3_w=ap['v3_w']) if ap else None,
                    c4=dict(precheck=ties['precheck'], self_check=ties['self_check'], n_keys_decoded=ties['n_keys_decoded'],
                            per_run_role=ties['per_run_role'], wrong_picks_by_variant=ties['wrong_picks_by_variant'],
                            lsf_equivalent_keys=ties['lsf_equivalent_keys']) if ties else None),
        jobs=[dict(name=r['name'], start=r['start'], end=r['end'], wall_s=r['wall_s'], cpu_s=r['cpu_s'], paused_s=r['paused_s'],
                   rc=r['rc']) for r in jobs],
        line_cpu_s=round(sum(r['cpu_s'] for r in jobs), 1),
        outputs_sha256={str(p.relative_to(ROOT)): sha(p) for p in (PC/'calib/picks.npz', PC/'ties/syn.npz',
                                                                    PC/'calib/report.json') if p.exists()})
    (HERE/'results.json').write_text(json.dumps(out, indent=1))
    print('written', HERE/'results.json')


if __name__ == '__main__':
    main()
