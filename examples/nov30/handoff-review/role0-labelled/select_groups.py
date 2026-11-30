"""Select the labelled test groups.

    python3 select_groups.py      # -> results/selection.json, results/qualifying.csv

A group qualifies when
  * all 16 text-derived key bytes are CRC-supported (role 0 j0..j10, role 1 j0..j4);
  * >= 5 "paired cycles": cycles whose role-0 frame AND role-1 frame are mode 0xF8 with
    plaintext class bit 0 (HQ_NORMAL, 22 bands) -- the class bit is MSB of payload byte 0,
    i.e. of ks[0] / ks[11], both known;
  * label sanity (uses role-0 truth only as a check of the label, never in a score):
    every role-0 0xF8 frame decodes in the probe (LIGHT, full role-0 key) to TCQ pulses
    with BER_detect = 0; every paired role-1 frame has an exactly known envelope
    (env_end <= bit 128 = start of role-1 j5) without an energy BER.
Garbled-key risk: groups whose neighbours (counter-1 and counter+1) are also full-keyed are
flagged 'nbr_keyed'; the study set prefers them.

Study set: from the qualifying groups with nbr_keyed, per capture, greedily take groups in
counter order that are >= SPACING counters from the previously taken one (to limit
near-duplicate adjacent music), then cap at PER_CAPTURE per capture by a seeded draw.
Negative-control reference for each study group: the nearest full-keyed group of the same
capture with |delta counter| >= 50 whose role-1 frames are stationary 0xF8 in all of the
study group's paired cycles (else in as many as possible, >= 3).
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from common import load_all, stationary_f8, envdec, energies, energy_ber, NCYC, CAPTURES, sha256  # noqa: E402
from pulse import PulseProbe  # noqa: E402

SPACING = 8
PER_CAPTURE = 8
SEED = 20261130
CTRL_MIN_SHIFT = 50


def main():
    G, dup = load_all()
    full = {c: g for c, g in G.items() if g['full']}
    rows = []
    with PulseProbe() as pp:
        for c in sorted(full):
            g = full[c]
            fr, ks = g['frames'], g['ks16']
            st0 = stationary_f8(fr, 0, ks[0])
            st1 = stationary_f8(fr, 1, ks[11])
            paired = np.where(st0 & st1)[0]
            row = dict(counter=c, capture=g['capture'], n_st0=int(st0.sum()), n_st1=int(st1.sum()),
                       paired=paired.tolist(), n_paired=int(len(paired)),
                       nbr_keyed=bool((c - 1) in full and (c + 1) in full))
            if len(paired) >= 5:
                # label sanity: role-0 F8 frames under the full role-0 key
                i0 = np.array([4*k for k in range(NCYC) if fr[4*k, 0] == 0xF8])
                p0 = fr[i0].copy()
                for j in range(11):
                    p0[:, 1 + 3*j] ^= ks[j]
                r0 = pp.light(p0)
                ok0 = bool(((r0['kind'] == 1) & (r0['ber_hq'] == 0)).all())
                # role-1 paired frames: envelope exactly known?
                p1 = fr[4*paired + 1].copy()
                for j in range(5):
                    p1[:, 1 + 3*j] ^= ks[11 + j]
                d1 = envdec(p1)
                env1_ok = bool(((d1['status'] == 0) & (d1['env_end'] <= 128) & (d1['ber'] == 0)).all()
                               and not energy_ber(energies(d1, 40)).any())
                d0 = envdec(p0[[list(i0).index(4*k) for k in paired]])
                row.update(label_ok=ok0, env1_known=env1_ok,
                           r0_env_end=d0['env_end'].tolist(), r1_env_end=d1['env_end'].tolist())
            rows.append(row)
    q = [r for r in rows if r['n_paired'] >= 5]
    qual = [r for r in q if r['label_ok'] and r['env1_known']]
    by_cap = {}
    for r in qual:
        by_cap.setdefault(r['capture'], []).append(r)
    rng = np.random.default_rng(SEED)
    study = []
    for tag, _, _ in CAPTURES:
        cand = [r for r in by_cap.get(tag, []) if r['nbr_keyed']]
        taken, last = [], None
        for r in sorted(cand, key=lambda r: r['counter']):
            if last is None or r['counter'] - last >= SPACING:
                taken.append(r)
                last = r['counter']
        if len(taken) > PER_CAPTURE:
            pick = sorted(rng.choice(len(taken), PER_CAPTURE, replace=False).tolist())
            taken = [taken[i] for i in pick]
        study += taken
    # negative-control references
    for r in study:
        cap = r['capture']
        need = set(r['paired'])
        best = None
        for c2 in sorted(full, key=lambda x: abs(x - r['counter'])):
            if abs(c2 - r['counter']) < CTRL_MIN_SHIFT or full[c2]['capture'] != cap:
                continue
            g2 = full[c2]
            st1 = stationary_f8(g2['frames'], 1, g2['ks16'][11])
            cov = sorted(k for k in need if st1[k])
            if best is None or len(cov) > len(best[1]):
                best = (c2, cov)
            if len(cov) == len(need):
                break
        r['ctrl_counter'] = best[0] if best and len(best[1]) >= 3 else None
        r['ctrl_cycles'] = best[1] if best and len(best[1]) >= 3 else []
    summary = dict(
        n_groups_loaded=len(G), n_full_keyed=len(full), dup_copy_mismatch=dup,
        n_paired_ge5=len(q),
        n_paired_ge5_label_fail=int(sum(not r['label_ok'] for r in q)),
        n_paired_ge5_env1_unknown=int(sum(r['label_ok'] and not r['env1_known'] for r in q)),
        n_qualifying=len(qual),
        n_qualifying_nbr_keyed=int(sum(r['nbr_keyed'] for r in qual)),
        qualifying_by_capture={k: len(v) for k, v in by_cap.items()},
        qualifying_nbr_keyed_by_capture={k: sum(r['nbr_keyed'] for r in v) for k, v in by_cap.items()},
        n_paired_hist_qualifying={int(k): int(sum(r['n_paired'] == k for r in qual)) for k in range(5, 16)},
        spacing=SPACING, per_capture=PER_CAPTURE, seed=SEED,
        n_study=len(study), study_by_capture={tag: sum(r['capture'] == tag for r in study) for tag, _, _ in CAPTURES},
        study=study,
        inputs={str(p.relative_to(HERE.parents[2])): sha256(p) for _, d, k in CAPTURES for p in (d, k)},
    )
    (HERE/'results').mkdir(exist_ok=True)
    (HERE/'results/selection.json').write_text(json.dumps(summary, indent=1))
    with open(HERE/'results/qualifying.csv', 'w') as f:
        f.write('counter,capture,n_paired,nbr_keyed,label_ok,env1_known\n')
        for r in q:
            f.write('%d,%s,%d,%d,%d,%d\n' % (r['counter'], r['capture'], r['n_paired'], r['nbr_keyed'],
                                             r['label_ok'], r['env1_known']))
    print(json.dumps({k: v for k, v in summary.items() if k not in ('study', 'inputs')}, indent=1))
    for r in study:
        print(r['capture'], r['counter'], r['n_paired'], r['paired'], 'ctrl', r['ctrl_counter'], len(r['ctrl_cycles']))


if __name__ == '__main__':
    main()
