"""A3.1-T blind TCX20 role-1 pipeline: shared library.

Imports (read-only) the TCX20 probe API from work/a3h/tcx20/probe/tcxprobe.py.  Nothing is written
outside work/a3h2/tcx20-pipeline.  Run every script with PYTHONDONTWRITEBYTECODE=1.

Simulation of a blind receiver on syn-dev (labelled) role-1 cases
-----------------------------------------------------------------
* Each case draws a random true mask m5..m10 (uniform bytes).  "Ciphertext" byte j = plaintext XOR m_j.
  Candidate mask values v are absolute bytes; the candidate plaintext is cipher XOR v.  So candidate
  indices carry no information about the truth (ties broken by v are not truth-favouring).
* Known to the receiver (text side channel in KCBS): role 0 (all bytes) and role-1 j0..j4 (plaintext
  used as is), all clear mode bytes.  Role-1 frame bit 8 (last_core_bs, the MSB of j0) is known.
* Unknown bytes not yet hypothesised are left at mask value 0 (plaintext = cipher, i.e. wrong with
  probability 255/256).  j10 is held at mask value 0 throughout and reported as unresolved.
* The truth (m5..m9) is used only to label outcomes.
"""
import hashlib, json, sys, time
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
ROOT = STUDY.parents[2]
RESULTS = STUDY/'results'
STREAMS = ROOT/'work/phase1/streams'
PROBE_DIR = ROOT/'work/a3h/tcx20/probe'
sys.dont_write_bytecode = True
sys.path.insert(0, str(PROBE_DIR))
from tcxprobe import TcxPool, is_tcx20, canonical, determined, smooth3, cosine  # noqa: E402

NC = 320                    # lines scored (as in work/a3h/tcx20)
VAL_CTXHM = 9               # index of ctx_hm_flag in rec['vals']
POOLS = {'nov27-programme': 'eval', 'wangjaesan-02-seashore': 'eval', 'librosa-vibeace': 'eval',
         'librosa-brahms': 'eval', 'librosa-fishin': 'eval', 'wjs-01-happy-country': 'prior',
         'wjs-04-merry-laughter': 'prior', 'wjs-07-wellside': 'prior', 'wjs-10-return-voyage': 'prior',
         'wjs-13-cuckoos': 'prior'}
# Split by SOURCE (album-level): calibration = the Wangjaesan album tracks; evaluation = the rest.
SPLIT = {'cal': ['wjs-01-happy-country', 'wjs-04-merry-laughter', 'wjs-07-wellside', 'wjs-10-return-voyage',
                 'wjs-13-cuckoos', 'wangjaesan-02-seashore'],
         'eval': ['nov27-programme', 'librosa-vibeace', 'librosa-brahms', 'librosa-fishin']}
BASE_MIN = dict(n_tcx=4, n_sc=2, n_self=1)   # base pool (blind); K is chosen on calibration (K >= 4)


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def jdump(obj, path):
    def d(o):
        if isinstance(o, np.integer):
            return int(o)
        if isinstance(o, np.floating):
            return float(o)
        if isinstance(o, np.ndarray):
            return o.tolist()
        if isinstance(o, (set, tuple)):
            return list(o)
        return str(o)
    Path(path).write_text(json.dumps(obj, indent=1, default=d))


# --------------------------------------------------------------------------------------------
# cases
# --------------------------------------------------------------------------------------------

def load_source(name):
    p = STREAMS/POOLS[name]/(name + '.npz')
    fr = np.load(p)['frames'].astype(np.uint8)
    return fr[:len(fr)//60*60].reshape(-1, 60, 33), p


def build_cases(tp, names):
    """All role-1 cases of the given sources with blind structure fields.  Returns list of dicts, inputs."""
    cases, inputs = [], {}
    for name in names:
        G, p = load_source(name)
        inputs[str(p.relative_to(ROOT))] = sha256(p)
        R = tp.light(G, compact=NC)                     # true plaintext decode; used for ROLE 0 only
        for g in range(len(G)):
            grp = G[g]
            r0, r1 = grp[0::4], grp[1::4]
            R0 = R[g][0::4]
            r1_tcx = is_tcx20(r1)
            r1_nt = r1_tcx & ((r1[:, 1] >> 7) == 1)                       # bit 8 = MSB of j0 (text-known)
            r0_ok = is_tcx20(r0) & ((r0[:, 1] >> 7) == 1) & (R0['kind'] == 1)   # role 0 fully known
            sc = np.where(r1_nt & r0_ok)[0]
            selfp = np.where(r1_nt[:-1] & r1_nt[1:])[0]
            cases.append(dict(src=name, g=g, grp=grp, n_tcx=int(r1_tcx.sum()), n_sc=int(len(sc)),
                              n_self=int(len(selfp)), tcx_cyc=np.where(r1_tcx)[0], sc=sc, selfp=selfp,
                              ref=np.abs(R0['x'][sc].astype(np.float64)),
                              mixed=bool(0 < r1_tcx.sum() < 15)))
    return cases, inputs


def in_base(c):
    return c['n_tcx'] >= BASE_MIN['n_tcx'] and c['n_sc'] >= BASE_MIN['n_sc'] and c['n_self'] >= BASE_MIN['n_self']


# --------------------------------------------------------------------------------------------
# scores
# --------------------------------------------------------------------------------------------

def det_score(rc, ref, j):
    """The det score of work/a3h/tcx20/scripts/l2_test.py (role 1): mean over scored frames of
    cos(smooth3(|x|*D), smooth3(|ref|*D)), D = lines determined by bytes <= j (level j+1);
    a candidate whose decode hits a BER forced by bytes <= j gets -2.  rc: (n, S) compact records."""
    lvl = j + 1
    x = np.abs(rc['x'].astype(np.float64))
    D = determined(rc, lvl)
    known_mask = (1 << lvl) - 1
    forced = (rc['kind'] != 1) & (((rc['ber_prm'] != 0) & (rc['ac_ber_code'] == 0)) |
                                  ((rc['ac_ber_code'] > 0) & ((rc['ac_ber_dep'].astype(int) & ~known_mask & 0x7FF) == 0)))
    valid = ~forced.any(1)
    s = cosine(smooth3(x*D), smooth3(ref[None]*D)).mean(1)
    return np.where(valid, s, -2.0)


def cross_score(xa, D, ref):
    """xa, D: (n, S, NC) |x| and level-10 determined mask on the scored frames; ref (S, NC)."""
    return cosine(smooth3(xa*D), smooth3(ref[None]*D)).mean(1)


def self_score(xa, D, pairs):
    """pairs: list of (i, i2) indices into the used-frame axis; M = D_i & D_i2."""
    out = []
    for i, i2 in pairs:
        M = D[:, i] & D[:, i2]
        out.append(cosine(smooth3(xa[:, i]*M), smooth3(xa[:, i2]*M)))
    return np.mean(out, 0)


# --------------------------------------------------------------------------------------------
# per-case pipeline
# --------------------------------------------------------------------------------------------

class CaseRun:
    """Blind pipeline state for one role-1 case.  `ref` may be overridden (null-reference control)."""

    def __init__(self, tp, case, seed, ref=None):
        self.tp, self.c = tp, case
        self.rng = np.random.default_rng(seed)
        self.m = self.rng.integers(0, 256, 11).astype(np.uint8)       # true mask; only m[5:] used
        r1 = case['grp'][1::4]
        cf = r1.copy()
        for j in range(5, 11):
            cf[:, 1 + 3*j] ^= self.m[j]                                # simulated ciphertext of role 1
        self.cf = cf                                                   # (15, 33); j0..j4 plaintext (known)
        self.ref = case['ref'] if ref is None else ref
        self.sc = case['sc']
        # used frames for final scoring: scored cycles plus self-pair cycles
        used = sorted(set(case['sc'].tolist()) | set(case['selfp'].tolist()) | set((case['selfp'] + 1).tolist()))
        self.used = np.array(used, int)
        pos = {c: i for i, c in enumerate(used)}
        self.sc_idx = np.array([pos[c] for c in case['sc']], int)
        self.self_pairs = [(pos[c], pos[c + 1]) for c in case['selfp']]
        # gate frames: every TCX20 frame of role 1, frames without ctx-HM first (order only affects speed)
        tc = case['tcx_cyc']
        hdr = tp.light(cf[tc], compact=1)
        hm = hdr['vals'][:, VAL_CTXHM] != 0                           # ctx-HM flag lies in known bytes (j2)
        self.gate_cyc = tc[np.argsort(hm, kind='stable')]
        self.n_hm = int(hm.sum())
        self.exp_cache = {}
        self.enum_cache = {}
        self.decodes = 0

    # ---- frames ----
    def frames(self, cyc, vals):
        """vals: dict j -> mask value (scalar) for j in 5..10; others stay at mask 0."""
        f = self.cf[cyc].copy()
        for j, v in vals.items():
            f[:, 1 + 3*j] ^= np.uint8(v)
        return f

    @property
    def truth(self):
        return tuple(int(v) for v in self.m[5:10])

    # ---- beam ----
    def expand(self, prefix, j):
        key = (prefix, j)
        if key in self.exp_cache:
            return self.exp_cache[key]
        base = self.frames(self.sc, {5 + i: v for i, v in enumerate(prefix)})
        S = len(base)
        X = np.repeat(base[None], 256, 0)
        X[:, :, 1 + 3*j] ^= np.arange(256, dtype=np.uint8)[:, None]
        rc = self.tp.light(X.reshape(-1, 33), compact=NC).reshape(256, S)
        self.decodes += 256*S
        s = det_score(rc, self.ref, j)
        self.exp_cache[key] = s
        return s

    def beam(self, k):
        beams = [()]
        steps = []
        for j in (5, 6, 7):
            cand = []
            for p in beams:
                s = self.expand(p, j)
                for v in np.argsort(-s, kind='stable')[:k]:
                    cand.append((float(s[v]), p + (int(v),)))
            cand.sort(key=lambda t: -t[0])                             # stable: ties keep beam/value order
            beams = [p for _, p in cand[:k]]
            steps.append(beams)
        return beams, steps

    # ---- exhaustive (j8, j9) under the strict gate ----
    def enumerate(self, prefix):
        if prefix in self.enum_cache:
            return self.enum_cache[prefix]
        alive = np.arange(65536)
        base = self.frames(self.gate_cyc, {5 + i: v for i, v in enumerate(prefix)})
        for k in range(len(base)):
            fr = np.broadcast_to(base[k], (len(alive), 33)).copy()
            fr[:, 1 + 24] ^= (alive >> 8).astype(np.uint8)
            fr[:, 1 + 27] ^= (alive & 255).astype(np.uint8)
            rec = self.tp.light(fr, compact=1)
            self.decodes += len(alive)
            alive = alive[canonical(rec, fr)['ok']]
            if not len(alive):
                break
        self.enum_cache[prefix] = alive
        return alive

    def decode_used(self, cands):
        """cands (n, 5) mask values v5..v9 -> |x| (n, U, NC) float and D10 (n, U, NC) on used frames."""
        n, U = len(cands), len(self.used)
        if n == 0:
            return np.zeros((0, U, NC)), np.zeros((0, U, NC), bool)
        X = np.repeat(self.cf[self.used][None], n, 0)
        for i, j in enumerate(range(5, 10)):
            X[:, :, 1 + 3*j] ^= cands[:, i, None].astype(np.uint8)
        rc = self.tp.light(X.reshape(-1, 33), compact=NC).reshape(n, U)
        self.decodes += n*U
        return np.abs(rc['x'].astype(np.float64)), determined(rc, 10)

    def truth_gate(self):
        f = self.frames(self.gate_cyc, {j: self.m[j] for j in range(5, 10)})
        rec = self.tp.light(f, compact=1)
        ok = canonical(rec, f)['ok']
        return bool(ok.all()), int((~ok).sum())

    def null(self, n=400):
        """Random-key null of the cross-role score: random v5..v9 (j10 at mask 0)."""
        V = self.rng.integers(0, 256, (n, 5))
        xa, D = self.decode_used(V)
        X = cross_score(xa[:, self.sc_idx], D[:, self.sc_idx], self.ref)
        return float(X.mean()), float(X.std(ddof=1)), X

    # ---- pools ----
    def pool(self, prefixes):
        """Survivors of all prefixes: (n, 5) candidates."""
        rows = []
        for p in prefixes:
            a = self.enumerate(p)
            if len(a):
                r = np.zeros((len(a), 5), int)
                r[:, :3] = p
                r[:, 3] = a >> 8
                r[:, 4] = a & 255
                rows.append(r)
        return np.concatenate(rows) if rows else np.zeros((0, 5), int)

    def classes(self, cands):
        """Group candidates into evidence classes (identical |x|*D10 and D10 on all used frames) and score."""
        if not len(cands):
            return []
        xa, D = self.decode_used(cands)
        Xs = cross_score(xa[:, self.sc_idx], D[:, self.sc_idx], self.ref)
        Ss = self_score(xa, D, self.self_pairs) if self.self_pairs else np.full(len(cands), np.nan)
        keys = {}
        q = (xa*D).astype(np.int16)
        for i in range(len(cands)):
            kk = q[i].tobytes() + np.packbits(D[i]).tobytes()
            keys.setdefault(kk, []).append(i)
        t = self.truth
        out = []
        for idx in keys.values():
            mem = cands[idx]
            v58 = sorted(set(tuple(int(u) for u in r[:4]) for r in mem))
            j9 = sorted(set(int(r[4]) for r in mem))
            out.append(dict(X=float(Xs[idx[0]]), S=float(Ss[idx[0]]), n=len(idx),
                            has_truth=any(tuple(int(u) for u in r) == t for r in mem),
                            v58=v58, j9=j9, prefixes=sorted(set(tuple(int(u) for u in r[:3]) for r in mem)),
                            members=[[int(u) for u in r] for r in mem[:64]]))
        return out


def select(classes, mu0, sd0):
    """Selection (no thresholds): the classes with the largest cross-role X (exact ties merged into one
    selection; only bits constant across the merged set are committed); rule (a) = same-role S ranks a
    selected class strictly above every other class.  Returns a dict with everything the frozen rule needs."""
    if not classes:
        return dict(status='empty', n_classes=0)
    X = np.array([c['X'] for c in classes])
    S = np.array([c['S'] for c in classes])
    xt = X.max()
    T = np.abs(X - xt) <= 1e-12
    selc = [classes[i] for i in np.where(T)[0]]
    if np.isnan(S[T]).all():
        agree = False
    else:
        agree = bool((~T).sum() == 0 or np.nanmax(S[T]) > np.nanmax(S[~T]))
    order = np.argsort(-X, kind='stable')
    t_idx = [i for i, c in enumerate(classes) if c['has_truth']]
    truth_rank_X = int(np.where(order == t_idx[0])[0][0]) + 1 if t_idx else None
    truth_rank_S = (int((S > S[t_idx[0]]).sum()) + 1) if t_idx and not np.isnan(S[t_idx[0]]) else None
    v58 = sorted(set(tuple(v) for c in selc for v in c['v58']))
    j9 = sorted(set(v for c in selc for v in c['j9']))
    varying = 0
    for v in j9:
        varying |= v ^ j9[0]
    Xo = X[~T]
    return dict(status='ok', n_classes=len(classes), n_cands=int(sum(c['n'] for c in classes)), n_tied=int(T.sum()),
                X=float(xt), S=float(np.nanmax(S[T])) if not np.isnan(S[T]).all() else float('nan'),
                z=(float(xt) - mu0)/sd0 if sd0 > 0 else float('nan'), agree=agree,
                X2=float(Xo.max()) if len(Xo) else None,
                correct=any(c['has_truth'] for c in selc), v58=[list(v) for v in v58], j9=j9,
                j9_unresolved_bits=int(bin(varying).count('1')), j9_unresolved_mask=int(varying),
                v58_unique=len(v58) == 1, class_size=int(sum(c['n'] for c in selc)),
                sel_prefixes=sorted(set(tuple(p) for c in selc for p in c['prefixes'])),
                truth_in_pool=bool(t_idx), truth_rank_X=truth_rank_X, truth_rank_S=truth_rank_S)


def slim(classes):
    """Class list as stored in the records (members dropped)."""
    return [dict(X=c['X'], S=c['S'], n=c['n'], has_truth=c['has_truth'], v58=c['v58'], j9=c['j9'],
                 prefixes=c['prefixes']) for c in classes]


def frozen_decision(s, zstar):
    """The decision rule: accept iff a unique argmax-X class exists, same-role S agrees, and z >= zstar."""
    if s['status'] != 'ok':
        return 'abstain'
    return 'accept' if (s['agree'] and s['z'] >= zstar) else 'abstain'
