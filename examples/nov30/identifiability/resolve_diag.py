"""Exact float32 diag scores from the stored float16 values, for every item and condition.

    python resolve_diag.py FULL_DIR OUT.json [--check RESOLVE_L0.json]

diag's per-frame value is float32(log-prob of next_bit_pos + clas_dec + coder_type given the frame's mode byte),
read from count tables in model.pkl: log(c + 0.5) - log(n + 32) per key, summed in float64 in that key order,
as DiagPrior.logp_frames does. Per mode byte only a few count triples are possible. If no two of the possible
float32 values round to the same float16, the stored float16 value identifies the float32 value exactly. This script
checks that for every mode byte in the run, rebuilds each item's (256, 15) float32 array, and sums it as oracle.py
did (numpy float32 sum over frames), which gives the float32 totals that oracle.py ranked in memory.

Checks: every stored value must be found in its mode's table; the float32 tie-aware top-1 per cell must equal
summary.json's diag top-1 in every cell; with --check, strict rank 1 and ties at the top must equal resolve_l0.py's
re-decoded float32 values item by item.

Output: diag's float32 tie-aware top-1 on the hidden bytes; its strict all-27 and all-11 rates per condition (raw
and census-weighted, as in analyze.py); hidden bytes at strict rank 1 per group; and the checks.
"""
import argparse
import json
import pickle
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from oracle import DIAG_KEYS, HIDDEN, mode_family, tie_top1  # noqa: E402
from analyze import weighted_block  # noqa: E402


def mode_tables(dp, modes):
    """mode -> {float16 bits: float32 value}; raises if two possible float32 values share a float16 value."""
    out = {}
    for mo in modes:
        terms = []
        for k in DIAG_KEYS:
            t = dp[k].get(mo, {})
            n = sum(t.values())
            terms.append([np.log(c + 0.5) - np.log(n + 32.0) for c in sorted(set(t.values()) | {0})])
        vals = {np.float32(0.0 + a + b + c) for a in terms[0] for b in terms[1] for c in terms[2]}
        lut = {}
        for v in vals:
            h = np.float16(v).view(np.uint16).item()
            if h in lut and lut[h] != v:
                raise SystemExit(f'mode {mo}: float32 values {lut[h]} and {v} share a float16 value')
            lut[h] = v
        out[mo] = lut
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('full')
    ap.add_argument('out')
    ap.add_argument('--check')
    a = ap.parse_args()
    full = Path(a.full)
    with open(full / 'model.pkl', 'rb') as f:
        dp = pickle.load(f)['dp']
    z = np.load(full / 'items.npz')
    meta = [json.loads(x) for x in z['meta']]
    pf16 = z['pf_diag']
    summary = json.loads((full / 'summary.json').read_text())
    luts = mode_tables(dp, sorted({int(x) for m in meta for x in m['modes']}))
    print('mode bytes', len(luts), 'possible values per mode, max', max(len(v) for v in luts.values()), flush=True)

    rows, cells, missing = [], defaultdict(list), 0
    for i, m in enumerate(meta):
        bits = pf16[i].view(np.uint16)
        arr = np.empty(bits.shape, np.float32)
        for f, mo in enumerate(m['modes']):
            lut = luts[int(mo)]
            col = [lut.get(int(b)) for b in bits[:, f]]
            if any(v is None for v in col):
                missing += 1
                col = [np.float32(np.nan) if v is None else v for v in col]
            arr[:, f] = col
        s = arr.sum(axis=1)                                   # as oracle.totals: float32 sum over the 15 frames
        if m['null']:
            continue
        fam = m['family'] if m['family_share'] >= 0.6 else 'mixed'
        cells[f"{fam}|{m['j']}|{m['cond']}"].append(tie_top1(s.astype(np.float64)))
        rows.append(dict(source=m['source'], group=m['group'], role=m['role'], j=m['j'], cond=m['cond'],
                         families=[mode_family(int(x)) for x in m['modes']],
                         strict=bool((s[1:] < s[0]).all()), top1=tie_top1(s.astype(np.float64)),
                         ties_at_top=None if (s[1:] > s[0]).any() else int((s[1:] == s[0]).sum())))

    cell_bad = [dict(cell=k, summary_float32=summary['table'][k]['diag']['top1'], here=round(float(np.mean(v)), 3))
                for k, v in sorted(cells.items())
                if k in summary['table'] and abs(summary['table'][k]['diag']['top1'] - round(float(np.mean(v)), 3)) > 1e-9]

    check = None
    if a.check:
        ref = {(r['source'], r['group'], r['role'], r['j']): r for r in json.loads(Path(a.check).read_text())['items_detail']}
        here = {(r['source'], r['group'], r['role'], r['j']): r for r in rows if r['cond'] == 'L0'}
        diff = [k for k in ref if k not in here or here[k]['strict'] != ref[k]['strict']['diag']
                or here[k]['ties_at_top'] != ref[k]['ties_at_top']['diag']]
        check = dict(items=len(ref), mismatches=len(diff), first=[list(k) for k in diff[:5]])

    by = defaultdict(dict)
    for r in rows:
        by[(r['source'], r['group'], r['cond'])][(r['role'], r['j'])] = r
    joint = {}
    for cond in ('L0', 'L1', 'L2'):
        g27, r11 = [], []
        for (src, g, c), d in sorted(by.items()):
            if c != cond:
                continue
            if all(h in d for h in HIDDEN):
                g27.append(dict(source=src, families=[f for h in HIDDEN for f in d[h]['families']],
                                v=float(all(d[h]['strict'] for h in HIDDEN)), n=sum(d[h]['strict'] for h in HIDDEN)))
            for role in range(4):
                if all((role, j) in d for j in range(11)):
                    r11.append(dict(source=src, families=[f for j in range(11) for f in d[(role, j)]['families']],
                                    v=float(all(d[(role, j)]['strict'] for j in range(11)))))
        joint[cond] = dict(all27=weighted_block(g27, lambda r: r['v']), all11=weighted_block(r11, lambda r: r['v']),
                           hidden_bytes_at_strict_rank1_median=float(np.median([x['n'] for x in g27])) if g27 else None,
                           hidden_bytes_at_strict_rank1_max=int(max(x['n'] for x in g27)) if g27 else None)
    hidden = set(HIDDEN)
    hid_top1 = {cond: weighted_block([r for r in rows if r['cond'] == cond and (r['role'], r['j']) in hidden],
                                     lambda r: r['top1']) for cond in ('L0', 'L1', 'L2')}
    out = dict(mode_bytes=len(luts), possible_values_per_mode={str(k): len(v) for k, v in luts.items()},
               max_possible_values_per_mode=max(len(v) for v in luts.values()), values_not_in_table=missing, cells=len(cells), cell_top1_mismatches=cell_bad,
               check_vs_resolve_l0=check, hidden_27_top1=hid_top1, joint=joint)
    Path(a.out).write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
