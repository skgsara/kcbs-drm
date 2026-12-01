"""Synthetic code check of the construction check and the mechanical prediction (protocol sections 4.4, 4.6, 8).

Reads no DEV data: only the frozen tool's synthetic Carousel fixture (items=30, seed=31, 85% of groups labelled),
at 4.2, 2.9 and 2.1 passes, the carousels of the design review's probes.
    PYTHONDONTWRITEBYTECODE=1 nice -n 19 python3 examples/dec01/b0-carousel/tests/probe_predict.py construction
    PYTHONDONTWRITEBYTECODE=1 nice -n 19 python3 examples/dec01/b0-carousel/tests/probe_predict.py tool <scratch dir>
'construction' (seconds): every cell's construction check with the right P0 and with P0 +- 7 and 2*P0, and the
sub-multiple ratios.  'tool' (about 3 min, one process): 21 cells, each edited capture and matched null through the
frozen tool, against predict_cell.  Prints JSON lines.  The output directory must lie outside the repository.
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

STUDY = Path(__file__).resolve().parents[1]
ROOT = STUDY.parents[2]
sys.path.insert(0, str(STUDY/'scripts'))
sys.path.insert(0, str(ROOT/'scripts'))
sys.dont_write_bytecode = True

import b0lib as B  # noqa: E402
import test_recover_carousel_keys as T  # noqa: E402  (synthetic Carousel fixture only)

CELLS = {4.2: ['del:3:0.25', 'ins:5:0.25', 'del:2:0.5', 'del:3:0.5', 'del:5:0.5', 'ins:1:0.5', 'ins:3:0.5',
               'ins:5:0.5', 'del:1:0.75', 'del:2:0.75', 'del:5:0.75', 'ins:2:0.75', 'ins:5:0.75'],
         2.9: ['ins:2:0.25', 'del:1:0.5', 'ins:5:0.5', 'del:3:0.75'],
         2.1: ['del:2:0.5', 'ins:5:0.5', 'del:1:0.75', 'ins:5:0.75']}


def carousel(passes):
    car = T.Carousel(seed=31, items=30, passes=passes, first=5000)
    rng = np.random.default_rng(5)
    units = {}
    for t, tail in car.tails.items():
        row = rng.integers(0, 256, 716, dtype=np.uint8)
        row[1] = (t % 3) << 4 | (row[1] & 15)
        units[t] = B.with_tail(row, tail)
    labels = {c: k for c, k in car.keys.items() if rng.random() < 0.85}
    null_units, _, null_plain, _ = B.build_cell(units, labels, 0, 0, None, 0)
    P0, _ = B.period_from_plaintext(null_plain)
    return car, units, labels, null_units, P0


def construction():
    for passes in CELLS:
        car, units, labels, nu, P0 = carousel(passes)
        bad, worst, wrong_min, wrong_ok = 0, 0.0, 9.0, 0
        for f in B.FRACTIONS:
            E = B.edit_point(sorted(nu), f)
            for op in B.OPS:
                for k in B.KS:
                    _, _, ep, _ = B.build_cell(units, labels, E, P0, op, k)
                    c = B.construction_check(ep, E, P0, op, k)
                    bad += c['status'] != 'ok'
                    worst = max(worst, max(c['submultiple_best'].values()) / max(c['count_at_expected'], 1))
                    for wrong in (P0 + 7, P0 - 7, 2 * P0):
                        _, _, ep, _ = B.build_cell(units, labels, E, wrong, op, k)
                        c = B.construction_check(ep, E, wrong, op, k)
                        wrong_ok += c['status'] == 'ok'
                        if wrong == 2 * P0:
                            wrong_min = min(wrong_min, max(c['submultiple_best'].values())
                                            / max(c['count_at_expected'], 1))
        print(json.dumps(dict(passes=passes, period=car.period, P0=P0, cells=24, failed_with_right_P0=bad,
                              wrong_P0_passing=wrong_ok, worst_submultiple_ratio_right_P0=round(worst, 3),
                              min_submultiple_ratio_doubled_P0=round(wrong_min, 3))), flush=True)


def run_tool(outdir, name, cells, corpus, truth, E):
    p = outdir/f'{name}.npz'
    B.write_units(p, cells)
    out = outdir/'runs'/name
    r = subprocess.run([sys.executable, str(ROOT/B.TOOL), '--data-units', str(p), '--phrase-corpus', str(corpus),
                        '--holdout', '0.5', '--out', str(out)], capture_output=True, text=True, timeout=B.TOOL_TIMEOUT_S,
                       env=dict(os.environ, PYTHONHASHSEED='0', PYTHONDONTWRITEBYTECODE='1'))
    if r.returncode:
        raise SystemExit(f'{name}: tool failed: {r.stderr[-800:]}')
    rep = json.loads((out/'report.json').read_text(encoding='utf-8'))
    return B.score_keys(out/'keys.npz', truth, E=E), B.tool_summary(rep)


def tool(outdir):
    outdir = Path(outdir).resolve()
    if outdir == ROOT or ROOT in outdir.parents:
        raise SystemExit('the output directory must lie outside the repository')
    definite = agree = wrong = 0
    for passes, cells in CELLS.items():
        car, units, labels, nu, P0 = carousel(passes)
        d = outdir/f'p{int(passes * 10)}'
        d.mkdir(parents=True, exist_ok=False)
        corpus = car.corpus(d)[0]
        for spec in cells:
            op, k, f = spec.split(':')
            k, f = int(k), float(f)
            E = B.edit_point(sorted(nu), f)
            ed, mn, ep, _ = B.build_cell(units, labels, E, P0, op, k)
            truth = {c: labels[c] for c in {t // 3 for t in ed}}
            pred = B.predict_cell(sorted(ed), E, P0, op, k)
            t0 = time.time()
            se, te = run_tool(d, f'E-{op}{k}-{int(f * 100)}', ed, corpus, truth, E)
            sm, tm = run_tool(d, f'M-{op}{k}-{int(f * 100)}', mn, corpus, truth, E)
            cls, extra = B.classify_cell(se, sm, construction=B.construction_check(ep, E, P0, op, k)['status'])
            wrong += se['wrong'] + sm['wrong']
            if pred['predicted_class'] != 'UNCERTAIN':
                definite += 1
                agree += pred['predicted_class'] == cls
            print(json.dumps(dict(passes=passes, cell=f'{op}{k} f{f}', decisive=pred['decisive'],
                                  predicted=pred['predicted_class'], predicted_signature=pred['predicted_signature_m'],
                                  observed=cls, observed_signature=te['signature_m'],
                                  ratios=[round(extra.get('ratio_pre', 0), 2), round(extra.get('ratio_post', 0), 2)],
                                  mechanical_pre=round(pred['mechanical_pre_ratio_if_planted'], 2),
                                  scores=[pred['s_old'], pred['s_new']],
                                  tool=dict(period=te['period'], confirmed=te['confirmed'],
                                            recurring=te['recurring_at_period'], best_control=te['best_control'],
                                            offset=te['best_control_offset']),
                                  wrong=[se['wrong'], sm['wrong']], seconds=round(time.time() - t0, 1))), flush=True)
    print(json.dumps(dict(cells=sum(len(c) for c in CELLS.values()), definite=definite, agreeing=agree,
                          wrong_keys=wrong)), flush=True)


if __name__ == '__main__':
    if sys.argv[1:2] == ['construction']:
        construction()
    elif sys.argv[1:2] == ['tool'] and len(sys.argv) == 3:
        tool(sys.argv[2])
    else:
        raise SystemExit(__doc__)
