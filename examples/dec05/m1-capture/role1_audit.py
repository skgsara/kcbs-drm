#!/usr/bin/env python3
"""ROLE1 audit: truth for role-1 key bytes 12-15 of the KCBS-2 text key (ROLE1-TRUTH-SPEC.md, stage 2).

    work/venv311/bin/python examples/dec05/m1-capture/role1_audit.py --session-manifest SESSION-MANIFEST
        --out-root OUTROOT --out ROLE1OUT [--rf-gate as_built|gated [--conformance-test ID --conformance-sha SHA]]
        [--jobs 1|2]
    work/venv311/bin/python examples/dec05/m1-capture/role1_audit.py --selftest FIXTUREDIR

The audit re-assembles the text records of the keyed 16-byte tails of live-accepted groups and checks the record
CRC-16 (3.2 to 3.7), runs the planted-error control (4.1), the Tier C codec gate (4.3) and the role-0 transform codec
gate (4.5), and writes role1_truth_<kHz>.json, status_<kHz>.csv, role1_report_<kHz>.txt, role1_manifest.json and
runtime.json (3.8, 3.13). Exit code 0: the audit ran for every frequency (a frequency that is not measured is a normal
result); 2: a refusal before any frequency ran (role1_refusal.json holds the reasons); 3: an internal error.

The spec fixes every number and every sentence; this file chooses nothing the spec fixes. The pinned modules
(scripts/group_text_keys.py, scripts/group_key_audit.py) are imported lazily AFTER the pin check, so importing this
file has no side effects and needs neither the model nor the decoder.
"""
import argparse
import binascii
import csv
import hashlib
import io
import json
import math
import os
import platform
import sys
import time
from functools import lru_cache
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]

SPEC_NAME = 'ROLE1-TRUTH-SPEC.md'

# ----------------------------------------------------------------------------------------------------------------
# constants (spec section 8 and 3.12)
# ----------------------------------------------------------------------------------------------------------------
FILL = bytes([0xBB]) * 16
M8_MIN = 5.0
PLAUS = -10.0
NEAR_FILL_MIN, NEAR_FILL_MAX = 12, 15
MAX_L = 92
GRAMMAR_MIN_CRC_OK = 30
GRAMMAR_SHARE_MIN = 0.9
INVARIANCE_RATIO_MAX = 1.1
TIER_BOUNDED_N, TIER_PARTIAL_N, COVERAGE_MIN = 299, 59, 0.8
PLANTED_N, PLANTED_MIN, PLANTED_SPACING_GT, PLANTED_SEED = 60, 30, 4, 20261205
SHUFFLE_SEED = 20261205
RR_HG_MAX = 0.02
TIERC_ACELP_FLAGS, TIERC_TCX20_FLAGS, TIERC_TESTED_WORDS = 2, 1, 3
TIERC_WITHDRAW_N, TIERC_WITHDRAW_RATE = 100, 0.02
MODEL_SHA256 = 'a8bce147e6e51d7f3a2000868b2d01f0604cea92efeb19e109d4f4f1d28f8321'

# The report.json constants (ANALYSIS-SPEC 6.2; ROLE1-TRUTH-SPEC 3.1). The group clock (ANALYSIS-SPEC 1.4) is
# T(c) = T_REF_MS + (c - C_REF) * 1200 ms.
EXPECTED_CONSTANTS = {
    'T_REF_MS': 1795934381232, 'C_REF': 44000000, 'W_MS': 300000, 'D_MS': 4000, 'LAMBDA_MS': 0,
    'ACCEPT_MARGIN': 5.0,
}
GROUP_MS = 1200

# Section 3.12: the six hard pins of ANALYSIS-SPEC 6.5 and, for this audit alone, the traced decoder.
HARD_PINS = {
    'scripts/group_text_keys.py': '104c501358cec749abf3ff2b2a585662363a4648915e9846360def97146e7b6e',
    'scripts/group_key_audit.py': '595ec3b2c2965a975f1bb3e0a1ea10c1504ab3dd9dcdb22672aafd328918c2f6',
    'models/kcbs-text-keys-v1.npz': MODEL_SHA256,
    'scripts/group_store.py': '43d2658100adfe4e7a715f9b4253d497ffea2796f53cf16fd9625aa6f8dade55',
    'scripts/keyed_listen.py': '6572edd3eabed863379211e28a82b24bf550a7f40e6efd6e665360a22e60d6a7',
    'examples/dec05/m1-capture/mode_mix.py': '74d2c14ec72fcea1abd5f0d52adccfdbd989a8c6b7535cddd91a103240d522f3',
}
TRACED_PATH = 'work/evs_traced/EVS_dec_traced'
TRACED_SHA256 = '7d3027dbee47b36ac668b0adadbdf449086929be3055db3a0461df1b06f834ce'
# The receiver_m8.py row of the pin table is added by the pin script at the freeze commit (3.12); until it is there
# --rf-gate gated is refused.
RECEIVER_M8_PATH = 'examples/dec05/m1-capture/receiver_m8.py'
RECEIVER_M8_SHA256 = '2718b57387e9e35a81605e5bfac1ad142b558fee3b305b935ce3f01fa0cee6f5'

# Section 3.12 and ANALYSIS-SPEC 6.3 / 6.10: the pinned interpreter.
PINNED_INTERPRETER = {'python_major_minor': (3, 11), 'numpy': '1.26.4', 'scipy': '1.13.1'}

PARAMS = {
    'M8_MIN': M8_MIN,
    'PLAUS': PLAUS,
    'coverage_min': COVERAGE_MIN,
    'grammar_min_crc_ok': GRAMMAR_MIN_CRC_OK,
    'grammar_share_min': GRAMMAR_SHARE_MIN,
    'invariance_ratio_max': INVARIANCE_RATIO_MAX,
    'model_sha256': MODEL_SHA256,
    'near_fill_max': NEAR_FILL_MAX,
    'near_fill_min': NEAR_FILL_MIN,
    'planted_min': PLANTED_MIN,
    'planted_n': PLANTED_N,
    'planted_seed': PLANTED_SEED,
    'planted_spacing_gt': PLANTED_SPACING_GT,
    'rr_hg_max': RR_HG_MAX,
    'shuffle_seed': SHUFFLE_SEED,
    'tier_bounded_n_crc': TIER_BOUNDED_N,
    'tier_partial_n_crc': TIER_PARTIAL_N,
    'tierc_acelp_flags': TIERC_ACELP_FLAGS,
    'tierc_tcx20_flags': TIERC_TCX20_FLAGS,
    'tierc_tested_words': TIERC_TESTED_WORDS,
    'tierc_withdraw_n': TIERC_WITHDRAW_N,
    'tierc_withdraw_rate': TIERC_WITHDRAW_RATE,
}

STATUSES = ('V', 'D', 'W', 'U', 'Uc', 'NF', 'N')
AUDITED_STATUSES = ('V', 'W', 'Uc', 'U', 'NF', 'D')
FAIL_CONS = ('W', 'U', 'Uc', 'NF')
FAIL_ADJ = ('W', 'U', 'NF')
STRATA = ('M8HI', 'M8LO')

STATUS_COLUMNS = (
    'counter', 'stratum', 'margin8', 'status', 'cluster', 'repair_col', 'repair_bytes', 'repair_gain',
    'crc_valid_repairs', 'r1_acelp_words', 'r1_tcx20_words', 'r1_hq_words', 'r2_acelp_words', 'r3_acelp_words',
    'r0_tcx20_words', 'r0_hq_words', 'other_e8_f7_words', 'span12_15',
)

W7_PREFIX = 'Feasibility on development data (not evidence for this capture): '
TEXT_KEYS_COLUMNS = 8


class Refusal(Exception):
    """A named refusal. reasons: reason ids in the order found; detail: a JSON-able dict. run_level True: the whole
    run stops (exit 2, role1_refusal.json); False: one frequency-block is NOT MEASURED (3.1)."""

    def __init__(self, reasons, detail=None, run_level=True):
        if isinstance(reasons, str):
            reasons = [reasons]
        self.reasons = list(reasons)
        self.detail = dict(detail or {})
        self.run_level = bool(run_level)
        super().__init__(','.join(self.reasons) + (' ' + json.dumps(self.detail, sort_keys=True, default=str)
                                                    if self.detail else ''))


# ----------------------------------------------------------------------------------------------------------------
# rounding, bounds (D11, section 5)
# ----------------------------------------------------------------------------------------------------------------
def pct_up(v):
    """100 x v rounded UP to two decimals: ceil(v x 10000 - 1e-9) / 100 (D11). None stays None."""
    if v is None:
        return None
    return math.ceil(float(v) * 10000 - 1e-9) / 100


def up2(v):
    """v rounded UP to two decimals (groups per text)."""
    if v is None:
        return None
    return math.ceil(float(v) * 100 - 1e-9) / 100


def ub(x, n):
    """Exact one-sided 95 % upper bound u(x, n); 1 when x >= n; None (no bound is printed) when n = 0."""
    if n <= 0:
        return None
    if x >= n:
        return 1.0
    from scipy.stats import beta
    return float(beta.ppf(0.95, x + 1, n - x))


def lb(k, n):
    """One-sided 95 % Clopper-Pearson lower bound beta.ppf(0.05, k, n - k + 1); 0 when k = 0."""
    if n <= 0:
        return None
    if k <= 0:
        return 0.0
    from scipy.stats import beta
    return float(beta.ppf(0.05, k, n - k + 1))


def val_pct(v):
    """{value, pct} of a fraction, or None."""
    if v is None:
        return None
    return {'value': float(v), 'pct': pct_up(v)}


def tier_of(n_crc, accepted):
    """6.4: integer tests (coverage >= 0.80 iff 5 n_crc >= 4 accepted); not measured below 59 and at accepted = 0."""
    if accepted <= 0 or n_crc < TIER_PARTIAL_N:
        return 'not measured'
    if n_crc >= TIER_BOUNDED_N and 5 * n_crc >= 4 * accepted:
        return 'bounded'
    return 'partial'


def sha256_bytes(b):
    return hashlib.sha256(bytes(b)).hexdigest()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def dumps_json(obj):
    """The one JSON spelling of every output: keys sorted, indent 1, ASCII only, LF, final newline, no timestamp."""
    return json.dumps(obj, sort_keys=True, indent=1, ensure_ascii=True) + '\n'


# ----------------------------------------------------------------------------------------------------------------
# pins and interpreter (3.12), lazy pinned imports
# ----------------------------------------------------------------------------------------------------------------
def current_interpreter():
    import scipy
    return {'python': platform.python_version(), 'numpy': np.__version__, 'scipy': scipy.__version__}


def interpreter_ok(interp):
    """True iff python is 3.11 (major and minor), numpy 1.26.4 and scipy 1.13.1 (3.12)."""
    try:
        major, minor = [int(x) for x in str(interp['python']).split('.')[:2]]
    except (KeyError, ValueError):
        return False
    return ((major, minor) == PINNED_INTERPRETER['python_major_minor']
            and str(interp.get('numpy')) == PINNED_INTERPRETER['numpy']
            and str(interp.get('scipy')) == PINNED_INTERPRETER['scipy'])


def pin_table(include_traced=True):
    t = dict(HARD_PINS)
    if include_traced:
        t[TRACED_PATH] = TRACED_SHA256
    return t


def check_environment(root=ROOT, hard_pins=None, traced_sha=None, interpreter=None, report_pins=()):
    """The run-level refusals of 3.12 that do not need a block: pin_mismatch (a hard-pin file differs from the table or
    from the pins of a block report), traced_decoder_changed (this audit alone), interpreter_mismatch. Returns the
    list of reason ids in that order (empty when all hold)."""
    root = Path(root)
    hard_pins = dict(HARD_PINS if hard_pins is None else hard_pins)
    traced_sha = TRACED_SHA256 if traced_sha is None else traced_sha
    reasons = []
    bad_pin = False
    for rel, want in hard_pins.items():
        p = root / rel
        got = sha256_file(p) if p.is_file() else None
        if got != want:
            bad_pin = True
    for pins in report_pins:
        hp = (pins or {}).get('hard_pins') if isinstance(pins, dict) else None
        for rel, sha in (hp or {}).items():
            if rel in hard_pins:
                p = root / rel
                got = sha256_file(p) if p.is_file() else None
                if got != sha or sha != hard_pins[rel]:
                    bad_pin = True
    if bad_pin:
        reasons.append('pin_mismatch')
    p = root / TRACED_PATH
    if not p.is_file() or sha256_file(p) != traced_sha:
        reasons.append('traced_decoder_changed')
    if not interpreter_ok(current_interpreter() if interpreter is None else interpreter):
        reasons.append('interpreter_mismatch')
    return reasons


class _Pinned:
    """The lazily imported pinned modules and the frozen model (loaded after the pin check, never at import)."""
    gtk = None
    gka = None
    model = None
    model_path = None


def pinned(root=None):
    """Import scripts/group_text_keys.py and scripts/group_key_audit.py (3.12) and load the frozen model once."""
    if _Pinned.gtk is None:
        scripts = str((Path(root) if root else ROOT) / 'scripts')
        if scripts not in sys.path:
            sys.path.insert(0, scripts)
        import group_key_audit as gka
        import group_text_keys as gtk
        _Pinned.gtk, _Pinned.gka = gtk, gka
    return _Pinned


def load_model(root=None):
    """The frozen text model models/kcbs-text-keys-v1.npz (sha256 asserted by the pin check)."""
    p = pinned(root)
    path = (Path(root) if root else ROOT) / 'models/kcbs-text-keys-v1.npz'
    if p.model is None or p.model_path != str(path):
        p.model = p.gtk.TextModel.load(path)
        p.model_path = str(path)
    return p.model


def accept_margin_of_module():
    return float(pinned().gtk.ACCEPT_MARGIN)


# ----------------------------------------------------------------------------------------------------------------
# tables of the audit input
# ----------------------------------------------------------------------------------------------------------------
class Table:
    """The accepted groups of a frequency (all measured blocks pooled, session order, counters ascending).

    counters (n,) int64; ks (n, 16) uint8; margin8 (n,) float64 (the exact widening of the float32 the replay wrote;
    +inf marks idle provenance; the development fixtures hold the batch harness float64); tails (n, 3, 16) uint8, the
    CIPHER tail du[698:714] of each phase; modes (n, 60) uint8, the mode bytes of the group; block (n,) int, the index
    of the measured block the group came from (records never span blocks, 3.1); du (n, 3, 716) uint8 and present
    (n, 3) bool when the full units are needed by the codec gates (4.3, 4.5)."""

    def __init__(self, counters, ks, margin8, tails, modes, block=None, du=None, present=None):
        self.counters = np.asarray(counters, dtype=np.int64)
        n = self.counters.shape[0]
        self.ks = np.asarray(ks, dtype=np.uint8).reshape(n, 16)
        self.margin8 = np.asarray(margin8, dtype=np.float64).reshape(n)
        self.tails = np.asarray(tails, dtype=np.uint8).reshape(n, 3, 16)
        self.modes = np.asarray(modes, dtype=np.uint8).reshape(n, 60)
        self.block = np.zeros(n, dtype=np.int64) if block is None else np.asarray(block, dtype=np.int64).reshape(n)
        self.du = None if du is None else np.asarray(du, dtype=np.uint8).reshape(n, 3, 716)
        self.present = None if present is None else np.asarray(present, dtype=bool).reshape(n, 3)

    def __len__(self):
        return int(self.counters.shape[0])

    def copy(self):
        return Table(self.counters.copy(), self.ks.copy(), self.margin8.copy(), self.tails, self.modes,
                     self.block, self.du, self.present)

    def with_ks(self, ks):
        t = Table(self.counters, ks, self.margin8, self.tails, self.modes, self.block, self.du, self.present)
        return t

    def idle(self):
        return np.isposinf(self.margin8)

    def m8hi(self):
        """accepted, non-idle, margin8 >= 5.0 tested on the float32 value (1.2)."""
        return (~self.idle()) & (self.margin8.astype(np.float32) >= np.float32(M8_MIN))

    def m8lo(self):
        return (~self.idle()) & (~self.m8hi())

    def stratum_names(self):
        out = np.full(len(self), 'M8HI', dtype=object)
        out[self.m8lo()] = 'M8LO'
        out[self.idle()] = 'I'
        return out


# ----------------------------------------------------------------------------------------------------------------
# records (3.3)
# ----------------------------------------------------------------------------------------------------------------
class Record:
    """One parsed record. start: stream index of its first block; idxs: the nb stream indices; state: crc_ok, crc_fail
    or incomplete; R: the record bytes (None when incomplete); cluster (first 16 hex digits of the id, 3.3); text: the
    SHA-256 of R[2:L+2] (crc_ok only); crc_syndrome: stored XOR computed CRC (crc_fail only)."""
    __slots__ = ('start', 'L', 'nb', 'idxs', 'state', 'R', 'cluster', 'text', 'syndrome', 'block')

    def __init__(self, start, L, nb, block):
        self.start, self.L, self.nb, self.block = start, L, nb, block
        self.idxs = list(range(start, start + nb))
        self.state = 'incomplete'
        self.R = None
        self.cluster = None
        self.text = None
        self.syndrome = None


def record_crc(R, L):
    """CRC = crc_hqx(R[:L+2], 0xFFFF) XOR 0xFFFF (3.3)."""
    return binascii.crc_hqx(bytes(R[:L + 2]), 0xFFFF) ^ 0xFFFF


def cluster_id(R):
    """First 16 hex digits of SHA-256(bytes([R[0] & 0x7F]) + R[1:12]) (3.3): bit 7 of record byte 0 is masked."""
    return hashlib.sha256(bytes([R[0] & 0x7F]) + bytes(R[1:12])).hexdigest()[:16]


def fully_inside(k, L):
    """Block k (0-based) of a record is fully inside it iff 16 (k + 1) <= L + 4 (3.3)."""
    return 16 * (k + 1) <= L + 4


def parse_records(blk, block=0):
    """Scan stream indices ascending (3.3). blk: dict stream index -> 16 bytes of ONE measured block. Returns the
    list of Record (crc_ok, crc_fail and incomplete) in ascending start order."""
    recs = []
    for s in sorted(blk):
        if blk[s] != FILL:
            continue
        nxt = blk.get(s + 1)
        if nxt is None or nxt == FILL:
            continue
        b0, b1 = nxt[0], nxt[1]
        if b0 & 0x58:
            continue
        L = ((b0 & 7) << 4) | (b1 & 0x0F)
        if not (2 <= L <= MAX_L and L % 2 == 0):
            continue
        nb = (L + 4 + 15) // 16
        rec = Record(s + 1, L, nb, block)
        if all(i in blk for i in rec.idxs):
            R = b''.join(blk[i] for i in rec.idxs)
            rec.R = R
            rec.cluster = cluster_id(R)
            crc = record_crc(R, L)
            stored = int.from_bytes(R[L + 2:L + 4], 'big')
            if stored == crc:
                rec.state = 'crc_ok'
                rec.text = hashlib.sha256(R[2:L + 2]).hexdigest()
            else:
                rec.state = 'crc_fail'
                rec.syndrome = stored ^ crc
        recs.append(rec)
    return recs


def near_fill_count(block_bytes):
    return int(sum(1 for b in block_bytes if b == 0xBB))


def is_near_fill(block_bytes):
    return NEAR_FILL_MIN <= near_fill_count(block_bytes) <= NEAR_FILL_MAX


# ----------------------------------------------------------------------------------------------------------------
# localisation (3.7), vectorised through the linearity of the CRC
# ----------------------------------------------------------------------------------------------------------------
@lru_cache(maxsize=64)
def _syndrome_tables(L):
    """T[pos][d] (uint16): the change of (computed CRC XOR stored CRC) when byte d is XORed into record byte pos.
    pos < L + 2: the message (CRC is affine: crc_hqx(M ^ E, 0xFFFF) = crc_hqx(M, 0xFFFF) ^ crc_hqx(E, 0)); pos = L + 2 and
    L + 3: the stored big-endian CRC field; pos >= L + 4: padding, no effect. Shape (L + 4, 256)."""
    T = np.zeros((L + 4, 256), dtype=np.uint16)
    for pos in range(L + 2):
        basis = []
        for j in range(8):
            msg = bytearray(L + 2)
            msg[pos] = 1 << j
            basis.append(binascii.crc_hqx(bytes(msg), 0))
        for d in range(1, 256):
            v = 0
            for j in range(8):
                if d >> j & 1:
                    v ^= basis[j]
            T[pos, d] = v
    for d in range(256):
        T[L + 2, d] = d << 8
        T[L + 3, d] = d
    return T


def localise_pair(rec, owned, tails_g, ks_g, lp_unit, lp_unit0, plaus=PLAUS):
    """Single-column repair search (3.7) of the failing record rec for one suspect group.

    owned: [(k, phase)] the blocks of the group that lie in rec (block index k in the record, phase 0..2);
    tails_g (3, 16) the cipher tails, ks_g (16,) the current key. For every column col 0..7 and every 16-bit value
    key16 != current the key with bytes (2 col, 2 col + 1) replaced is tried; L and nb stay fixed. Returns
    {n_valid, n_plausible, repairs: [(col, key16, gain, plausible)]} over the CRC-valid repairs only."""
    L = rec.L
    T = _syndrome_tables(L)
    s0 = rec.syndrome
    d = np.arange(1, 65536, dtype=np.int64)
    dlo, dhi = d & 0xFF, d >> 8
    tails_u = (tails_g[:, 0::2].astype(np.int64) | (tails_g[:, 1::2].astype(np.int64) << 8))     # (3, 8)
    repairs = []
    for col in range(8):
        delta = np.zeros(65535, dtype=np.uint16)
        for k, _p in owned:
            p0 = 16 * k + 2 * col
            if p0 < T.shape[0]:
                delta ^= T[p0][dlo]
            if p0 + 1 < T.shape[0]:
                delta ^= T[p0 + 1][dhi]
        hit = np.flatnonzero(delta == s0)
        cur = int(ks_g[2 * col]) | (int(ks_g[2 * col + 1]) << 8)
        lp = lp_unit0 if col == 0 else lp_unit
        for h in hit:
            key16 = cur ^ int(d[h])
            gain = 0.0
            for p in range(3):
                u = int(tails_u[p, col])
                gain += float(lp[u ^ key16]) - float(lp[u ^ cur])
            repairs.append((col, key16, gain, bool(gain >= plaus)))
    plausible = [r for r in repairs if r[3]]
    return {'n_valid': len(repairs), 'n_plausible': len(plausible), 'repairs': repairs}


def localise_pair_bruteforce(rec, owned_blocks, tails_g, ks_g, lp_unit, lp_unit0, plaus=PLAUS):
    """The definition of 3.7 evaluated literally (8 columns x 65535 values, one CRC per candidate, about 0.4 s per pair).
    owned_blocks: [(k, phase)] as localise_pair. Used by the tests to check the vectorised search."""
    L = rec.L
    R = bytearray(rec.R)
    tails_u = (tails_g[:, 0::2].astype(np.int64) | (tails_g[:, 1::2].astype(np.int64) << 8))
    repairs = []
    for col in range(8):
        cur = int(ks_g[2 * col]) | (int(ks_g[2 * col + 1]) << 8)
        lp = lp_unit0 if col == 0 else lp_unit
        for key16 in range(65536):
            if key16 == cur:
                continue
            Rp = bytearray(R)
            kb = (key16 & 0xFF, key16 >> 8)
            for k, p in owned_blocks:
                for j in (0, 1):
                    pos = 16 * k + 2 * col + j
                    if pos < len(Rp):
                        Rp[pos] = tails_g[p, 2 * col + j] ^ kb[j]
            if int.from_bytes(bytes(Rp[L + 2:L + 4]), 'big') != record_crc(bytes(Rp), L):
                continue
            gain = 0.0
            for p in range(3):
                u = int(tails_u[p, col])
                gain += float(lp[u ^ key16]) - float(lp[u ^ cur])
            repairs.append((col, key16, gain, bool(gain >= plaus)))
    plausible = [r for r in repairs if r[3]]
    return {'n_valid': len(repairs), 'n_plausible': len(plausible), 'repairs': repairs}


def changed_key_bytes(col, key16, cur16):
    """Key byte positions 0..15 that differ between the current key and the repair (status csv repair_bytes)."""
    out = []
    if (key16 ^ cur16) & 0xFF:
        out.append(2 * col)
    if (key16 ^ cur16) >> 8:
        out.append(2 * col + 1)
    return out


# ----------------------------------------------------------------------------------------------------------------
# the audit of a table (3.2 to 3.7)
# ----------------------------------------------------------------------------------------------------------------
class AuditResult:
    """Per-group outcome of the audit over a Table (all arrays indexed like the table)."""

    def __init__(self, table):
        n = len(table)
        self.table = table
        self.status = np.full(n, 'N', dtype=object)
        self.cluster = np.full(n, '', dtype=object)
        self.span = np.zeros(n, dtype=bool)
        self.repair = [None] * n            # (col, key16, gain, n_valid, record start) for W groups
        self.records = []                   # all Record objects, ascending start (blocks in session order)
        self.record_counts = {'crc_ok': 0, 'crc_fail': 0, 'incomplete': 0}
        self.ids = 0
        self.texts = 0
        self.near_fill = []                 # one dict per near-fill block of an NF group
        self.anomalies = []                 # [{'name', 'counters'}]
        self.pairs = 0
        self.grammar_pass = None
        self.invariance_pass = None


def _group_blocks(table):
    """dict stream index -> 16 plain bytes per measured block index, plus index maps."""
    plain = table.tails ^ table.ks[:, None, :]
    per_block = {}
    owner = {}
    for i in range(len(table)):
        c = int(table.counters[i])
        b = int(table.block[i])
        d = per_block.setdefault(b, {})
        for p in range(3):
            s = 3 * c + p
            d[s] = bytes(plain[i, p])
            owner[s] = (i, p)
    return per_block, owner


def grammar_gate(crc_ok, crc_fail):
    """3.10: passes iff crc_ok >= 30 and 10 crc_ok >= 9 parsed, parsed = crc_ok + crc_fail."""
    parsed = crc_ok + crc_fail
    return bool(crc_ok >= GRAMMAR_MIN_CRC_OK and 10 * crc_ok >= 9 * parsed), parsed


def invariance_gate(ids, texts):
    """3.11: passes iff 10 ids <= 11 texts."""
    return bool(10 * ids <= 11 * texts)


def parse_table(table):
    """Steps 2 to 4 of 3.11 up to the gates: block table, records, record counts, ids and texts. Returns
    (records, per_block_blk, owner, counts dict)."""
    per_block, owner = _group_blocks(table)
    records = []
    for b in sorted(per_block):
        records.extend(parse_records(per_block[b], b))
    counts = {'crc_ok': 0, 'crc_fail': 0, 'incomplete': 0}
    ok_ids, ok_texts = set(), set()
    for r in records:
        counts[r.state] += 1
        if r.state == 'crc_ok':
            ok_ids.add(r.cluster)
            ok_texts.add(r.text)
    counts['ids'] = len(ok_ids)
    counts['texts'] = len(ok_texts)
    return records, per_block, owner, counts


def audit_table(table, model, plaus=PLAUS, parsed=None, localise=True):
    """The status of every accepted group (3.4) with localisation and attribution (3.7).

    parsed: the output of parse_table when the caller already ran it (the gates need it first). localise=False skips
    step 5 (grammar-unverified frequencies: statuses are not published)."""
    res = AuditResult(table)
    records, per_block, owner, counts = parsed if parsed is not None else parse_table(table)
    res.records = records
    res.record_counts = {k: counts[k] for k in ('crc_ok', 'crc_fail', 'incomplete')}
    res.ids, res.texts = counts['ids'], counts['texts']
    n = len(table)
    idle = table.idle()
    blk_all = {}
    for b in per_block:
        blk_all.update(per_block[b])
    rec_by_block = {}                       # stream index -> [(record, k)]
    for r in records:
        if r.state == 'incomplete':
            continue
        for k, s in enumerate(r.idxs):
            rec_by_block.setdefault(s, []).append((r, k))
    # span12_15, V and the seed blocks
    v_cluster = {}
    seeds = {}
    for i in range(n):
        c = int(table.counters[i])
        best = None
        span = False
        for p in range(3):
            for r, k in rec_by_block.get(3 * c + p, ()):
                if fully_inside(k, r.L):
                    span = True
                    if r.state == 'crc_ok' and (best is None or r.start < best.start):
                        best = r
        res.span[i] = span
        if best is not None and not idle[i]:
            v_cluster[i] = best.cluster
    for r in records:
        if r.state != 'crc_ok':
            continue
        for k, s in enumerate(r.idxs):
            if not fully_inside(k, r.L):
                continue
            b = blk_all[s]
            if len(set(b)) >= 8 and b != FILL:
                cur = seeds.get(b)
                cand = (s, r.start)
                if cur is None or cand < cur[0]:
                    seeds[b] = (cand, r.cluster)
    status = res.status
    for i in range(n):
        if idle[i]:
            status[i] = 'I'
        elif i in v_cluster:
            status[i] = 'V'
            res.cluster[i] = v_cluster[i]
    def seed_hit(c):
        for p in range(3):
            s = 3 * c + p
            sd = seeds.get(blk_all[s])
            if sd is not None and sd[0][0] != s:
                return sd
        return None

    if not localise:
        # grammar-unverified (3.10): statuses I and V as above; the failure steps (W, Uc, U, NF) are not evaluated, so
        # every other group is D (steps 7 of 3.4) or N (step 8).
        for i in range(n):
            if status[i] in ('I', 'V'):
                continue
            hit = seed_hit(int(table.counters[i]))
            if hit is not None:
                status[i] = 'D'
                res.cluster[i] = hit[1]
        return res
    # suspects and localisation
    lp_unit, lp_unit0 = model.lp_unit, model.lp_unit0
    fail_records = [r for r in records if r.state == 'crc_fail']
    suspects = {}                           # record.start -> [(group index, [(k, phase)])]
    for r in fail_records:
        own = {}
        for k, s in enumerate(r.idxs):
            i, p = owner[s]
            own.setdefault(i, []).append((k, p))
        suspects[r.start] = [(i, blocks) for i, blocks in sorted(own.items())
                             if status[i] != 'I' and status[i] != 'V']
    w_in_record = {}                        # record.start -> {group index: loc}
    w_groups = {}
    for r in fail_records:
        locs = {}
        for i, blocks in suspects[r.start]:
            loc = localise_pair(r, blocks, table.tails[i], table.ks[i], lp_unit, lp_unit0, plaus)
            res.pairs += 1
            locs[i] = loc
            if loc['n_plausible'] == 1 and i not in w_groups:
                col, key16, gain, _ = [x for x in loc['repairs'] if x[3]][0]
                w_groups[i] = (r, loc, col, key16, gain)
        w_in_record[r.start] = locs
    for i, (r, loc, col, key16, gain) in sorted(w_groups.items()):
        status[i] = 'W'
        res.cluster[i] = r.cluster
        res.repair[i] = (col, key16, gain, loc['n_valid'], r.start)
    # Uc and U
    suspect_any = {}
    for r in fail_records:
        for i, blocks in suspects[r.start]:
            suspect_any.setdefault(i, []).append((r, blocks))
    for i, lst in sorted(suspect_any.items()):
        if status[i] == 'W':
            continue
        lst.sort(key=lambda t: t[0].start)
        uc_rec = None
        for r, blocks in lst:
            inside = any(fully_inside(k, r.L) for k, _p in blocks)
            if not inside:
                continue
            others = [j for j, loc in w_in_record[r.start].items() if j != i and loc['n_plausible'] == 1]
            if others:
                uc_rec = r
                break
        if uc_rec is not None:
            status[i] = 'Uc'
            res.cluster[i] = uc_rec.cluster
        else:
            status[i] = 'U'
            res.cluster[i] = lst[0][0].cluster
    # NF, D, N for the groups that are none of I, V, W, Uc, U
    near_fill_v = []
    for i in range(n):
        c = int(table.counters[i])
        if status[i] in ('I', 'W', 'Uc', 'U'):
            continue
        nf_blocks = [p for p in range(3) if is_near_fill(blk_all[3 * c + p])]
        if status[i] == 'V':
            if nf_blocks:
                near_fill_v.append(c)
            continue
        if nf_blocks:
            status[i] = 'NF'
            res.cluster[i] = 'nf%d' % c
            for p in nf_blocks:
                bb = blk_all[3 * c + p]
                res.near_fill.append({'counter': c, 'phase': p, 'fill_bytes': near_fill_count(bb),
                                      'differing_positions': [q for q in range(16) if bb[q] != 0xBB]})
            continue
        hit = seed_hit(c)
        if hit is not None:
            status[i] = 'D'
            res.cluster[i] = hit[1]
        else:
            status[i] = 'N'
    if near_fill_v:
        res.anomalies.append({'name': 'v_group_near_fill', 'counters': sorted(near_fill_v)})
    return res


# ----------------------------------------------------------------------------------------------------------------
# words by role from the mode bytes (T3, status csv)
# ----------------------------------------------------------------------------------------------------------------
ROLE = np.arange(60) % 4


def mode_masks(modes):
    """Boolean classes of mode bytes (modes (..., 60)): ACELP 0x50-0x9f, HQ 0xf8-0xfb, TCX20 0xfc-0xff, E8F7 0xe8-0xf7."""
    m = np.asarray(modes)
    return {'ACELP': (m >= 0x50) & (m <= 0x9F), 'HQ': (m >= 0xF8) & (m <= 0xFB), 'TCX20': m >= 0xFC,
            'E8F7': (m >= 0xE8) & (m <= 0xF7)}


def word_counts(modes):
    """The word columns of status_<kHz>.csv for one group (modes (60,))."""
    mk = mode_masks(modes)
    r1, r2, r3, r0 = ROLE == 1, ROLE == 2, ROLE == 3, ROLE == 0
    return {
        'r1_acelp_words': int((mk['ACELP'] & r1).sum()),
        'r1_tcx20_words': int((mk['TCX20'] & r1).sum()),
        'r1_hq_words': int((mk['HQ'] & r1).sum()),
        'r2_acelp_words': int((mk['ACELP'] & r2).sum()),
        'r3_acelp_words': int((mk['ACELP'] & r3).sum()),
        'r0_tcx20_words': int((mk['TCX20'] & r0).sum()),
        'r0_hq_words': int((mk['HQ'] & r0).sum()),
        'other_e8_f7_words': int(mk['E8F7'].sum()),
    }


def margin_text(x):
    """repr(float(x)) of the float64 margin (the widening of the float32 value for replay rows); +inf is 'inf'."""
    return repr(float(x))


def status_rows(res):
    """The rows of status_<kHz>.csv, as lists of strings in STATUS_COLUMNS order (all columns of fixture status_<set>.csv)."""
    t = res.table
    strata = t.stratum_names()
    rows = []
    for i in range(len(t)):
        wc = word_counts(t.modes[i])
        rp = res.repair[i]
        if rp is not None:
            col, key16, gain, nvalid, _start = rp
            cur16 = int(t.ks[i, 2 * col]) | (int(t.ks[i, 2 * col + 1]) << 8)
            rcol = str(col)
            rbytes = '+'.join(str(b) for b in changed_key_bytes(col, key16, cur16))
            rgain = '%.3f' % gain
            rvalid = str(nvalid)
        else:
            rcol = rbytes = rgain = rvalid = ''
        rows.append([
            str(int(t.counters[i])), str(strata[i]), margin_text(t.margin8[i]), str(res.status[i]), str(res.cluster[i]),
            rcol, rbytes, rgain, rvalid,
            str(wc['r1_acelp_words']), str(wc['r1_tcx20_words']), str(wc['r1_hq_words']), str(wc['r2_acelp_words']),
            str(wc['r3_acelp_words']), str(wc['r0_tcx20_words']), str(wc['r0_hq_words']),
            str(wc['other_e8_f7_words']), '1' if res.span[i] else '0',
        ])
    return rows


def status_csv_text(res):
    """status_<kHz>.csv: header, one row per accepted group in counter order, LF line ends, final newline."""
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator='\n')
    w.writerow(STATUS_COLUMNS)
    for r in status_rows(res):
        w.writerow(r)
    return buf.getvalue()


# ----------------------------------------------------------------------------------------------------------------
# fixture inputs (7.0): inputs_<set>.csv and modes_<set>.csv
# ----------------------------------------------------------------------------------------------------------------
def load_fixture_table(fixture_dir, name):
    """The Table of a development row from inputs_<name>.csv (counter, margin8, choice, ks_hex, tail0_hex, tail1_hex,
    tail2_hex) and modes_<name>.csv (counter, modes_hex). The margins are read as the float64 they are written as."""
    d = Path(fixture_dir)
    modes = {}
    with open(d / ('modes_%s.csv' % name), newline='') as f:
        for row in csv.DictReader(f):
            modes[int(row['counter'])] = np.frombuffer(bytes.fromhex(row['modes_hex']), np.uint8)
    counters, ks, m8, tails, mo, choices = [], [], [], [], [], []
    with open(d / ('inputs_%s.csv' % name), newline='') as f:
        for row in csv.DictReader(f):
            c = int(row['counter'])
            counters.append(c)
            ks.append(np.frombuffer(bytes.fromhex(row['ks_hex']), np.uint8))
            m8.append(float(row['margin8']))
            tails.append(np.stack([np.frombuffer(bytes.fromhex(row['tail%d_hex' % p]), np.uint8) for p in range(3)]))
            mo.append(modes[c])
            choices.append(row.get('choice', ''))
    order = np.argsort(counters, kind='stable')
    t = Table(np.array(counters)[order], np.array(ks)[order], np.array(m8)[order], np.array(tails)[order],
              np.array(mo)[order])
    t.choices = [choices[i] for i in order]
    return t


# ----------------------------------------------------------------------------------------------------------------
# counts per stratum (3.6)
# ----------------------------------------------------------------------------------------------------------------
def _nz(d):
    return {k: v for k, v in d.items() if v}


def count_strata(res, cluster_level=True):
    """The per-stratum counts of 3.6 and 3.8 (counts.M8HI, counts.M8LO, counts.I). cluster_level False (the invariance
    gate failed, 3.11) withdraws N_c, x_c, N_c_adj, x_c_adj, N_c_aud and groups_per_text."""
    t = res.table
    strata = t.stratum_names()
    status = res.status
    out = {}
    for st in STRATA:
        idx = np.flatnonzero(strata == st)
        c = {s: int(sum(1 for i in idx if status[i] == s)) for s in STATUSES}
        accepted = int(len(idx))
        audited = sum(c[s] for s in AUDITED_STATUSES)
        F = c['W'] + c['U'] + c['NF']
        F_cons = F + c['Uc']
        F_nospan = int(sum(1 for i in idx if status[i] in ('W', 'Uc', 'U') and not res.span[i]))
        n_crc = c['V'] + F_cons
        n_crc_adj = c['V'] + F
        cl_pop = set(res.cluster[i] for i in idx if status[i] == 'V' or status[i] in FAIL_CONS)
        cl_fail = set(res.cluster[i] for i in idx if status[i] in FAIL_CONS)
        cl_pop_adj = set(res.cluster[i] for i in idx if status[i] == 'V' or status[i] in FAIL_ADJ)
        cl_fail_adj = set(res.cluster[i] for i in idx if status[i] in FAIL_ADJ)
        cl_aud = set(res.cluster[i] for i in idx if status[i] in AUDITED_STATUSES)
        d = {'accepted': accepted, 'V': c['V'], 'D': c['D'], 'W': c['W'], 'U': c['U'], 'Uc': c['Uc'], 'NF': c['NF'],
             'N': c['N'], 'audited': audited, 'n_crc': n_crc, 'n_crc_adj': n_crc_adj, 'F': F, 'F_cons': F_cons,
             'F_nospan': F_nospan}
        if cluster_level:
            d.update({'N_c': len(cl_pop), 'x_c': len(cl_fail), 'N_c_adj': len(cl_pop_adj), 'x_c_adj': len(cl_fail_adj),
                      'N_c_aud': len(cl_aud),
                      'groups_per_text': up2(n_crc / len(cl_pop)) if cl_pop else None})
        else:
            d.update({'N_c': None, 'x_c': None, 'N_c_adj': None, 'x_c_adj': None, 'N_c_aud': None,
                      'groups_per_text': None})
        out[st] = d
    out['I'] = {'accepted': int((strata == 'I').sum())}
    return out


def coverage_of(counts_hi):
    """audit coverage n_crc / accepted and dictionary-extended coverage audited / accepted (3.6)."""
    a = counts_hi['accepted']
    if a <= 0:
        return {'audit': None, 'dictionary_extended': None}
    return {'audit': val_pct(counts_hi['n_crc'] / a), 'dictionary_extended': val_pct(counts_hi['audited'] / a)}


def shares_of(counts_hi):
    a = counts_hi['audited']
    if a <= 0:
        return {'D': None, 'Uc': None}
    return {'D': val_pct(counts_hi['D'] / a), 'Uc': val_pct(counts_hi['Uc'] / a)}


def bounds_of(counts_hi, d_lo, cluster_level=True):
    """Section 5: H_g, A_g, P_g, H_c, A_c, P_c, S_bound and d_lo, each {value, pct} or None."""
    c = counts_hi
    out = {
        'H_g': val_pct(ub(c['F_cons'], c['n_crc'])),
        'A_g': val_pct(ub(c['F'], c['n_crc_adj'])),
        'P_g': val_pct(ub(c['F_cons'], c['audited'])),
        'H_c': None, 'A_c': None, 'P_c': None,
        'S_bound': None,
        'd_lo': val_pct(d_lo) if d_lo is not None else None,
    }
    if cluster_level and c['N_c'] is not None:
        out['H_c'] = val_pct(ub(c['x_c'], c['N_c']))
        out['A_c'] = val_pct(ub(c['x_c_adj'], c['N_c_adj']))
        out['P_c'] = val_pct(ub(c['x_c'], c['N_c_aud']))
    if d_lo and c['accepted'] > 0:
        u = ub(c['F_cons'], c['accepted'])
        out['S_bound'] = val_pct(u / d_lo)
    return out


def exposure_of(res):
    """T3: the role-1 ACELP words by stratum and status, the role-2 and role-3 ACELP words of M8LO groups (6.3)."""
    t = res.table
    strata = t.stratum_names()
    mk = mode_masks(t.modes)
    r1 = (mk['ACELP'] & (ROLE == 1)).sum(axis=1)
    r2 = (mk['ACELP'] & (ROLE == 2)).sum(axis=1)
    r3 = (mk['ACELP'] & (ROLE == 3)).sum(axis=1)
    words = {st: int(r1[strata == st].sum()) for st in ('M8HI', 'M8LO', 'I')}
    words['all'] = int(r1.sum())
    by_status = {}
    for st in STRATA:
        d = {}
        for i in np.flatnonzero(strata == st):
            d[str(res.status[i])] = d.get(str(res.status[i]), 0) + int(r1[i])
        by_status[st] = _nz(d)
    lo = strata == 'M8LO'
    return {
        'by_status': by_status,
        'm8lo_share': val_pct(words['M8LO'] / words['all'] if words['all'] else 0.0),
        'role1_acelp_words': words,
        'role2_acelp_words_M8LO': int(r2[lo].sum()),
        'role3_acelp_words_M8LO': int(r3[lo].sum()),
    }


# ----------------------------------------------------------------------------------------------------------------
# planted-error control (4.1) and shuffled-key test (4.2)
# ----------------------------------------------------------------------------------------------------------------
KINDS = ('one_byte', 'one_column', 'both_columns')


def plant_errors(table, seed=PLANTED_SEED, n=PLANTED_N, spacing_gt=PLANTED_SPACING_GT, minimum=PLANTED_MIN):
    """Steps 1 to 3 of 4.1. Returns (kept indices in kept order, kinds, modified ks, list of changed (index, byte)) or
    the kept list alone when fewer than `minimum` can be kept (incomplete)."""
    S = [int(i) for i in np.flatnonzero(table.m8hi())]
    rng = np.random.default_rng(seed)
    order = rng.permutation(S)
    kept = []
    for i in order:
        i = int(i)
        c = int(table.counters[i])
        if all(abs(c - int(table.counters[j])) > spacing_gt for j in kept):
            kept.append(i)
            if len(kept) >= n:
                break
    if len(kept) < minimum:
        return kept, None, None
    ks = table.ks.copy()
    kinds = []

    def draw_new(old):
        v = int(rng.integers(0, 256))
        while v == old:
            v = int(rng.integers(0, 256))
        return v

    for i in kept:
        t = int(rng.integers(0, 3))
        kinds.append(KINDS[t])
        if t == 0:
            j = 12 + int(rng.integers(0, 4))
            ks[i, j] = draw_new(int(ks[i, j]))
        elif t == 1:
            col = 6 + int(rng.integers(0, 2))
            for b in (2 * col, 2 * col + 1):
                ks[i, b] = draw_new(int(ks[i, b]))
        else:
            for b in (12, 13, 14, 15):
                ks[i, b] = draw_new(int(ks[i, b]))
    return kept, kinds, ks


def planted_control(table, model, base, plaus=PLAUS):
    """The planted-error control of 4.1 on the pooled table; base is the unplanted AuditResult (the statuses before
    planting). Returns the control record: the fields of the `control` key of 3.8 plus planted_counters, kinds and
    w_repair_equals_original for the tests."""
    kept, kinds, ks = plant_errors(table)
    out = {'planted': len(kept), 'planted_counters': [int(table.counters[i]) for i in kept]}
    if kinds is None:
        out.update({'status': 'incomplete', 'flagged_adj': None, 'flagged_cons': None, 'left_VD': None,
                    'per_kind': None, 'collateral': None, 'd_hat': None, 'd_lo': None})
        return out
    after = audit_table(table.with_ks(ks), model, plaus)
    per_kind = {k: {'planted': 0, 'flagged_adj': 0, 'flagged_cons': 0, 'left_VD': 0, 'N': 0} for k in KINDS}
    n_w = n_w_eq = 0
    for i, kind in zip(kept, kinds):
        st = str(after.status[i])
        pk = per_kind[kind]
        pk['planted'] += 1
        if st in FAIL_ADJ:
            pk['flagged_adj'] += 1
            pk['flagged_cons'] += 1
        elif st == 'Uc':
            pk['flagged_cons'] += 1
        elif st in ('V', 'D'):
            pk['left_VD'] += 1
        elif st == 'N':
            pk['N'] += 1
        if st == 'W':
            n_w += 1
            col, key16 = after.repair[i][0], after.repair[i][1]
            orig16 = int(table.ks[i, 2 * col]) | (int(table.ks[i, 2 * col + 1]) << 8)
            n_w_eq += int(key16 == orig16)
    planted = len(kept)
    flagged_adj = sum(v['flagged_adj'] for v in per_kind.values())
    flagged_cons = sum(v['flagged_cons'] for v in per_kind.values())
    left = sum(v['left_VD'] for v in per_kind.values())
    kept_set = set(kept)
    coll = {}
    n_unplanted = 0
    for i in range(len(table)):
        if i in kept_set or base.status[i] not in ('V', 'D'):
            continue
        n_unplanted += 1
        if after.status[i] != base.status[i]:
            key = 'to_' + str(after.status[i])
            coll[key] = coll.get(key, 0) + 1
    collateral = {'n_unplanted_VD': n_unplanted}
    collateral.update(coll)
    d_lo = lb(flagged_cons, planted)
    out.update({
        'status': 'failed' if left > 0 else 'passed',
        'flagged_adj': flagged_adj, 'flagged_cons': flagged_cons, 'left_VD': left,
        'per_kind': per_kind, 'collateral': collateral,
        'd_hat': flagged_cons / planted, 'd_lo': d_lo,
        'w_repair_equals_original': [n_w_eq, n_w],
        'kinds': list(kinds),
    })
    return out


def shuffle_test(table, model, plaus=PLAUS, base=None):
    """4.2: swap ks between the pairs (order[0], order[1]), (order[2], order[3]), ... of the M8HI groups (a pair with
    equal keys is skipped, an odd last group stays), re-run the audit. Returns before and after status counts of the
    swapped groups; a V or D afterwards would be a false pass."""
    S = [int(i) for i in np.flatnonzero(table.m8hi())]
    rng = np.random.default_rng(SHUFFLE_SEED)
    order = [int(i) for i in rng.permutation(S)]
    ks = table.ks.copy()
    swapped = []
    pairs = 0
    for k in range(0, len(order) - 1, 2):
        a, b = order[k], order[k + 1]
        if bytes(table.ks[a]) == bytes(table.ks[b]):
            continue
        ks[a], ks[b] = table.ks[b].copy(), table.ks[a].copy()
        swapped += [a, b]
        pairs += 1
    base = base if base is not None else audit_table(table, model, plaus)
    after = audit_table(table.with_ks(ks), model, plaus)

    def tally(res):
        d = {}
        for i in swapped:
            d[str(res.status[i])] = d.get(str(res.status[i]), 0) + 1
        return dict(sorted(d.items()))
    return {'S': len(S), 'pairs': pairs, 'swapped_groups': len(swapped), 'before': tally(base), 'after': tally(after)}


# ----------------------------------------------------------------------------------------------------------------
# read-out rule RR (6.9), Tier C summary (4.3)
# ----------------------------------------------------------------------------------------------------------------
def rr_of(measured, F, h_g_value, fb4_applies):
    """6.9: RR0 when not measured; else RR1 (reason F_ge_1, Hg_above_2pct, FB4, first that applies) or RR2. The
    tests use the unrounded values; H_g exactly 0.02 gives RR2."""
    if not measured:
        return 'RR0', None
    if F >= 1:
        return 'RR1', 'F_ge_1'
    if h_g_value is not None and h_g_value > RR_HG_MAX:
        return 'RR1', 'Hg_above_2pct'
    if fb4_applies:
        return 'RR1', 'FB4'
    return 'RR2', None


FAMILY_NAMES = ('ACELP', 'TCX20')


def p1_status(n, k):
    """4.3: not_tested below 100 tested V groups; withdrawn when n >= 100 and 50 k > n; else supported."""
    if n < TIERC_WITHDRAW_N:
        return 'not_tested'
    if 50 * k > n:
        return 'withdrawn'
    return 'supported'


def tier_c_summary(per_family):
    """per_family: {family: (n, k)} over M8HI V groups. Returns the `tier_c` key of 3.8 {families, fb4}."""
    fams = {}
    fb4 = None
    for name in FAMILY_NAMES:
        n, k = per_family.get(name, (0, 0))
        st = p1_status(n, k)
        fams[name] = {'k': int(k), 'n': int(n), 'p1_status': st}
        if st == 'withdrawn' and fb4 is None:
            fb4 = {'family': name, 'k': int(k), 'n': int(n), 'rate_pct': pct_up(k / n)}
    return {'families': fams, 'fb4': fb4}


# ----------------------------------------------------------------------------------------------------------------
# codec gates: Tier C (4.3) and the role-0 transform gate (4.5); the traced decoder is run through decode_trace
# ----------------------------------------------------------------------------------------------------------------
FAMILY_ORDER = ('TCX20', 'HQ', 'ACELP', 'other', 'other_e8_f7')


def family_names(modes):
    """Family of each mode byte (4.5): TCX20 0xfc-0xff, HQ 0xf8-0xfb, ACELP 0x50-0x9f, other_e8_f7 0xe8-0xf7, other."""
    m = np.asarray(modes)
    out = np.full(m.shape, 'other', dtype=object)
    out[(m >= 0xE8) & (m <= 0xF7)] = 'other_e8_f7'
    out[(m >= 0x50) & (m <= 0x9F)] = 'ACELP'
    out[(m >= 0xF8) & (m <= 0xFB)] = 'HQ'
    out[m >= 0xFC] = 'TCX20'
    return out


def _decode_default(frames, keep):
    return pinned().gka.decode_trace(frames, keep, pinned().gka.TRACED)


def _flagged(data, keep):
    return ((data[:, 1] != 0) | (data[:, 2] != 0)) & keep


def _group_stream(du_row, ks16, present, role1_family=None):
    """The (64, 33) slot stream of one group and its keep mask: role-0 words exact; with role1_family ('ACELP' or
    'TCX20') the role-1 words of that family unmasked with ks[11..15] and j5..j10 copied from the preceding role-0
    word (keyed_listen.keyed_timeline); roles 2 and 3 and the other family erased; SPACER erased slots at the end."""
    g = pinned().gka
    modes, payload = g.group_words(du_row)
    plain = g.unmask(payload, np.asarray(ks16, np.uint8))
    frames = np.zeros((60 + g.SPACER, 33), np.uint8)
    frames[:60, 0] = modes
    frames[:60, 1:] = plain
    keep = np.zeros(60 + g.SPACER, bool)
    on = np.zeros(60 + g.SPACER, bool)
    on[:60] = np.repeat(np.asarray(present, bool), 20)
    keep[0:60:4] = True
    keep &= on
    if role1_family is not None:
        fam = family_names(modes)
        for s in range(1, 60, 4):
            if on[s] and fam[s] == role1_family and on[s - 1]:
                frames[s, 1:][g.KEYED[5:]] = plain[s - 1][g.KEYED[5:]]
                keep[s] = True
    return frames, keep, modes


def role0_group(du_row, ks16, present, decode=None):
    """One decoder call for the role-0 words of one group under ks[0..10] (4.5). Returns
    {words: {family: n}, flagged: {family: n}, n_flagged, transform_words}."""
    decode = decode or _decode_default
    frames, keep, modes = _group_stream(du_row, ks16, present)
    data = decode(frames, keep)
    fl = _flagged(data, keep)
    fam = family_names(modes)
    words, flagged = {}, {}
    for s in np.flatnonzero(keep):
        words[fam[s]] = words.get(fam[s], 0) + 1
        if fl[s]:
            flagged[fam[s]] = flagged.get(fam[s], 0) + 1
    return {'words': words, 'flagged': flagged, 'n_flagged': int(fl.sum())}


def has_transform_role0(modes, present):
    fam = family_names(np.asarray(modes))
    on = np.repeat(np.asarray(present, bool), 20)
    sel = (ROLE == 0) & on
    return bool(np.any((fam[sel] == 'TCX20') | (fam[sel] == 'HQ')))


def role0_gate(table, fail_rows=None, decode=None):
    """The role-0 transform codec gate of 4.5 (report only). table needs du and present. fail_rows: {counters, ks, du,
    present} of the rows with choice -1 (row audit_failed). Returns (gate dict of the `role0_gate` key of 3.8, extras).
    Each stratum row of the gate also holds groups_no_transform_word (the groups with no TCX20 or HQ role-0 word, not
    tested) and no_transform_e8f7_words (the role-0 words of modes 0xE8-0xF7 of those groups, 4.5); extras repeats both
    and holds the anomalies codec_audit_mismatch and audit_failure_not_reproduced and the number of decoder calls."""
    strata = table.stratum_names()
    gate = {s: {'groups_tested': 0, 'words': {}, 'flagged_frames': {}, 'groups_with_flag': 0} for s in
            ('M8HI', 'M8LO', 'I')}
    extras = {'groups_no_transform_word': {'M8HI': 0, 'M8LO': 0, 'I': 0},
              'no_transform_e8f7_words': {'M8HI': 0, 'M8LO': 0, 'I': 0}, 'calls': 0}
    mismatch = []
    for i in range(len(table)):
        st = str(strata[i])
        present = table.present[i] if table.present is not None else np.ones(3, bool)
        if not has_transform_role0(table.modes[i], present):
            extras['groups_no_transform_word'][st] += 1
            on = np.repeat(np.asarray(present, bool), 20)
            fam = family_names(table.modes[i])
            extras['no_transform_e8f7_words'][st] += int(((fam == 'other_e8_f7') & on & (ROLE == 0)).sum())
            continue
        r = role0_group(table.du[i], table.ks[i], present, decode)
        extras['calls'] += 1
        g = gate[st]
        g['groups_tested'] += 1
        for k, v in r['words'].items():
            g['words'][k] = g['words'].get(k, 0) + v
        for k, v in r['flagged'].items():
            g['flagged_frames'][k] = g['flagged_frames'].get(k, 0) + v
        if r['n_flagged']:
            g['groups_with_flag'] += 1
            mismatch.append(int(table.counters[i]))
    anomalies = []
    if mismatch:
        anomalies.append({'name': 'codec_audit_mismatch', 'counters': sorted(mismatch)})
    failed = None
    if fail_rows is not None and len(fail_rows['counters']):
        failed = {'groups_tested': 0, 'words': {}, 'flagged_frames': {}, 'groups_with_flag': 0}
        not_reproduced = []
        for j in range(len(fail_rows['counters'])):
            present = fail_rows['present'][j]
            r = role0_group(fail_rows['du'][j], fail_rows['ks'][j], present, decode)
            extras['calls'] += 1
            failed['groups_tested'] += 1
            for k, v in r['words'].items():
                failed['words'][k] = failed['words'].get(k, 0) + v
            for k, v in r['flagged'].items():
                failed['flagged_frames'][k] = failed['flagged_frames'].get(k, 0) + v
            if r['n_flagged']:
                failed['groups_with_flag'] += 1
            else:
                not_reproduced.append(int(fail_rows['counters'][j]))
        if not_reproduced:
            anomalies.append({'name': 'audit_failure_not_reproduced', 'counters': sorted(not_reproduced)})
    gate['audit_failed'] = failed
    for s in ('M8HI', 'M8LO', 'I'):
        gate[s]['words'] = dict(sorted(gate[s]['words'].items()))
        gate[s]['flagged_frames'] = dict(sorted(gate[s]['flagged_frames'].items()))
        gate[s]['groups_no_transform_word'] = extras['groups_no_transform_word'][s]
        gate[s]['no_transform_e8f7_words'] = extras['no_transform_e8f7_words'][s]
    if failed:
        failed['words'] = dict(sorted(failed['words'].items()))
        failed['flagged_frames'] = dict(sorted(failed['flagged_frames'].items()))
    extras['anomalies'] = anomalies
    return gate, extras


def tier_c_group(du_row, ks16, present, family, decode=None):
    """Tier C for one group and family (4.3): one decoder call. Returns (n_words, n_flagged_role1_frames, flagged)
    where flagged is the codec-flagged verdict of the rule (ACELP >= 2 and TCX20 >= 1 flagged role-1 frames, both with
    >= 3 role-1 words of the family)."""
    decode = decode or _decode_default
    frames, keep, modes = _group_stream(du_row, ks16, present, role1_family=family)
    fam = family_names(modes)
    r1 = np.zeros(len(keep), bool)
    r1[1:60:4] = True
    words = int((r1 & keep & (np.concatenate([fam, np.array(['other'] * (len(keep) - 60), dtype=object)]) == family)).sum())
    if words < TIERC_TESTED_WORDS:
        return words, 0, False, False
    data = decode(frames, keep)
    fl = _flagged(data, keep) & r1
    nfl = int(fl.sum())
    need = TIERC_ACELP_FLAGS if family == 'ACELP' else TIERC_TCX20_FLAGS
    return words, nfl, bool(nfl >= need), True


def tier_c(table, res, decode=None):
    """The Tier C gate over the M8HI and M8LO groups (4.3). Returns (summary for the `tier_c` key of 3.8, detail) where
    detail[(family, stratum, status)] = {'tested': n, 'flagged': k} (the table of T7) and rows is the per-group list
    (counter, family, words, flagged_frames, flagged, tested)."""
    strata = table.stratum_names()
    detail = {}
    rows = []
    calls = 0
    for i in range(len(table)):
        st = str(strata[i])
        if st == 'I':
            continue
        present = table.present[i] if table.present is not None else np.ones(3, bool)
        for family in FAMILY_NAMES:
            words, nfl, flagged, tested = tier_c_group(table.du[i], table.ks[i], present, family, decode)
            calls += int(tested)
            rows.append((int(table.counters[i]), family, words, nfl, flagged, tested))
            if tested:
                d = detail.setdefault((family, st, str(res.status[i])), {'tested': 0, 'flagged': 0})
                d['tested'] += 1
                d['flagged'] += int(flagged)
    per_family = {}
    for family in FAMILY_NAMES:
        d = detail.get((family, 'M8HI', 'V'), {'tested': 0, 'flagged': 0})
        per_family[family] = (d['tested'], d['flagged'])
    return tier_c_summary(per_family), detail, rows, calls


# ----------------------------------------------------------------------------------------------------------------
# the sentences (6.5, 6.6, 6.9, 1.4): fixed text, fields resolved from role1_truth_<kHz>.json and nothing else
# ----------------------------------------------------------------------------------------------------------------
ROLE0_AUDIT_WORDING = (
    'Outputs say isolated per-candidate role-0 audit. The 0.17 percent bound of protocol 7 (0 errors in 1,782 labelled '
    'sealed-TEST groups) was measured with the batch harness (shared decoder state, alternative-candidate fallback, '
    'neighbour pass); the live gate is a different decision function; on 757 development groups it differs on 1; no '
    'bound is claimed for the live gate until a registered capture measures its own error rate.')

LABEL_CAVEAT = (
    'Music figures cover well-received music only: windows with at least 2,000 received words, in programmes with at '
    'least two such windows. Music heard through weaker reception is not in this row; <N> of <M> music windows qualified.')

TEMPLATES = {
    'HL1': ('Role-1 key bytes 12-15, <freq> kHz, capture <id> (<nights> night(s), <n_meas> of <n_blocks> block(s) '
            'measured): of <n_acc> accepted groups with M8 >= 5.0 (M8HI), <n_crc> (<cov> %) were checked by the record '
            'CRC (audit coverage): <V> CRC-verified and <F_cons> failing (<F> if groups cleared by attribution are not '
            'counted).'),
    'HL2': ('One-sided 95 % upper bound on the failing fraction of the checked groups: <H_g> % (<A_g> % with the '
            'adjudicated count); the bound speaks about CRC-checked groups only.'),
    'CAV': ('Groups of one carousel text are not independent evidence: the <n_crc> checked groups hold <N_c> distinct '
            'texts (<gpt> groups per text), so this bound counts repeats of a text as separate trials.'),
    'SENS': 'Cluster-level sensitivity: <H_c> % over <N_c> texts (<A_c> % with the adjudicated count).',
    'SENS_withdrawn': ('Cluster-level sensitivity withdrawn (cluster-id invariance failed: <ids> ids for <texts> texts); '
                       'groups of one text are not independent.'),
    'DICT': ('Groups confirmed only by the dictionary, which are not part of these bounds: <D> (<Dshare> % of the '
             '<n_aud> audited groups); groups cleared by attribution and counted as failing in the conservative '
             'count: <Uc> (<Ucshare> % of audited).'),
    'TIER_bounded': 'Tier: bounded (299 or more checked groups and audit coverage of at least 0.80).',
    'TIER_partial': 'Tier: partial (59 to 298 checked groups, or audit coverage below 0.80).',
    'RFS_as_built': ('The shipped receiver as built applies role-1 fill to every accepted group, including <n_lo> '
                     'role-1 fill words (<s_lo> % of <n_all>) taken from the <g_lo> accepted M8LO groups, where the '
                     'audit found <F_lo> failing of <n_crc_lo> CRC-checked groups; those words, and the role-2 and '
                     'role-3 solved slots of those groups, are outside these bounds.'),
    'RFS_gated': ('The receiver applies role-1 fill and role-2 and role-3 solved slots only in M8-usable groups (M8HI '
                  'and idle; rule RF; conformance test <conf_id>, sha256 <sha>); the <n_lo> role-1 fill words of the '
                  '<g_lo> M8LO groups are concealed.'),
    'P1S': 'This CRC-verifies the 16-byte key of the <V> verified groups, which contains bytes 12-15.',
    'P1S_untested': ('The premise that bytes 11-15 of the text key mask role-1 j0..j4 was not tested on this capture '
                     '(fewer than 100 codec-testable CRC-verified groups).'),
    'END': ('It does not verify unchecked groups, the M8 < 5.0 stratum (M8LO), the hidden role-1 bytes or audio '
            'quality. Accepted means that the top candidate passed the isolated per-candidate role-0 audit and the '
            'margin test (rule LA); the 0.17 percent bound of protocol section 7 belongs to the batch harness and is '
            'not claimed for this gate (wording in T9).'),
    'FB1': ('The audit found <F_cons> failing group(s) (<F> counting only groups not cleared by attribution) at <freq> '
            'kHz[, in <x_c> text(s)]. The bound above is the statement; no reading of it as error-free is permitted.'),
    'FB2': ('Role-1 key bytes 12-15 were not measured on this capture at <freq> kHz (reason: <reason>). The only '
            'protection that protocol section 7 asks for is the full eight-column margin M8 >= 5.0, which is a filter '
            'and not a measurement, and the receiver as built <applies it to role-1 fill and to role-2 and role-3 '
            'solved slots only in M8-usable groups|does not apply it to role-1 fill or to role-2 and role-3 solved '
            'slots>. Any claim about role-1 accuracy rests on development data only and cannot bound this capture.'),
    'FB3': ('The audit failed its own planted-error control at <freq> kHz (<k> of <n> planted groups left '
            'CRC-verified or dictionary-confirmed); its output is withheld and role-1 key bytes 12-15 were not '
            'measured on this capture.'),
    'FB3_incomplete': ('The planted-error control could not be completed at <freq> kHz (<k> planted groups placed, at '
                       'least 30 required); its output is withheld and role-1 key bytes 12-15 were not measured on '
                       'this capture.'),
    'FB4': ('The codec-gate false-alarm rate among CRC-verified groups at <freq> kHz was <k> of <n> (<rate> %) for '
            '<family>, above the pre-fixed limit of 2.00 %. That bytes 11-15 of the 16-byte text key mask role-1 '
            "j0..j4 is not supported on this capture; the sentence 'This CRC-verifies the 16-byte key ... which "
            "contains bytes 12-15' is withdrawn. The CRC counts above remain a statement about the 16-byte text key "
            'only.'),
    'RR0': ('Role-1 accuracy was not measured at <freq> kHz; the policy table for role-1 fill is unchanged and its '
            'accuracy is reported as not measured.'),
    'RR1': ('The audit does not support default-on role-1 fill from M8HI groups at <freq> kHz (rule RR1, reason: '
            '<reason>): at least one failure, or the group-level bound above 2.00 percent, which at zero failures '
            'happens for n_crc <= 148. The protocol section 1 policy row for role-1 fill is unchanged until the owner '
            'amends it (contract C-8).'),
    'RR2': ('The audit does not contradict default-on role-1 fill from M8HI groups at <freq> kHz: F = <F>, H_g = <h> % '
            'over <n_crc> groups (tier <tier>). This is not a bound-based pass.'),
}

# Where each field of the templates comes from (3.8): a path into role1_truth_<kHz>.json. A field not in this map is
# an error: the sentences are generated from the JSON and from nothing else (TS20, TS25).
FIELD_MAP = {
    'freq': 'frequency_khz', 'id': 'capture_id', 'nights': 'nights', 'n_meas': 'blocks_measured.n',
    'n_blocks': 'blocks_measured.m', 'n_acc': 'counts.M8HI.accepted', 'V': 'counts.M8HI.V', 'F': 'counts.M8HI.F',
    'F_cons': 'counts.M8HI.F_cons', 'n_crc': 'counts.M8HI.n_crc', 'N_c': 'counts.M8HI.N_c',
    'gpt': 'counts.M8HI.groups_per_text', 'D': 'counts.M8HI.D', 'Uc': 'counts.M8HI.Uc',
    'n_aud': 'counts.M8HI.audited', 'x_c': 'counts.M8HI.x_c', 'cov': 'coverage.audit.pct',
    'H_g': 'bounds.H_g.pct', 'A_g': 'bounds.A_g.pct', 'H_c': 'bounds.H_c.pct', 'A_c': 'bounds.A_c.pct',
    'h': 'bounds.H_g.pct', 'Dshare': 'shares.D.pct', 'Ucshare': 'shares.Uc.pct', 'ids': 'gates.invariance.ids',
    'texts': 'gates.invariance.texts', 'n_lo': 'exposure.role1_acelp_words.M8LO',
    'n_all': 'exposure.role1_acelp_words.all', 's_lo': 'exposure.m8lo_share.pct', 'g_lo': 'counts.M8LO.accepted',
    'F_lo': 'counts.M8LO.F_cons', 'n_crc_lo': 'counts.M8LO.n_crc', 'conf_id': 'rf_conformance.id',
    'sha': 'rf_conformance.sha256', 'rate': 'tier_c.fb4.rate_pct', 'family': 'tier_c.fb4.family',
    'tier': 'tier', 'reason': 'rr_reason',
}


def _get(truth, path):
    cur = truth
    for part in path.split('.'):
        if cur is None:
            raise KeyError(path)
        cur = cur[part]
    if cur is None:
        raise KeyError(path)
    return cur


def _fmt(v):
    if isinstance(v, float):
        return '%.2f' % v
    return str(v)


def fill(template, truth, overrides=None):
    """Replace every <field> of template from truth through FIELD_MAP (and overrides for the fields that depend on the
    template: <k>, <n> of FB3 and FB4, <reason> of FB2). An unknown field is a KeyError."""
    import re

    def sub(m):
        name = m.group(1)
        if overrides and name in overrides:
            return _fmt(overrides[name])
        if name not in FIELD_MAP:
            raise KeyError(name)
        return _fmt(_get(truth, FIELD_MAP[name]))
    return re.sub(r'<([A-Za-z_0-9]+)>', sub, template)


def template_fields(template):
    import re
    return re.findall(r'<([A-Za-z_0-9]+)>', template)


def render_fb1(truth):
    t = TEMPLATES['FB1']
    if truth['bounds']['H_c'] is None:
        t = t.replace('[, in <x_c> text(s)]', '')
    else:
        t = t.replace('[, in <x_c> text(s)]', ', in <x_c> text(s)')
    return fill(t, truth)


def render_fb2(truth):
    t = TEMPLATES['FB2']
    first = 'applies it to role-1 fill and to role-2 and role-3 solved slots only in M8-usable groups'
    second = 'does not apply it to role-1 fill or to role-2 and role-3 solved slots'
    t = t.replace('<%s|%s>' % (first, second), first if truth['rf_gate'] == 'gated' else second)
    return fill(t, truth, {'reason': '; '.join(truth['reasons'])})


def render_fb3(truth):
    c = truth['control']
    if c['status'] == 'incomplete':
        return fill(TEMPLATES['FB3_incomplete'], truth, {'k': c['planted']})
    return fill(TEMPLATES['FB3'], truth, {'k': c['left_VD'], 'n': c['planted']})


def render_fb4(truth):
    f = truth['tier_c']['fb4']
    return fill(TEMPLATES['FB4'], truth, {'k': f['k'], 'n': f['n']})


def render_cav(truth):
    return fill(TEMPLATES['CAV'], truth)


def render_rr(truth):
    r = truth['rr_result']
    return fill(TEMPLATES[r], truth, {'reason': truth['rr_reason']} if r == 'RR1' else None)


def headline_parts(truth):
    """The sentences of the headline in the order of 6.5: HL1 HL2 (CAV SENS | SENS_withdrawn) DICT TIER RFS [P1S
    [P1S_untested]] END; empty when the frequency is not measured."""
    parts = []
    if not truth['measured']:
        return parts
    parts.append(fill(TEMPLATES['HL1'], truth))
    parts.append(fill(TEMPLATES['HL2'], truth))
    if truth['bounds']['H_c'] is None:
        parts.append(fill(TEMPLATES['SENS_withdrawn'], truth))
    else:
        parts.append(render_cav(truth))
        parts.append(fill(TEMPLATES['SENS'], truth))
    parts.append(fill(TEMPLATES['DICT'], truth))
    parts.append(TEMPLATES['TIER_bounded'] if truth['tier'] == 'bounded' else TEMPLATES['TIER_partial'])
    parts.append(fill(TEMPLATES['RFS_gated' if truth['rf_gate'] == 'gated' else 'RFS_as_built'], truth))
    fb4 = truth['tier_c'] is not None and truth['tier_c']['fb4'] is not None
    if not fb4:
        parts.append(fill(TEMPLATES['P1S'], truth))
        fams = truth['tier_c']['families'] if truth['tier_c'] else {}
        if not any(f['p1_status'] == 'supported' for f in fams.values()):
            parts.append(TEMPLATES['P1S_untested'])
    parts.append(TEMPLATES['END'])
    return parts


def fb_sentences(truth):
    """FB1 (F_cons > 0) and FB4 for a measured frequency; FB3 or FB2 for a frequency that is not measured."""
    out = {}
    if truth['measured']:
        if truth['counts']['M8HI']['F_cons'] > 0:
            out['FB1'] = render_fb1(truth)
        if truth['tier_c'] is not None and truth['tier_c']['fb4'] is not None:
            out['FB4'] = render_fb4(truth)
    else:
        c = truth['control']
        if c is not None and c.get('status') in ('failed', 'incomplete') and truth['reasons'] and \
                truth['reasons'][0].startswith('planted_control'):
            out['FB3'] = render_fb3(truth)
        else:
            out['FB2'] = render_fb2(truth)
    return out


def render_sentences(truth, prefix=''):
    """The sentences of 6.5, 6.6 and 6.9 from role1_truth_<kHz>.json (the rows of fixture sentences_dev.json): headline
    (the parts of headline_parts joined by one space, after the prefix), fb_sentences, rr_result, rr_reason and the RR
    sentence."""
    return {'fb_sentences': fb_sentences(truth), 'headline': prefix + ' '.join(headline_parts(truth)),
            'rr_result': truth['rr_result'], 'rr_reason': truth['rr_reason'], 'rr_sentence': render_rr(truth)}


FORBIDDEN_WORDS = ('accurate', 'exact', 'error-free', 'zero errors', 'correct keys', 'guaranteed', 'proved')
FORBIDDEN_PHRASES = ('of all accepted groups', 'of all groups')


# ----------------------------------------------------------------------------------------------------------------
# group time, nights (T4, T10), music subset (T8)
# ----------------------------------------------------------------------------------------------------------------
def group_time_ms(counter, constants):
    """T(c) = T_REF_MS + (c - C_REF) x 1200 ms (3.1; constants from report.json)."""
    return int(constants['T_REF_MS']) + (int(counter) - int(constants['C_REF'])) * GROUP_MS


def utc_ms(text):
    """Milliseconds since the epoch of a 'YYYY-MM-DDTHH:MM:SSZ' stamp (block manifests, ANALYSIS-SPEC 1.6)."""
    import datetime as dt
    s = str(text).replace('Z', '+00:00')
    d = dt.datetime.fromisoformat(s)
    if d.tzinfo is None:
        d = d.replace(tzinfo=dt.timezone.utc)
    return int(round(d.timestamp() * 1000))


def block_for_time(blocks, t_ms):
    """The manifest block that contains the group time: start <= T < end; a group time outside every block (the
    unrecorded tail, 3.1) goes to the last block that started before it, else to the first block."""
    best = None
    for i, b in enumerate(blocks):
        if b['start_ms'] <= t_ms < b['end_ms']:
            return i
        if b['start_ms'] <= t_ms:
            best = i
    return best if best is not None else 0


def status_dict_rows(res):
    """The rows of status_<kHz>.csv as dicts (what T2, T4 and T10 are regenerated from)."""
    return [dict(zip(STATUS_COLUMNS, r)) for r in status_rows(res)]


def parse_status_csv(text):
    return list(csv.DictReader(io.StringIO(text)))


def per_night_rows(rows, blocks, constants):
    """T10 (6.3) from the status rows. blocks: the measured blocks of the frequency in session order, each with
    block_id, b0_utc_date, start_ms, end_ms. Returns the list of per-night rows (no bound)."""
    nights = []
    for b in blocks:
        if b['b0_utc_date'] not in nights:
            nights.append(b['b0_utc_date'])
    nights.sort()
    out = {n: {'night': n, 'blocks': sum(1 for b in blocks if b['b0_utc_date'] == n), 'accepted_M8HI': 0,
               'V': 0, 'D': 0, 'W': 0, 'U': 0, 'Uc': 0, 'NF': 0, 'N': 0, 'n_crc': 0, 'clusters_seen': 0,
               'clusters_first_seen': 0, '_seen': set()} for n in nights}
    first_seen = set()
    for r in rows:
        if r['stratum'] != 'M8HI':
            continue
        night = blocks[block_for_time(blocks, group_time_ms(int(r['counter']), constants))]['b0_utc_date']
        d = out[night]
        d['accepted_M8HI'] += 1
        st = r['status']
        if st in d:
            d[st] += 1
        if st == 'V' or st in FAIL_CONS:
            d['n_crc'] += 1
            d['_seen'].add(r['cluster'])
    for n in nights:
        d = out[n]
        d['clusters_seen'] = len(d['_seen'])
        new = d['_seen'] - first_seen
        d['clusters_first_seen'] = len(new)
        first_seen |= d['_seen']
        del d['_seen']
    return [out[n] for n in nights]


MUSIC_LABELS = ('music-TCX-heavy', 'music-HQ-heavy', 'music-mixed')


def t8_rows(table, res, group_meta, labels_list, window_s=300):
    """T8 and T8b (6.3): T1 restricted to the M8HI groups whose window is a non-edge music window (T8) and to those inside
    a programme of labels_<kHz>.json (T8b). group_meta: {counter: (window_ms, edge)}; labels_list: the parsed
    labels_<kHz>.json of the measured blocks (windows: rows with start_epoch, words, hq, tcx20, label and optionally
    edge; programmes: rows with start_utc and windows). Returns {'windows': row, 'programmes': row}."""
    music, prog, total = set(), set(), 0
    for lab in labels_list:
        edge_starts = set(int(w['start_epoch']) for w in lab.get('windows', []) if w.get('edge'))
        for w in lab.get('windows', []):
            if w.get('edge'):
                continue
            words = int(w.get('words', 0))
            if words > 0 and (int(w.get('hq', 0)) + int(w.get('tcx20', 0))) * 2 >= words:
                total += 1
            if w.get('label') in MUSIC_LABELS:
                music.add(int(w['start_epoch']) * 1000)
        for p in lab.get('programmes', []):
            start = utc_ms(p['start_utc']) // 1000
            for k in range(int(p['windows'])):
                s = start + k * window_s
                if s not in edge_starts and s * 1000 in music:
                    prog.add(s * 1000)
    qualified = len(prog)

    def row(window_set):
        idx = [i for i in np.flatnonzero(table.m8hi())
               if int(table.counters[i]) in group_meta
               and group_meta[int(table.counters[i])][0] in window_set and not group_meta[int(table.counters[i])][1]]
        sub = [str(res.status[i]) for i in idx]
        V = sub.count('V')
        F = sum(sub.count(s) for s in FAIL_ADJ)
        F_cons = F + sub.count('Uc')
        n_crc = V + F_cons
        accepted = len(idx)
        cap = LABEL_CAVEAT.replace('<N>', str(qualified)).replace('<M>', str(total))
        return {'accepted': accepted, 'V': V, 'F': F, 'F_cons': F_cons, 'n_crc': n_crc,
                'coverage': val_pct(n_crc / accepted) if accepted else None,
                'H_g': val_pct(ub(F_cons, n_crc)), 'A_g': val_pct(ub(F, V + F)), 'P_g': val_pct(
                    ub(F_cons, V + F_cons + sub.count('D'))),
                'tier': tier_of(n_crc, accepted), 'windows_qualified': qualified, 'windows_total': total,
                'label_caveat': cap}
    return {'windows': row(music), 'programmes': row(prog)}


# ----------------------------------------------------------------------------------------------------------------
# the pooled input of one frequency and its evaluation (3.11 order)
# ----------------------------------------------------------------------------------------------------------------
class FreqInput:
    """Everything evaluate_frequency needs. blocks: one dict per block of session-manifest.json, in session order:
    block_id, manifest_sha256, report_sha256, outputs, valid, partial, measured, reasons, b0_utc_date, start_ms,
    end_ms, in_m (the block manifest lists the frequency), read (a BlockRead for a measured block), hashes.
    table (pooled Table of the measured blocks), fail_rows, rescue and the other pooled lists are filled from the
    reads by pool_reads; a development row passes them directly."""

    def __init__(self, khz, blocks, capture_id, session_manifest_sha256=None, constants=None, pins=None,
                 interpreter=None, rf_gate='as_built', conformance=None, table=None, fail_rows=None, rescue=None,
                 anomalies=None, mixed_rx=None, conflicts=None, group_meta=None, labels=None, counter_overlap=None,
                 label_prefix='', dev=False):
        self.khz = int(khz)
        self.blocks = blocks
        self.capture_id = capture_id
        self.session_manifest_sha256 = session_manifest_sha256
        self.constants = constants
        self.pins = pins
        self.interpreter = interpreter
        self.rf_gate = rf_gate
        self.conformance = conformance
        self.table = table
        self.fail_rows = fail_rows
        self.rescue = rescue if rescue is not None else {'count': 0, 'list': [], 'choice_minus1': []}
        self.anomalies = list(anomalies or [])
        self.mixed_rx = mixed_rx
        self.conflicts = conflicts
        self.group_meta = group_meta
        self.labels = labels
        self.counter_overlap = counter_overlap
        self.label_prefix = label_prefix
        self.dev = dev


def blocks_summary(inp):
    """The `blocks` and `blocks_measured` keys of 3.8: one entry per block of session-manifest.json, measured or not."""
    entries = []
    for b in inp.blocks:
        entries.append({'block_id': b['block_id'], 'manifest_sha256': b['manifest_sha256'],
                        'report_sha256': b['report_sha256'], 'outputs': dict(sorted((b.get('outputs') or {}).items())),
                        'valid': b['valid'], 'partial': b['partial'], 'measured': bool(b['measured']),
                        'reasons': list(b['reasons']), 'b0_utc_date': b['b0_utc_date']})
    m = sum(1 for b in inp.blocks if b.get('in_m', True))
    n = sum(1 for b in inp.blocks if b['measured'])
    return entries, {'n': n, 'm': m}


def _empty_counts():
    keys = ('accepted', 'V', 'D', 'W', 'U', 'Uc', 'NF', 'N', 'audited', 'n_crc', 'n_crc_adj', 'F', 'F_cons',
            'F_nospan', 'N_c', 'x_c', 'N_c_adj', 'x_c_adj', 'N_c_aud', 'groups_per_text')
    return {'M8HI': {k: None for k in keys}, 'M8LO': {k: None for k in keys}, 'I': {'accepted': None}}


def base_truth(inp, reasons):
    blocks, bm = blocks_summary(inp)
    measured_dates = sorted(set(b['b0_utc_date'] for b in inp.blocks if b['measured'] and b['b0_utc_date']))
    nights = len(measured_dates) if measured_dates else (1 if inp.dev else 0)
    inputs = {}
    for b in inp.blocks:
        if b['measured']:
            inputs[b['block_id']] = b.get('hashes') or {
                'keys': None, 'units': None, 'units_sidecar': None, 'groups': None, 'report': None,
                'block_manifest': None}
    return {
        'anomalies': [], 'blocks': blocks, 'blocks_measured': bm, 'bounds': {k: None for k in (
            'A_c', 'A_g', 'H_c', 'H_g', 'P_c', 'P_g', 'S_bound', 'd_lo')},
        'capture_id': inp.capture_id, 'control': None, 'correlation_caveat': None, 'counts': _empty_counts(),
        'coverage': {'audit': None, 'dictionary_extended': None}, 'exposure': None, 'fb_statement': None,
        'frequency_khz': inp.khz,
        'gates': {'valid': bool(bm['n'] > 0), 'grammar': {'crc_ok': None, 'parsed': None, 'pass': None},
                  'invariance': {'ids': None, 'texts': None, 'pass': None}},
        'inputs': inputs, 'interpreter': inp.interpreter, 'measured': False, 'mixed_rx': {'count': inp.mixed_rx},
        'model_sha256': MODEL_SHA256, 'near_fill': [], 'nights': nights, 'parameters': dict(PARAMS), 'per_night': None,
        'pins': inp.pins, 'reasons': list(reasons), 'rescue': inp.rescue,
        'rf_conformance': inp.conformance, 'rf_gate': inp.rf_gate, 'role0_audit_wording': ROLE0_AUDIT_WORDING,
        'role0_gate': None, 'rr_reason': None, 'rr_result': 'RR0', 'rr_sentence': None,
        'session_manifest_sha256': inp.session_manifest_sha256, 'shares': {'D': None, 'Uc': None},
        'status_csv_sha256': None, 't8': None, 'tier': 'not measured', 'tier_c': None,
    }


class FreqOutput:
    def __init__(self, truth, status_csv=None, extras=None):
        self.truth = truth
        self.status_csv = status_csv
        self.extras = extras or {}
        self.report_text = None


def finish_truth(truth, prefix=''):
    """Fill correlation_caveat, fb_statement and the RR sentence from the other keys of the truth (and nothing else)."""
    if truth['measured']:
        if truth['bounds']['H_c'] is not None:
            truth['correlation_caveat'] = render_cav(truth)
    elif truth['control'] is not None and truth['control'].get('status') in ('failed', 'incomplete') and \
            truth['reasons'] and truth['reasons'][0].startswith('planted_control'):
        truth['fb_statement'] = render_fb3(truth)
    else:
        truth['fb_statement'] = render_fb2(truth)
    truth['rr_sentence'] = render_rr(truth)
    return truth


def pool_keys_check(reads):
    """Counters must be unique and ascending across the measured blocks in session order (3.1). Returns the sorted list
    of the counters that break this: a counter that is not greater than every counter before it in session order (a
    counter present in two blocks, a block that starts below the end of the previous one, a repeated counter in a block)."""
    viol = set()
    last = None
    for r in reads:
        cs = [int(c) for c in r.keys_counters.tolist()]
        prev = last
        for i, c in enumerate(cs):
            if (prev is not None and c <= prev) or (i > 0 and c <= cs[i - 1]):
                viol.add(c)
        if cs:
            last = max(cs) if last is None else max(last, max(cs))
    return sorted(viol)


def evaluate_frequency(inp, model, decode=None, run_codec=True):
    """Steps 1 to 9 of 3.11 for one frequency. Returns a FreqOutput (truth dict of 3.8, status csv text or None, extras
    for the text report)."""
    extras = {'record_states': None, 'tier_c_detail': None, 'role0_extras': None, 'control': None,
              'conflicts': inp.conflicts, 'decoder_calls': 0, 'pairs': 0}
    reasons = []
    measured_blocks = [b for b in inp.blocks if b['measured']]
    if inp.table is None and not measured_blocks:
        reasons = ['%s:%s' % (b['block_id'], r) for b in inp.blocks if b.get('in_m', True) for r in b['reasons']]
        truth = finish_truth(base_truth(inp, reasons))
        return FreqOutput(truth, None, extras)
    if inp.counter_overlap:
        truth = finish_truth(base_truth(inp, ['counter_overlap']))
        truth['anomalies'] = [{'name': 'counter_overlap', 'counters': list(inp.counter_overlap)}]
        return FreqOutput(truth, None, extras)
    table = inp.table
    if table is None or len(table) == 0:
        truth = finish_truth(base_truth(inp, ['zero_accepted']))
        return FreqOutput(truth, None, extras)
    # (2) block table and records, (3) grammar gate, (4) invariance gate
    parsed = parse_table(table)
    counts_rec = parsed[3]
    extras['record_states'] = {k: counts_rec[k] for k in ('crc_ok', 'crc_fail', 'incomplete')}
    g_ok, n_parsed = grammar_gate(counts_rec['crc_ok'], counts_rec['crc_fail'])
    inv_ok = invariance_gate(counts_rec['ids'], counts_rec['texts'])
    truth = base_truth(inp, [])
    truth['gates'] = {'valid': True,
                      'grammar': {'crc_ok': counts_rec['crc_ok'], 'parsed': n_parsed, 'pass': g_ok},
                      'invariance': {'ids': counts_rec['ids'], 'texts': counts_rec['texts'], 'pass': inv_ok}}
    truth['anomalies'] = list(inp.anomalies)
    if not g_ok:
        # grammar-unverified (3.10): V, D and N counts only; no localisation, no failure count, bound or tier
        res = audit_table(table, model, parsed=parsed, localise=False)
        counts = _empty_counts()
        strata = table.stratum_names()
        for st in STRATA:
            idx = np.flatnonzero(strata == st)
            counts[st].update({'accepted': int(len(idx)), 'V': int(sum(res.status[i] == 'V' for i in idx)),
                               'D': int(sum(res.status[i] == 'D' for i in idx)),
                               'N': int(sum(res.status[i] == 'N' for i in idx))})
        counts['I']['accepted'] = int((strata == 'I').sum())
        truth['counts'] = counts
        truth['reasons'] = ['grammar_unverified']
        truth['exposure'] = None
        truth = finish_truth(truth)
        return FreqOutput(truth, None, extras)
    # (5) statuses with localisation
    base = audit_table(table, model, parsed=parsed)
    extras['pairs'] = base.pairs
    cluster_level = inv_ok
    counts = count_strata(base, cluster_level)
    hi = counts['M8HI']
    truth['counts'] = counts
    truth['near_fill'] = base.near_fill
    truth['anomalies'] += base.anomalies
    csv_text = status_csv_text(base)
    truth['status_csv_sha256'] = sha256_bytes(csv_text.encode('ascii'))
    truth['exposure'] = exposure_of(base)
    # (6) planted control
    ctl = planted_control(table, model, base)
    extras['control'] = ctl
    truth['control'] = {k: ctl[k] for k in ('collateral', 'd_hat', 'd_lo', 'flagged_adj', 'flagged_cons', 'left_VD',
                                             'per_kind', 'planted', 'status')}
    if ctl['status'] != 'passed':
        truth['reasons'] = ['planted_control_failed' if ctl['status'] == 'failed' else 'planted_control_incomplete']
        truth['tier_c'] = None
        truth = finish_truth(truth)
        return FreqOutput(truth, csv_text, extras)
    # (7) bounds, tier, coverage, shares, RR
    truth['bounds'] = bounds_of(hi, ctl['d_lo'], cluster_level)
    truth['coverage'] = coverage_of(hi)
    truth['shares'] = shares_of(hi)
    truth['tier'] = tier_of(hi['n_crc'], hi['accepted'])
    if truth['tier'] == 'not measured':
        truth['reasons'] = ['tier_not_measured']
        truth['bounds'] = {k: None for k in truth['bounds']}
        truth['coverage'] = {'audit': None, 'dictionary_extended': None}
        truth['shares'] = {'D': None, 'Uc': None}
        truth = finish_truth(truth)
        return FreqOutput(truth, csv_text, extras)
    truth['measured'] = True
    if inp.blocks and not inp.dev:
        mb = [b for b in inp.blocks if b['measured']]
        consts = inp.constants
        rows = status_dict_rows(base)
        truth['per_night'] = per_night_rows(rows, mb, consts)
        if inp.labels:
            truth['t8'] = t8_rows(table, base, inp.group_meta or {}, inp.labels)
    # (8) Tier C and (9) role-0 gate: diagnostics, they never change a count
    fb4 = False
    if run_codec and table.du is not None:
        summ, detail, _rows, calls = tier_c(table, base, decode)
        truth['tier_c'] = summ
        extras['tier_c_detail'] = detail
        extras['decoder_calls'] += calls
        fb4 = summ['fb4'] is not None
    else:
        truth['tier_c'] = {'families': {f: {'k': 0, 'n': 0, 'p1_status': 'not_tested'} for f in FAMILY_NAMES},
                           'fb4': None}
    if run_codec and table.du is not None:
        gate, ex = role0_gate(table, inp.fail_rows, decode)
        truth['role0_gate'] = gate
        extras['role0_extras'] = ex
        extras['decoder_calls'] += ex['calls']
        truth['anomalies'] += ex['anomalies']
    truth['rr_result'], truth['rr_reason'] = rr_of(True, hi['F'], truth['bounds']['H_g']['value'] if truth[
        'bounds']['H_g'] else None, fb4)
    truth = finish_truth(truth)
    return FreqOutput(truth, csv_text, extras)


# ----------------------------------------------------------------------------------------------------------------
# reading a session (3.1): session-manifest.json, block manifests, reports, replay output trees
# ----------------------------------------------------------------------------------------------------------------
KEYS_REQUIRED = ('counters', 'ks', 'accepted', 'margin5', 'margin8', 'choice', 'alt_choice', 'rescue',
                 't_complete_ns', 'prev_used')
GROUPS_REQUIRED = ('counter', 'prov', 'rescue', 'mixed_rx')
HEX64 = None


def _is_hex64(s):
    return isinstance(s, str) and len(s) == 64 and all(c in '0123456789abcdef' for c in s)


def read_json_file(path):
    return json.loads(Path(path).read_bytes().decode('utf-8'))


class Session:
    def __init__(self, path, raw, data, blocks, constants, pins_list):
        self.path = Path(path)
        self.sha256 = sha256_bytes(raw)
        self.capture_id = self.sha256[:12]
        self.spec_sha256 = data['spec_sha256']
        self.blocks = blocks                  # dicts: block_id, manifest_sha256, report_sha256, manifest, report, dir
        self.constants = constants
        self.pins_list = pins_list


def load_session(manifest_path, out_root, blocks_dir=None):
    """Read session-manifest.json and every block it names (3.1). Raises Refusal (run level, exit 2) with
    session_manifest_missing, session_manifest_malformed, block_not_in_manifest, manifest_mismatch or
    constants_mismatch. The audit reads, for each block, exactly the report the manifest names (a second report of a
    block is never read)."""
    manifest_path = Path(manifest_path)
    out_root = Path(out_root)
    blocks_dir = Path(blocks_dir) if blocks_dir is not None else HERE / 'blocks'
    if not manifest_path.is_file():
        raise Refusal('session_manifest_missing', {'path': str(manifest_path)})
    raw = manifest_path.read_bytes()
    try:
        data = json.loads(raw.decode('utf-8'))
        ok = (isinstance(data, dict) and data.get('version') == 1 and _is_hex64(data.get('spec_sha256'))
              and isinstance(data.get('blocks'), list) and len(data['blocks']) > 0
              and all(isinstance(b, dict) and isinstance(b.get('block_id'), str) and _is_hex64(b.get('manifest_sha256'))
                      and _is_hex64(b.get('report_sha256')) for b in data['blocks']))
        ids = [b['block_id'] for b in data['blocks']] if ok else []
        ok = ok and len(set(ids)) == len(ids)
    except (ValueError, UnicodeDecodeError):
        ok = False
    if not ok:
        raise Refusal('session_manifest_malformed', {'path': str(manifest_path)})
    names = set(b['block_id'] for b in data['blocks'])
    if out_root.is_dir():
        for d in sorted(out_root.iterdir()):
            if d.is_dir() and d.name not in names and ((d / 'report.json').is_file() or (d / 'block.json').is_file()):
                raise Refusal('block_not_in_manifest', {'directory': d.name})
    blocks = []
    constants = None
    pins_list = []
    for b in data['blocks']:
        bid = b['block_id']
        mpath = blocks_dir / bid / 'manifest.json'
        if not mpath.is_file():
            raise Refusal('manifest_mismatch', {'what': 'block manifest missing', 'block': bid})
        mraw = mpath.read_bytes()
        if sha256_bytes(mraw) != b['manifest_sha256']:
            raise Refusal('manifest_mismatch', {'what': 'block manifest sha256', 'block': bid})
        bdir = out_root / bid
        rpath = bdir / 'report.json'
        if not rpath.is_file():
            raise Refusal('manifest_mismatch', {'what': 'report.json missing', 'block': bid})
        rraw = rpath.read_bytes()
        if sha256_bytes(rraw) != b['report_sha256']:
            raise Refusal('manifest_mismatch', {'what': 'report.json sha256', 'block': bid})
        try:
            manifest = json.loads(mraw.decode('utf-8'))
            report = json.loads(rraw.decode('utf-8'))
        except (ValueError, UnicodeDecodeError):
            raise Refusal('manifest_mismatch', {'what': 'unreadable block manifest or report', 'block': bid})
        jpath = bdir / 'block.json'
        copy = None
        if jpath.is_file():
            try:
                copy = json.loads(jpath.read_bytes().decode('utf-8')).get('manifest')
            except (ValueError, UnicodeDecodeError, AttributeError):
                copy = None
        if copy != manifest:
            raise Refusal('manifest_mismatch', {'what': 'block.json copy differs from the committed manifest',
                                                'block': bid})
        if report.get('spec_sha256') != data['spec_sha256']:
            raise Refusal('manifest_mismatch', {'what': 'report spec_sha256 differs from session-manifest.json',
                                                'block': bid})
        consts = report.get('constants')
        if constants is not None and consts != constants:
            raise Refusal('constants_mismatch', {'block': bid, 'what': 'constants differ across blocks'})
        if consts != EXPECTED_CONSTANTS:
            raise Refusal('constants_mismatch', {'block': bid, 'constants': consts})
        constants = consts
        if float(consts['ACCEPT_MARGIN']) != accept_margin_of_module() or float(consts['ACCEPT_MARGIN']) != 5.0:
            raise Refusal('constants_mismatch', {'block': bid, 'what': 'ACCEPT_MARGIN'})
        listed = set(int(x) for x in manifest.get('frequencies_khz', []))
        freqs = report.get('frequencies')
        if not isinstance(freqs, dict):
            raise Refusal('manifest_mismatch', {'what': 'report.json has no frequencies', 'block': bid})
        for k in freqs:
            if int(k) not in listed:
                raise Refusal('block_not_in_manifest', {'block': bid, 'frequency_khz': int(k)})
        if isinstance(report.get('pins'), dict):
            pins_list.append(report['pins'])
        blocks.append({'block_id': bid, 'manifest_sha256': b['manifest_sha256'], 'report_sha256': b['report_sha256'],
                       'manifest': manifest, 'report': report, 'dir': bdir, 'listed': listed})
    return Session(manifest_path, raw, data, blocks, constants, pins_list)


class BlockRead:
    """One measured frequency-block as the audit reads it (3.1)."""

    def __init__(self):
        self.keys_counters = None
        self.table = None
        self.fail_rows = None
        self.rescue = {'count': 0, 'list': [], 'choice_minus1': []}
        self.anomalies = []
        self.mixed_rx = []
        self.conflicts = []
        self.group_meta = {}
        self.labels = None
        self.hashes = {}


def _read_npz(path, names):
    with np.load(path, allow_pickle=False) as z:
        return {k: z[k] for k in names if k in z.files}, list(z.files)


def _jf(x):
    x = float(x)
    return x if math.isfinite(x) else None


def rescue_rule(choice, alt_choice, margin5):
    """Rule LA (1.2): rescue = 1 iff choice == -1 and alt_choice >= 1 and margin5 >= ACCEPT_MARGIN (5.0), the margin
    tested on its float32 value. Arrays or scalars in, int64 array out."""
    c = np.asarray(choice).astype(np.int64)
    a = np.asarray(alt_choice).astype(np.int64)
    m = np.asarray(margin5).astype(np.float32)
    return ((c == -1) & (a >= 1) & (m >= np.float32(M8_MIN))).astype(np.int64)


def read_frequency_block(bdir, khz, report, entry, manifest_sha256, report_sha256, manifest_path=None):
    """Read frequency khz of the block output tree bdir (3.1). entry is report['frequencies'][str(khz)]. Returns a
    BlockRead or raises Refusal: run level manifest_mismatch (a hash that fails), or block level (run_level False) with
    reasons legacy_choice, margin8_missing, missing_column_<name>, units_incomplete (counters in detail)."""
    bdir = Path(bdir)
    khz = int(khz)
    outputs = entry.get('outputs') or {}

    def checked(name, required):
        p = bdir / name
        listed = outputs.get(name)
        if listed is None:
            if required:
                raise Refusal('manifest_mismatch', {'what': 'output not listed in report.json', 'file': name})
            return p if p.is_file() else None, None
        if not p.is_file() or sha256_file(p) != listed:
            raise Refusal('manifest_mismatch', {'what': 'outputs sha256', 'file': name})
        return p, listed

    kp, ksha = checked('keys_%d.npz' % khz, True)
    up, usha = checked('units_%d.npz' % khz, True)
    sp, ssha = checked('units_%d.json' % khz, False)
    gp, gsha = checked('groups_%d.csv' % khz, False)
    if sp is None or not sp.is_file():
        raise Refusal('manifest_mismatch', {'what': 'units sidecar missing', 'file': 'units_%d.json' % khz})
    side = json.loads(sp.read_bytes().decode('utf-8'))
    cutoff = side.get('cutoff') or {}
    if (int(side.get('frequency_khz', -1)) != khz or cutoff.get('D_MS') != 4000 or cutoff.get('LAMBDA_MS') != 0
            or side.get('npz_sha256') != sha256_file(up)):
        raise Refusal('manifest_mismatch', {'what': 'units sidecar check', 'file': 'units_%d.json' % khz})
    if gp is None or not gp.is_file():
        raise Refusal('missing_column_counter', {'what': 'groups file missing'}, run_level=False)
    read = BlockRead()
    read.hashes = {'keys': ksha, 'units': usha, 'units_sidecar': ssha if ssha else sha256_file(sp),
                   'groups': gsha if gsha else sha256_file(gp), 'report': report_sha256,
                   'block_manifest': manifest_sha256}
    reasons, detail = [], {}
    # keys file
    kz, kfiles = _read_npz(kp, KEYS_REQUIRED)
    missing_fixed = [k for k in ('counters', 'ks', 'accepted', 'margin5', 't_complete_ns', 'prev_used') if k not in kz]
    if missing_fixed:
        raise ValueError('keys file lacks %s' % ','.join(missing_fixed))
    if 'margin8' not in kz:
        reasons.append('margin8_missing')
    if any(k not in kz for k in ('choice', 'alt_choice', 'rescue')):
        reasons.append('legacy_choice')
        detail['legacy'] = 'keys file without the rule LA fields'
    keys = None
    if not reasons:
        keys = {'counters': kz['counters'].astype(np.int64), 'ks': kz['ks'].astype(np.uint8),
                'accepted': kz['accepted'].astype(bool), 'margin5': kz['margin5'].astype(np.float32),
                'margin8': kz['margin8'].astype(np.float32), 'choice': kz['choice'].astype(np.int64),
                'alt_choice': kz['alt_choice'].astype(np.int64), 'rescue': kz['rescue'].astype(np.int64)}
        bad = (keys['choice'] > 0) | (keys['accepted'] & (keys['choice'] == -1))
        if bool(bad.any()):
            reasons.append('legacy_choice')
            detail['legacy_counters'] = [int(c) for c in keys['counters'][bad]]
    # groups file
    with open(gp, newline='') as f:
        rd = csv.DictReader(f)
        header = list(rd.fieldnames or [])
        grows = list(rd)
    need = list(GROUPS_REQUIRED)
    if (bdir / ('labels_%d.json' % khz)).is_file():
        need += ['window_ms', 'edge']
    for name in need:
        if name not in header:
            reasons.append('missing_column_%s' % name)
    if reasons:
        raise Refusal(reasons, detail, run_level=False)
    # units
    uz, _ = _read_npz(up, ('counters', 'phases', 'du', 'held', 'in_time'))
    ucount = uz['counters'].astype(np.int64)
    uphase = uz['phases'].astype(np.int64)
    usable = uz['held'].astype(bool) & uz['in_time'].astype(bool)
    index = {}
    for j in np.flatnonzero(usable):
        index[(int(ucount[j]), int(uphase[j]))] = int(j)
    read.conflicts = sorted(set(int(c) for c in ucount[uz['in_time'].astype(bool) & ~uz['held'].astype(bool)]))
    # the padding rule: the union of the counters of both files; a counter with a units row and no keys row has
    # accepted false and ks = 0 and no entry in the block table (accepted groups come from the keys rows only)
    union = np.union1d(keys['counters'], ucount)
    acc_rows = np.flatnonzero(keys['accepted'])
    missing = [int(keys['counters'][i]) for i in acc_rows if any((int(keys['counters'][i]), p) not in index
                                                                  for p in range(3))]
    if missing:
        raise Refusal('units_incomplete', {'counters': missing}, run_level=False)
    pad = {'union_counters': int(len(union)), 'padded': int(len(union) - len(keys['counters']))}
    read.keys_counters = keys['counters']
    n = len(acc_rows)
    du = np.zeros((n, 3, 716), np.uint8)
    for r, i in enumerate(acc_rows):
        for p in range(3):
            du[r, p] = uz['du'][index[(int(keys['counters'][i]), p)]]
    mg = gka_positions()
    modes = du[:, :, :][:, :, mg].reshape(n, 60) if n else np.zeros((0, 60), np.uint8)
    read.table = Table(keys['counters'][acc_rows], keys['ks'][acc_rows], keys['margin8'][acc_rows].astype(np.float64),
                       du[:, :, 698:714], modes, du=du, present=np.ones((n, 3), bool))
    # rows with choice -1: the audit failures of 4.5 (their units exist)
    fidx = np.flatnonzero(keys['choice'] == -1)
    fdu = np.zeros((len(fidx), 3, 716), np.uint8)
    fpresent = np.zeros((len(fidx), 3), bool)
    for r, i in enumerate(fidx):
        for p in range(3):
            j = index.get((int(keys['counters'][i]), p))
            if j is not None:
                fdu[r, p] = uz['du'][j]
                fpresent[r, p] = True
    read.fail_rows = {'counters': keys['counters'][fidx], 'ks': keys['ks'][fidx], 'du': fdu, 'present': fpresent}
    # rescue: the stored field is the count; the rule is recomputed and a difference is an anomaly (1.2)
    rule = rescue_rule(keys['choice'], keys['alt_choice'], keys['margin5'])
    stored = keys['rescue']
    mism = set(int(c) for c in keys['counters'][rule != stored])
    byc = {}
    for r in grows:
        try:
            byc[int(r['counter'])] = r
        except (KeyError, ValueError):
            continue
    for i, c in enumerate(keys['counters'].tolist()):
        r = byc.get(c)
        if r is not None and str(r.get('rescue', '')) not in ('', str(int(stored[i]))):
            mism.add(int(c))
    if mism:
        read.anomalies.append({'name': 'rescue_field_mismatch', 'counters': sorted(mism)})
    read.rescue = {
        'count': int(stored.sum()),
        'list': [{'accepted': bool(keys['accepted'][i]), 'alt_choice': int(keys['alt_choice'][i]),
                  'choice': int(keys['choice'][i]), 'counter': int(keys['counters'][i]),
                  'margin5': _jf(keys['margin5'][i]), 'margin8': _jf(keys['margin8'][i])}
                 for i in np.flatnonzero(stored == 1)],
        'choice_minus1': [{'accepted': bool(keys['accepted'][i]), 'alt_choice': int(keys['alt_choice'][i]),
                           'counter': int(keys['counters'][i]), 'margin5': _jf(keys['margin5'][i])} for i in fidx],
    }
    # prov against margin8 (T9; no effect on a status)
    bad = []
    for i, c in enumerate(keys['counters'].tolist()):
        r = byc.get(c)
        if r is None:
            continue
        if (str(r.get('prov', '')) == 'idle') != bool(np.isposinf(keys['margin8'][i])):
            bad.append(int(c))
    if bad:
        read.anomalies.append({'name': 'prov_margin8_inconsistent', 'counters': sorted(bad)})
    if read.conflicts:
        read.anomalies.append({'name': 'unit_conflicts', 'counters': list(read.conflicts)})
    read.mixed_rx = sorted(int(r['counter']) for r in grows if str(r.get('mixed_rx', '')) == '1')
    if 'window_ms' in header and 'edge' in header:
        for r in grows:
            try:
                read.group_meta[int(r['counter'])] = (int(r['window_ms']), str(r['edge']) == '1')
            except ValueError:
                continue
    lp = bdir / ('labels_%d.json' % khz)
    if lp.is_file():
        read.labels = read_json_file(lp)
    read.padding = pad
    return read


def gka_positions():
    """The (3, 60)-shaped index arrays of the mode bytes of one group: du[phase][MODE_POSITIONS]."""
    return np.array(pinned().gka.MODE_POSITIONS)


def b0_date(manifest):
    return str(manifest['start_utc'])[:10]


def entries_for_frequency(session, khz):
    """The `blocks` of a FreqInput for frequency khz, in session order (3.1): reads every block that lists the
    frequency and has a report entry; valid false or partial true means NOT MEASURED without reading a file."""
    entries = []
    reads = []
    for b in session.blocks:
        man, rep = b['manifest'], b['report']
        e = {'block_id': b['block_id'], 'manifest_sha256': b['manifest_sha256'], 'report_sha256': b['report_sha256'],
             'outputs': {}, 'valid': None, 'partial': None, 'measured': False, 'reasons': [],
             'b0_utc_date': b0_date(man), 'start_ms': utc_ms(man['start_utc']), 'end_ms': utc_ms(man['end_utc']),
             'in_m': khz in b['listed'], 'read': None, 'hashes': None}
        entry = rep['frequencies'].get(str(khz))
        if khz not in b['listed'] or entry is None:
            e['reasons'] = ['absent']
            entries.append(e)
            continue
        e['outputs'] = dict(entry.get('outputs') or {})
        e['valid'], e['partial'] = bool(entry['valid']), bool(entry['partial'])
        if entry['valid'] is False:
            e['reasons'].append('valid_false')
        if entry['partial'] is True:
            e['reasons'].append('partial')
        if not e['reasons']:
            try:
                rd = read_frequency_block(b['dir'], khz, rep, entry, b['manifest_sha256'], b['report_sha256'])
                e['measured'] = True
                e['read'] = rd
                e['hashes'] = rd.hashes
                reads.append(rd)
            except Refusal as r:
                if r.run_level:
                    raise
                e['reasons'] = list(r.reasons)
                e['detail'] = r.detail
        entries.append(e)
    return entries, reads


def pool_reads(reads):
    """Pool the measured blocks of a frequency in session order: the Table (block index = position among the measured
    blocks), the fail rows, rescue lists, anomalies, mixed_rx count and conflicts. Returns (table or None, extra dict,
    overlap list)."""
    if not reads:
        return None, {}, None
    viol = pool_keys_check(reads)
    parts = []
    for bi, r in enumerate(reads):
        t = r.table
        parts.append(Table(t.counters, t.ks, t.margin8, t.tails, t.modes, np.full(len(t), bi), t.du, t.present))
    table = Table(np.concatenate([p.counters for p in parts]), np.concatenate([p.ks for p in parts]),
                  np.concatenate([p.margin8 for p in parts]), np.concatenate([p.tails for p in parts]),
                  np.concatenate([p.modes for p in parts]), np.concatenate([p.block for p in parts]),
                  np.concatenate([p.du for p in parts]), np.concatenate([p.present for p in parts]))
    fr = [r.fail_rows for r in reads]
    fail_rows = {k: np.concatenate([f[k] for f in fr]) for k in ('counters', 'ks', 'du', 'present')}
    rescue = {'count': sum(r.rescue['count'] for r in reads),
              'list': sum((r.rescue['list'] for r in reads), []),
              'choice_minus1': sum((r.rescue['choice_minus1'] for r in reads), [])}
    anomalies = {}
    for r in reads:
        for a in r.anomalies:
            anomalies.setdefault(a['name'], set()).update(a['counters'])
    anomalies = [{'name': k, 'counters': sorted(v)} for k, v in sorted(anomalies.items())]
    extra = {'fail_rows': fail_rows, 'rescue': rescue, 'anomalies': anomalies,
             'mixed_rx': sum(len(r.mixed_rx) for r in reads), 'conflicts': sum(len(r.conflicts) for r in reads),
             'group_meta': {c: m for r in reads for c, m in r.group_meta.items()},
             'labels': [r.labels for r in reads if r.labels is not None]}
    overlap = viol if viol else None
    return table, extra, overlap


# ----------------------------------------------------------------------------------------------------------------
# the text report (3.8, 6.3): sentences, then T1 to T11
# ----------------------------------------------------------------------------------------------------------------
SBOUND_SENTENCE = (
    'S-bound (supplementary, coverage-free, group level): u(F_cons, accepted M8HI) / d_lo with d_lo of the planted-error '
    'control (4.1); joint confidence at least 90 % (two 95 % one-sided pieces). It covers wrong keys of the planted kinds '
    'that fell into N. It assumes that real wrong keys are detected at the planted rate d_lo. Planted keys are random in '
    'bytes 12-15 and drawn uniformly over M8HI; real solver errors are LM-plausible alternatives and not uniform (the '
    'planted groups include baseline-N groups).')


def _v(x):
    if x is None:
        return '-'
    if isinstance(x, float):
        return '%.2f' % x
    return str(x)


def _table(title, headers, rows):
    cols = [list(map(_v, [h] + [r[i] for r in rows])) for i, h in enumerate(headers)]
    widths = [max(len(c) for c in col) for col in cols]
    lines = [title]
    for ri in range(len(rows) + 1):
        lines.append('  '.join(cols[ci][ri].ljust(widths[ci]) for ci in range(len(headers))).rstrip())
    return lines


def _pct(d):
    return '-' if d is None else '%.2f' % d['pct']


def render_report_text(truth, status_csv=None, extras=None, blocks=None, constants=None, prefix=''):
    """role1_report_<kHz>.txt: the sentences of 6.5, 6.6 and 6.9 and the tables T1 to T11, generated from the JSON
    (and, for T2, T4 and T10, from status_<kHz>.csv, the report constants and the block manifests)."""
    extras = extras or {}
    L = []
    t = truth
    L.append('ROLE1 AUDIT, role-1 key bytes 12-15, %s kHz, capture %s' % (t['frequency_khz'], t['capture_id']))
    L.append('measured: %s; tier: %s; rf_gate: %s' % (str(t['measured']).lower(), t['tier'], t['rf_gate']))
    if t['reasons']:
        L.append('reasons: ' + '; '.join(t['reasons']))
    L.append('')
    L.append('== Sentences (6.5, 6.6, 6.9)')
    for s in headline_parts(t):
        L.append(s)
    for k, s in fb_sentences(t).items():
        L.append(s)
    L.append(render_rr(t))
    if t['rf_gate'] == 'as_built' and t['measured']:
        L.append(fill(TEMPLATES['RFS_as_built'], t))      # 6.9: the RR sentence is followed by the RFS sentence
    c = t['counts']
    hi, lo = c['M8HI'], c['M8LO']
    L.append('')
    keys = ['accepted', 'V', 'D', 'W', 'U', 'Uc', 'NF', 'N', 'audited', 'n_crc', 'F', 'F_cons', 'F_nospan',
            'n_crc_adj', 'groups_per_text', 'N_c', 'x_c', 'N_c_adj', 'x_c_adj', 'N_c_aud']
    rows = [[k, hi[k], lo[k]] for k in keys]
    rows.append(['I (idle, counts only)', c['I']['accepted'], '-'])
    rows.append(['coverage (CRC) %', _pct(t['coverage']['audit']), '-'])
    rows.append(['coverage (audited) %', _pct(t['coverage']['dictionary_extended']), '-'])
    rows.append(['D share %', _pct(t['shares']['D']), '-'])
    rows.append(['Uc share %', _pct(t['shares']['Uc']), '-'])
    L += _table('T1 Population and bounds (M8HI carries the bounds; M8LO and I carry counts only)',
                ['field', 'M8HI', 'M8LO'], rows)
    b = t['bounds']
    L.append('H_g (headline) %s %%; A_g %s %%; P_g %s %%' % (_pct(b['H_g']), _pct(b['A_g']), _pct(b['P_g'])))
    L.append('cluster-level sensitivity: H_c %s %%; A_c %s %%; P_c %s %%' % (_pct(b['H_c']), _pct(b['A_c']), _pct(b['P_c'])))
    L.append('S-bound %s %% (d_lo %s %%)' % (_pct(b['S_bound']), _pct(b['d_lo'])))
    L.append(SBOUND_SENTENCE)
    L.append('tier: %s' % t['tier'])
    if t['correlation_caveat']:
        L.append(t['correlation_caveat'])
    # T2, T4, T10 from status_<kHz>.csv
    rows_s = parse_status_csv(status_csv) if status_csv else []
    L.append('')
    L.append('T2 Localisation')
    ws = [r for r in rows_s if r['status'] == 'W']
    if ws:
        L += _table('W groups', ['counter', 'stratum', 'col', 'bytes', 'gain', 'crc_valid_repairs'],
                    [[r['counter'], r['stratum'], r['repair_col'], r['repair_bytes'], r['repair_gain'],
                      r['crc_valid_repairs']] for r in ws])
    else:
        L.append('W groups: none')
    hist = [0] * 16
    for r in ws:
        for part in r['repair_bytes'].split('+'):
            if part != '':
                hist[int(part)] += 1
    L.append('byte histogram of W repairs (bytes 0..15): ' + ' '.join(str(h) for h in hist))
    nf = t['near_fill']
    if nf:
        L += _table('near-fill list', ['counter', 'phase', 'fill_bytes', 'differing_positions', 'note'],
                    [[e['counter'], e['phase'], e['fill_bytes'], ','.join(str(x) for x in e['differing_positions']),
                      'role-0 key suspect' if any(x < 12 for x in e['differing_positions']) else ''] for e in nf])
    else:
        L.append('near-fill list: none')
    L.append('rescue: count %s' % t['rescue']['count'])
    for e in t['rescue']['list']:
        L.append('  rescue counter %s choice %s alt_choice %s margin5 %s margin8 %s accepted %s' % (
            e['counter'], e['choice'], e['alt_choice'], _v(e['margin5']), _v(e['margin8']), str(e['accepted']).lower()))
    for e in t['rescue']['choice_minus1']:
        L.append('  choice -1: counter %s alt_choice %s margin5 %s' % (e['counter'], e['alt_choice'], _v(e['margin5'])))
    nos = [r['counter'] for r in rows_s if r['status'] in ('W', 'Uc', 'U') and r['span12_15'] == '0']
    L.append('F_nospan groups: ' + (', '.join(nos) if nos else 'none'))
    # T3
    L.append('')
    ex = t['exposure']
    if ex is None:
        L.append('T3 Exposure: not available')
    else:
        w = ex['role1_acelp_words']
        L += _table('T3 Exposure (role-1 ACELP fill words from the mode bytes)', ['stratum', 'words'],
                    [['M8HI', w['M8HI']], ['M8LO', w['M8LO']], ['I', w['I']], ['all', w['all']]])
        for st in STRATA:
            L.append('  %s by status: %s' % (st, ', '.join('%s %d' % kv for kv in sorted(ex['by_status'][st].items()))))
        L.append('  M8LO share of all role-1 fill words: %s %%' % _pct(ex['m8lo_share']))
        L.append('  role-2 / role-3 ACELP words of M8LO groups (upper bound of the solved slots RF conceals): %s / %s' % (
            ex['role2_acelp_words_M8LO'], ex['role3_acelp_words_M8LO']))
    # T4
    L.append('')
    if rows_s and blocks and constants:
        t0 = min(bk['start_ms'] for bk in blocks)
        bins, bands = {}, {'[5,10)': [0, 0], '[10,20)': [0, 0], '[20,inf)': [0, 0]}
        for r in rows_s:
            if r['stratum'] != 'M8HI':
                continue
            k = (group_time_ms(int(r['counter']), constants) - t0) // 1800000
            aud = r['status'] in AUDITED_STATUSES
            bins.setdefault(k, [0, 0])[0 if aud else 1] += 1
            m8 = float(r['margin8'])
            band = '[5,10)' if m8 < 10 else ('[10,20)' if m8 < 20 else '[20,inf)')
            bands[band][0 if aud else 1] += 1
        L += _table('T4 Representativeness (accepted M8HI; counts only)', ['30-minute block', 'audited', 'not audited'],
                    [[k, v[0], v[1]] for k, v in sorted(bins.items())])
        L += _table('T4 by M8 band', ['band', 'audited', 'not audited'], [[k, v[0], v[1]] for k, v in bands.items()])
    else:
        L.append('T4 Representativeness: not available (no status table or no session)')
    # T6
    L.append('')
    ctl = t['control']
    if ctl is None:
        L.append('T6 Planted-error control: not run')
    else:
        L.append('T6 Planted-error control (4.1): status %s; planted %s; flagged adjudicated %s; flagged conservative %s; '
                 'left V or D %s; d_hat %s; d_lo %s %%' % (ctl['status'], ctl['planted'], _v(ctl['flagged_adj']),
                                                         _v(ctl['flagged_cons']), _v(ctl['left_VD']),
                                                         _v(ctl['d_hat']), _pct(t['bounds']['d_lo'])))
        if ctl['per_kind']:
            L += _table('per kind', ['kind', 'planted', 'flagged_adj', 'flagged_cons', 'left_VD', 'N'],
                        [[k] + [v[x] for x in ('planted', 'flagged_adj', 'flagged_cons', 'left_VD', 'N')]
                         for k, v in ctl['per_kind'].items()])
        if ctl['collateral']:
            L.append('collateral (unplanted V or D groups whose status changed): ' + ', '.join(
                '%s %s' % kv for kv in sorted(ctl['collateral'].items())))
            L.append('neighbour-became-W: %s' % ctl['collateral'].get('to_W', 0))
    L.append('shuffled-key unit test (4.2): part of the stage-2 test suite (TS22), not part of the capture report')
    # T7
    L.append('')
    tc = t['tier_c']
    if tc is None:
        L.append('T7 Tier C: not run')
    else:
        L += _table('T7 Tier C codec gate (4.3; diagnostic, never in a bound)', ['family', 'n (M8HI V tested)', 'k flagged',
                                                                                 'P1'],
                    [[f, tc['families'][f]['n'], tc['families'][f]['k'], tc['families'][f]['p1_status']]
                     for f in FAMILY_NAMES])
        for f in FAMILY_NAMES:
            if tc['families'][f]['p1_status'] == 'not_tested':
                L.append('P1 not tested for %s (n = %d)' % (f, tc['families'][f]['n']))
        det = extras.get('tier_c_detail')
        if det:
            L += _table('tested and codec-flagged by family, stratum and status',
                        ['family', 'stratum', 'status', 'tested', 'flagged'],
                        [[f, s, st, v['tested'], v['flagged']] for (f, s, st), v in sorted(det.items())])
    L.append('Tier D reference labels: not run (pending decision R9)')
    # T8
    L.append('')
    t8 = t['t8']
    if t8 is None:
        L.append('T8 Music-programme subset: not measured (labels file absent)')
    else:
        for name, row in (('T8 (music windows)', t8['windows']), ('T8b (windows inside programmes)', t8['programmes'])):
            L.append('%s: accepted %s, V %s, F_cons %s, n_crc %s, H_g %s %%, A_g %s %%, P_g %s %%, tier %s' % (
                name, row['accepted'], row['V'], row['F_cons'], row['n_crc'], _pct(row['H_g']), _pct(row['A_g']),
                _pct(row['P_g']), row['tier']))
            L.append('  windows_qualified %s of windows_total %s' % (row['windows_qualified'], row['windows_total']))
            L.append('  ' + row['label_caveat'])
    # T9
    L.append('')
    L.append('T9 Gates, records and inputs')
    g = t['gates']
    rs = extras.get('record_states')
    if rs:
        L.append('record states: crc_ok %d, crc_fail %d, incomplete %d' % (rs['crc_ok'], rs['crc_fail'], rs['incomplete']))
    L.append('grammar gate (3.10): crc_ok %s of parsed %s, pass %s' % (_v(g['grammar']['crc_ok']), _v(g['grammar']['parsed']),
                                                                      _v(g['grammar']['pass'])))
    L.append('ids %s, texts %s' % (_v(g['invariance']['ids']), _v(g['invariance']['texts'])))
    if g['invariance']['pass'] is False:
        L.append('cluster_id_invariance failed: the cluster-level line is withdrawn')
    L.append('parameters: ' + ', '.join('%s=%s' % kv for kv in sorted(t['parameters'].items())))
    L.append('pins: ' + ('not recorded' if t['pins'] is None else json.dumps(t['pins'], sort_keys=True)))
    L.append('interpreter: ' + ('not recorded' if t['interpreter'] is None else json.dumps(t['interpreter'], sort_keys=True)))
    L.append('session-manifest.json sha256: %s' % _v(t['session_manifest_sha256']))
    bm = t['blocks_measured']
    L.append('%d of %d blocks measured' % (bm['n'], bm['m']))
    L += _table('blocks', ['block_id', 'b0_utc_date', 'valid', 'partial', 'measured', 'reasons'],
                [[e['block_id'], e['b0_utc_date'], e['valid'], e['partial'], str(e['measured']).lower(),
                  ','.join(e['reasons'])] for e in t['blocks']])
    for bid, h in sorted(t['inputs'].items()):
        L.append('inputs %s: %s' % (bid, ', '.join('%s=%s' % kv for kv in sorted(h.items()))))
    if t['anomalies']:
        for a in t['anomalies']:
            L.append('anomaly %s: %s' % (a['name'], ', '.join(str(x) for x in a['counters'])))
    else:
        L.append('anomalies: none')
    L.append('conflicts (units with in_time true and held false): %s' % _v(extras.get('conflicts')))
    L.append('rescue count: %s' % t['rescue']['count'])
    L.append('mixed-receiver groups: %s' % _v(t['mixed_rx']['count']))
    L.append('V count (groups whose role-0 key ks[0..10] has a CRC witness, pending decision R11): %s' % _v(hi['V']))
    L.append('role0_audit_wording: ' + t['role0_audit_wording'])
    # T10
    L.append('')
    pn = t['per_night']
    if pn is None:
        L.append('T10 Per-night companion: not available')
    else:
        L += _table('T10 Per-night companion (no bound)',
                    ['night', 'blocks', 'accepted_M8HI', 'V', 'D', 'W', 'U', 'Uc', 'NF', 'N', 'n_crc',
                     'clusters_seen', 'clusters_first_seen'],
                    [[r[k] for k in ('night', 'blocks', 'accepted_M8HI', 'V', 'D', 'W', 'U', 'Uc', 'NF', 'N', 'n_crc',
                                     'clusters_seen', 'clusters_first_seen')] for r in pn])
    # T11
    L.append('')
    r0 = t['role0_gate']
    if r0 is None:
        L.append('T11 Role-0 transform codec gate: not run')
    else:
        rows11 = []
        for name in ('M8HI', 'M8LO', 'I', 'audit_failed'):
            e = r0.get(name)
            if e is None:
                continue
            rows11.append([name, e['groups_tested'], ', '.join('%s %d' % kv for kv in sorted(e['words'].items())),
                           ', '.join('%s %d' % kv for kv in sorted(e['flagged_frames'].items())) or '0',
                           e['groups_with_flag']])
        L += _table('T11 Role-0 transform codec gate (4.5; report only)',
                    ['row', 'groups tested', 'role-0 words decoded', 'flagged frames', 'groups with a flag'], rows11)
        nt = [(n, r0[n]) for n in ('M8HI', 'M8LO', 'I') if r0.get(n) is not None and 'groups_no_transform_word' in r0[n]]
        if nt:
            L.append('groups_no_transform_word (not tested; role-0 words of modes 0xE8-0xF7 in brackets): ' + ', '.join(
                '%s %d [%d]' % (n, e['groups_no_transform_word'], e['no_transform_e8f7_words']) for n, e in nt))
    L.append('')
    text = '\n'.join(L) + '\n'
    return prefix + text if prefix else text


# ----------------------------------------------------------------------------------------------------------------
# outputs (3.8, 3.13)
# ----------------------------------------------------------------------------------------------------------------
def write_text(path, text):
    Path(path).write_bytes(text.encode('ascii'))


def write_frequency_outputs(out_dir, out, blocks=None, constants=None, prefix=''):
    """Write role1_truth_<kHz>.json, status_<kHz>.csv (when the statuses are published) and role1_report_<kHz>.txt."""
    out_dir = Path(out_dir)
    khz = out.truth['frequency_khz']
    files = {}
    names = {'role1_truth_%d.json' % khz: dumps_json(out.truth)}
    if out.status_csv is not None:
        names['status_%d.csv' % khz] = out.status_csv
    out.report_text = render_report_text(out.truth, out.status_csv, out.extras, blocks, constants, prefix)
    names['role1_report_%d.txt' % khz] = out.report_text
    for name, text in names.items():
        write_text(out_dir / name, text)
        files[name] = sha256_bytes(text.encode('ascii'))
    return files


def write_refusal(out_dir, reasons):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    write_text(out_dir / 'role1_refusal.json', dumps_json({'reasons': list(reasons)}))


def check_rf_gate(rf_gate, conformance_id, conformance_sha, root=ROOT, receiver_m8_sha=None):
    """--rf-gate gated needs the conformance test id and sha256 and a receiver_m8.py row in the pin table (3.12);
    until the pin script adds the row it is refused. Returns the rf_conformance key value."""
    if rf_gate == 'as_built':
        return None
    sha = RECEIVER_M8_SHA256 if receiver_m8_sha is None else receiver_m8_sha
    if not conformance_id or not conformance_sha:
        raise Refusal('rf_gate_refused', {'what': 'gated needs --conformance-test and --conformance-sha'})
    if sha is None:
        raise Refusal('rf_gate_refused', {'what': 'no receiver_m8.py row in the pin table (3.12)'})
    p = Path(root) / RECEIVER_M8_PATH
    if not p.is_file() or sha256_file(p) != sha:
        raise Refusal('rf_gate_refused', {'what': 'receiver_m8.py does not match its pin row'})
    return {'id': conformance_id, 'sha256': conformance_sha}


def run_audit(session_manifest, out_root, out_dir, rf_gate='as_built', conformance_id=None, conformance_sha=None,
              jobs=1, root=ROOT, blocks_dir=None, interpreter=None, hard_pins=None, traced_sha=None, decode=None,
              receiver_m8_sha=None, run_codec=True):
    """The audit of 3.13. Returns the exit code: 0 (every frequency ran), 2 (a refusal before any frequency ran;
    role1_refusal.json is the only output), 3 (an internal error; nothing is written)."""
    t_start = time.time()
    out_dir = Path(out_dir)
    root = Path(root)
    try:
        try:
            check_rf = check_rf_gate(rf_gate, conformance_id, conformance_sha, root, receiver_m8_sha)
            pre = check_environment(root, hard_pins, traced_sha, interpreter)
            if pre:
                raise Refusal(pre)
            session = load_session(session_manifest, out_root, blocks_dir)
            late = check_environment(root, hard_pins, traced_sha, interpreter, session.pins_list)
            if late:
                raise Refusal(late)
        except Refusal as r:
            write_refusal(out_dir, r.reasons)
            return 2
        interp = current_interpreter() if interpreter is None else interpreter
        pins_result = {'result': 'ok', 'table': pin_table(True)}
        model = load_model(root)
        freqs = sorted(set(int(k) for b in session.blocks for k in b['report']['frequencies']))
        out_dir.mkdir(parents=True, exist_ok=True)

        def one(khz):
            entries, reads = entries_for_frequency(session, khz)
            table, extra, overlap = pool_reads(reads)
            inp = FreqInput(khz, entries, session.capture_id, session.sha256, session.constants, pins_result, interp,
                            rf_gate, check_rf, table=table, fail_rows=extra.get('fail_rows'),
                            rescue=extra.get('rescue'), anomalies=extra.get('anomalies'), mixed_rx=extra.get('mixed_rx'),
                            conflicts=extra.get('conflicts'), group_meta=extra.get('group_meta'),
                            labels=extra.get('labels'), counter_overlap=overlap)
            out = evaluate_frequency(inp, model, decode, run_codec)
            return khz, inp, out

        try:
            if jobs and int(jobs) > 1 and len(freqs) > 1:
                from concurrent.futures import ThreadPoolExecutor
                with ThreadPoolExecutor(max_workers=int(jobs)) as ex:
                    results = list(ex.map(one, freqs))
            else:
                results = [one(k) for k in freqs]
        except Refusal as r:
            # a run-level refusal found while reading the blocks (a hash of the outputs or sidecar check, 3.1): nothing
            # is written but role1_refusal.json
            write_refusal(out_dir, r.reasons)
            return 2
        files = {}
        timings = {}
        for khz, inp, out in sorted(results, key=lambda r: r[0]):
            mb = [b for b in inp.blocks if b['measured']]
            files.update(write_frequency_outputs(out_dir, out, mb or None, session.constants))
            timings[str(khz)] = {'pairs': out.extras.get('pairs'), 'decoder_calls': out.extras.get('decoder_calls')}
        write_text(out_dir / 'role1_manifest.json', dumps_json({'files': dict(sorted(files.items())),
                                                               'session_manifest_sha256': session.sha256}))
        write_text(out_dir / 'runtime.json', dumps_json({
            'elapsed_s': round(time.time() - t_start, 3), 'interpreter': interp, 'jobs': int(jobs or 1),
            'frequencies': timings,
            'determinism_env': {k: os.environ.get(k) for k in ('PYTHONHASHSEED', 'OMP_NUM_THREADS',
                                                                'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS')}}))
        return 0
    except Exception:
        import traceback
        traceback.print_exc(file=sys.stderr)
        return 3


# ----------------------------------------------------------------------------------------------------------------
# self-test against the fixtures of 7.0 (TS10, TS9); writes nothing
# ----------------------------------------------------------------------------------------------------------------
SELFTEST_SETS = ('dev0448', 'dev1246', 'dec4merged')


def _close(a, b):
    if a is None or b is None:
        return a is None and b is None
    return abs(a - b) <= 1e-12 * max(1.0, abs(b))


def _same_val_pct(a, b):
    if a is None or b is None:
        return a is None and b is None
    return a['pct'] == b['pct'] and _close(a['value'], b['value'])


def selftest(fixture_dir, model=None, sets=SELFTEST_SETS):
    """Regenerate status_<set>.csv (all columns) and the rows of 7.1 and 7.3 from inputs_<set>.csv and modes_<set>.csv and
    compare them with the fixtures (the csv byte for byte, counts and printed percentages exactly, float values to
    1e-12 relative because the scipy of the test interpreter differs from the pinned one in the last digit)."""
    d = Path(fixture_dir)
    model = model or load_model()
    truth = read_json_file(d / 'role1_truth_dev.json')['rows']
    control = read_json_file(d / 'control.json')
    result = {'sets': {}, 'ok': True}
    for name in sets:
        table = load_fixture_table(d, name)
        parsed = parse_table(table)
        res = audit_table(table, model, parsed=parsed)
        text = status_csv_text(res)
        ref_text = (d / ('status_%s.csv' % name)).read_text()
        counts = count_strata(res)
        ref = truth[name]
        ctl = planted_control(table, model, res)
        rc = control[name]
        b = bounds_of(counts['M8HI'], ctl['d_lo'])
        checks = {
            'status_csv_identical': text == ref_text,
            'counts': counts == ref['counts'],
            'tier': tier_of(counts['M8HI']['n_crc'], counts['M8HI']['accepted']) == ref['tier'],
            'bounds_pct': all((b[k] or {}).get('pct') == (ref['bounds'][k] or {}).get('pct') for k in b),
            'bounds_value': all(_same_val_pct(b[k], ref['bounds'][k]) or _close(
                (b[k] or {}).get('value'), (ref['bounds'][k] or {}).get('value')) for k in b),
            'coverage': coverage_of(counts['M8HI'])['audit']['pct'] == ref['coverage']['audit']['pct'],
            'control_counters': ctl['planted_counters'] == rc['planted_counters'],
            'control_flagged': (ctl['flagged_adj'], ctl['flagged_cons'], ctl['left_VD']) ==
                               (rc['flagged_adj'], rc['flagged_cons'], rc['left_VD']),
            'control_per_kind': ctl['per_kind'] == rc['per_kind'],
            'control_collateral': ctl['collateral'] == rc['collateral'],
            'control_d_lo': _close(ctl['d_lo'], rc['d_lo_cons']),
        }
        result['sets'][name] = checks
        result['ok'] = result['ok'] and all(checks.values())
    return result


def main(argv=None, **seams):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--session-manifest')
    ap.add_argument('--out-root')
    ap.add_argument('--out')
    ap.add_argument('--rf-gate', choices=('as_built', 'gated'), default='as_built')
    ap.add_argument('--conformance-test')
    ap.add_argument('--conformance-sha')
    ap.add_argument('--jobs', type=int, choices=(1, 2), default=1)
    ap.add_argument('--selftest', metavar='FIXTUREDIR')
    a = ap.parse_args(argv)
    if a.selftest:
        try:
            pre = check_environment(seams.get('root', ROOT), seams.get('hard_pins'), seams.get('traced_sha'),
                                    seams.get('interpreter'))
            if pre:
                print(dumps_json({'refusal': pre}), end='')
                return 2
            res = selftest(a.selftest)
        except Exception:
            import traceback
            traceback.print_exc(file=sys.stderr)
            return 3
        print(dumps_json(res), end='')
        return 0 if res['ok'] else 1
    if not (a.session_manifest and a.out_root and a.out):
        ap.error('--session-manifest, --out-root and --out are required (or --selftest FIXTUREDIR)')
    return run_audit(a.session_manifest, a.out_root, a.out, a.rf_gate, a.conformance_test, a.conformance_sha, a.jobs,
                     **seams)


if __name__ == '__main__':
    sys.exit(main())
