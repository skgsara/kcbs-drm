"""Verifier rerun of the A3.1-T frozen primary pipeline on the 76 evaluation-source base-pool roles that the study's
evaluation sample did not include, with new masks (salt 9).  Also: sampling reconstruction check and the ctx-HM
flag blindness check.

    PYTHONDONTWRITEBYTECODE=1 python3 work/a3h2/tcx20-pipeline/verify/scripts/rerun.py [--limit N]

Imports the study's pipeline code read-only (scripts/pipelib.py, scripts/run_cases.py).  Writes ONLY to
verify/results/ (rerun_records.jsonl, rerun_run.json, ctxhm_check.json).
"""
import argparse, json, sys, time
from pathlib import Path
import numpy as np

sys.dont_write_bytecode = True
V = Path(__file__).resolve().parents[1]
STUDY = V.parent
sys.path.insert(0, str(STUDY/'scripts'))
import pipelib  # noqa: E402
from pipelib import TcxPool, SPLIT, build_cases, in_base, NC, sha256, PROBE_DIR  # noqa: E402
from run_cases import run_one, SAMPLE  # noqa: E402

OUT = V/'results'
SALT = 9


def ctxhm_check(tp, cases, rng):
    """Decoded ctx-HM flag (vals[9]) of role-1 TCX20 frames: plaintext vs j5..j10 XOR random masks."""
    fr = np.concatenate([c['grp'][1::4][c['tcx_cyc']] for c in cases])
    base = tp.light(fr, compact=1)['vals'][:, 9] != 0
    mism = []
    for d in range(3):
        f2 = fr.copy()
        for j in range(5, 11):
            f2[:, 1 + 3*j] ^= rng.integers(1, 256, len(f2)).astype(np.uint8)
        h = tp.light(f2, compact=1)['vals'][:, 9] != 0
        mism.append(int((h != base).sum()))
    return dict(frames=int(len(fr)), hm_frames_plaintext=int(base.sum()), mismatches_per_draw=mism)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--limit', type=int, default=0)
    a = ap.parse_args()
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    study_recs = [json.loads(l) for l in open(STUDY/'results/eval_records.jsonl')]
    study_set = set((r['src'], r['g']) for r in study_recs)
    with TcxPool(2) as tp:
        cases, inputs = build_cases(tp, SPLIT['eval'])
        base = [c for c in cases if in_base(c)]
        # reconstruct the study's evaluation sample (its own code path: default_rng(202).choice over the base pool)
        sp = SAMPLE['eval']
        sel = sorted(np.random.default_rng(sp['seed']).choice(len(base), min(sp['total'], len(base)), replace=False).tolist())
        recon = set((base[i]['src'], base[i]['g']) for i in sel)
        samp = dict(base_pool=len(base), reconstructed=len(recon), equals_study_records=recon == study_set,
                    case_index_match=sorted(sel) == sorted(r['case_index'] for r in study_recs))
        comp = sorted([c for c in base if (c['src'], c['g']) not in study_set], key=lambda c: (c['src'], c['g']))
        order = np.random.default_rng(909).permutation(len(comp))
        comp = [comp[i] for i in order]
        # ctx-HM blindness (eval + cal sources)
        cal_cases, cal_inputs = build_cases(tp, SPLIT['cal'])
        hm = dict(eval_sources=ctxhm_check(tp, [c for c in cases if c['n_tcx'] > 0], np.random.default_rng(31)),
                  cal_sources=ctxhm_check(tp, [c for c in cal_cases if c['n_tcx'] > 0], np.random.default_rng(32)))
        (OUT/'ctxhm_check.json').write_text(json.dumps(hm, indent=1))
        print('sampling', samp, 'ctxhm', hm, flush=True)
        if a.limit:
            comp = comp[:a.limit]
        n_done = 0
        probe_hash = sha256(PROBE_DIR/'tcx_probe')
        with open(OUT/'rerun_records.jsonl', 'w') as f:
            for n, c in enumerate(comp):
                rec = run_one(tp, c, [5], True, salt=SALT)
                rec['order'] = n
                f.write(json.dumps(rec, default=lambda o: o.tolist() if hasattr(o, 'tolist') else
                                   (int(o) if isinstance(o, np.integer) else float(o))) + '\n')
                f.flush()
                n_done += 1
                m = rec['k']['5']['main']
                print(n, c['src'], c['g'], 'ntcx', c['n_tcx'], 'ngate', c['n_tcx'] - rec['n_hm'], 'beam',
                      rec['k']['5']['truth_in_beam'], m['status'], m.get('correct'), m.get('agree'),
                      round(m['z'], 2) if 'z' in m else None, rec['seconds'], round(time.time() - t0), flush=True)
                (OUT/'rerun_run.json').write_text(json.dumps(dict(
                    sampling_check=samp, complement=len(comp), done=n_done, salt=SALT, k=5, neighbours=True,
                    inputs_sha256=inputs, cal_inputs_sha256=cal_inputs, probe_sha256=probe_hash,
                    nc=NC, seconds=round(time.time() - t0, 1)), indent=1))


if __name__ == '__main__':
    main()
