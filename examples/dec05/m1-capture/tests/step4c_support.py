"""Shared builders and oracles of the step-4c tests (the replay glue of ANALYSIS-SPEC 3.4, 3.5, 3.9, 6.2 and the Dec-4 dry run, 6.9).
Not a test module.

Two kinds of helper live here.

  * Test doubles and oracles for the synthetic tests: a deterministic stub solver and a stub role-0 audit (hash functions of their
    inputs, so a wrong context, a wrong byte string or a wrong candidate changes the answer), and a plain loop written from the spec
    text (3.3 merge, 3.4 order, 3.5 context table, 3.6 rule LA, 3.9 late layer, 4.2 statuses) that computes what the replay must
    produce from the raw events alone. The oracle uses nothing of merge, context, keys, taxonomy or replay; the only frozen function
    it calls is group_text_keys.units_of, which the spec names in the definition of prev_unit.
  * Disk-backed memoisation of the real solver and the real isolated audit for the development-data tests. Both are pure functions of
    their arguments (the audit is a one-item call, so the decoder starts fresh), so a memo changes nothing but speed; the memo
    namespace carries the sha256 of every pinned file the two functions run (the solver script, the audit script, the model, the TRACED
    decoder binary), so a changed pin starts a new memo. The replay glue under test always runs; only these two functions are
    memoised. M1_STEP4C_CACHE=<dir> keeps the memo between runs (default: memory only)."""
import hashlib
import os
import pickle
import random
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
M1 = HERE.parent
REPO = HERE.parents[3]
for _p in (str(M1), str(HERE), str(REPO / 'scripts')):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import step4a_support as S  # noqa: E402

D_NS = S.D_NS
S1_NS = 150 * 1000000
JL, EDO = S.JL, S.EDO

# ------------------------------------------------------------------------------------------------ the stubs

MARGIN5_CHOICES = (52.6, 5.0, 4.999999, 5.000001, 12.25, 3.5, 0.04, 100.0, 7.75)
MARGIN8_CHOICES = (20.5, 5.0, 4.5, 30.0, 2.5)


def pass_digest(tails_bytes, prev_unit):
    """The hash the stub solver derives everything from: the tails and the hint (None and an int never collide)."""
    tag = b'N' if prev_unit is None else b'P' + str(int(prev_unit)).encode()
    return hashlib.sha256(bytes(tails_bytes) + b'|' + tag).digest()


def stub_r2(tails_bytes, prev_unit, alternatives=6):
    """The solver result for these inputs: ks, five alternatives, six column margins whose minimum is margin5, margin, provenance."""
    h = pass_digest(tails_bytes, prev_unit)
    m5 = MARGIN5_CHOICES[h[16] % len(MARGIN5_CHOICES)]
    m8 = min(m5, MARGIN8_CHOICES[h[17] % len(MARGIN8_CHOICES)])
    idle = h[18] % 17 == 0
    if idle:
        cm, margin = [float('inf')] * 8, float('inf')
    else:
        cm = [m5 + 0.5 * i for i in range(6)] + [m5 + 9.0, m5 + 11.0]
        margin = m8
    alts = [{'ks': hashlib.sha256(h + bytes([j])).digest()[:16].hex(), 'margin': 0.0} for j in range(alternatives - 1)]
    return {'ks': np.frombuffer(h[:16], np.uint8).copy(), 'alternatives': alts, 'column_margin': cm, 'margin': margin,
            'provenance': 'idle' if idle else 'text'}


def stub_flag(du3_bytes, cand_bytes):
    """The role-0 flag count of one candidate on one group: one group in eight fails every candidate (no alternative can pass), the
    others fail one candidate in four."""
    if hashlib.sha256(b'doom' + bytes(du3_bytes)).digest()[0] % 8 == 0:
        return 2
    return 1 if hashlib.sha256(bytes(du3_bytes) + b'#' + bytes(cand_bytes)).digest()[0] % 4 == 0 else 0


class StubSolver:
    """solve_group stand-in that logs every call. kind is 'pass2' when the caller passed prev_unit (even None) and 'pass1' otherwise."""

    def __init__(self):
        self.calls = []

    def __call__(self, tails, model, present=None, alternatives=6, **kw):
        extra = sorted(set(kw) - {'prev_unit'})
        assert not extra, 'unexpected solver arguments %s (next_unit and friends are never used)' % extra
        tails = np.ascontiguousarray(np.asarray(tails, np.uint8))
        assert tails.shape == (3, 16)
        assert present is not None and np.asarray(present).all() and np.asarray(present).shape == (3,)
        assert alternatives == 6
        prev = kw.get('prev_unit')
        self.calls.append({'kind': 'pass2' if 'prev_unit' in kw else 'pass1', 'tails': tails.tobytes(), 'prev_unit': prev})
        return stub_r2(tails.tobytes(), prev, alternatives)


class StubAudit:
    """role0_flags stand-in that logs every call: the number of items and the candidate and unit bytes of each."""

    def __init__(self):
        self.calls = []

    def __call__(self, items, *rest):
        assert not rest, 'the stub decoder argument is None'
        self.calls.append([(np.ascontiguousarray(d, np.uint8).tobytes(), bytes(np.asarray(k, np.uint8)), tuple(bool(x) for x in p))
                           for d, k, p in items])
        return [stub_flag(np.ascontiguousarray(d, np.uint8).tobytes(), bytes(np.asarray(k, np.uint8))) for d, k, p in items]


# ------------------------------------------------------------------------------------------------ the oracle

def _units_of_plain(tails, ks):
    from group_text_keys import NUNITS, units_of
    plain = units_of(np.asarray(tails, np.uint8) ^ np.asarray(ks, np.uint8))
    return int(plain[2, NUNITS - 1])


def oracle_la(du3_bytes, tails_bytes, prev_unit):
    """Rule LA of 3.6 written from the text on the stub: dict(ks, choice, alt_choice, rescue, margin5, margin8, prov, accepted)."""
    r2 = stub_r2(tails_bytes, prev_unit)
    cands = [bytes(r2['ks'])] + [bytes.fromhex(a['ks']) for a in r2['alternatives']]
    assert len(cands) <= 6
    f0 = stub_flag(du3_bytes, cands[0])
    choice = 0 if f0 == 0 else -1
    alt = -1
    audited = [cands[0]]
    if choice == -1:
        for j in range(1, len(cands)):
            audited.append(cands[j])
            if stub_flag(du3_bytes, cands[j]) == 0:
                alt = j
                break
    m5 = np.float32(min(r2['column_margin'][:6]))
    m8 = np.float32(r2['margin'])
    prov = r2['provenance']
    accepted = bool(choice == 0 and (m5 >= np.float32(5.0) or prov == 'idle'))
    rescue = int(choice == -1 and alt >= 1 and m5 >= np.float32(5.0))
    return dict(ks=cands[0], choice=choice, alt_choice=alt, rescue=rescue, margin5=m5, margin8=m8, prov=prov, accepted=accepted,
                audited=audited, du3=bytes(du3_bytes))


def oracle_replay(events, counters, keyed, cells, s1_ns=S1_NS):
    """What the replay must produce, from the raw events {counter: {phase: [(t, site, bytes)]}} alone.

    keyed: the set of counters inside the block windows (only these are keyed; any complete_in group may give a hint).
    cells: [(spans, kd)] for covered(c). Returns dict(order, keys {c: oracle_la + prev_used + t_complete + prev_counter},
    late {c: oracle_la + prev_used}, status {c: 'S1'..'S7'}, merges {c: naive_merge})."""
    nm = {c: S.naive_merge(events[c]) for c in counters}
    tc, du_in, tails_in = {}, {}, {}
    for c, m in nm.items():
        if m['complete_in']:
            tc[c] = max(min(t for t, _s, _d in events[c][p] if t <= m['cutoff']) for p in range(3))
            du_in[c] = b''.join(m['adm'][p] for p in range(3))
            tails_in[c] = np.stack([np.frombuffer(m['adm'][p], np.uint8)[698:714] for p in range(3)]).tobytes()
    order = sorted(tc, key=lambda c: (tc[c], c))
    hint_memo = {}

    def pass1_hint(tails_bytes):
        if tails_bytes not in hint_memo:
            r1 = stub_r2(tails_bytes, None)
            hint_memo[tails_bytes] = _units_of_plain(np.frombuffer(tails_bytes, np.uint8).reshape(3, 16), r1['ks'])
        return hint_memo[tails_bytes]

    keys = {}
    for c in order:
        if c not in keyed:
            continue
        hint = None
        if c - 1 in tc and tc[c - 1] + s1_ns <= tc[c]:
            hint = pass1_hint(tails_in[c - 1])
        rec = oracle_la(du_in[c], tails_in[c], hint)
        rec.update(prev_used=hint is not None, t_complete=tc[c], prev_unit=hint)
        keys[c] = rec
    late = {}
    for c in counters:
        m = nm[c]
        if c not in keyed or not (m['complete_any'] and not m['complete_in']):
            continue
        pm = nm.get(c - 1)
        hint = None
        if pm is not None and pm['complete_any']:
            ptails = np.stack([np.frombuffer(pm['anyu'][p], np.uint8)[698:714] for p in range(3)]).tobytes()
            hint = pass1_hint(ptails)
        du = b''.join(m['anyu'][p] for p in range(3))
        tails = np.stack([np.frombuffer(m['anyu'][p], np.uint8)[698:714] for p in range(3)]).tobytes()
        rec = oracle_la(du, tails, hint)
        rec.update(prev_used=hint is not None, prev_unit=hint)
        late[c] = rec
    status = {}
    for c in counters:
        m = nm[c]
        if m['complete_in']:
            status[c] = 'S1' if keys[c]['accepted'] else 'S2'
        elif m['complete_any']:
            status[c] = 'S3' if late[c]['accepted'] else 'S4'
        elif m['held_bits']:
            status[c] = 'S5'
        else:
            status[c] = 'S6' if S.naive_covered(c, cells) else 'S7'
    return dict(order=order, keys=keys, late=late, status=status, merges=nm, tc=tc)


def window_set(windows):
    out = set()
    for w in windows:
        out.update(S.window_counters_naive(w.index))
    return out


# ------------------------------------------------------------------------------------------------ the memo of the real functions

PINNED_FILES = ('scripts/group_text_keys.py', 'scripts/group_key_audit.py', 'models/kcbs-text-keys-v1.npz',
                'work/evs_traced/EVS_dec_traced')


def _sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def memo_namespace():
    """A short digest of the pinned files the memoised functions run; a missing file gives a namespace of its own (never shared)."""
    h = hashlib.sha256()
    for rel in PINNED_FILES:
        p = REPO / rel
        h.update(rel.encode() + b'=' + (_sha256_file(p).encode() if p.is_file() else b'missing') + b';')
    return h.hexdigest()[:20]


class Memo:
    """A dict that may live on disk (pickle, written atomically by save()). Only ever read from the cache directory the developer
    named; a pickle of numpy arrays and plain Python values written by this class."""

    def __init__(self, directory):
        self.data = {}
        self.hits = self.misses = 0
        self.path = None
        if directory:
            Path(directory).mkdir(parents=True, exist_ok=True)
            self.path = Path(directory) / ('solver_audit_memo_%s.pkl' % memo_namespace())
            if self.path.is_file():
                with open(self.path, 'rb') as f:
                    self.data = pickle.load(f)

    def save(self):
        if self.path is None:
            return
        tmp = self.path.with_name(self.path.name + '.tmp')
        with open(tmp, 'wb') as f:
            pickle.dump(self.data, f, protocol=4)
        os.replace(tmp, self.path)


class MemoSolver:
    """The real solve_group behind a memo keyed by every argument that can change its answer (tails, present, alternatives, prev_unit,
    next_unit); the model is fixed by the namespace."""

    def __init__(self, memo, solve=None):
        self.memo, self._solve = memo, solve
        self.calls = 0

    def __call__(self, tails, model, present=None, alternatives=6, **kw):
        self.calls += 1
        t = np.ascontiguousarray(np.asarray(tails, np.uint8))
        pr = np.ones(3, bool) if present is None else np.asarray(present, bool)
        key = ('solve', t.tobytes(), pr.tobytes(), int(alternatives), tuple(sorted((k, kw[k]) for k in kw)))
        if key in self.memo.data:
            self.memo.hits += 1
            return self.memo.data[key]
        if self._solve is None:
            from m1lib import keys
            self._solve = keys.frozen_module().solve_group
        self.memo.misses += 1
        out = self._solve(t, model, present=pr, alternatives=alternatives, **kw)
        self.memo.data[key] = out
        return out


class MemoAudit:
    """The real isolated role-0 audit behind a memo; only one-item calls (rule LA) are memoised, any other call goes straight through."""

    def __init__(self, memo):
        self.memo = memo
        self._real = None
        self.decoder = None
        self.one_item_calls = 0

    def __call__(self, items, decoder=None):
        if self._real is None:
            from m1lib import keys
            self._real, self.decoder = keys.real_audit()
        dec = decoder if decoder is not None else self.decoder
        if len(items) != 1:
            return self._real(items, dec)
        self.one_item_calls += 1
        d, k, p = items[0]
        key = ('audit', np.ascontiguousarray(d, np.uint8).tobytes(), bytes(np.asarray(k, np.uint8)),
               np.asarray(p, bool).tobytes())
        if key in self.memo.data:
            self.memo.hits += 1
            return list(self.memo.data[key])
        self.memo.misses += 1
        out = list(self._real(items, dec))
        self.memo.data[key] = out
        return out


# ------------------------------------------------------------------------------------------------ the batch solver of check C9, cached

class CachedBatchSolver:
    """checks.c9's solver argument: the unmodified solve_and_audit run on the merged transport (replay.real_batch_solver), its keys npz
    kept under cache_dir keyed by the sha256 of the transport (counters, du, present) and the pinned files. Without cache_dir every call
    runs the batch (about 125 s for 552 groups). The cached file is the batch's own output, nothing derived."""

    def __init__(self, model, workdir, cache_dir=None):
        from m1lib import replay
        self._real = replay.real_batch_solver(model, workdir)
        self.cache_dir = Path(cache_dir) if cache_dir else None
        self.calls = 0
        self.ran = 0

    def __call__(self, counters, du, present):
        self.calls += 1
        h = hashlib.sha256()
        for a in (np.asarray(counters, np.int64), np.ascontiguousarray(du, np.uint8), np.asarray(present, bool)):
            h.update(a.tobytes())
        h.update(memo_namespace().encode())
        path = None if self.cache_dir is None else self.cache_dir / ('batch_keys_%s.npz' % h.hexdigest()[:32])
        if path is not None and path.is_file():
            with np.load(path) as z:
                return {k: z[k] for k in z.files}
        self.ran += 1
        out = self._real(counters, du, present)
        if path is not None:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            tmp = path.with_name(path.name + '.tmp.npz')
            np.savez(tmp, **out)
            os.replace(tmp, path)
        return out


# ------------------------------------------------------------------------------------------------ the skip rule of T12

def dry_run_gate(check, stems):
    """What a dry-run test does with an InputCheck for the cells in stems: ('run', '') when every input is present and equal to
    dev_inputs.json; ('skip', message) when files are missing (the message names each file and what could not be reproduced);
    ('fail', message) when a file differs or is unlisted (the run is refused, never skipped)."""
    sub = check.restricted(stems)
    if sub.mismatched or sub.unlisted:
        return 'fail', sub.describe()
    if sub.missing:
        return 'skip', sub.describe()
    return 'run', ''


def apply_gate(check, stems):
    import pytest
    kind, msg = dry_run_gate(check, stems)
    if kind == 'skip':
        pytest.skip('development input missing, T12 part not reproduced: ' + msg)
    if kind == 'fail':
        pytest.fail('Dec-4 development input differs from fixture dev_inputs.json: ' + msg)
