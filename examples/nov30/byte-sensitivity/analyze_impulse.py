"""Analyse the A1 impulse run against the decision rules registered in protocol.md.

    python analyze_impulse.py IMPULSE_DIR OUT.json [--metric esr_db]

Unit: equivalent erased role frames (EERF). Each group's erase-k candidates (k = 1, 2, 3, 5, 8, 11, 15 of the
role's frames, and the whole 60-frame group) give that group's own damage scale; any candidate's damage is mapped
onto it by monotone interpolation (0 = clean, 15 = as bad as concealing every frame of the role, 60 = as bad as
losing the whole group; values beyond the group erasure are reported as 60+).
"""
import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

CENSUS = {'TCX20/SWB': 34.7, 'HQ/SWB': 26.5, 'SWB GEN TBE': 16.1, 'SWB INA(GSC)': 9.9, 'SWB VOI TBE': 9.1,
          'SWB TRA': 3.1, 'SWB AUD(GSC)': 0.5}
WORSE_HIGHER = {'esr_db': True, 'lsd_lo': True, 'lsd_hi': True, 'over_p95': True, 'over_max': True, 'segsnr': False}


def load(d):
    d = Path(d)
    desc = json.loads((d / 'candidates.json').read_text())
    data = []
    for p in sorted(d.glob('*.npz')):
        z = np.load(p)
        data.append((p.stem, {k: z[k] for k in z.files}))
    return desc, data


def eerf(values, scale_x, scale_k):
    """values (C,), scale_x increasing damage at erase counts scale_k -> equivalent erased frames."""
    x = np.maximum.accumulate(scale_x)
    out = np.interp(values, x, scale_k)
    out[values > x[-1]] = 61.0  # worse than losing the whole group
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('impulse')
    ap.add_argument('out')
    ap.add_argument('--metric', default='esr_db')
    a = ap.parse_args()
    desc, data = load(a.impulse)
    kinds = np.array([c['kind'] for c in desc])
    idx = defaultdict(list)
    for i, c in enumerate(desc):
        idx[c['kind']].append(i)
    erase_idx = [i for i in idx['erase']]
    erase_k = [desc[i]['k'] for i in erase_idx]
    sign = 1 if WORSE_HIGHER[a.metric] else -1
    rep = dict(metric=a.metric, sources=[s for s, _ in data], candidates=len(desc))

    # controls
    zero_ok = all(bool(z['zero_change_identical'].all()) for _, z in data)
    med_curve = {}
    for m in WORSE_HIGHER:
        allv = np.concatenate([z[m][:, [idx['clean'][0]] + erase_idx + idx['erase_group']] for _, z in data])
        med = np.median(allv, axis=0) * (1 if WORSE_HIGHER[m] else -1)
        med_curve[m] = dict(median_along_scale=np.round(med * (1 if WORSE_HIGHER[m] else -1), 2).tolist(),
                            monotone=bool(np.all(np.diff(med) > 0)))
    rep['controls'] = dict(zero_change_bit_identical=zero_ok, erase_scale=med_curve,
                           erase_scale_points=['clean'] + [f'k={k}' for k in erase_k] + ['group'])

    # per-group EERF of every candidate
    rows = []  # (source, family, share, role, eerf (C,), bfi (C,))
    for src, z in data:
        M = z[a.metric] * sign
        for g in range(len(M)):
            clean = M[g, idx['clean'][0]]
            sx = np.concatenate([[clean], M[g, erase_idx], M[g, idx['erase_group']]])
            sk = np.array([0] + erase_k + [60], float)
            e = eerf(M[g], sx, sk)
            fams = list(z['families'][g])
            fam = max(set(fams), key=fams.count)
            rows.append(dict(source=src, family=fam, share=fams.count(fam) / 15, role=int(z['role'][g]), e=e,
                             bfi=z['bfi'][g] + z['ber'][g]))
    rep['groups'] = len(rows)
    fams = sorted({r['family'] for r in rows})

    def by_family(sel):
        out = defaultdict(list)
        for r in rows:
            if r['share'] >= 0.6:
                out[r['family']].append(r)
        return out
    fam_rows = by_family(None)
    table = {}
    for fam, rs in sorted(fam_rows.items()):
        srcs = sorted({r['source'] for r in rs})
        entry = dict(groups=len(rs), sources=len(srcs), census_percent=CENSUS.get(fam))
        bytes_ = {}
        for j in range(11):
            cj = [i for i in idx['byte'] if desc[i]['j'] == j]
            per_group = np.array([np.median(r['e'][cj]) for r in rs])
            frac_better = np.array([np.mean(r['e'][cj] < 15) for r in rs])
            flagged = np.array([np.mean(r['bfi'][cj] > 0) for r in rs])
            src_win = []
            for s in srcs:
                v = [np.median(r['e'][cj]) for r in rs if r['source'] == s]
                src_win.append(np.median(v) < 15)
            donor = np.array([r['e'][idx['donor_all'][0]] for r in rs])
            src_donor_win = [np.median([r['e'][idx['donor_all'][0]] for r in rs if r['source'] == s]) < 15 for s in srcs]
            win_share = np.mean([w or d for w, d in zip(src_win, src_donor_win)])
            lose_share = np.mean([(not w) and (not d) for w, d in zip(src_win, src_donor_win)])
            tier = 'must_exact' if lose_share >= 0.8 else ('guess_acceptable' if win_share >= 0.8 else 'indifferent')
            bits = {b: round(float(np.median([r['e'][[i for i in idx['bit'] if desc[i]['j'] == j and desc[i]['b'] == b][0]]
                                              for r in rs])), 2) for b in range(8)}
            clear = round(float(np.median([r['e'][[i for i in idx['clear'] if desc[i]['j'] == j][0]] for r in rs])), 2)
            bytes_[j] = dict(median_eerf_wrong=round(float(np.median(per_group)), 2),
                             share_wrong_values_better_than_conceal=round(float(np.mean(frac_better)), 3),
                             share_wrong_flagged=round(float(np.mean(flagged)), 3),
                             sources_wrong_beats_conceal=f'{sum(src_win)}/{len(srcs)}', tier=tier,
                             median_eerf_bitflip=bits, median_eerf_clear_byte_control=clear)
        entry['bytes'] = bytes_
        pre = {}
        for k in range(-1, 11):
            ck = [i for i in idx['prefix'] if desc[i]['k'] == k]
            per_src = [np.median([np.median(r['e'][ck]) for r in rs if r['source'] == s]) for s in srcs]
            pre[k] = dict(median_eerf=round(float(np.median([np.median(r['e'][ck]) for r in rs])), 2),
                          sources_beating_conceal=f'{sum(v < 15 for v in per_src)}/{len(srcs)}')
        entry['prefix_curve'] = pre
        need = [k for k in range(-1, 11) if int(pre[k]['sources_beating_conceal'].split('/')[0]) >= 0.8 * len(srcs)]
        entry['prefix_length_that_must_be_exact'] = (need[0] + 1) if need else 'whole role (11 bytes)'
        suf = {}
        for k in range(1, 11):
            ck = [i for i in idx['suffix'] if desc[i]['k'] == k]
            suf[k] = round(float(np.median([np.median(r['e'][ck]) for r in rs])), 2)
        entry['suffix_curve_first_k_wrong'] = suf
        entry['donor_all_median_eerf'] = round(float(np.median([r['e'][idx['donor_all'][0]] for r in rs])), 2)
        entry['donor_late_median_eerf'] = round(float(np.median([r['e'][idx['donor_late'][0]] for r in rs])), 2)
        table[fam] = entry
    rep['families'] = table

    # additivity: pair vs its two singles (same values: the first draw of each byte)
    add_ok, masking, tot = 0, 0, 0
    for src, z in data:
        M = z[a.metric] * sign
        for i in idx['pair']:
            j1, j2 = desc[i]['j1'], desc[i]['j2']
            s1 = [k for k in idx['byte'] if desc[k]['j'] == j1][0]
            s2 = [k for k in idx['byte'] if desc[k]['j'] == j2][0]
            p, x1, x2 = M[:, i], M[:, s1], M[:, s2]
            add_ok += int((p <= np.maximum(x1, x2) + 3).sum())
            masking += int((p <= np.maximum(x1, x2) + 0.5).sum())
            tot += len(p)
    rep['additivity'] = dict(pairs=tot, within_max_single_plus_3db=round(add_ok / tot, 3),
                             within_max_single_plus_0p5db=round(masking / tot, 3),
                             per_byte_map_publishable=bool(add_ok / tot >= 0.8))

    # census-weighted summary: share of hidden byte positions per tier
    weighted = defaultdict(float)
    wsum = 0
    for fam, entry in table.items():
        w = CENSUS.get(fam)
        if not w:
            continue
        for j, b in entry['bytes'].items():
            weighted[b['tier']] += w
        wsum += 11 * w
    rep['census_weighted_tier_share'] = {k: round(v / wsum, 3) for k, v in weighted.items()} if wsum else {}
    Path(a.out).write_text(json.dumps(rep, indent=1))
    print(json.dumps(dict(controls=rep['controls']['zero_change_bit_identical'],
                          monotone={k: v['monotone'] for k, v in med_curve.items()}, additivity=rep['additivity'],
                          census_weighted_tier_share=rep['census_weighted_tier_share']), indent=1))
    for fam, e in table.items():
        print(f"\n{fam}: groups {e['groups']} sources {e['sources']} prefix-must-exact {e['prefix_length_that_must_be_exact']} "
              f"donor_all {e['donor_all_median_eerf']} donor_late {e['donor_late_median_eerf']}")
        print('  j  EERF_wrong  better%  flagged%  srcwin  tier            clear')
        for j, b in e['bytes'].items():
            print(f"  {j:2d} {b['median_eerf_wrong']:9.2f} {100*b['share_wrong_values_better_than_conceal']:7.1f} "
                  f"{100*b['share_wrong_flagged']:8.1f}  {b['sources_wrong_beats_conceal']:>5s}  {b['tier']:15s} {b['median_eerf_clear_byte_control']}")
        print('  prefix:', {k: v['median_eerf'] for k, v in e['prefix_curve'].items()})


if __name__ == '__main__':
    main()
