#!/usr/bin/env python3
"""Hidden-role HQ frames, anchors, truth and calibration pairs for the hq-beam study (PLAN.md sections 3, 4.1, 4.3,
5.2). Development data only.

    python3 examples/dec04/hq-beam/heavy.py --label data -- work/venv311/bin/python examples/dec04/hq-beam/data.py

Inputs (read-only): work/devsets/dev0448.npz, dev1246.npz (accepted groups only) and the nine synthetic development
music streams work/h3/syn/<name>.npz (frames only). Nothing else is read.

DEV. Role 1 is pseudo-hidden: its words as recorded (keyed_listen.words) are the ciphertext; its exact key bytes
ks[11..14] (j0..j3) are the truth; j4..j10 stay ciphertext. Role 0 is exact (ks[0..10]). Roles 2 and 3 are not used.
SYN. Every word is known plaintext. Roles 2 and 3 are hidden by a random 11-byte key per (stream, group, role):
numpy default_rng([20261204, stream index, group, role]).integers(0, 256, 11); j0..j10 masked as on air. Role 0
exact; role 1 has j0..j4 known (its envelope is an anchor only where all 22 bands are final with j5..j10 unknown,
i.e. every band horizon <= 128). For the score fit, the SYN calibration entries also carry every slot's exact envelope
(all words known), so that true pairs at lags 1, 2 and 3 can be counted over whole streams (fit.py).

Searched frames: 0xF8/0xF9 words of the hidden role. Anchors (PLAN 4.3): for each searched frame the nearest exact
22-band HQ envelope (an 0xF8/0xF9 word of class NORMAL or HARMONIC whose 22 band energies are all final and in range)
on each side within 3 slots; lags are signed slot offsets. N1 anchors: the same procedure at the same slot of the
group floor(G/2) positions away (cyclically) in the same capture / stream. N3 masks: an independent seeded 4-byte XOR
per searched frame on j0..j3 (default_rng([20261204, 3, set, role index, frame index])).

Writes work/hq-beam/data-dev.pkl and data-syn.pkl, and prints the population counts of PLAN 5.1 and 6.1.
"""
import pickle
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT/'scripts'))
import eb  # noqa: E402
from keyed_listen import words as group_words  # noqa: E402

WORK = ROOT/'work/hq-beam'
SEED = 20261204
CAPS = ('dev0448', 'dev1246')
SYN = ROOT/'work/h3/syn'
STREAMS = ('wangjaesan-02-seashore', 'librosa-vibeace', 'librosa-brahms', 'librosa-fishin', 'wjs-01-happy-country',
           'wjs-04-merry-laughter', 'wjs-07-wellside', 'wjs-10-return-voyage', 'wjs-13-cuckoos')
SHORT = dict(zip(STREAMS, ('seashore', 'vibeace', 'brahms', 'fishin', 'wjs01', 'wjs04', 'wjs07', 'wjs10', 'wjs13')))
FOLD = {s: ('A' if i < 4 else 'B') for i, s in enumerate(STREAMS)}
HQ = (0xF8, 0xF9)
KO = eb.KEY_OCT


def exact_envelopes(words, km, ok):
    """Energies (n,22) and a validity flag: 0xF8/0xF9, class 0/2, all 22 bands final, in range."""
    n = len(words)
    E = np.zeros((n, eb.NB))
    valid = np.zeros(n, bool)
    idx = np.flatnonzero(ok & np.isin(words[:, 0], HQ))
    if len(idx):
        p = eb.parse(words[idx], km[idx])
        good = ((p['clas'] == 0) | (p['clas'] == 2)) & (p['n_fin'] == eb.NB) & (p['range_fail'] == 0) & (p['status'] == 2)
        E[idx] = p['E'][:, :eb.NB]
        valid[idx] = good
    return E, valid


def find_anchors(t, envE, envV, lo, hi):
    """Nearest exact envelope on each side of slot t within 3 slots, inside [lo, hi)."""
    out = []
    for side in (-1, 1):
        for d in (1, 2, 3):
            u = t + side*d
            if lo <= u < hi and envV[u]:
                out.append((side*d, envE[u].copy()))
                break
    return out


def build_dev():
    roles, calib_words = [], []
    for cap in CAPS:
        z = np.load(ROOT/'work/devsets'/f'{cap}.npz')
        counters, du, ks, acc = z['counters'].astype(np.int64), z['du'], z['ks'], z['accepted']
        acelp = z['acelp']
        first, last = int(counters[0]), int(counters[-1])
        n = (last - first + 1)*60
        cw = np.zeros((n, 33), np.uint8)            # as recorded (cipher)
        pw = np.zeros((n, 33), np.uint8)            # role 0 plaintext; role 1 j0..j4 plaintext
        exact = np.zeros(n, bool)                   # role-0 slot of an accepted group
        km_full = np.full((n, 33), 0xFF, np.uint8)
        gidx = {}
        acc_list = []
        for i in np.flatnonzero(acc):
            c = int(counters[i])
            base = (c - first)*60
            modes, payload = group_words(du[i])
            w = np.concatenate([modes[:, None], payload], 1).astype(np.uint8)
            cw[base:base + 60] = w
            p = w.copy()
            p[0::4, KO] ^= ks[i][:11]
            p[1::4, KO[:5]] ^= ks[i][11:16]
            pw[base:base + 60] = p
            exact[base:base + 60:4] = True
            gidx[c] = i
            acc_list.append(c)
        envE, envV = exact_envelopes(pw, km_full, exact)
        G = len(acc_list)
        km_role1 = eb.known_mask(set(range(5)))[0]
        for r, c in enumerate(acc_list):
            i = gidx[c]
            base = (c - first)*60
            partner = acc_list[(r + G//2) % G]
            pbase = (partner - first)*60
            frames = []
            for s in range(1, 60, 4):
                t = base + s
                if cw[t, 0] not in HQ:
                    continue
                anchors = find_anchors(t, envE, envV, 0, n)
                wrong = find_anchors(pbase + s, envE, envV, 0, n)
                frames.append(dict(slot=s, t=t, mode=int(cw[t, 0]), cw=cw[t].copy(), pw=pw[t].copy(),
                                   anchors=anchors, anchors_n1=wrong))
            if not frames:
                continue
            roles.append(dict(set='dev', fold=cap, unit=cap, group=c, gpos=r, role=1, frames=frames,
                              truth=np.array(ks[i][11:15], np.uint8), truth_j4=int(ks[i][15]),
                              n_acelp=int(acelp[i][1::4].sum()), n_hq_all=int(np.isin(z['modes'][i][1::4],
                                                                                     (0xF8, 0xF9, 0xFA, 0xFB)).sum()),
                              truth_km=km_role1))
        # calibration words for the header model: role 0 (exact) and role 1 truth (j0..j4 known) 0xF8/0xF9
        r0 = np.flatnonzero(exact & np.isin(cw[:, 0], HQ))
        r1 = np.array([fr['t'] for ro in roles if ro['unit'] == cap for fr in ro['frames']], int)
        calib_words.append(dict(fold=cap, words=np.concatenate([pw[r0], pw[r1]]), roles=np.r_[np.zeros(len(r0), int),
                                                                                       np.ones(len(r1), int)]))
    return roles, calib_words


def build_syn():
    roles, calib_words = [], []
    for si, name in enumerate(STREAMS):
        fr_all = np.load(SYN/f'{name}.npz')['frames'].astype(np.uint8)
        n = len(fr_all)
        role = np.arange(n) % 4
        group = np.arange(n)//60
        G = int(group[-1]) + 1
        cw = fr_all.copy()
        keys = {}
        for g in range(G):
            for r in (2, 3):
                k = np.random.default_rng([SEED, si, g, r]).integers(0, 256, 11).astype(np.uint8)
                keys[(g, r)] = k
                sl = np.flatnonzero((group == g) & (role == r))
                cw[np.ix_(sl, KO)] ^= k
        km_full = np.full((n, 33), 0xFF, np.uint8)
        km_r1 = np.broadcast_to(eb.known_mask(set(range(5))), (n, 33)).copy()
        E0, V0 = exact_envelopes(fr_all, km_full, role == 0)
        E1, V1 = exact_envelopes(fr_all, km_r1, role == 1)
        envE = np.where((role == 0)[:, None], E0, E1)
        envV = np.where(role == 0, V0, V1)
        for g in range(G):
            partner = (g + G//2) % G
            for r in (2, 3):
                frames = []
                for s in range(r, 60, 4):
                    t = g*60 + s
                    if t >= n or cw[t, 0] not in HQ:
                        continue
                    anchors = find_anchors(t, envE, envV, 0, n)
                    wrong = find_anchors(partner*60 + s, envE, envV, 0, n) if partner*60 + s < n else []
                    frames.append(dict(slot=s, t=t, mode=int(cw[t, 0]), cw=cw[t].copy(), pw=fr_all[t].copy(),
                                       anchors=anchors, anchors_n1=wrong))
                if not frames:
                    continue
                roles.append(dict(set='syn', fold=FOLD[name], unit=SHORT[name], group=g, gpos=g, role=r, frames=frames,
                                  truth=keys[(g, r)][:4].copy(), truth_j4=int(keys[(g, r)][4]),
                                  truth_km=np.full(33, 0xFF, np.uint8)))
        hq = np.isin(fr_all[:, 0], HQ)
        Ef, Vf = exact_envelopes(fr_all, km_full, np.ones(n, bool))
        calib_words.append(dict(fold=FOLD[name], unit=SHORT[name], words=fr_all[hq], roles=role[hq],
                                envE=Ef.astype(np.float32), envV=Vf))
    return roles, calib_words


def add_n3(roles, set_id):
    for ri, ro in enumerate(roles):
        for fi, fr in enumerate(ro['frames']):
            fr['n3_mask'] = np.random.default_rng([SEED, 3, set_id, ri, fi]).integers(0, 256, 4).astype(np.uint8)


def summary(roles):
    out = {}
    for f in sorted({r['fold'] for r in roles} | {r['unit'] for r in roles}):
        sel = [r for r in roles if r['fold'] == f or r['unit'] == f]
        out[f] = dict(roles=len(sel), hq_frames=sum(len(r['frames']) for r in sel),
                      roles_ge5=sum(len(r['frames']) >= 5 for r in sel),
                      frames_with_anchor=sum(bool(fr['anchors']) for r in sel for fr in r['frames']))
    out['all'] = dict(roles=len(roles), hq_frames=sum(len(r['frames']) for r in roles),
                      roles_ge5=sum(len(r['frames']) >= 5 for r in roles),
                      frames_with_anchor=sum(bool(fr['anchors']) for r in roles for fr in r['frames']),
                      frames_with_2_anchors=sum(len(fr['anchors']) == 2 for r in roles for fr in r['frames']))
    return out


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    dev, dev_cal = build_dev()
    add_n3(dev, 1)
    syn, syn_cal = build_syn()
    add_n3(syn, 2)
    with open(WORK/'data-dev.pkl', 'wb') as f:
        pickle.dump(dict(roles=dev, calib=dev_cal), f)
    with open(WORK/'data-syn.pkl', 'wb') as f:
        pickle.dump(dict(roles=syn, calib=syn_cal), f)
    import json
    p2 = [r for r in dev if len(r['frames']) >= 2 and r['n_acelp'] >= 4]
    rep = dict(dev=summary(dev), syn=summary(syn),
               q2_population=dict(total=len(p2), **{c: sum(r['fold'] == c for r in p2) for c in CAPS},
                                  acelp_ge8=sum(r['n_acelp'] >= 8 for r in p2),
                                  acelp_4_7=sum(r['n_acelp'] < 8 for r in p2),
                                  min_anchored_hq=min((sum(bool(fr['anchors']) for fr in r['frames']) for r in p2),
                                                      default=None)))
    (WORK/'data-summary.json').write_text(json.dumps(rep, indent=1) + '\n')
    print(json.dumps(rep, indent=1))


if __name__ == '__main__':
    main()
