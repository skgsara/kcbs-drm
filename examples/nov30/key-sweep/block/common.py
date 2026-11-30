"""Shared pieces of the block family: March screening set, counter encodings, key dictionary, vectorised scoring.

The vectorised scorer `batch_stats` computes exactly the statistics of match.score (exact16, per-position byte
equality, xor-const and add-const max bins, off-diagonal byte-permutation equality) for a stack of hypotheses at
once; `check_equivalence` asserts it agrees with match.score, which remains the scorer of record: every hypothesis
reported (strongest near misses, anything flagged, all controls) is re-scored with match.score itself.
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from scipy.stats import binom

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import match  # noqa: E402

ROOT = HERE.parents[3]
OUT = ROOT / 'work/key-sweep/block'
OUT.mkdir(parents=True, exist_ok=True)
N_STATS = 16 + 16 + 16 + 240      # tests per hypothesis inside match.score
RNG = np.random.default_rng(20261130)


# ----------------------------------------------------------------------------- data
def load(capture='march16-idle'):
    z = match.load()
    names = list(z['capture_names'])
    m = (z['capture'] == names.index(capture)) & z['has_trailer'] if capture else z['has_trailer']
    if capture == 'nov27-receiver':
        m = z['capture'] == names.index(capture)
    o = np.argsort(z['counter'][m])
    return dict(counter=z['counter'][m][o].astype(np.int64), ks=z['ks'][m][o], trailer=z['trailer'][m][o],
                capture=capture)


def derangement(n, rng=None):
    rng = rng or np.random.default_rng(424242)
    while True:
        p = rng.permutation(n)
        if not np.any(p == np.arange(n)):
            return p


# ----------------------------------------------------------------------------- counter encodings
def _int_bytes(v, width, endian):
    v = np.asarray(v, np.uint64)
    sh = np.arange(width, dtype=np.uint64) * np.uint64(8)
    b = ((v[:, None] >> sh[None, :]) & np.uint64(255)).astype(np.uint8)
    return b if endian == 'le' else b[:, ::-1]


def _ascii(strings, width, align='left', pad=b'\0'):
    out = np.frombuffer(pad * width, np.uint8)[None].repeat(len(strings), 0).copy()
    for i, s in enumerate(strings):
        s = s[-width:] if align == 'right' else s[:width]
        if align == 'right':
            out[i, width - len(s):] = np.frombuffer(s, np.uint8)
        else:
            out[i, :len(s)] = np.frombuffer(s, np.uint8)
    return out


def block_encodings(bs):
    """name -> f(counters int64 array) -> (N, bs) uint8. Duplicates (identical bytes) are removed by dedupe_encodings."""
    E = {}
    for fill, fb in (('00', 0), ('FF', 255)):
        for off in range(0, bs - 3, 4):
            for en in ('be', 'le'):
                def f(c, off=off, en=en, fb=fb):
                    out = np.full((len(c), bs), fb, np.uint8)
                    out[:, off:off + 4] = _int_bytes(np.asarray(c) & 0xFFFFFFFF, 4, en)
                    return out
                E[f'u32{en}@{off}/{fill}'] = f
        for off in range(0, bs - 7, 8):
            for en in ('be', 'le'):
                def f(c, off=off, en=en, fb=fb):
                    out = np.full((len(c), bs), fb, np.uint8)
                    out[:, off:off + 8] = _int_bytes(c, 8, en)
                    return out
                E[f'u64{en}@{off}/{fill}'] = f
    for en in ('be', 'le'):
        E[f'u{8 * bs}{en}'] = lambda c, en=en: _int_bytes(c, min(bs, 8), en) if bs == 8 else \
            (np.concatenate([np.zeros((len(c), 8), np.uint8), _int_bytes(c, 8, 'be')], 1) if en == 'be'
             else np.concatenate([_int_bytes(c, 8, 'le'), np.zeros((len(c), 8), np.uint8)], 1))
        E[f'rep{en}'] = lambda c, en=en: np.tile(_int_bytes(np.asarray(c) & 0xFFFFFFFF, 4, en), (1, bs // 4))
    E['nonce0||u32be'] = lambda c: np.concatenate([np.zeros((len(c), bs - 4), np.uint8), _int_bytes(np.asarray(c) & 0xFFFFFFFF, 4, 'be')], 1)
    E['dec/right0'] = lambda c: _ascii([str(int(x)).encode() for x in c], bs, 'right', b'0')
    E['dec/leftnul'] = lambda c: _ascii([str(int(x)).encode() for x in c], bs, 'left', b'\0')
    E['dec/leftsp'] = lambda c: _ascii([str(int(x)).encode() for x in c], bs, 'left', b' ')
    E['hex8u/leftnul'] = lambda c: _ascii([b'%08X' % int(x) for x in c], bs, 'left', b'\0')
    E['hex8l/leftnul'] = lambda c: _ascii([b'%08x' % int(x) for x in c], bs, 'left', b'\0')
    E['hexU/right0'] = lambda c: _ascii([b'%X' % int(x) for x in c], bs, 'right', b'0')
    return dedupe_encodings(E)


def dedupe_encodings(E, probe=None):
    probe = np.array([25463783, 25464737, 43712345, 1, 0xFFFFFFF0, 3, 255, 65536 + 7], np.int64) if probe is None else probe
    seen, out = {}, {}
    for k, f in E.items():
        sig = f(probe).tobytes()
        if sig in seen:
            continue
        seen[sig] = k
        out[k] = f
    return out


def message_encodings():
    """Counter encodings for hashing (variable length messages): name -> f(c int) -> bytes."""
    M = {}
    for w in (3, 4, 8, 16):
        for en in ('big', 'little'):
            M[f'u{8 * w}{en[0]}e'] = lambda c, w=w, en=en: int(c).to_bytes(w, en)
    M['dec'] = lambda c: str(int(c)).encode()
    for w in (8, 10, 12, 16):
        M[f'dec0{w}'] = lambda c, w=w: b'%0*d' % (w, int(c))
    M['hex8l'] = lambda c: b'%08x' % int(c)
    M['hex8u'] = lambda c: b'%08X' % int(c)
    M['hexl'] = lambda c: b'%x' % int(c)
    M['dec\\n'] = lambda c: str(int(c)).encode() + b'\n'
    M['dec\\0'] = lambda c: str(int(c)).encode() + b'\0'
    M['utf16le-dec'] = lambda c: str(int(c)).encode('utf-16-le')
    M['rep4be'] = lambda c: int(c).to_bytes(4, 'big') * 4
    M['rep4le'] = lambda c: int(c).to_bytes(4, 'little') * 4
    for d, name in ((-1, 'c-1'), (1, 'c+1')):
        M[f'u32be({name})'] = lambda c, d=d: int(c + d).to_bytes(4, 'big')
        M[f'u32le({name})'] = lambda c, d=d: int(c + d).to_bytes(4, 'little')
        M[f'dec({name})'] = lambda c, d=d: str(int(c + d)).encode()
    M['u32be(3c)'] = lambda c: int(3 * c).to_bytes(4, 'big')
    M['u32le(3c)'] = lambda c: int(3 * c).to_bytes(4, 'little')
    M['u32be(44c)'] = lambda c: int(44 * c).to_bytes(4, 'big')
    blk = block_encodings(16)
    for k in ('u32be@0/00', 'u32le@0/00', 'u32be@12/00', 'u32le@12/00', 'u32be@0/FF', 'u32be@12/FF', 'u32le@0/FF', 'u32le@12/FF'):
        M[f'blk16:{k}'] = lambda c, k=k: blk[k](np.array([c]))[0].tobytes()
    # dedupe
    seen, out = set(), {}
    for k, f in M.items():
        sig = b'|'.join(f(c) for c in (25463783, 43712345, 7))
        if sig not in seen:
            seen.add(sig)
            out[k] = f
    return out


# ----------------------------------------------------------------------------- key dictionary
ASCII_SEEDS = ['KCBS', 'KCBS2', 'KCBS-2', 'A00002', 'DPRK', 'Korea', 'Pyongyang', 'Juche', 'DRM', 'drm', 'password',
               '12345678', '0123456789ABCDEF', '3205', '6140', '3250', '6100',
               '19120415', '19420216', '19480909', '19451010', '20260101']
KOREAN = ['조선중앙방송', '조선중앙제2라지오방송']


def seeds():
    s = {f'"{a}"': a.encode() for a in ASCII_SEEDS}
    for k in KOREAN:
        for enc in ('utf-8', 'utf-16-le', 'utf-16-be'):
            s[f'"{k}"/{enc}'] = k.encode(enc)
    # extras: BCD dates and frequencies as 16-bit integers
    for d in ('19120415', '19420216', '19480909', '19451010', '20260101'):
        s[f'bcd{d}'] = bytes.fromhex(d)
    for f in (3205, 6140, 3250, 6100):
        s[f'u16be({f})'] = f.to_bytes(2, 'big')
    return s


def _tile(b, L):
    return (b * (L // len(b) + 1))[:L]


def dictionary_keys(L):
    """name -> key bytes of length L: fixed patterns plus every seed zero-padded/truncated, repeated, MD5- and SHA-256-derived."""
    out = {'zero': bytes(L), 'ff': b'\xff' * L, 'asc': bytes(range(L)), 'desc': bytes(range(L))[::-1],
           '000102..0F-tiled': _tile(bytes(range(16)), L), '0F..00-tiled': _tile(bytes(range(16))[::-1], L)}
    for name, s in seeds().items():
        out[f'{name}/zpad'] = (s + bytes(L))[:L]
        out[f'{name}/rep'] = _tile(s, L)
        out[f'{name}/md5'] = _tile(hashlib.md5(s).digest(), L)
        out[f'{name}/sha256'] = _tile(hashlib.sha256(s).digest(), L)
    seen, ded = set(), {}
    for k, v in out.items():
        if v not in seen:
            seen.add(v)
            ded[k] = v
    return ded


def raw_keys(lo, hi):
    return {f'{n}/raw': s for n, s in seeds().items() if lo <= len(s) <= hi}


def plaintext_constants(bs):
    """Constant plaintexts for key = f(counter): patterns and every seed zero-padded to bs."""
    out = {'zero': bytes(bs), 'ff': b'\xff' * bs, 'asc': bytes(range(bs)), 'desc': bytes(range(bs))[::-1]}
    for name, s in seeds().items():
        out[f'{name}/zpad'] = (s + bytes(bs))[:bs]
    seen, ded = set(), {}
    for k, v in out.items():
        if v not in seen:
            seen.add(v)
            ded[k] = v
    return ded


# ----------------------------------------------------------------------------- vectorised scoring
class Scorer:
    """Batch replica of match.score against one truth matrix (N, 16)."""

    def __init__(self, true):
        self.T = np.ascontiguousarray(true, np.uint8)
        self.n = len(true)
        c = np.arange(self.n + 2)
        self.sf = binom.sf(c - 1, self.n, 1 / 256)          # P(count >= c)
        self.sf256 = np.minimum(1.0, 256 * self.sf)

    def stats(self, P):
        P = np.ascontiguousarray(P, np.uint8)
        H, N, _ = P.shape
        T = self.T
        eq = P == T[None]
        exact = eq.all(2).sum(1)
        be = eq.sum(1)                                     # (H, 16)
        base = ((np.arange(H)[:, None, None] * 16 + np.arange(16)[None, None, :]) * 256)
        xc = np.bincount((base + (P ^ T[None])).ravel(), minlength=H * 4096).reshape(H, 16, 256).max(2)
        ac = np.bincount((base + (T[None] - P)).ravel(), minlength=H * 4096).reshape(H, 16, 256).max(2)
        perm = np.empty((H, 16, 16), np.int64)
        for j in range(16):
            perm[:, :, j] = (P == T[None, :, j:j + 1]).sum(1)
        idx = np.arange(16)
        perm[:, idx, idx] = 0
        m_eq = np.maximum(be.max(1), perm.reshape(H, -1).max(1))
        m_c = np.maximum(xc.max(1), ac.max(1))
        p_eq = self.sf[m_eq]
        p_c = self.sf256[m_c]
        p_raw = np.minimum(p_eq, p_c)
        which = np.where(p_eq <= p_c, 0, 1)
        return dict(exact16=exact, p_raw=p_raw, byte_equal_total=be.sum(1), max_eq=m_eq, max_const=m_c, which=which)


def check_equivalence(scorer, P, family_size=1):
    """Assert the vectorised stats agree with match.score on every hypothesis of P."""
    s = scorer.stats(P)
    for h in range(len(P)):
        r = match.score(P[h], scorer.T, family_size)
        assert r['exact16'] == s['exact16'][h], (r, h)
        assert r['byte_equal_total'] == s['byte_equal_total'][h]
        assert abs(np.log(max(r['strongest']['p_raw'], 1e-300)) - np.log(max(s['p_raw'][h], 1e-300))) < 1e-6, (r, s['p_raw'][h])
    return True


class Recorder:
    """Keeps per-class aggregates, the strongest hypotheses and anything with exact matches, for the true pairing
    and for the counter-derangement negative (same predictions scored against permuted truth)."""

    def __init__(self, ks, derange, top=25):
        self.true = Scorer(ks)
        self.neg = Scorer(ks[derange])
        self.top = top
        self.n = 0
        self.classes = {}
        self.best = {'true': [], 'neg': []}
        self.exact = {'true': [], 'neg': []}
        self.preds_of_best = {}

    def add(self, cls, labels, P):
        if len(labels) == 0:
            return
        P = np.asarray(P, np.uint8)
        assert P.shape == (len(labels), self.true.n, 16), P.shape
        self.n += len(labels)
        c = self.classes.setdefault(cls, dict(n=0, true_min_p=1.0, neg_min_p=1.0, true_exact_rows=0, neg_exact_rows=0,
                                              true_p_lt_1e-4=0, neg_p_lt_1e-4=0))
        c['n'] += len(labels)
        for tag, sc in (('true', self.true), ('neg', self.neg)):
            s = sc.stats(P)
            c[f'{tag}_min_p'] = float(min(c[f'{tag}_min_p'], s['p_raw'].min()))
            c[f'{tag}_exact_rows'] += int(s['exact16'].sum())
            c[f'{tag}_p_lt_1e-4'] += int((s['p_raw'] < 1e-4).sum())
            for h in np.flatnonzero(s['exact16'] > 0):
                self.exact[tag].append(dict(cls=cls, label=labels[h], exact16=int(s['exact16'][h])))
            order = np.argsort(s['p_raw'])[:self.top]
            for h in order:
                self.best[tag].append((float(s['p_raw'][h]), cls, labels[h], int(s['exact16'][h]), int(s['max_eq'][h]),
                                       int(s['max_const'][h])))
                if tag == 'true':
                    self.preds_of_best[(cls, labels[h])] = P[h].copy()
            self.best[tag].sort(key=lambda t: t[0])
            del self.best[tag][self.top:]
        keep = {(b[1], b[2]) for b in self.best['true']}
        self.preds_of_best = {k: v for k, v in self.preds_of_best.items() if k in keep}

    def summary(self, family_size):
        out = dict(hypotheses=self.n, family_size=family_size, classes=self.classes)
        for tag in ('true', 'neg'):
            out[f'{tag}_exact'] = self.exact[tag]
            best = []
            for p, cls, lab, ex, meq, mc in self.best[tag][:10]:
                best.append(dict(cls=cls, label=lab, p_raw=p, p_bonferroni=min(1.0, p * N_STATS * family_size),
                                 exact16=ex, max_equal_count=meq, max_const_bin=mc))
            out[f'{tag}_strongest'] = best
            out[f'{tag}_flagged'] = int(sum(1 for b in self.best[tag] if b[3] >= 2 or b[0] * N_STATS * family_size < 0.01)
                                        + 0)
        # re-score the strongest true hypotheses with match.score itself (scorer of record)
        rescored = []
        for p, cls, lab, *_ in self.best['true'][:5]:
            P = self.preds_of_best.get((cls, lab))
            if P is not None:
                r = match.score(P, self.true.T, family_size)
                rescored.append(dict(cls=cls, label=lab, match_score=r))
        out['true_strongest_match_score'] = rescored
        return out


def dump(obj, path):
    def conv(o):
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, (np.floating,)):
            return float(o)
        if isinstance(o, np.ndarray):
            return o.tolist()
        if isinstance(o, (bytes, bytearray)):
            return o.hex()
        raise TypeError(type(o))
    Path(path).write_text(json.dumps(obj, indent=1, default=conv))
