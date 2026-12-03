#!/usr/bin/env python3
"""eSTOI on synthetic KCBS-condition speech for hidden-role policies (development).

    work/venv311/bin/python examples/dec03/syn/syn_listen.py SYN.npz OUTDIR [--joint JOINT.npz] [--groups N]

Policies (every stream: role 0 exact; role 1 j0-j4 exact with j5-j10 copied from the role-0 word before):
  base          roles 2-3 erased (today's listener)
  oracle_lsf    roles 2-3 ACELP frames decoded with true j0, j1; other unknown bytes copied from the
                nearest exact word (role 2: the role-1 word before; role 3: the role-0 word after)
  oracle_early  the same with true j0-j4
  solver        j0, j1 from lsf_joint.py where the role passes its accept rule (beats the null and the
                even/odd halves agree); otherwise the role stays erased
  solver_all    j0, j1 from lsf_joint.py for every solved role, no accept rule
  exact         the clear stream
  <policy>_g    the same, with the gain bits of j5/j7/j9 (gain_solve.py's 13-bit key) in roles 1-3
  <policy>_aNN  the same, with the gain index of every subframe that has unknown FCB bits (roles 2-3, and
                role 1 subframes 1-3) rewritten to the nearest pitch gain and NN% of the code gain
  <policy>_fv   the same, with every unknown FCB bit chosen so the pulses line up with the adaptive
                excitation (fcb/fcb_fill.py, one decode pass)
  orx_<r1>_<r2>_<r3>  oracle: true role-1 late bytes r1, true role-2 bytes r2, true role-3 bytes r3
                (byte lists like 0-4+6-9 or none); other unknown bytes as in oracle_lsf
  <policy>_vcNN the same, with voicing-conditional gain substitution (vc_fill): in every subframe with
                unknown FCB bits and pitch gain >= NN/100, the gain index with the smallest code gain at
                the energy-compensating pitch gain; _vnNN without the compensation (same pitch gain)
  rndp_*        control: the solver_* policy with every role's j2 key replaced by a random byte (the cost
                of a falsely accepted pitch key)
  shuffled_*    control: the solver_* policy with every role's solved keys taken from another group of
                the same role (derange(), seed 20261203)
Scored with eSTOI against the encoder input (32 kHz), over the whole decoded span.
"""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
from pystoi import stoi

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts'))
from group_key_audit import write_g192  # noqa: E402
from keyed_listen import decode  # noqa: E402

KEYED = np.arange(0, 32, 3)


def acelp(m):
    return (m >= 0x50) & (m < 0xa0)


GBYTES = ((5, 0x03, 11), (7, 0x3f, 5), (9, 0x1f, 0))   # (byte j, key-bit mask, shift in the 13-bit gain key)


def derange(d, seed=20261203):
    """Move every (group, role) value to another group of the same role (fixed cyclic shift of a permutation)."""
    out = {}
    for r in sorted({k[1] for k in d}):
        ks = sorted(k for k in d if k[1] == r)
        if len(ks) < 2:
            continue
        perm = np.random.default_rng(seed + r).permutation(len(ks))
        for i in range(len(ks)):
            out[ks[perm[i]]] = d[ks[perm[(i + 1) % len(ks)]]]
    return out


def put_gain(f, c, k13):
    """Overwrite the gain bits of j5, j7, j9 in frame f with ciphertext c ^ the 13-bit gain key."""
    for j, m, sh in GBYTES:
        kj = (k13 >> sh) & m
        f[1 + KEYED[j]] = (f[1 + KEYED[j]] & ~m & 0xff) | ((c[1 + KEYED[j]] ^ kj) & m)


GPOS = {'G': (93, 134, 178, 227), 'V': (91, 139, 179, 227)}
_Q6 = None


def damp(f, alpha, subframes):
    """Rewrite the gain index of the given subframes: same pitch gain (nearest), code gain times alpha."""
    global _Q6
    if _Q6 is None:
        sys.path.insert(0, str(ROOT/'examples/dec03/gain-bytes'))
        from gain_solve import Q6
        _Q6 = Q6
    m = int(f[0])
    fam = 'G' if 0x50 <= m <= 0x53 or 0x98 <= m <= 0x9b else 'V' if 0x58 <= m <= 0x5b else None
    if fam is None:
        return
    b = np.unpackbits(f[1:])
    for k in subframes:
        pos = GPOS[fam][k] - 8
        i = int(b[pos:pos+6].dot(1 << np.arange(5, -1, -1)))
        gp, gc = _Q6[i]
        cost = (_Q6[:, 0] - gp)**2/0.01 + (np.log(np.maximum(_Q6[:, 1], 1e-6)) - np.log(alpha*gc))**2
        b[pos:pos+6] = (int(np.argmin(cost)) >> np.arange(5, -1, -1)) & 1
    f[1:] = np.packbits(b)


def stream(plain, policy, keys=None, cipher=None, pitch=None, gain=None):
    G = len(plain)
    alpha = None
    if '_a' in policy and policy.rsplit('_a', 1)[1].isdigit():
        policy, a_ = policy.rsplit('_a', 1)
        alpha = int(a_)/100
    use_gain = policy.endswith('_g')
    if use_gain:
        policy = policy[:-2]
    fr = plain.copy()
    good = np.zeros((G, 60), bool)
    good[:, 0::4] = True
    good[:, 1::4] = True
    late = 1 + KEYED[5:]
    fr[:, 1::4][:, :, late] = plain[:, 0::4][:, :, late]
    if policy == 'exact':
        return plain.reshape(-1, 33), np.ones(G*60, bool)
    if use_gain:
        for g in range(G):
            if (g, 1) in gain:
                for s in range(1, 60, 4):
                    if acelp(plain[g, s, 0]):
                        put_gain(fr[g, s], cipher[g, s], gain[(g, 1)])
    if alpha is not None:
        for g in range(G):
            for s in range(1, 60, 4):
                if acelp(plain[g, s, 0]):
                    damp(fr[g, s], alpha, (1, 2, 3))
    if policy == 'base':
        return fr.reshape(-1, 33), good.reshape(-1)
    true_r = {}
    if policy.startswith('orc_') or policy.startswith('orx_'):
        # orc_<roles 2-3 true bytes>_<role 1 true late bytes>, lists like 0-4+5+7+9 or none
        # orx_<role 1 true late bytes>_<role 2 true bytes>_<role 3 true bytes>
        def parse(t):
            out = []
            for part in t.split('+'):
                if part == 'none':
                    continue
                lo, _, hi = part.partition('-')
                out += list(range(int(lo), int(hi or lo) + 1))
            return np.array(out, int)
        if policy.startswith('orc_'):
            _, a23, a1 = policy.split('_')
            true_r = {2: parse(a23), 3: parse(a23)}
        else:
            _, a1, a2, a3 = policy.split('_')
            true_r = {2: parse(a2), 3: parse(a3)}
        b1 = parse(a1)
        if len(b1):
            fr[:, 1::4][:, :, 1 + KEYED[b1]] = plain[:, 1::4][:, :, 1 + KEYED[b1]]
        policy = 'orc'
    for g in range(G):
        for r in (2, 3):
            for s in range(r, 60, 4):
                if not acelp(plain[g, s, 0]):
                    continue
                nb = s - 1 if r == 2 else min(s + 1, 59)
                f = fr[g, nb].copy()
                f[0] = plain[g, s, 0]
                clear = np.ones(33, bool)
                clear[1 + KEYED] = False
                f[clear] = plain[g, s][clear]
                if r == 3:
                    f[1 + KEYED[10]] = plain[g, s, 1 + KEYED[10]]
                if policy in ('oracle_lsf', 'oracle_lsf_p'):
                    f[1 + KEYED[:2]] = plain[g, s, 1 + KEYED[:2]]
                    if policy == 'oracle_lsf_p' and (g, r) in pitch:
                        f[7] = cipher[g, s, 7] ^ pitch[(g, r)]
                elif policy == 'orc':
                    if len(true_r[r]):
                        f[1 + KEYED[true_r[r]]] = plain[g, s, 1 + KEYED[true_r[r]]]
                elif policy == 'oracle_j012':
                    f[1 + KEYED[:3]] = plain[g, s, 1 + KEYED[:3]]
                elif policy == 'oracle_early':
                    f[1 + KEYED[:5]] = plain[g, s, 1 + KEYED[:5]]
                elif policy in ('solver', 'solver_all', 'solver_all_p', 'solver_p'):
                    k = keys.get((g, r))
                    if k is None or (policy in ('solver', 'solver_p') and not k[2]):
                        continue
                    f[1] = cipher[g, s, 1] ^ k[0]
                    f[4] = cipher[g, s, 4] ^ k[1]
                    if policy.endswith('_p') and (g, r) in pitch:
                        f[7] = cipher[g, s, 7] ^ pitch[(g, r)]
                if use_gain and (g, r) in gain:
                    put_gain(f, cipher[g, s], gain[(g, r)])
                if alpha is not None:
                    damp(f, alpha, range(4))
                fr[g, s] = f
                good[g, s] = True
    return fr.reshape(-1, 33), good.reshape(-1)


def fcb_align(f, good):
    """Unknown FCB bits (role 1: bytes j5-j10; roles 2-3: j2-j10) set to line up with the adaptive excitation."""
    sys.path.insert(0, str(ROOT/'examples/dec03/fcb'))
    from fcb_fill import align
    return align(f, good, unknown_fcb(f, good))


def unknown_fcb(f, good):
    """(N, 264) mask of frame bits the receiver does not know (role 1: bytes j5-j10; roles 2-3: j2-j10)."""
    role = np.arange(len(f)) % 4
    unknown = np.zeros((len(f), 264), bool)
    for j in range(11):
        cols = np.arange(8 + 24*j, 16 + 24*j)
        sel = good & (((role == 1) & (j >= 5)) | ((role >= 2) & (j >= 2)))
        unknown[np.ix_(np.flatnonzero(sel), cols)] = True
    return unknown


def vc_fill(f, good, thr, comp=True, passes=1):
    """Voicing-conditional gain substitution in subframes whose FCB bits are unknown.

    Where the decoded pitch gain is at least thr, the gain index is replaced by the table entry with the
    smallest code gain among entries whose pitch gain is within 0.08 of a target: the decoded pitch gain,
    or (comp) sqrt(gp^2 + gc^2 Ec/Ev), which keeps the excitation energy with the innovation removed
    (Ev, Ec: energies of the decoded adaptive and fixed excitation). Other subframes are left alone.
    """
    sys.path.insert(0, str(ROOT/'examples/dec03/fcb'))
    sys.path.insert(0, str(ROOT/'examples/dec03/gain-bytes'))
    import fcb_dump as F
    from gain_solve import Q6
    unknown = unknown_fcb(f, good)
    f = f.copy()
    n_sub = n_rew = 0
    for _ in range(passes):
        R = F.dump(f, good)
        bits = np.unpackbits(f, axis=1)
        for rec in R:
            i, pos, nb = int(rec['frame']), int(rec['pos']), int(rec['nbits'])
            if not unknown[i, pos:pos+nb].any():
                continue
            m = int(f[i, 0])
            fam = 'G' if 0x50 <= m <= 0x53 or 0x98 <= m <= 0x9b else 'V' if 0x58 <= m <= 0x5b else None
            if fam is None:
                continue
            n_sub += 1
            gp, gc = float(rec['gp']), float(rec['gc'])
            if gp < thr:
                continue
            ev = float(np.mean(rec['v'].astype(float)**2))
            ec = float(np.mean(rec['code'].astype(float)**2))
            tgt = np.sqrt(gp**2 + gc**2*ec/ev) if (comp and ev > 1e-9) else gp
            tgt = min(tgt, float(Q6[:, 0].max()))
            ok = np.flatnonzero(np.abs(Q6[:, 0] - tgt) <= 0.08)
            idx = int(ok[np.argmin(Q6[ok, 1])]) if len(ok) else int(np.argmin(np.abs(Q6[:, 0] - tgt)))
            gpos = GPOS[fam][int(rec['i_subfr']) // 64] - 8
            bits[i, gpos:gpos+6] = (idx >> np.arange(5, -1, -1)) & 1
            n_rew += 1
        f = np.packbits(bits, axis=1)
    print(f'vc_fill thr={thr} comp={comp}: {n_rew} of {n_sub} unknown-FCB subframes rewritten', flush=True)
    return f


def band_env_err(ref, dec, fs=32000):
    """Mean absolute band-energy error (dB) in 1/3-octave bands 150-8000 Hz, 32 ms frames, active frames."""
    n = 1024
    m = min(len(ref), len(dec)) // n * n
    w = np.hanning(n)
    def bands(x):
        X = np.abs(np.fft.rfft(x[:m].reshape(-1, n)*w, axis=1))**2
        fr = np.fft.rfftfreq(n, 1/fs)
        c = 150*2**(np.arange(19)/3)
        B = np.stack([X[:, (fr >= c_/2**(1/6)) & (fr < c_*2**(1/6))].sum(1) for c_ in c if c_ < 8000], 1)
        return 10*np.log10(B + 1e-3)
    R, D = bands(ref), bands(dec)
    act = R.max(1) > R.max() - 50
    return float(np.mean(np.abs(R[act] - D[act])))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('syn')
    ap.add_argument('out')
    ap.add_argument('--joint')
    ap.add_argument('--groups', type=int, default=10**9)
    ap.add_argument('--pitch', help='pitch_solve.py output (.npy): j2 key per (group, role)')
    ap.add_argument('--gain', help='gain_solve.py output (.npy): 13-bit gain key per (group, role)')
    ap.add_argument('--gain-truth', action='store_true', help='use the true gain key column instead (oracle)')
    ap.add_argument('--policies', help='comma list to run (default all)')
    ap.add_argument('--conf-thr', type=float, default=None,
                    help='v2: accept a role when the re-ranker confidence (joint conf) is at least this, instead of v1\'s rule')
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    z = np.load(a.syn)
    plain, cipher, pcm = z['plain'][:a.groups], z['cipher'][:a.groups], z['pcm']
    keys = {}
    policies = ['base', 'oracle_lsf', 'oracle_early', 'exact']
    if a.joint:
        J = np.load(a.joint)
        for i in range(len(J['gid'])):
            acc = (J['smax'][i] > J['null_max'][i]) and all(J['ev'][i] == [J['k0'][i], J['k1'][i]]) \
                and all(J['od'][i] == [J['k0'][i], J['k1'][i]])
            if a.conf_thr is not None:
                acc = bool(J['conf'][i] >= a.conf_thr)
            keys[(int(J['gid'][i]), int(J['role'][i]))] = (int(J['k0'][i]), int(J['k1'][i]), bool(acc))
        policies[1:1] = ['solver', 'solver_all']
        G = int(J['gid'].max()) + 1
        plain, cipher = plain[:G], cipher[:G]
    pitch = {}
    if a.pitch:
        for row in np.load(a.pitch):
            pitch[(int(row[0]), int(row[1]))] = int(row[2])
        policies += ['oracle_j012', 'oracle_lsf_p'] + (['solver_p', 'solver_all_p'] if a.joint else [])
    gain = {}
    if a.gain:
        for row in np.load(a.gain):
            gain[(int(row[0]), int(row[1]))] = int(row[3] if a.gain_truth else row[2])
        policies += ['base_g'] + (['solver_all_p_g'] if a.joint and a.pitch else [])
    if a.policies:
        policies = a.policies.split(',')
    n = len(plain)*60*640
    ref = pcm[:n].astype(float)
    res = {}
    env = {}
    for p in policies:
        vc = None
        q = p
        for suf in ('_vc', '_vn'):
            if suf in q and q.rsplit(suf, 1)[1].isdigit():
                q, t_ = q.rsplit(suf, 1)
                vc = (int(t_)/100, suf == '_vc')
        q = q[:-3] if q.endswith('_fv') else q
        if q.startswith('shuffled_'):
            f, good = stream(plain, q.replace('shuffled_', 'solver_'), derange(keys), cipher, derange(pitch), derange(gain))
        elif q.startswith('rndp_'):
            # control: the solver_* policy with every role's j2 key replaced by an independent random byte
            rng = np.random.default_rng(20261203)
            rp = {k: int(rng.integers(256)) for k in sorted(pitch)}
            f, good = stream(plain, q.replace('rndp_', 'solver_'), keys, cipher, rp, gain)
        else:
            f, good = stream(plain, q, keys, cipher, pitch, gain)
        if p.endswith('_fv'):
            f = fcb_align(f, good)
        if vc is not None:
            f = vc_fill(f, good, *vc)
        write_g192(out/f'{p}.192', f, good)
        dec = decode(out/f'{p}.192', out/f'{p}.wav', 32, ROOT/'work/evs_gcc_independent/EVS_dec').astype(float)
        m = min(len(dec), len(ref))
        np.random.seed(0)
        res[p] = float(stoi(ref[:m], dec[:m], 32000, extended=True))
        env[p] = band_env_err(ref[:m], dec[:m])
        print(p, round(res[p], 4), 'env_dB', round(env[p], 2), flush=True)
    if keys:
        acc_roles = {r: np.mean([keys[k][2] for k in keys if k[1] == r]) for r in (2, 3)}
        res['accept_rate'] = acc_roles
    res['band_env_err_dB'] = env
    (out/'scores.json').write_text(json.dumps(res, indent=1, default=float))


if __name__ == '__main__':
    main()
