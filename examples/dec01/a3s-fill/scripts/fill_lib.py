"""A3.S-fill harness: A1's steady-state harness plus the mode-aware role-1 fill and A3.S Stage 1 strategies.

Origin.  Copied from examples/nov30/byte-sensitivity/steady.py (A1, registered at commit 32b10d9).  The A1 parts are
kept verbatim and marked "A1 verbatim": the constants, strategy_frames (renamed a1_strategy_frames), decode, metrics
and equivalent_erasure.  scripts/codecheck.py checks that the copies behave identically to the original.  New code is
marked "new".

Knowledge state of every group (A1's steady state, an IQ-only receiver with the text tail): role 0 exact, role 1
bytes j=0..4 exact, role 3 j=10 clear; the 27 hidden bytes (role 1 j=5..10, role 2 j=0..10, role 3 j=0..9) are
handled by a strategy.  The clear mode byte (frame byte 0) is known for every frame.  Whole streams are decoded from
reset by the stock decoder (EVS_dec -q 32) and compared with the stored clean decode of the same stream.

New strategies (see protocol.md section 4):
  r1_mode        mode-aware role-1 fill: role-1 frames whose clear mode byte is ACELP (any non-MDCT mode, INA
                 included) take j5..j10 from the preceding frame (the role-0 frame of the same cycle), exactly as
                 A1's r1_donor; role-1 MDCT frames (TCX20, HQ) are erased (concealed); roles 2, 3 erased.
  a3s_<class>    role 1 as r1_mode; role-2/3 MDCT frames erased; role-2/3 ACELP frames decoded with the class's
                 mask bits exact (truth) and every other hidden bit from a receiver-buildable donor:
                   role 2  j0..j4 from the role-1 frame just before it (text-known j0..j4),
                           j5..j10 from the role-0 frame of the same cycle;
                   role 3  j0..j9 from the following role-0 frame (the same-cycle role-0 frame for the last
                           cycle of the stream, which has no following frame inside the full groups).
  a3sr_<class>   as a3s_<class>, but every non-class hidden bit of role-2/3 ACELP frames gets a wrong mask value
                 (one uniform nonzero value over the non-class bits per (group, role, j), as A1's random strategies)
                 instead of the donor fill (secondary comparator; two draws).
Fills read a receiver view in which every hidden byte is scrambled; class bits are the only truth used.
check_construction() proves both properties on every source before anything is decoded.
"""
import subprocess
import sys
import zlib
from pathlib import Path

sys.dont_write_bytecode = True
import os
for _v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[_v] = '1'      # one CPU per process (budget and determinism); set before numpy loads

import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
ROOT = STUDY.parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
from evs_candidates import write_g192  # noqa: E402  (A1's steady.py imports the same writer)

# ----------------------------------------------------------------------------------------- A1 verbatim: constants
EVS_DEC = ROOT / 'work/evs_gcc_independent/EVS_dec'
RATE = 32000
L = RATE // 50
KEYED = np.arange(0, 32, 3)
SPEECH = ('librivox',)
HIDDEN = [(1, j) for j in range(5, 11)] + [(2, j) for j in range(11)] + [(3, j) for j in range(10)]
ERASURE = (0, 2, 5, 10, 25, 50, 75)

# ----------------------------------------------------------------------------------------- new: data and plan
ERASURE_DENSE = (60, 65, 70)          # sensitivity calibration points (tcx20-value verifier's densification)
STREAMS_EVAL = ROOT / 'work/phase1/streams/eval'
STREAMS_PRIOR = ROOT / 'work/phase1/streams/prior'
SPEECH_SOURCES = ('librivox-en-spc160-anticipation', 'librivox-en-spc160-duringmusic',
                  'librivox-en-spc160-withaflower', 'librivox-ko-hyun-01')
MUSIC_SOURCES = ('librosa-brahms', 'librosa-fishin', 'librosa-vibeace', 'nov27-programme', 'wangjaesan-02-seashore')
SOURCES = SPEECH_SOURCES + MUSIC_SOURCES
# File SHA-256 of each registered stream (equal to npz_sha256 in work/phase1/streams/receipt.json).
SOURCE_SHA256 = {
    'librivox-en-spc160-anticipation': 'b63c93c180d26a916436386fec0ead7d761fdd2773363115ebc40123fd8b2c9e',
    'librivox-en-spc160-duringmusic': 'e82f2824c58a06f5896358cf5d79c9ec9e077e3675475ca70297c28a2a04f567',
    'librivox-en-spc160-withaflower': '6ea7cb862ceaeafafc3020fae0f7c2712b3b3a91eb8ed2219022c59aaefec6a9',
    'librivox-ko-hyun-01': '23e3759fbb8374c0823158cb2eb60c81592c6c314f2c4804c36ba0ead80b3a69',
    'librosa-brahms': 'e06838c0f9f5f6b15b6cc74db8b98a5475eb2dcb983996cd2aac7907025c93be',
    'librosa-fishin': '7da4d3521b3e3c35ef91959aaba56657422cb471dc6fd35b1d5a4b731a7f8413',
    'librosa-vibeace': '728e35f586e51a2ae77d3229854f6dfa30ee580436f8b564cb081e0e171b6476',
    'nov27-programme': '932ac6533cecbcafd72e8ee3246fed3a1fe3f5cd8b6227b9e74c816b18f53484',
    'wangjaesan-02-seashore': 'fb2e422cea76e439e5fea79f0954b8acb1cc3bc34d8c81d98830721719d4f12d',
}
# Prior-pool streams used only by code checks (never by the registered run).
CODECHECK_PRIOR_SHA256 = {
    'librivox-ko-hyun-02': '4ff65bb2c03e3ea38295210d841ff4ecb473df1ba402e4da6bba401d4e82015c',
    'wjs-01-happy-country': '1b16350767c42c486ac11162e40c7e71a56d83017c442daccee3b1191e4a2cbf',
}

# Mask bits known exactly (truth) on role-2/3 frames, per hidden byte j (bit b = value 1 << b, as A1's bit flips).
# Mask bytes are shared by the 15 frames of a role, so a known mask bit is known on every frame of the role.
CLASSES = {
    'fill0': {},                                     # control: nothing exact, receiver-buildable fill only
    'ina_b1': {2: 0x02},                             # memo: "INA bit 1" (A1: INA j2 bit 1 flip = 61 EERF)
    'j2hi': {2: 0xE0},                               # memo: j2 bits 5-7
    'j2hi_inab1': {2: 0xE2},                         # added: union of the two smallest memo classes
    'j0hi_j2hi': {0: 0xE0, 2: 0xE0},                 # memo: j0 bits 5-7 with j2 bits 5-7
    'j2': {2: 0xFF},                                 # memo: full j2
    'j0j2': {0: 0xFF, 2: 0xFF},                      # memo: j0 plus j2
    'j0to4': {j: 0xFF for j in range(5)},            # memo: j0..j4
    'acelp_exact': {j: 0xFF for j in range(11)},     # added ceiling: role-2/3 ACELP frames fully exact
}
SMALL_CLASS_ORDER = ('ina_b1', 'j2hi', 'j2hi_inab1', 'j0hi_j2hi', 'j2', 'j0j2')   # by exact mask bits per role
CLASS_BITS = {c: int(sum(bin(m).count('1') for m in cm.values())) for c, cm in CLASSES.items()}
A1_STRATEGIES = ('conceal', 'r1_donor', 'r1_exact')


def plan(name):
    """(strategy, draw) list for one source, fixed by the protocol (section 5)."""
    p = [(s, 0) for s in A1_STRATEGIES]
    p += [('r1_mode', 0)]
    p += [('a3s_' + c, 0) for c in CLASSES]
    p += [('a3sr_' + c, d) for c in CLASSES if c != 'acelp_exact' for d in (0, 1)]
    p += [(f'erasure_{q}', d) for q in ERASURE + ERASURE_DENSE for d in (0, 1, 2)]
    return p


def strategy_rng(name, s, d):
    """A1's seeding for A1 strategies and every erasure_p row (so calibration equals A1's); a crc32 seeding for new."""
    if s in A1_STRATEGIES or s.startswith('erasure_'):
        return np.random.default_rng([20261130, d, sum(map(ord, name)), sum(map(ord, s))])   # A1 verbatim
    return np.random.default_rng([20261201, d, zlib.crc32(name.encode()), zlib.crc32(s.encode())])


# ----------------------------------------------------------------------------------------- new: mode families
# MODE_NAMES and mode_family are verbatim copies from scripts/build_mask_benchmark.py (not imported, so that module
# and its sealed-data paths are never loaded); codecheck.py compares them with the original source text via ast.
MODE_NAMES = {0: 'NB GEN', 1: 'NB VOI', 2: 'NB TRA', 3: 'NB AUD', 4: 'NB INA', 5: 'WB GEN', 6: 'WB VOI',
              7: 'WB TRA', 8: 'WB AUD(GSC)', 9: 'WB INA', 10: 'SWB GEN TBE', 11: 'SWB VOI TBE', 12: 'SWB TRA',
              13: 'SWB AUD(GSC)', 14: 'SWB INA(GSC)', 15: 'NB GEN0', 16: 'NB VOI0', 17: 'WB GEN0',
              18: 'WB VOI0', 19: 'SWB GEN BWE', 20: 'SWB VOI BWE', 29: 'NB MDCT', 30: 'WB MDCT', 31: 'SWB MDCT'}


def mode_family(mode):
    """Coder family of a 13.2 kbps EVS mode byte (top five bits index the mode table)."""
    index = int(mode) >> 3
    if index >= 29:
        return ('TCX20' if mode & 4 else 'HQ') + '/' + ['NB', 'WB', 'SWB'][index - 29]
    return MODE_NAMES.get(index, f'idx{index}')


def mode_class(mode_bytes):
    """Per frame: 'mdct' (TCX20, HQ; index >= 29), 'ina' (an INA mode), 'acelp' (any other mode with index <= 20),
    'unknown' (index 21..28, not in the table; treated as non-ACELP, i.e. concealed)."""
    idx = np.asarray(mode_bytes).astype(int) >> 3
    ina = np.isin(idx, [k for k, v in MODE_NAMES.items() if 'INA' in v])
    return np.where(idx >= 29, 'mdct', np.where(idx <= 20, np.where(ina, 'ina', 'acelp'), 'unknown'))


def is_acelp(mode_bytes):
    """True for frames the mode-aware policy decodes: ACELP-core modes, INA included (index <= 20)."""
    return (np.asarray(mode_bytes).astype(int) >> 3) <= 20


# ----------------------------------------------------------------------------------------- A1 verbatim: strategies
def a1_strategy_frames(frames, name, rng):
    f = frames.copy()
    n = len(f) // 60 * 60
    good = np.ones(len(f), bool)
    idx = np.arange(n)
    role = idx % 4
    grp = idx // 60

    def xor_random(sel_hidden):
        vals = rng.integers(1, 256, (n // 60, 4, 11))
        for r, j in sel_hidden:
            rows = idx[role == r]
            f[rows, 1 + KEYED[j]] ^= vals[grp[rows], r, j].astype(np.uint8)

    def donor(sel_hidden):
        for r, j in sel_hidden:
            rows = idx[role == r]
            f[rows, 1 + KEYED[j]] = frames[rows - 1, 1 + KEYED[j]]  # preceding frame (role r-1)

    def erase(roles):
        for r in roles:
            good[idx[role == r]] = False
    if name == 'conceal':
        erase((1, 2, 3))
    elif name == 'r1_donor':
        donor([h for h in HIDDEN if h[0] == 1]); erase((2, 3))
    elif name == 'r1_random':
        xor_random([h for h in HIDDEN if h[0] == 1]); erase((2, 3))
    elif name == 'r1_exact':
        erase((2, 3))
    elif name == 'r12_exact':
        erase((3,))
    elif name == 'early_late_rand':
        xor_random([h for h in HIDDEN if h[1] >= 5])
    elif name == 'early_late_donor':
        donor([h for h in HIDDEN if h[1] >= 5])
    elif name == 'all_random':
        xor_random(HIDDEN)
    elif name.startswith('prefix_'):
        k = int(name.split('_')[1])
        xor_random([h for h in HIDDEN if h[1] > k])
    elif name.startswith('erasure_'):
        p = int(name.split('_')[1]) / 100
        good[:n] = rng.random(n) >= p
    else:
        raise ValueError(name)
    return f, good


# ----------------------------------------------------------------------------------------- new: receiver view
def known_mask(nrows, n):
    """(nrows, 33) bool, True where a receiver with the group's text key knows the plaintext byte.  Rows >= n (the
    partial group at the end of a stream) are left as A1 leaves them: unmodified and decoded."""
    k = np.ones((nrows, 33), bool)
    role = np.arange(n) % 4
    for r, j in HIDDEN:
        k[np.flatnonzero(role == r), 1 + KEYED[j]] = False
    return k


def receiver_view(frames, seed):
    """The frames as a receiver sees them: every hidden byte XORed with a random nonzero value (always wrong)."""
    n = len(frames) // 60 * 60
    rx = frames.copy()
    unk = ~known_mask(len(frames), n)
    rx[unk] ^= np.random.default_rng(seed).integers(1, 256, int(unk.sum())).astype(np.uint8)
    return rx


def donor_rows(rows, r, j, n):
    """Receiver-buildable donor frame for hidden byte j of role-r frames `rows` (never a hidden position)."""
    if r == 1:
        return rows - 1                                   # preceding role-0 frame (A1 r1_donor, receiver role1_donor)
    if r == 2:
        return rows - 1 if j <= 4 else rows - 2           # role-1 j0..j4 just before; role-0 of the same cycle
    if r == 3:
        nxt = rows + 1                                    # following role-0 frame
        return np.where(nxt < n, nxt, rows - 3)           # last cycle of the full groups: same-cycle role 0
    raise ValueError(r)


def nonclass_values(rng, m, size):
    """Uniform nonzero values whose class bits (m) are zero: a wrong mask on the non-class bits only."""
    cand = np.array([x for x in range(1, 256) if x & m == 0], np.uint8)
    return cand[rng.integers(0, len(cand), size)]


def build(frames, name, rng, rx):
    """New strategies (r1_mode, a3s_<class>, a3sr_<class>).  Truth (frames) is read only at known positions (which
    rx holds identically) and at class mask bits; every fill reads rx at receiver-known positions only."""
    f = frames.copy()
    n = len(f) // 60 * 60
    good = np.ones(len(f), bool)
    idx = np.arange(n)
    role = idx % 4
    grp = idx // 60
    acelp = is_acelp(frames[:n, 0])
    rows = idx[(role == 1) & acelp]                       # role 1: mode-aware fill
    for j in range(5, 11):
        c = 1 + KEYED[j]
        f[rows, c] = rx[donor_rows(rows, 1, j, n), c]
    good[idx[(role == 1) & ~acelp]] = False
    if name == 'r1_mode':
        good[idx[role >= 2]] = False
        return f, good
    kind, cls = name.split('_', 1)
    if kind not in ('a3s', 'a3sr') or cls not in CLASSES or (kind == 'a3sr' and cls == 'acelp_exact'):
        raise ValueError(name)
    cm = CLASSES[cls]
    for r in (2, 3):
        rr = idx[role == r]
        good[rr[~acelp[rr]]] = False
        rows = rr[acelp[rr]]
        for hr, j in HIDDEN:
            if hr != r:
                continue
            c = 1 + KEYED[j]
            m = np.uint8(cm.get(j, 0))
            if kind == 'a3s':
                f[rows, c] = (frames[rows, c] & m) | (rx[donor_rows(rows, r, j, n), c] & ~m)
            elif int(m) != 0xFF:
                v = nonclass_values(rng, int(m), n // 60)  # one value per (group, role, j)
                f[rows, c] = frames[rows, c] ^ v[grp[rows]]
    return f, good


def make(frames, name, s, d):
    """Decoder input (frames, good) for strategy s, draw d of source `name`."""
    rng = strategy_rng(name, s, d)
    if s in A1_STRATEGIES or s.startswith('erasure_'):
        return a1_strategy_frames(frames, s, rng)
    return build(frames, s, rng, receiver_view(frames, zlib.crc32(('%s/rx' % name).encode())))


# ----------------------------------------------------------------------------------------- new: construction checks
def strategy_kind(s):
    if s.startswith('erasure_'):
        return 'calibration'                               # true frames, random erasures: not a receiver strategy
    if s == 'conceal':
        return 'erase'
    if s in ('r1_donor', 'r1_mode') or s.startswith('a3s_'):
        return 'fill'
    if s.startswith('a3sr_'):
        return 'wrongmask'
    if s == 'r1_exact':
        return 'oracle'
    return 'other'


def class_masks(s, n):
    """(n, 33) uint8: the mask bits strategy s takes from the truth (role-2/3 class bits; 0 elsewhere)."""
    out = np.zeros((n, 33), np.uint8)
    if s.startswith('a3s_') or s.startswith('a3sr_'):
        role = np.arange(n) % 4
        for r in (2, 3):
            for j, m in CLASSES[s.split('_', 1)[1]].items():
                if (r, j) in HIDDEN:
                    out[np.flatnonzero(role == r), 1 + KEYED[j]] = m
    return out


def decoder_input_equal(fa, ga, fb, gb):
    return bool(np.array_equal(ga, gb) and np.array_equal(fa[ga], fb[gb]))


def check_construction(frames, name, strategies, a1_builder=None):
    """Pre-decode checks of every strategy on one source; returns (all_ok, report).  For each strategy:
      determinism       built twice -> identical decoder input
      known_unchanged   every receiver-known byte of every decoded frame equals the truth
      no_rx_leak        rebuilt from a differently scrambled receiver view -> identical decoder input
      no_truth_leak     truth's non-class hidden bits re-randomised -> identical decoder input ('fill', 'erase';
                        for 'wrongmask' on role 1, where it fills), identical (decoder input XOR truth) on the
                        role-2/3 frames of 'wrongmask'; expected to FAIL for 'oracle' and 'calibration' rows
      class_exact       class bits of decoded role-2/3 frames equal the truth (a3s, a3sr)
      erase_set         the erased frames are exactly those the strategy defines
      role1_matches     r1_mode / a3s / a3sr: role-1 decoder input equals r1_mode's; on role-1 ACELP frames it
                        equals A1's mode-blind r1_donor
    a1_builder (optional) is an alternative A1 strategy function (the original steady.strategy_frames) whose output
    must be identical to a1_strategy_frames for A1 strategies (codecheck only)."""
    n = len(frames) // 60 * 60
    idx = np.arange(n)
    role = idx % 4
    known = known_mask(len(frames), n)
    acelp = is_acelp(frames[:n, 0])
    rep, ok = {}, True
    rx_a = receiver_view(frames, 101)
    rx_b = receiver_view(frames, 202)
    pert_rng = np.random.default_rng(303)
    hidden = ~known
    f_r1, g_r1 = build(frames, 'r1_mode', None, rx_a)
    f_bl, g_bl = a1_strategy_frames(frames, 'r1_donor', None)
    for s, d in strategies:
        kind = strategy_kind(s)
        a1 = s in A1_STRATEGIES or s.startswith('erasure_')
        r = {}

        def mk(fr, rx):
            rng = strategy_rng(name, s, d)
            return a1_strategy_frames(fr, s, rng) if a1 else build(fr, s, rng, rx)
        fa, ga = mk(frames, rx_a)
        fb, gb = mk(frames, rx_a)
        r['determinism'] = decoder_input_equal(fa, ga, fb, gb)
        r['known_unchanged'] = bool(np.array_equal(fa[ga][known[ga]], frames[ga][known[ga]]))
        if not a1:
            fc, gc = mk(frames, rx_b)
            r['no_rx_leak'] = decoder_input_equal(fa, ga, fc, gc)
        cm = np.zeros((len(frames), 33), np.uint8)
        cm[:n] = class_masks(s, n)
        noise = pert_rng.integers(0, 256, frames.shape).astype(np.uint8) & ~cm
        noise[~hidden] = 0
        fr2 = frames ^ noise
        rx2 = rx_a ^ noise                                 # identical at known positions; hidden stay scrambled
        f2, g2 = mk(fr2, rx2)
        if kind == 'wrongmask':
            s23 = np.zeros(len(frames), bool)
            s23[idx[role >= 2]] = True
            r['no_truth_leak'] = bool(np.array_equal(ga, g2) and
                                      np.array_equal(fa[ga & ~s23], f2[g2 & ~s23]) and
                                      np.array_equal((fa ^ frames)[ga & s23], (f2 ^ fr2)[g2 & s23]))
        else:
            r['no_truth_leak'] = decoder_input_equal(fa, ga, f2, g2)
        if s.startswith('a3s'):
            sel = np.zeros(len(frames), bool)
            sel[idx[(role >= 2) & ga[:n]]] = True
            r['class_exact'] = bool(np.array_equal(fa[sel] & cm[sel], frames[sel] & cm[sel]))
        want = np.ones(len(frames), bool)
        if s == 'conceal':
            want[idx[role >= 1]] = False
        elif s in ('r1_donor', 'r1_exact'):
            want[idx[role >= 2]] = False
        elif s == 'r1_mode':
            want[idx[((role == 1) & ~acelp) | (role >= 2)]] = False
        elif s.startswith('a3s'):
            want[idx[(role >= 1) & ~acelp]] = False
        if not s.startswith('erasure_'):
            r['erase_set'] = bool(np.array_equal(ga, want))
        else:
            r['erase_set'] = bool(ga[n:].all())
        if s == 'r1_mode' or s.startswith('a3s'):
            r1 = np.zeros(len(frames), bool)
            r1[idx[role == 1]] = True
            r1a = r1.copy()
            r1a[idx[(role == 1) & ~acelp]] = False
            r['role1_matches'] = bool(np.array_equal(ga[r1], g_r1[r1]) and np.array_equal(fa[r1a], f_r1[r1a])
                                      and np.array_equal(fa[r1a], f_bl[r1a]))
        if a1 and a1_builder is not None:
            fo, go = a1_builder(frames, s, strategy_rng(name, s, d))
            r['a1_copy_identical'] = bool(np.array_equal(fo, fa) and np.array_equal(go, ga))
        expect_fail = {'no_truth_leak'} if kind in ('oracle', 'calibration') else set()
        bad = [k for k, v in r.items() if (not v) != (k in expect_fail)]
        r['ok'] = not bad
        ok &= r['ok']
        rep['%s/%d' % (s, d)] = r
    return bool(ok), rep


def leak_positive_control(frames, name):
    """The leak test must flag A1's early_late_donor (its role-2/3 late bytes copy hidden bytes of the clean
    preceding frame).  Returns True when the test correctly flags it."""
    n = len(frames) // 60 * 60
    known = known_mask(len(frames), n)
    noise = np.random.default_rng(404).integers(0, 256, frames.shape).astype(np.uint8)
    noise[known] = 0
    fa, ga = a1_strategy_frames(frames, 'early_late_donor', np.random.default_rng(0))
    f2, g2 = a1_strategy_frames(frames ^ noise, 'early_late_donor', np.random.default_rng(0))
    leaks = not decoder_input_equal(fa, ga, f2, g2)
    fc, gc = a1_strategy_frames(frames, 'r1_donor', np.random.default_rng(0))
    f3, g3 = a1_strategy_frames(frames ^ noise, 'r1_donor', np.random.default_rng(0))
    return bool(leaks and decoder_input_equal(fc, gc, f3, g3))


# ----------------------------------------------------------------------------------------- new: data descriptives
def describe(frames):
    """Mode census and fill diagnostics (no decoding).  Uses the truth only to describe the fill."""
    n = len(frames) // 60 * 60
    idx = np.arange(n)
    role = idx % 4
    mc = mode_class(frames[:n, 0])
    fam = np.array([mode_family(m) for m in frames[:n, 0]])
    out = dict(frames=int(len(frames)), full_group_frames=int(n), groups=int(n // 60), census={})
    for r in range(4):
        rr = role == r
        out['census']['role%d' % r] = {k: int(((mc == k) & rr).sum()) for k in ('acelp', 'ina', 'mdct', 'unknown')}
    rows1 = idx[(role == 1) & is_acelp(frames[:n, 0])]
    out['role1_acelp_with_mdct_donor'] = int((~is_acelp(frames[rows1 - 1, 0])).sum())
    rx = receiver_view(frames, 1)
    agree = {}
    for r in (2, 3):
        rows = idx[(role == r) & is_acelp(frames[:n, 0])]
        a = dict(acelp_frames=int(len(rows)), same_family_donor={}, byte_equal={})
        for hr, j in HIDDEN:
            if hr != r:
                continue
            c = 1 + KEYED[j]
            d = donor_rows(rows, r, j, n)
            a['same_family_donor']['j%d' % j] = float(np.mean(fam[d] == fam[rows])) if len(rows) else None
            a['byte_equal']['j%d' % j] = float(np.mean(rx[d, c] == frames[rows, c])) if len(rows) else None
            if j in (0, 2):
                a['bits_e0_equal_j%d' % j] = float(np.mean((rx[d, c] & 0xE0) == (frames[rows, c] & 0xE0))) \
                    if len(rows) else None
            if j == 2:
                a['bit1_equal_j2'] = float(np.mean((rx[d, c] & 2) == (frames[rows, c] & 2))) if len(rows) else None
        agree['role%d' % r] = a
    out['role23_acelp_fill'] = agree
    return out


# ----------------------------------------------------------------------------------------- A1 verbatim: decode, metrics
def decode(frames, good, tmp):
    g192, raw = Path(tmp) / 'x.192', Path(tmp) / 'x.raw'
    write_g192(g192, frames, good)
    subprocess.run([str(EVS_DEC), '-q', '32', str(g192), str(raw)], check=True, capture_output=True)
    return np.fromfile(raw, '<i2').astype(np.float32)


def metrics(x, ref, speech):
    n = min(len(x), len(ref)) // L * L
    x, ref = x[:n], ref[:n]
    e = x - ref
    out = dict(esr_db=float(10 * np.log10(((e ** 2).sum() + 1e-3) / ((ref ** 2).sum() + 1e-3))))
    X, R, E = x.reshape(-1, L), ref.reshape(-1, L), e.reshape(-1, L)
    fr, fe, fx = (R ** 2).sum(1), (E ** 2).sum(1), (X ** 2).sum(1)
    active = fr > L * (32768 * 10 ** (-60 / 20)) ** 2
    seg = np.clip(10 * np.log10((fr + 1e-3) / (fe + 1e-3)), -10, 35)
    out['segsnr'] = float(seg[active].mean())
    lvl = 10 * np.log10((fx + 1) / (fr + 1))
    out['over_p95'] = float(np.percentile(lvl, 95))
    out['over_max'] = float(lvl.max())
    w = np.hanning(L).astype(np.float32)
    S = 20 * np.log10(np.abs(np.fft.rfft(X * w, axis=1)) + 1) - 20 * np.log10(np.abs(np.fft.rfft(R * w, axis=1)) + 1)
    fq = np.fft.rfftfreq(L, 1 / RATE)
    lo, hi = (fq >= 50) & (fq < 8000), (fq >= 8000) & (fq < 16000)
    out['lsd_lo'] = float(np.sqrt((S[active][:, lo] ** 2).mean(1)).mean())
    out['lsd_hi'] = float(np.sqrt((S[active][:, hi] ** 2).mean(1)).mean())
    if speech:
        from pystoi import stoi
        out['estoi'] = float(stoi(ref, x, RATE, extended=True))
        win = 6 * RATE
        vals = [stoi(ref[s:s + win], x[s:s + win], RATE, extended=True) for s in range(0, len(ref) - win + 1, win)]
        out['estoi_6s_median'] = float(np.median(vals)) if vals else None
    return out


def equivalent_erasure(rows):
    """Add eq_erasure_<metric> per row by interpolating the source's mean calibration curve (monotone part)."""
    by_src = {}
    for r in rows:
        by_src.setdefault(r['source'], []).append(r)
    checks = {}
    for src, rs in by_src.items():
        cal = {}
        for r in rs:
            if r['strategy'].startswith('erasure_'):
                cal.setdefault(int(r['strategy'].split('_')[1]), []).append(r)
        ps = sorted(cal)
        for metric, worse_is_higher in (('esr_db', True), ('lsd_lo', True), ('lsd_hi', True), ('segsnr', False),
                                        ('estoi', False)):
            if metric not in rs[0]:
                continue
            curve = np.array([np.mean([c[metric] for c in cal[p]]) for p in ps])
            y = curve if worse_is_higher else -curve
            monotone = bool(np.all(np.diff(y) > 0))
            checks[f'{src}:{metric}'] = monotone
            yy = np.maximum.accumulate(y)
            for r in rs:
                v = r[metric] if worse_is_higher else -r[metric]
                r[f'eq_erasure_{metric}'] = float(np.interp(v, yy, ps)) if v <= yy[-1] else float('inf')
    return checks


# ----------------------------------------------------------------------------------------- new: one source
def run_source(name, path, tmp, strategies, groups=None, log=None):
    """Decode every (strategy, draw) of one source and return its raw metric rows.  groups=None: the whole stream,
    compared with the stored clean decode (A1).  groups=k (code checks only): the first k groups, compared with the
    decode of the unmodified slice."""
    import time
    z = np.load(path)
    frames, clean = z['frames'], z['clean_pcm'].astype(np.float32)
    speech = name.startswith(SPEECH)
    info = {}
    if groups is not None:
        if groups < 1:
            raise ValueError('groups must be None (whole stream) or >= 1')
        frames = frames[:groups * 60]
        ref = decode(frames, np.ones(len(frames), bool), tmp)
        info['slice_ref_vs_clean_esr_db'] = metrics(ref, clean[:len(ref)], False)['esr_db']
    else:
        ref = clean
    rows = []
    for s, d in strategies:
        t0 = time.time()
        f, g = make(frames, name, s, d)
        x = decode(f, g, tmp)
        m = metrics(x, ref, speech)
        nn = min(len(x), len(ref)) // L * L
        rows.append(dict(source=name, strategy=s, draw=d, seconds=round(time.time() - t0, 3),
                         identical_to_ref=bool(np.array_equal(x[:nn], ref[:nn])), **m))
        if log:
            log('%s %s/%d %.2fs' % (name, s, d, time.time() - t0))
    return rows, info
