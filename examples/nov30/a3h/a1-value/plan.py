"""Step 1 of the A3.H value study: probe the clean syn-dev music streams and fix every per-draw choice.

    python3 work/a3h/a1-value/plan.py [--draws 10]

For each of A1's five music sources (examples/nov30/byte-sensitivity steady-state pool) this script:
  * decodes the clean stream with the termination-capturing HQ probe (LIGHT, chain=True = the contiguous stream from
    reset), which gives per frame: LR-MDCT or not (kind 1), TCQ block end, arithmetic end, canonical termination;
  * marks HQ frames = hidden-role frames (roles 1-3) that are LR-MDCT decoded (kind 1);
  * per (group, role r in 1,2) computes the FREE bits of mask[r,10] (payload byte 30 = frame bits 248..255): the bits
    at frame positions >= the largest TCQ block end among the role's LR-MDCT frames in that group.  These bits lie after
    the TCQ block in every LR frame of the role, so no pulse of the role depends on them (ORACLE: block ends are read
    from the true bytes);
  * draws, per draw d and (group, role), the wrong values used by the decode step:
        fg      nonzero XOR restricted to the free bits (a wrong value inside the canonical-termination class)
        low3    nonzero XOR on the low 3 bits (fallback without the class computation)
        j10     uniform nonzero XOR on the whole byte (worst case)
  * verifies with the probe (true context from the clean chain) that every fg-modified LR frame keeps identical pulses
    (raw and restored) and still passes canonical termination, and measures the gate pass rate of j10 / low3 draws.
Output: plan.npz (per source arrays) and plan.json (receipt).
"""
import argparse
import hashlib
import json
import sys
import time
import zlib
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / 'work/handoff-check/synthetic'))
from common import term_probe, canonical_termination, pulse_matrix, KEYED, KIND_PULSES  # noqa: E402
from pulse import ctx_from_stream  # noqa: E402

STREAMS = ROOT / 'work/phase1/streams'
MUSIC = ['librosa-brahms', 'librosa-fishin', 'librosa-vibeace', 'nov27-programme', 'wangjaesan-02-seashore']
SEED = 20261130
B30 = 1 + KEYED[10]          # frame byte holding payload byte 30 (mask index j = 10)
K_ELIG = 5                   # census Track-A eligibility: >= 5 0xF8 frames in the role's 15 frames


def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def free_mask(maxend):
    """Bit mask (within byte 31, MSB = frame bit 248) of frame bits >= maxend."""
    v = 0
    for b in range(248, 256):
        if b >= maxend:
            v |= 1 << (255 - b)
    return v


def rand_submask(rng, m):
    """Uniform nonzero value v with v & ~m == 0 (0 if m == 0)."""
    if m == 0:
        return 0
    vals = [v for v in range(1, 256) if v & ~m == 0]
    return int(vals[rng.integers(len(vals))])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--draws', type=int, default=10)
    a = ap.parse_args()
    t0 = time.time()
    out, receipt = {}, dict(study='a3h-a1-value plan', sources={}, draws=a.draws, seed=SEED,
                            inputs={'probe_term_binary': sha256(ROOT / 'work/handoff-check/synthetic/probe_term/hq_pulse_probe_term')})
    with term_probe() as tp:
        for name in MUSIC:
            path = STREAMS / 'eval' / f'{name}.npz'
            frames = np.load(path)['frames'].astype(np.uint8)
            n = len(frames) // 60 * 60
            G = n // 60
            idx = np.arange(n)
            role, grp = idx % 4, idx // 60
            rec = tp.light(frames[:n], chain=True)
            ctx = ctx_from_stream(rec)
            kind = rec['kind'].astype(np.int8)
            lr = kind == KIND_PULSES
            mode = frames[:n, 0]
            hqmode = (mode >= 0xF8) & (mode <= 0xFB)
            term = canonical_termination(rec, frames[:n])['ok']
            blk = rec['bit_tcq_block_end'].astype(np.int16)
            P0, _ = pulse_matrix(rec)
            R0, _ = pulse_matrix(rec, raw=True)
            hq = lr & (role > 0)
            # per (group, role) quantities
            nlr = np.zeros((G, 4), int)
            nf8 = np.zeros((G, 4), int)
            maxend = np.full((G, 4), -1, int)
            for g in range(G):
                for r in range(4):
                    rows = idx[(grp == g) & (role == r)]
                    nlr[g, r] = lr[rows].sum()
                    nf8[g, r] = (mode[rows] == 0xF8).sum()
                    if nlr[g, r]:
                        maxend[g, r] = blk[rows][lr[rows]].max()
            fmask = np.zeros((G, 4), np.uint8)
            for g in range(G):
                for r in (1, 2):
                    if nlr[g, r]:
                        fmask[g, r] = free_mask(maxend[g, r])
            elig = nf8 >= K_ELIG
            # draws
            fg = np.zeros((a.draws, G, 4), np.uint8)
            low3 = np.zeros((a.draws, G, 4), np.uint8)
            j10 = np.zeros((a.draws, G, 4), np.uint8)
            for d in range(a.draws):
                rng = np.random.default_rng([SEED, d, zlib.crc32(name.encode()), zlib.crc32(b'fine-gain')])
                for g in range(G):
                    for r in (1, 2):
                        fg[d, g, r] = rand_submask(rng, int(fmask[g, r]))
                        low3[d, g, r] = rng.integers(1, 8)
                        j10[d, g, r] = rng.integers(1, 256)
            # verification on every LR frame of roles 1-2 that a draw modifies (true context)
            ver = {}
            for tag, D in (('fg', fg), ('low3', low3), ('j10', j10)):
                rows_all, cand = [], []
                for d in range(a.draws):
                    delta = D[d][grp, role]            # (n,)
                    sel = lr & np.isin(role, (1, 2)) & (delta != 0)
                    rows = idx[sel]
                    c = frames[rows].copy()
                    c[:, B30] ^= delta[rows]
                    rows_all.append(rows)
                    cand.append(c)
                rows_all = np.concatenate(rows_all)
                cand = np.concatenate(cand)
                rr = tp.light(cand, ctx=ctx[rows_all])
                ok = canonical_termination(rr, cand)['ok']
                P, v = pulse_matrix(rr)
                R, _ = pulse_matrix(rr, raw=True)
                same = v & (P == P0[rows_all]).all(-1) & (R == R0[rows_all]).all(-1)
                # per (draw, group, role): does every modified LR frame of the role pass the gate?
                d_of = np.concatenate([np.full(len(rw), d) for d, rw in
                                       enumerate([idx[lr & np.isin(role, (1, 2)) & (D[d][grp, role] != 0)]
                                                  for d in range(a.draws)])])
                key = d_of * (G * 4) + grp[rows_all] * 4 + role[rows_all]
                uk = np.unique(key)
                allpass = np.array([ok[key == k].all() for k in uk])
                ver[tag] = dict(frames_modified=int(len(rows_all)), canonical_pass=int(ok.sum()),
                                pulses_identical=int(same.sum()),
                                role_groups_modified=int(len(uk)), role_groups_all_frames_pass=int(allpass.sum()))
            # shares
            hid = role > 0
            mb = {}
            for lab, sel in (('F8', mode == 0xF8), ('F9', mode == 0xF9), ('FA', mode == 0xFA), ('FB', mode == 0xFB)):
                mb[lab] = int((sel & hid).sum())
            ends12 = maxend[:, 1:3][nlr[:, 1:3] > 0]
            fm12 = fmask[:, 1:3][nlr[:, 1:3] > 0]
            nbits = np.array([bin(int(v)).count('1') for v in fm12])
            src = dict(
                npz_sha256=sha256(path), frames=int(len(frames)), groups=int(G), frames_in_groups=int(n),
                hidden_role_frames=int(hid.sum()), hidden_hq_lr_frames=int(hq.sum()),
                hidden_hq_share=float(hq.sum() / hid.sum()),
                hidden_mode_F8_FB=int((hqmode & hid).sum()), hidden_mode_counts=mb,
                lr_iff_mode_F8_FB=bool(np.array_equal(lr, hqmode)),
                lr_frames_all_roles=int(lr.sum()), all_frames_hq_share=float(lr.mean()),
                clean_canonical_pass=int((term & lr).sum()), clean_lr=int(lr.sum()),
                role_groups_hidden=int(3 * G),
                role_groups_with_lr={str(r): int((nlr[:, r] > 0).sum()) for r in (1, 2, 3)},
                role_groups_eligible_k5={str(r): int(elig[:, r].sum()) for r in (0, 1, 2, 3)},
                groups_all_three_hidden_roles_eligible_k5=int(elig[:, 1:4].all(1).sum()),
                hq_frames_in_eligible_roles=int((hq & elig[grp, role]).sum()),
                roles12_with_lr=int(len(ends12)),
                roles12_maxend_hist={str(int(k)): int(v) for k, v in zip(*np.unique(ends12, return_counts=True))},
                roles12_free_bits_hist={str(int(k)): int(v) for k, v in zip(*np.unique(nbits, return_counts=True))},
                verification=ver)
            receipt['sources'][name] = src
            out[name] = dict(lr=lr, kind=kind, mode=mode, blk=blk, term=term, nlr=nlr, nf8=nf8, maxend=maxend,
                             fmask=fmask, elig=elig, fg=fg, low3=low3, j10=j10, n=n)
            print(name, json.dumps({k: src[k] for k in ('hidden_hq_share', 'lr_iff_mode_F8_FB', 'clean_canonical_pass',
                                                        'clean_lr', 'roles12_free_bits_hist')}), json.dumps(ver), flush=True)
    np.savez_compressed(HERE / 'plan.npz', **{f'{s}:{k}': v for s, d in out.items() for k, v in d.items()})
    tot = {k: sum(receipt['sources'][s][k] for s in MUSIC) for k in
           ('hidden_role_frames', 'hidden_hq_lr_frames', 'lr_frames_all_roles', 'frames_in_groups')}
    tot['hidden_hq_share_pooled'] = tot['hidden_hq_lr_frames'] / tot['hidden_role_frames']
    tot['all_frames_hq_share_pooled'] = tot['lr_frames_all_roles'] / tot['frames_in_groups']
    receipt['totals'] = tot
    receipt['seconds'] = time.time() - t0
    (HERE / 'plan.json').write_text(json.dumps(receipt, indent=1))
    print(json.dumps(tot))


if __name__ == '__main__':
    main()
