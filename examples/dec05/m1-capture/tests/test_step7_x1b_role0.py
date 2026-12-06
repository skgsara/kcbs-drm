"""Step 7, piece X1 (b): the role-0-as-hidden truth runner (m1lib/role0_hidden_truth.py).

Spec words under test: ANALYSIS-SPEC 0.6 (b) "the role-0-as-hidden truth runner (plan row 5, protocol 6; the existing
development script examples/dec05/music/ea/freetruth_role0.py, to be frozen on the capture format frozen here)"; protocol 6
"Truth: role-0-as-hidden at minimum (exact on any fresh capture, no reference needed)"; the method of FREETRUTH.md (role 0 of
an accepted group posed as hidden, bytes k..10 unknown, scored against the exact role-0 decode per class).

Evidence that is not the module's own output:
  * an independent float64 per-frame computation of the scores (LSD, ESR, the -60 dBFS activity floor);
  * role-0 words built by ENCRYPTING known plain words with a known key into data units and reading them back;
  * the random draws re-derived in this file from the documented seed order (default_rng([20261205, 1, draw, name code]), the
    xor arrays of k = 0..9, then the seven erasure masks) and the calibration curve and equivalent erasure computed from them;
  * the committed development result examples/dec05/music/ea/freetruth_role0.json (rows of dev1246 for the exact, conceal and
    randomfill_4 and randomfill_8 arms, produced by the development script with its own decoder) against the real EVS decoder;
  * the refusals of the capture format (valid_false, partial, frequency_absent, manifest_mismatch, legacy_choice) on a small
    block written by the real writer and read back by the real consumer-side reader.
The synthetic tests use a stand-in decoder (seeded noise per kept frame); only the development test needs the EVS binary.
"""
import copy
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import step3_support as S3  # noqa: E402  (puts m1-capture and the scripts directory on sys.path)

import group_key_audit as gka  # noqa: E402
from m1lib import contract, detnpz, interface, keys, units  # noqa: E402
from m1lib import role0_hidden_truth as R  # noqa: E402
from m1lib.contract import Refusal  # noqa: E402

M1 = HERE.parent
REPO = S3.REPO
FIX_ANALYSIS = M1 / 'results' / 'spec-evidence' / 'analysis'
FREETRUTH_JSON = REPO / 'examples' / 'dec05' / 'music' / 'ea' / 'freetruth_role0.json'
SPEC_SHA = hashlib.sha256((M1 / 'ANALYSIS-SPEC.md').read_bytes()).hexdigest()
COMMIT = 'ab' * 20
FRAME = 640
FLOOR_ENERGY = FRAME * (32768 * 10 ** (-60 / 20)) ** 2          # -60 dBFS per frame, as FREETRUTH.md


# ----------------------------------------------------------------------------------------------------------------
# builders: words, data units, streams, stand-in decoders
# ----------------------------------------------------------------------------------------------------------------
def exp_class(mode):
    """The contract classes (ANALYSIS-SPEC C-6, mode_mix): ACELP 0x50-0x9F, HQ 0xF8-0xFB, TCX20 0xFC-0xFF, else other."""
    m = int(mode)
    if 0x50 <= m <= 0x9F:
        return 'acelp'
    if 0xF8 <= m <= 0xFB:
        return 'hq'
    if m >= 0xFC:
        return 'tcx20'
    return 'other'


ROLE0_MODES = [0x61, 0xF9, 0xFD, 0xEF, 0x30, 0x9F, 0xA0, 0xFB, 0xFC, 0xF8, 0xF7, 0x50, 0x4F, 0xFF, 0xE8]   # 15 role-0 words


def plain_group(seed, modes=None):
    """A (60, 33) plain group: random bytes, role-0 mode bytes from `modes` (15 values, one per role-0 word)."""
    rng = np.random.default_rng(seed)
    plain = rng.integers(0, 256, (60, 33)).astype(np.uint8)
    modes = ROLE0_MODES if modes is None else modes
    plain[0::4, 0] = modes
    return plain


def make_du(plain, ks):
    """The (3, 716) data unit of a group: every word masked as the receiver unmasks it (role 0 with ks[0..10] at the keyed
    payload bytes, role 1 with ks[11..15] at the first five keyed bytes), written at the packet positions of the pinned layout."""
    du = np.zeros((3, 716), np.uint8)
    for phase in range(3):
        for j, (begin, mode) in enumerate(zip(gka.PACKET_STARTS, gka.MODE_POSITIONS)):
            w = phase * 20 + j
            payload = plain[w, 1:].copy()
            if w % 4 == 0:
                payload[gka.KEYED] ^= ks[:11]
            elif w % 4 == 1:
                payload[gka.KEYED[:5]] ^= ks[11:16]
            du[phase, mode] = plain[w, 0]
            du[phase, begin:begin + 32] = payload
    return du


def noise_pcm(frames, keep):
    """Stand-in decoder: a kept frame decodes to white noise seeded by ALL its bytes (so any changed byte changes the audio), an
    erased frame to silence. Flat spectra keep float32 and float64 scores close."""
    out = np.zeros((len(frames), FRAME), np.float64)
    for i in np.flatnonzero(keep):
        seed = int.from_bytes(hashlib.sha256(np.ascontiguousarray(frames[i]).tobytes()).digest()[:8], 'little')
        out[i] = np.random.default_rng(seed).normal(0.0, 2000.0, FRAME)
    return np.round(out).astype(np.int16).reshape(-1)


def slot_noise_pcm(frames, keep):
    """Stand-in decoder whose output depends on the slot only (a kept frame is noise seeded by its index): a stand-in for a
    decoder that is insensitive to the bytes."""
    out = np.zeros((len(frames), FRAME), np.float64)
    for i in np.flatnonzero(keep):
        out[i] = np.random.default_rng(1000 + i).normal(0.0, 2000.0, FRAME)
    return np.round(out).astype(np.int16).reshape(-1)


class Recorder:
    def __init__(self, fn):
        self.fn, self.calls = fn, []

    def __call__(self, frames, keep):
        self.calls.append((np.array(frames), np.array(keep)))
        return self.fn(frames, keep)


def toy_stream():
    """counters 100, 101, 102, 104: 100 accepted, 101 not accepted, 102 accepted but phase 1 not present, 104 accepted.
    Returns (stream, plains, kept slot list)."""
    counters = np.array([100, 101, 102, 104], np.int64)
    plains = {100: plain_group(1), 101: plain_group(2), 102: plain_group(3), 104: plain_group(4)}
    ks = np.zeros((4, 16), np.uint8)
    for i in range(4):
        ks[i] = np.random.default_rng(50 + i).integers(0, 256, 16)
    accepted = np.array([True, False, True, True])
    du = np.stack([make_du(plains[int(c)], ks[i]) for i, c in enumerate(counters)])
    present = np.ones((4, 3), bool)
    present[2, 1] = False
    stream = R.build_stream(counters, du, present, ks, accepted)
    kept = []
    for c, ok in ((100, True), (102, True), (104, True)):
        base = (c - 100) * 60
        for w in range(0, 60, 4):
            if c == 102 and 20 <= w < 40:
                continue                                  # phase 1 of counter 102 is not present
            kept.append((base + w, c, w))
    return stream, plains, kept


# ----------------------------------------------------------------------------------------------------------------
# the stream: role-0 words unmasked with ks[0..10]
# ----------------------------------------------------------------------------------------------------------------
def test_X1b_stream_keeps_exactly_the_role0_words_of_accepted_received_phases():
    stream, plains, kept = toy_stream()
    assert stream.first == 100 and stream.n == (104 - 100 + 1) * 60
    assert np.flatnonzero(stream.keep).tolist() == [k[0] for k in kept]
    assert len(kept) == 15 + 10 + 15
    for slot, c, w in kept:
        assert stream.frames[slot].tolist() == plains[c][w].tolist(), (c, w)
    # nothing else is kept: not the roles 1-3 of an accepted group, not the unaccepted group, not the missing counter 103
    assert not stream.keep[60:120].any() and not stream.keep[180:240].any()
    assert not (stream.keep & (np.arange(stream.n) % 4 != 0)).any()


def test_X1b_stream_classes_follow_the_contract_classes_and_counts_are_by_hand():
    stream, plains, kept = toy_stream()
    for slot, c, w in kept:
        want = exp_class(plains[c][w, 0])
        got = {v: k for k, v in R.CLASS_CODE.items()}[int(stream.cls[slot])]
        assert got == want, (hex(plains[c][w, 0]), got, want)
    by_hand = {'tcx20': 0, 'hq': 0, 'acelp': 0, 'other': 0}
    for slot, c, w in kept:
        by_hand[exp_class(plains[c][w, 0])] += 1
    assert stream.role0_words() == by_hand and sum(by_hand.values()) == 40
    # the boundaries of the table (C-6): 0xE8-0xF7 is other, as are the wide-band modes below 0x50 and 0xA0-0xE7
    for m, want in ((0x4F, 'other'), (0x50, 'acelp'), (0x9F, 'acelp'), (0xA0, 'other'), (0xE8, 'other'), (0xF7, 'other'),
                    (0xF8, 'hq'), (0xFB, 'hq'), (0xFC, 'tcx20'), (0xFF, 'tcx20')):
        assert exp_class(m) == want
        modes = [m] * 15
        s = R.build_stream(np.array([100]), make_du(plain_group(9, modes), np.zeros(16, np.uint8))[None], np.ones((1, 3), bool),
                           np.zeros((1, 16), np.uint8), np.array([True]))
        assert s.role0_words()[want] == 15


def test_X1b_a_group_that_is_not_accepted_gives_no_role0_word():
    plain = plain_group(5)
    ks = np.arange(16, dtype=np.uint8)
    s = R.build_stream(np.array([7]), make_du(plain, ks)[None], np.ones((1, 3), bool), ks[None], np.array([False]))
    assert not s.keep.any() and len(s.role0) == 0


# ----------------------------------------------------------------------------------------------------------------
# the scores (pure functions), against independent float64 computations
# ----------------------------------------------------------------------------------------------------------------
def lsd_independent(x, r):
    w = np.hanning(FRAME)
    s = 20 * np.log10(np.abs(np.fft.rfft(x * w)) + 1) - 20 * np.log10(np.abs(np.fft.rfft(r * w)) + 1)
    fq = np.fft.rfftfreq(FRAME, 1 / 32000)
    lo, hi = (fq >= 50) & (fq < 8000), (fq >= 8000) & (fq < 16000)
    return float(np.sqrt((s[lo] ** 2).mean())), float(np.sqrt((s[hi] ** 2).mean()))


def test_X1b_frame_metrics_match_an_independent_float64_computation():
    rng = np.random.default_rng(3)
    ref = np.round(rng.normal(0, 1500, 30 * FRAME)).astype(np.int16)
    x = np.round(ref + rng.normal(0, 400, 30 * FRAME)).astype(np.int16)
    ref[5 * FRAME:6 * FRAME] = np.round(rng.normal(0, 5, FRAME))               # a quiet frame: below the floor
    idx = [0, 2, 5, 9, 17, 29]
    fm = R.frame_metrics(x, ref, idx)
    assert fm['frames'].tolist() == idx
    for j, i in enumerate(idx):
        xr, rr = x[i * FRAME:(i + 1) * FRAME].astype(np.float64), ref[i * FRAME:(i + 1) * FRAME].astype(np.float64)
        lo, hi = lsd_independent(xr, rr)
        assert fm['lsd_lo'][j] == pytest.approx(lo, rel=1e-4, abs=1e-3)
        assert fm['lsd_hi'][j] == pytest.approx(hi, rel=1e-4, abs=1e-3)
        assert fm['fr'][j] == pytest.approx((rr ** 2).sum(), rel=1e-5)
        assert fm['fe'][j] == pytest.approx(((xr - rr) ** 2).sum(), rel=1e-5)
        assert bool(fm['active'][j]) == bool((rr ** 2).sum() > FLOOR_ENERGY)
    assert not fm['active'][2] and fm['active'].sum() == 5          # frame 5 only is below -60 dBFS
    # frames past the end of the signal are dropped
    assert R.frame_metrics(x, ref, [29, 30, 31])['frames'].tolist() == [29]


def test_X1b_the_activity_floor_is_minus_60_dbfs_per_frame():
    """A constant frame of amplitude a has energy 640 a^2; the floor is 640 * 32.768^2 = 687194.8: a = 32 is below, a = 33 above."""
    for a, want in ((32, False), (33, True), (-32, False), (-33, True), (0, False), (3000, True)):
        ref = np.full(FRAME, a, np.int16)
        fm = R.frame_metrics(ref, ref, [0])
        assert bool(fm['active'][0]) is want, a
    assert FLOOR_ENERGY == pytest.approx(687194.7674, rel=1e-6)


def test_X1b_region_esr_is_the_energy_ratio_in_db_over_active_frames_of_the_class():
    """ref 1000 and x 1100 (constant): error energy / reference energy = 0.01, so ESR = -20 dB (the 1e-3 floors are negligible);
    only the active frames inside the selected class count; no active frame gives None."""
    n = 6
    ref = np.full(n * FRAME, 1000, np.int16)
    ref[4 * FRAME:] = 10                                           # frames 4 and 5 inactive
    x = np.where(np.arange(n * FRAME) < 4 * FRAME, 1100, 10).astype(np.int16)
    fm = R.frame_metrics(x, ref, list(range(n)))
    select = np.array([True, True, False, True, True, True])        # frame 2 is outside the class
    r = R.region(fm, select)
    assert r['n'] == 3                                              # frames 0, 1, 3
    fe, fr = 3 * FRAME * 100.0 ** 2, 3 * FRAME * 1000.0 ** 2
    assert r['esr_db'] == pytest.approx(10 * np.log10((fe + 1e-3) / (fr + 1e-3)), abs=1e-9)
    assert r['esr_db'] == pytest.approx(-20.0, abs=1e-6)
    assert R.region(fm, np.array([False, False, False, False, True, True])) is None       # only inactive frames selected


def test_X1b_equivalent_erasure_interpolates_on_the_monotone_envelope_and_is_inf_off_scale():
    ps = (0, 2, 5, 10, 25, 50, 75)
    vals = [0.0, 10.0, 8.0, 30.0, 40.0, 50.0, 60.0]                # a dip at 5 percent: the running maximum makes it 10
    assert R.equivalent_erasure(0.0, ps, vals) == 0.0
    assert R.equivalent_erasure(5.0, ps, vals) == pytest.approx(1.0)               # between (0, 0) and (2, 10)
    assert R.equivalent_erasure(20.0, ps, vals) == pytest.approx(7.5)              # between (5, 10) and (10, 30)
    assert R.equivalent_erasure(35.0, ps, vals) == pytest.approx(10 + (35 - 30) / (40 - 30) * 15)     # = 17.5
    assert R.equivalent_erasure(60.0, ps, vals) == 75.0
    assert R.equivalent_erasure(60.0001, ps, vals) == float('inf')
    assert R.equivalent_erasure(1e9, ps, vals) == float('inf')
    assert R.equivalent_erasure(float('nan'), ps, vals) == float('inf')
    assert R.equivalent_erasure(10.0, ps, vals) == 2.0                              # on the flat stretch: its first point
    # a small class: 2 and 5 percent erase no word, the curve is flat at 0 and a perfect decode still reads 0 percent
    flat = [0.0, 0.0, 0.0, 10.0, 20.0, 30.0, 40.0]
    assert R.equivalent_erasure(0.0, ps, flat) == 0.0
    assert R.equivalent_erasure(5.0, ps, flat) == pytest.approx(5 + 0.5 * 5)         # between (5, 0) and (10, 10) = 7.5
    assert R.equivalent_erasure(10.0, ps, flat) == 10.0 and R.equivalent_erasure(40.0, ps, flat) == 75.0


# ----------------------------------------------------------------------------------------------------------------
# the arms
# ----------------------------------------------------------------------------------------------------------------
def draws_independent(name, draw, n0, n):
    """The random numbers of one draw re-derived from the documented order (FREETRUTH harness, freetruth_role0.py run_cap)."""
    rng = np.random.default_rng([20261205, 1, draw, sum(map(ord, name))])
    xor = [rng.integers(1, 256, (n0, 10 - k)).astype(np.uint8) for k in range(10)]
    erase = {p: rng.random(n) < p / 100 for p in (0, 2, 5, 10, 25, 50, 75)}
    return xor, erase


def test_X1b_randomfill_k_changes_exactly_the_masked_bytes_after_k_of_the_role0_words():
    stream, plains, kept = toy_stream()
    n0 = len(stream.role0)
    for k in (0, 4, 8, 9):
        rec = Recorder(noise_pcm)
        R.run_truth(stream, rec, 'toy', arms=('randomfill_%d' % k,), draws=1, calibrate=False)
        (truth_frames, truth_keep), (arm_frames, arm_keep) = rec.calls
        assert np.array_equal(arm_keep, truth_keep) and np.array_equal(truth_frames, stream.frames)
        diff = arm_frames != truth_frames
        assert set(np.flatnonzero(diff.any(1)).tolist()) == set(stream.role0.tolist())
        want_cols = [1 + 3 * j for j in range(k + 1, 11)]                  # the masked bytes j > k, mode byte excluded
        for slot in stream.role0:
            assert np.flatnonzero(diff[slot]).tolist() == want_cols, (k, slot)      # every one of them differs (xor is non-zero)
        xor, _ = draws_independent('toy', 0, n0, stream.n)
        expect = truth_frames.copy()
        expect[np.ix_(stream.role0, want_cols)] ^= xor[k]
        assert np.array_equal(arm_frames, expect), k
    assert [1 + 3 * j for j in range(10, 11)] == [31]                         # k = 9 leaves j10 only


def test_X1b_conceal_is_silence_and_scores_its_cost_exactly():
    stream, plains, kept = toy_stream()
    res = R.run_truth(stream, noise_pcm, 'toy', arms=('exact', 'conceal'), draws=1, calibrate=False)
    truth = noise_pcm(stream.frames, stream.keep)
    names = {v: k for k, v in R.CLASS_CODE.items()}
    for c in R.CLASSES:
        idx = [s for s in stream.role0 if names[int(stream.cls[s])] == c
               and float((truth[s * FRAME:(s + 1) * FRAME].astype(np.float64) ** 2).sum()) > FLOOR_ENERGY]
        row = [r for r in res['rows'] if r['strategy'] == 'conceal' and r['cls'] == c]
        if not idx:
            assert not row
            continue
        row = row[0]
        lsd = [lsd_independent(np.zeros(FRAME), truth[s * FRAME:(s + 1) * FRAME].astype(np.float64)) for s in idx]
        assert row['n'] == len(idx) and row['draw'] == 0
        assert row['esr_db'] == 0.0                                     # error energy equals reference energy: silence
        assert row['lsd_lo'] == pytest.approx(np.mean([a for a, _ in lsd]), rel=1e-4)
        assert row['lsd_hi'] == pytest.approx(np.mean([b for _, b in lsd]), rel=1e-4)
        ex = [r for r in res['rows'] if r['strategy'] == 'exact' and r['cls'] == c][0]
        assert ex['lsd_lo'] == 0.0 and ex['lsd_hi'] == 0.0 and ex['esr_db'] < -100 and ex['n'] == row['n']


def test_X1b_exact_control_needs_no_second_decode_and_conceal_needs_none():
    stream, _, _ = toy_stream()
    rec = Recorder(noise_pcm)
    R.run_truth(stream, rec, 'toy', arms=('exact', 'conceal'), draws=3, calibrate=False)
    assert len(rec.calls) == 1                                          # the truth only
    assert np.array_equal(rec.calls[0][1], stream.keep)


def test_X1b_random_draws_follow_the_documented_order_whatever_arms_are_asked():
    """A subset of arms gets the same draws as the full set: randomfill_8 alone equals randomfill_8 of the full run (the stand-in
    decoder is deterministic), and the xor arrays are the ones re-derived here."""
    stream, _, _ = toy_stream()
    full = R.run_truth(stream, noise_pcm, 'toy', arms=R.ARMS, draws=2, calibrate=False)
    one = R.run_truth(stream, noise_pcm, 'toy', arms=('randomfill_8',), draws=2, calibrate=False)
    pick = lambda res, s: sorted([r for r in res['rows'] if r['strategy'] == s], key=lambda r: (r['draw'], r['cls']))      # noqa: E731
    assert pick(one, 'randomfill_8') == pick(full, 'randomfill_8') and len(pick(one, 'randomfill_8')) > 0
    assert {r['draw'] for r in pick(full, 'randomfill_3')} == {0, 1}
    # the module's draw helper equals the independent derivation
    xor, erase = R.draws_for(stream, 'toy', 1)
    xor_i, erase_i = draws_independent('toy', 1, len(stream.role0), stream.n)
    assert all(np.array_equal(xor[k], xor_i[k]) for k in range(10))
    assert all(np.array_equal(erase[p], erase_i[p]) for p in erase_i)
    # the seed depends on the run name and on the draw
    other = R.draws_for(stream, 'toz', 1)[0]
    assert not np.array_equal(other[0], xor[0]) and not np.array_equal(R.draws_for(stream, 'toy', 0)[0][0], xor[0])


def eq_by_walking(value, ps, curve):
    """Equivalent erasure by walking the running maximum of the calibration curve from the left (no numpy): the first point that
    scores at least value, interpolated linearly from its left neighbour; inf above the last point."""
    best, env = -float('inf'), []
    for y in curve:
        best = max(best, y)
        env.append(best)
    if value > env[-1]:
        return float('inf')
    for i, y in enumerate(env):
        if y >= value:
            if i == 0 or y == value:
                return float(ps[i])
            return ps[i - 1] + (value - env[i - 1]) / (y - env[i - 1]) * (ps[i] - ps[i - 1])


def test_X1b_calibration_curve_and_equivalent_erasure_follow_the_independent_derivation():
    """Decoder that ignores the bytes (noise per slot): a role-0 word erased at p percent costs the same silence-vs-noise LSD
    as in the conceal arm, so the calibration score at p is the mean over draws of the erased share of the class times that
    word's cost, computed here from independent draws; eq of every arm is then read off by walking the monotone curve (eq_by_walking)."""
    stream, _, _ = toy_stream()
    res = R.run_truth(stream, slot_noise_pcm, 'cal', arms=R.ARMS, draws=3, calibrate=True)
    truth = slot_noise_pcm(stream.frames, stream.keep)
    names = {v: k for k, v in R.CLASS_CODE.items()}
    ps = (0, 2, 5, 10, 25, 50, 75)
    for c in R.CLASSES:
        idx = np.array([s for s in stream.role0 if names[int(stream.cls[s])] == c
                        and float((truth[s * FRAME:(s + 1) * FRAME].astype(np.float64) ** 2).sum()) > FLOOR_ENERGY])
        if not len(idx):
            assert c not in res['calibration']
            continue
        cost = np.array([lsd_independent(np.zeros(FRAME), truth[s * FRAME:(s + 1) * FRAME].astype(np.float64))[0] for s in idx])
        curve = []
        for p in ps:
            per_draw = []
            for d in range(3):
                _, erase = draws_independent('cal', d, len(stream.role0), stream.n)
                gone = erase[p][idx]
                per_draw.append(float((cost * gone).sum() / len(idx)))
            curve.append(float(np.mean(per_draw)))
        assert res['calibration'][c]['lsd_lo'] == pytest.approx(curve, rel=1e-4, abs=1e-6), c
        for row in res['rows']:
            if row['cls'] != c:
                continue
            want = eq_by_walking(row['lsd_lo'], ps, curve)
            assert row['eq_lsd_lo'] == pytest.approx(want, rel=1e-6, abs=1e-6) or (want == float('inf') == row['eq_lsd_lo'])
        conceal = [r for r in res['rows'] if r['cls'] == c and r['strategy'] == 'conceal'][0]
        assert conceal['eq_lsd_lo'] == float('inf')                    # silence costs more than 75 percent erasure
        exact = [r for r in res['rows'] if r['cls'] == c and r['strategy'] == 'exact'][0]
        assert exact['eq_lsd_lo'] == 0.0


def big_stream(groups=30, seed=700):
    """30 accepted groups (450 role-0 words, all four classes about 110 each): large enough for smooth calibration curves."""
    rng = np.random.default_rng(seed)
    counters = np.arange(500, 500 + groups, dtype=np.int64)
    ks = rng.integers(0, 256, (groups, 16)).astype(np.uint8)
    choose = [0x61, 0xF9, 0xFD, 0xEF]
    du = np.stack([make_du(plain_group(seed + i, [choose[j] for j in rng.integers(0, 4, 15)]), ks[i]) for i in range(groups)])
    return R.build_stream(counters, du, np.ones((groups, 3), bool), ks, np.ones(groups, bool))


def test_X1b_equivalent_erasure_of_an_arm_in_between_two_calibration_points():
    """A decoder that silences the odd-numbered words whose bytes differ from the truth and ignores the rest: randomfill_5
    changes every role-0 word (xor is non-zero), so it silences exactly the odd words and its LSD is the mean silence cost over
    the odd words of the class (computed here, independently); the equivalent erasure read off the calibration curve is then
    strictly between 0 and 75 (about the 50 percent point) and equals the interpolation on the monotone envelope."""
    stream = big_stream()
    orig = stream.frames.copy()
    names = {v: k for k, v in R.CLASS_CODE.items()}

    def damaged_odd(frames, keep):
        out = np.zeros((len(frames), FRAME), np.float64)
        for i in np.flatnonzero(keep):
            hit = (i // 4) % 2 == 1 and not np.array_equal(frames[i], orig[i])
            if not hit:
                out[i] = np.random.default_rng(1000 + i).normal(0.0, 2000.0, FRAME)
        return np.round(out).astype(np.int16).reshape(-1)

    res = R.run_truth(stream, damaged_odd, 'odd', arms=('randomfill_5',), draws=1, calibrate=True)
    truth = slot_noise_pcm(stream.frames, stream.keep)
    seen = 0
    for c, curves in res['calibration'].items():
        row = [r for r in res['rows'] if r['cls'] == c][0]
        slots = [s for s in stream.role0 if names[int(stream.cls[s])] == c]
        cost = [lsd_independent(np.zeros(FRAME), truth[s * FRAME:(s + 1) * FRAME].astype(np.float64))[0] * ((s // 4) % 2) for s in slots]
        assert row['n'] == len(slots)
        assert row['lsd_lo'] == pytest.approx(np.mean(cost), rel=1e-4)
        env = np.maximum.accumulate(curves['lsd_lo'])
        assert row['lsd_lo'] <= env[-1]
        want = float(np.interp(row['lsd_lo'], env, R.ERASURE_PERCENT))
        assert row['eq_lsd_lo'] == pytest.approx(want, rel=1e-9)
        assert 20 < row['eq_lsd_lo'] < 75, (c, row['eq_lsd_lo'])
        seen += 1
    assert seen == 4


# ----------------------------------------------------------------------------------------------------------------
# refusals and argument errors
# ----------------------------------------------------------------------------------------------------------------
def test_X1b_refuses_a_stream_without_a_role0_word_and_unknown_arms():
    plain = plain_group(5)
    ks = np.arange(16, dtype=np.uint8)
    s = R.build_stream(np.array([7]), make_du(plain, ks)[None], np.ones((1, 3), bool), ks[None], np.array([False]))
    with pytest.raises(Refusal) as e:
        R.run_truth(s, noise_pcm, 'none')
    assert e.value.reasons == ['no_role0_words']
    stream, _, _ = toy_stream()
    with pytest.raises(ValueError):
        R.run_truth(stream, noise_pcm, 'toy', arms=('randomfill_10',))
    with pytest.raises(ValueError):
        R.run_truth(stream, noise_pcm, 'toy', arms=('ea_9_p1',))            # the EA arms are not built (needs the tcx_ea probe)


def test_X1b_refuses_a_missing_devset_and_a_missing_decoder(tmp_path):
    with pytest.raises(Refusal) as e:
        R.load_dev_stream('nope', devsets=tmp_path)
    assert e.value.reasons == ['missing_devset']
    with pytest.raises(Refusal) as e:
        R.evs_decoder(tmp_path / 'EVS_dec_absent')
    assert e.value.reasons == ['decoder_missing']


def test_X1b_module_text_is_ascii_without_tabs_or_todo_and_imports_without_side_effects():
    src = (M1 / 'm1lib' / 'role0_hidden_truth.py').read_text(encoding='utf-8')
    src.encode('ascii')
    assert '\t' not in src and ('TO' + 'DO') not in src
    import subprocess
    code = ('import sys; sys.path.insert(0, %r); import m1lib.role0_hidden_truth as r; '
            'bad = [m for m in ("keyed_listen", "group_key_audit", "group_text_keys", "mode_mix", "m1_mode_mix") if m in sys.modules]; '
            'print(bad, [p for p in sys.path if p.endswith("scripts")])' % str(M1))
    out = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True, check=True).stdout.strip()
    assert out == '[] []', out


# ----------------------------------------------------------------------------------------------------------------
# the capture format: a block written by the real writer, read by the consumer-side reader
# ----------------------------------------------------------------------------------------------------------------
def sidecar_cells(khz):
    dev = json.loads((FIX_ANALYSIS / 'dev_inputs.json').read_text())['cells']
    out = []
    for stem in ('jl1edu-6140-20261204T220059Z', 'edo-6140-20261204T220757Z'):
        out.append(dict(stem=stem.replace('-6140-', '-%d-' % khz), wav_sha256=dev[stem]['wav_sha256'],
                        receipt_sha256=dev[stem]['receipt_sha256'], timing_csv_sha256=None,
                        data_units_npz_sha256=dev[stem]['data_units_npz_sha256'], msc_bin_sha256=dev[stem]['msc_bin_sha256']))
    return out


def make_record(counter, ks, accepted):
    f = np.float32
    return keys.GroupKey(counter=counter, ks=bytes(ks), accepted=accepted, choice=0 if accepted else -1, alt_choice=-1, rescue=0,
                         margin5=f(40.0 if accepted else 0.5), margin8=f(40.0 if accepted else 0.5),
                         margin5_f64=40.0 if accepted else 0.5, prov='text', prev_used=False, t_complete_ns=1796000000000000000 + counter,
                         flags=(), ncands=1)


class Block:
    """Block output tree of frequency khz: counters 200 (accepted), 201 (not accepted), 202 (accepted), and a partial group
    205 (only phase 0 held, no keys row)."""

    def __init__(self, tmp_path, khz=6140):
        self.khz = khz
        self.dir = Path(tmp_path) / 'block'
        self.dir.mkdir()
        self.counters = [200, 201, 202]
        self.accepted = {200: True, 201: False, 202: True}
        self.plain = {c: plain_group(10 + c) for c in self.counters}
        self.ks = {c: np.random.default_rng(300 + c).integers(0, 256, 16).astype(np.uint8) for c in self.counters}
        recs = [make_record(c, self.ks[c], self.accepted[c]) for c in self.counters]
        unit_rows = []
        for c in self.counters:
            du = make_du(self.plain[c], self.ks[c])
            unit_rows += [(c, p, bytes(du[p]), True) for p in range(3)]
        self.partial_du = np.random.default_rng(9).integers(0, 256, 716).astype(np.uint8)
        unit_rows.append((205, 0, bytes(self.partial_du), True))
        group_rows = []
        for r in recs:
            group_rows.append(dict(counter=r.counter, window_ms=0, edge=0, status='S1' if r.accepted else 'S2', held=7, admitted=7,
                                   t_complete_ns=r.t_complete_ns, prev_used=0, prov='text', margin5=r.margin5, margin8=r.margin8,
                                   choice=r.choice, accepted=int(r.accepted), alt_choice=r.alt_choice, rescue=r.rescue, mixed_rx=0))
        group_rows.append(dict(counter=205, window_ms=0, edge=0, status='S5', held=1, admitted=1, prov='', accepted=0, mixed_rx=0))
        self.outputs = interface.write_frequency_block(self.dir, khz, recs, unit_rows, group_rows, sidecar_cells(khz), COMMIT, SPEC_SHA)
        self.report = {'spec_sha256': SPEC_SHA, 'constants': {'T_REF_MS': 1795934381232, 'C_REF': 44000000, 'W_MS': 300000,
                                                              'D_MS': 4000, 'LAMBDA_MS': 0, 'ACCEPT_MARGIN': 5.0},
                       'pins': {}, 'canary': {}, 'frequencies': {str(khz): {
                           'valid': True, 'reasons': [], 'partial': False, 'stage': 'done', 'outputs': dict(self.outputs),
                           'checks': {}, 'totals': {}}}}

    def entry(self):
        return self.report['frequencies'][str(self.khz)]

    def stream(self, report=None):
        return R.load_block_stream(self.dir, self.khz, self.report if report is None else report)


def test_X1b_block_stream_has_the_padded_union_and_the_role0_words_of_accepted_groups(tmp_path):
    b = Block(tmp_path)
    s = b.stream()
    assert s.first == 200 and s.n == (205 - 200 + 1) * 60
    want_slots = [(c - 200) * 60 + w for c in (200, 202) for w in range(0, 60, 4)]
    assert np.flatnonzero(s.keep).tolist() == want_slots
    for c in (200, 202):
        for w in range(0, 60, 4):
            assert s.frames[(c - 200) * 60 + w].tolist() == b.plain[c][w].tolist()
    # counter 201 is read but not accepted, 203 and 204 have no row, 205 is the padded partial group: none of them is kept
    assert not s.keep[60:120].any() and not s.keep[180:].any()
    assert s.role0_words() == {c: sum(1 for cc in (200, 202) for w in range(0, 60, 4) if exp_class(b.plain[cc][w, 0]) == c)
                               for c in R.CLASSES}


def test_X1b_block_refuses_valid_false_and_partial_frequency_blocks(tmp_path):
    """ANALYSIS-SPEC 0 and 6.2: a frequency-block with valid=false or partial=true contributes nothing (reasons valid_false,
    partial), decided from the report before any file is read; the run is NOT MEASURED for that block."""
    b = Block(tmp_path)
    for valid, partial, want in ((False, False, ['valid_false']), (True, True, ['partial']), (False, True, ['valid_false', 'partial'])):
        rep = copy.deepcopy(b.report)
        rep['frequencies']['6140'].update(valid=valid, partial=partial)
        with pytest.raises(Refusal) as e:
            b.stream(rep)
        assert e.value.reasons == want and e.value.run_level is False
    # the same report with the planted flags cleared reads again
    assert b.stream().n == 360


def test_X1b_block_refuses_an_absent_frequency_a_changed_file_and_a_legacy_keys_file(tmp_path):
    b = Block(tmp_path)
    with pytest.raises(Refusal) as e:
        R.load_block_stream(b.dir, 3205, b.report)
    assert e.value.reasons == ['frequency_absent']
    # a changed keys file no longer matches the sha256 of report.json outputs
    keys_path = b.dir / 'keys_6140.npz'
    keep = keys_path.read_bytes()
    with np.load(keys_path) as z:
        arrays = {k: z[k] for k in z.files}
    arrays['choice'][0] = 1
    detnpz.write_npz(keys_path, arrays)
    with pytest.raises(Refusal) as e:
        b.stream()
    assert e.value.reasons == ['manifest_mismatch'] and e.value.run_level is True
    b.entry()['outputs']['keys_6140.npz'] = contract.sha256_file(keys_path)
    with pytest.raises(Refusal) as e:
        b.stream()                                                      # a choice > 0 row is a legacy batch-format file
    assert e.value.reasons == ['legacy_choice']
    keys_path.write_bytes(keep)
    b.entry()['outputs']['keys_6140.npz'] = contract.sha256_file(keys_path)
    assert b.stream().n == 360


def test_X1b_block_arrays_use_only_held_and_in_time_rows(tmp_path):
    """The units of a not-held row are zero bytes: a phase without a held, in-time row is not present, so its role-0 words are not
    kept (read from the arrays the module builds, against the rows the writer wrote)."""
    b = Block(tmp_path)
    blk = interface.read_frequency_block(b.dir, 6140, b.report)
    counters, du, present, ks, accepted = R.arrays_from_block(blk)
    assert counters.tolist() == [200, 201, 202, 205] and accepted.tolist() == [True, False, True, False]
    assert present.tolist() == [[True] * 3, [True] * 3, [True] * 3, [True, False, False]]
    assert du[3, 0].tolist() == b.partial_du.tolist() and not du[3, 1:].any()
    assert ks[0].tolist() == b.ks[200].tolist() and not ks[3].any()
    for i, c in enumerate((200, 201, 202)):
        assert du[i].tolist() == make_du(b.plain[c], b.ks[c]).tolist()


# ----------------------------------------------------------------------------------------------------------------
# command line, with the stand-in decoder
# ----------------------------------------------------------------------------------------------------------------
def fake_evs(monkeypatch):
    def factory(path=None, rate_khz=32):
        noise_pcm.sha256 = 'f' * 64
        return noise_pcm
    monkeypatch.setattr(R, 'evs_decoder', factory)


def test_X1b_cli_dev_run_writes_json_and_never_pools(tmp_path, monkeypatch, capsys):
    fake_evs(monkeypatch)
    stream, plains, kept = toy_stream()
    for name, seed in (('toyA', 1), ('toyB', 2)):
        counters = np.array([300, 301], np.int64)
        ks = np.stack([np.arange(16, dtype=np.uint8) + seed, np.arange(16, dtype=np.uint8) * 3 + seed])
        pl = [plain_group(seed), plain_group(seed + 10)]
        np.savez(tmp_path / ('%s.npz' % name), counters=counters, du=np.stack([make_du(p, k) for p, k in zip(pl, ks)]), ks=ks,
                 accepted=np.array([True, True]))
    monkeypatch.setattr(R, 'DEVSETS', tmp_path)
    out = tmp_path / 'res.json'
    assert R.main(['--dev', 'toyA', '--dev', 'toyB', '--arms', 'exact', 'conceal', 'randomfill_9', '--draws', '1',
                   '--no-calibration', '--out', str(out)]) == 0
    text = capsys.readouterr().out
    data = json.loads(out.read_text())['runs']
    assert [r['name'] for r in data] == ['toyA', 'toyB'] and all(r['measured'] for r in data)
    assert text.count('role-0-as-hidden truth (protocol 6; report only, not a gate): toy') == 2
    assert data[0]['role0_words'] == {c: sum(1 for w in range(0, 60, 4) for p in (plain_group(1), plain_group(11))
                                             if exp_class(p[w, 0]) == c) for c in R.CLASSES}
    assert data[0]['decoder_sha256'] == 'f' * 64 and list(data[0]) == sorted(data[0])
    assert {r['strategy'] for r in data[0]['rows']} == {'exact', 'conceal', 'randomfill_9'}
    assert all(r['eq_lsd_lo'] is None for r in data[0]['rows'])                   # no calibration asked


def test_X1b_cli_block_run_and_its_refusal_line(tmp_path, monkeypatch, capsys):
    fake_evs(monkeypatch)
    b = Block(tmp_path)
    rep_path = tmp_path / 'report.json'
    rep_path.write_text(json.dumps(b.report))
    out = tmp_path / 'res.json'
    assert R.main(['--block', str(b.dir), '--khz', '6140', '--report', str(rep_path), '--arms', 'exact', 'conceal', '--no-calibration',
                   '--out', str(out)]) == 0
    assert json.loads(out.read_text())['runs'][0]['name'] == 'block-6140'
    capsys.readouterr()
    bad = copy.deepcopy(b.report)
    bad['frequencies']['6140']['partial'] = True
    rep_path.write_text(json.dumps(bad))
    assert R.main(['--block', str(b.dir), '--khz', '6140', '--report', str(rep_path), '--out', str(out)]) == 2
    line = capsys.readouterr().out.strip()
    assert line == 'role-0-as-hidden truth (protocol 6; report only, not a gate): block-6140: NOT MEASURED (partial)'
    run = json.loads(out.read_text())['runs'][0]
    assert run['measured'] is False and run['reasons'] == ['partial']


def test_X1b_cli_refuses_arguments(tmp_path, monkeypatch, capsys):
    fake_evs(monkeypatch)
    with pytest.raises(SystemExit) as e:
        R.main(['--block', str(tmp_path)])                       # --khz missing
    assert e.value.code == 2
    with pytest.raises(SystemExit) as e:
        R.main(['--dev', 'a', '--dev', 'b', '--name', 'x'])
    assert e.value.code == 2
    monkeypatch.setattr(R, 'DEVSETS', tmp_path)
    assert R.main(['--dev', 'absent']) == 2
    assert capsys.readouterr().out.strip() == ('role-0-as-hidden truth (protocol 6; report only, not a gate): absent: '
                                               'NOT MEASURED (missing_devset)')


# ----------------------------------------------------------------------------------------------------------------
# the summary, the text of a run and the constants, on hand-written inputs
# ----------------------------------------------------------------------------------------------------------------
INF = float('inf')


def srow(strategy, draw, cls, n, esr, lo, hi, eq_lo):
    return dict(strategy=strategy, draw=draw, cls=cls, n=n, esr_db=esr, lsd_lo=lo, lsd_hi=hi, eq_esr_db=None, eq_lsd_lo=eq_lo,
                eq_lsd_hi=None)


def test_X1b_summary_is_the_mean_over_draws_of_every_figure_and_inf_stays_inf():
    """Asymmetric values, so that the mean differs from the largest, the smallest, the median and the first of the draws."""
    rows = [srow('randomfill_3', 0, 'hq', 10, -10.0, 2.0, 4.0, 10.0), srow('randomfill_3', 1, 'hq', 10, -20.0, 4.0, 8.0, 20.0),
            srow('randomfill_3', 2, 'hq', 10, -60.0, 9.0, 15.0, 60.0),
            srow('randomfill_8', 0, 'hq', 10, -50.0, 1.0, 2.0, 5.0), srow('randomfill_8', 1, 'hq', 10, -40.0, 3.0, 4.0, INF),
            srow('conceal', 0, 'tcx20', 7, 0.0, 9.5, 10.5, INF),
            srow('exact', 0, 'tcx20', 7, -150.0, 0.0, 0.0, None)]
    s = R.summarise(rows)
    assert s['hq']['randomfill_3'] == dict(n=10, draws=3, esr_db=-30.0, lsd_lo=5.0, lsd_hi=9.0, eq_lsd_lo=30.0)
    assert s['hq']['randomfill_8'] == dict(n=10, draws=2, esr_db=-45.0, lsd_lo=2.0, lsd_hi=3.0, eq_lsd_lo=INF)       # inf stays inf
    assert s['tcx20']['conceal'] == dict(n=7, draws=1, esr_db=0.0, lsd_lo=9.5, lsd_hi=10.5, eq_lsd_lo=INF)
    assert s['tcx20']['exact'] == dict(n=7, draws=1, esr_db=-150.0, lsd_lo=0.0, lsd_hi=0.0, eq_lsd_lo=None)           # no calibration
    assert set(s) == {'hq', 'tcx20'} and set(s['hq']) == {'randomfill_3', 'randomfill_8'}
    # one draw without a calibration figure makes the mean of the figure unknown, not the mean of the others
    mixed = [srow('randomfill_1', 0, 'hq', 4, -1.0, 1.0, 1.0, 10.0), srow('randomfill_1', 1, 'hq', 4, -1.0, 1.0, 1.0, None)]
    assert R.summarise(mixed)['hq']['randomfill_1']['eq_lsd_lo'] is None
    assert R.summarise([]) == {}


def test_X1b_run_summary_is_the_mean_of_the_draws_of_the_run():
    """Through a run: the rows of the randomfill arms differ from draw to draw (the stand-in decoder reads every byte) and the
    summary holds the mean of exactly those rows, the active-frame count and the number of draws."""
    stream, _, _ = toy_stream()
    res = R.run_truth(stream, noise_pcm, 'toy', arms=('exact', 'conceal', 'randomfill_4'), draws=3, calibrate=False)
    seen = 0
    for c, per in res['summary'].items():
        mine = [r for r in res['rows'] if r['cls'] == c and r['strategy'] == 'randomfill_4']
        assert [r['draw'] for r in mine] == [0, 1, 2]
        assert len({r['esr_db'] for r in mine}) == 3 and len({r['lsd_lo'] for r in mine}) == 3     # the draws do differ
        got = per['randomfill_4']
        assert got['draws'] == 3 and got['n'] == mine[0]['n']
        assert got['esr_db'] == pytest.approx(sum(r['esr_db'] for r in mine) / 3, rel=1e-12)
        assert got['lsd_lo'] == pytest.approx(sum(r['lsd_lo'] for r in mine) / 3, rel=1e-12)
        assert got['lsd_hi'] == pytest.approx(sum(r['lsd_hi'] for r in mine) / 3, rel=1e-12)
        assert got['eq_lsd_lo'] is None and per['exact']['draws'] == 1 and per['conceal']['draws'] == 1
        seen += 1
    assert seen == 4


def hand_result():
    """A result dict with distinct counts per class, the classes and the strategies in a scrambled insertion order, an unknown
    equivalent erasure, an infinite one, a class with an empty summary and a class that is absent."""
    full = lambda n, eq_lo, lo, hi: dict(n=n, draws=1, esr_db=-3.0, lsd_lo=lo, lsd_hi=hi, eq_lsd_lo=eq_lo)      # noqa: E731
    return {'name': 'hand', 'role0_words': {'tcx20': 11, 'hq': 22, 'acelp': 33, 'other': 44},
            'summary': {
                'other': {'conceal': full(5, INF, 12.0, 99.0), 'exact': full(5, 0.0, 0.0, 77.0)},
                'acelp': {'randomfill_9': full(40, 12.34, 5.678, 88.88), 'exact': full(40, 0.0, 0.0, 66.0),
                          'randomfill_0': full(40, 61.25, 9.999, 55.5), 'conceal': full(40, INF, 14.0, 44.4)},
                'tcx20': {'randomfill_4': full(30, None, 3.14159, 33.3), 'exact': full(30, 0.0, 0.0, 22.2)},
                'hq': {}}}


def table_line(strategy, eq, lsd):
    return '    ' + strategy.ljust(14) + ' ' + eq.rjust(6) + ' | ' + ('%.2f' % lsd).rjust(6)


def test_X1b_report_lines_text_classes_in_order_strategies_in_order_and_lsd_lo_in_the_table():
    """The table prints the equivalent erasure (percent, one decimal) and the raw LSD 50-8000 Hz, never the 8-16 kHz LSD; classes
    in the order tcx20, hq, acelp, other and strategies in the order of ARMS, whatever order the summary was built in; the header
    counts are tcx20, hq, acelp, other (distinct numbers here); a class with an empty summary or none is left out."""
    lines = R.report_lines(hand_result())
    head = 'role-0-as-hidden truth (protocol 6; report only, not a gate): hand: role-0 words of accepted groups tcx20 11, hq 22, acelp 33, other 44'
    assert lines == [
        head,
        '  [tcx20] role-0-as-hidden over 30 active frames (equivalent erasure % | raw LSD 50-8000 Hz)',
        table_line('exact', '0.0', 0.0),
        table_line('randomfill_4', 'n/a', 3.14159),
        '  [acelp] role-0-as-hidden over 40 active frames (equivalent erasure % | raw LSD 50-8000 Hz)',
        table_line('exact', '0.0', 0.0),
        table_line('conceal', 'inf', 14.0),
        table_line('randomfill_0', '61.2', 9.999),
        table_line('randomfill_9', '12.3', 5.678),
        '  [other] role-0-as-hidden over 5 active frames (equivalent erasure % | raw LSD 50-8000 Hz)',
        table_line('exact', '0.0', 0.0),
        table_line('conceal', 'inf', 12.0)]
    # the same lines, typed out once with their exact column positions
    assert lines[3] == '    randomfill_4      n/a |   3.14'
    assert lines[8] == '    randomfill_9     12.3 |   5.68'
    assert lines[7] == '    randomfill_0     61.2 |  10.00'
    assert lines[6] == '    conceal           inf |  14.00'
    assert not any('88.88' in x or '99.00' in x or '55.50' in x for x in lines)               # lsd_hi is not in the table
    for x in lines:
        x.encode('ascii')


def test_X1b_report_lines_counts_are_taken_by_class_name():
    """Each count goes to the class of its name: tcx20, hq, acelp, other are 1, 2, 3, 4 here."""
    res = dict(hand_result(), role0_words={'tcx20': 1, 'hq': 2, 'acelp': 3, 'other': 4}, summary={})
    assert R.report_lines(res) == ['role-0-as-hidden truth (protocol 6; report only, not a gate): hand: role-0 words of accepted '
                                   'groups tcx20 1, hq 2, acelp 3, other 4']


def test_X1b_constants_are_the_documented_ones_and_the_run_carries_them():
    want = {'rate_hz': 32000, 'frame': 640, 'active_floor_dbfs': -60.0, 'erasure_percent': [0, 2, 5, 10, 25, 50, 75], 'draws': 3,
            'seed': [20261205, 1, 'draw', 'sum of the code points of the run name'], 'classes': ['tcx20', 'hq', 'acelp', 'other'],
            'arms': ['exact', 'conceal'] + ['randomfill_%d' % k for k in range(10)]}
    assert R.constants() == want
    stream, _, _ = toy_stream()
    res = R.run_truth(stream, noise_pcm, 'toy', arms=('exact',), draws=1, calibrate=False)
    assert res['constants'] == want
    assert (R.RATE_HZ, R.FRAME, R.ACTIVE_FLOOR_DBFS, R.DRAWS, R.SEED, R.SEED_TAG) == (32000, 640, -60.0, 3, 20261205, 1)
    assert R.ERASURE_PERCENT == (0, 2, 5, 10, 25, 50, 75) and R.METRICS == ('esr_db', 'lsd_lo', 'lsd_hi')
    assert R.CLASSES == ('tcx20', 'hq', 'acelp', 'other') and R.CLASS_CODE == {'acelp': 0, 'hq': 1, 'tcx20': 2, 'other': 3}
    assert R.ARMS == tuple(want['arms']) and R.RANDOMFILL_K == tuple(range(10))
    assert R.KEY_COLS.tolist() == [1, 4, 7, 10, 13, 16, 19, 22, 25, 28, 31]


def test_X1b_classes_come_in_the_documented_order_everywhere():
    """tcx20, hq, acelp, other: the role-0 word counts, the rows of an arm and the calibration curves."""
    stream, _, _ = toy_stream()
    assert list(stream.role0_words()) == ['tcx20', 'hq', 'acelp', 'other']
    res = R.run_truth(stream, slot_noise_pcm, 'toy', arms=('exact', 'conceal'), draws=1, calibrate=True)
    for arm in ('exact', 'conceal'):
        assert [r['cls'] for r in res['rows'] if r['strategy'] == arm] == ['tcx20', 'hq', 'acelp', 'other']
    assert list(res['calibration']) == ['tcx20', 'hq', 'acelp', 'other'] and list(res['role0_words']) == ['tcx20', 'hq', 'acelp', 'other']
    assert list(res['summary']) == ['tcx20', 'hq', 'acelp', 'other']
    assert list(res['calibration']['hq']) == ['esr_db', 'lsd_lo', 'lsd_hi']
    assert all(len(v) == 7 for c in res['calibration'].values() for v in c.values())


# ----------------------------------------------------------------------------------------------------------------
# which decodes an arm set needs
# ----------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize('arms,draws,calibrate,decodes,strategies', [
    (('conceal',), 3, False, 1, {'conceal'}),
    (('exact',), 3, False, 1, {'exact'}),
    ((), 3, False, 1, set()),
    (('randomfill_3',), 2, False, 1 + 2, {'randomfill_3'}),
    (('randomfill_3', 'randomfill_9'), 2, False, 1 + 4, {'randomfill_3', 'randomfill_9'}),
    (('conceal',), 2, True, 1 + 2 * 6, {'conceal'}),
    (('exact',), 1, True, 1 + 6, {'exact'}),
    ((), 1, True, 1 + 6, set())])
def test_X1b_each_arm_alone_scores_only_itself_and_decodes_only_what_it_needs(arms, draws, calibrate, decodes, strategies):
    """A subset of arms is a run of its own: the truth decode, one decode per randomfill arm and draw, six per draw for the
    calibration (the 0 percent point needs none). Conceal and exact need nothing beyond the truth."""
    stream, _, _ = toy_stream()
    rec = Recorder(noise_pcm)
    res = R.run_truth(stream, rec, 'toy', arms=arms, draws=draws, calibrate=calibrate)
    assert len(rec.calls) == decodes
    assert {r['strategy'] for r in res['rows']} == strategies
    if 'conceal' in arms:
        rows = [r for r in res['rows'] if r['strategy'] == 'conceal']
        assert len(rows) == 4 and all(r['draw'] == 0 and r['lsd_lo'] > 0 and r['esr_db'] == 0.0 for r in rows)
    if 'exact' in arms:
        rows = [r for r in res['rows'] if r['strategy'] == 'exact']
        assert len(rows) == 4 and all(r['lsd_lo'] == 0.0 and r['esr_db'] < -100 for r in rows)
    if calibrate and 'conceal' in arms:                       # silence is worse than 75 percent random erasure on all three scores
        for r in res['rows']:
            assert (r['eq_esr_db'], r['eq_lsd_lo'], r['eq_lsd_hi']) == (INF, INF, INF)
    if calibrate and 'exact' in arms:
        for r in res['rows']:
            assert (r['eq_esr_db'], r['eq_lsd_lo'], r['eq_lsd_hi']) == (0.0, 0.0, 0.0)
    if not calibrate:
        assert res['calibration'] is None and all(r['eq_lsd_lo'] is None for r in res['rows'])


# ----------------------------------------------------------------------------------------------------------------
# the equivalent erasure of each score is read on the calibration curve of that score
# ----------------------------------------------------------------------------------------------------------------
def test_X1b_equivalent_erasure_of_each_metric_is_read_on_the_curve_of_that_metric():
    """ESR, LSD 50-8000 Hz and LSD 8-16 kHz each have a calibration curve (mean over two draws) and each row's eq_esr_db,
    eq_lsd_lo and eq_lsd_hi is read on the curve of its own metric. Curves and rows are re-derived here per word in float64 from
    the documented draws: a decoder that silences the odd-numbered words of an arm (every randomfill word differs from the truth)
    and decodes the others as the truth; an erased word decodes to silence, so a word costs its energy (ESR) and its spectral
    distance to silence (LSD) when it is gone and nothing otherwise."""
    stream = big_stream()
    orig = stream.frames.copy()
    names = {v: k for k, v in R.CLASS_CODE.items()}

    def damaged_odd(frames, keep):
        out = np.zeros((len(frames), FRAME), np.float64)
        for i in np.flatnonzero(keep):
            if not ((i // 4) % 2 == 1 and not np.array_equal(frames[i], orig[i])):
                out[i] = np.random.default_rng(1000 + i).normal(0.0, 2000.0, FRAME)
        return np.round(out).astype(np.int16).reshape(-1)

    arms = ('exact', 'conceal', 'randomfill_5')
    res = R.run_truth(stream, damaged_odd, 'odd', arms=arms, draws=2, calibrate=True)
    truth = slot_noise_pcm(stream.frames, stream.keep)
    ps = R.ERASURE_PERCENT
    erase = [draws_independent('odd', d, len(stream.role0), stream.n)[1] for d in range(2)]
    distinct = []
    for c in R.CLASSES:
        slots = [int(s) for s in stream.role0 if names[int(stream.cls[s])] == c
                 and float((truth[s * FRAME:(s + 1) * FRAME].astype(np.float64) ** 2).sum()) > FLOOR_ENERGY]
        assert len(slots) > 50, c
        frames = [truth[s * FRAME:(s + 1) * FRAME].astype(np.float64) for s in slots]
        energy = np.array([(f ** 2).sum() for f in frames])
        lo = np.array([lsd_independent(np.zeros(FRAME), f)[0] for f in frames])
        hi = np.array([lsd_independent(np.zeros(FRAME), f)[1] for f in frames])

        def scores(gone):
            return {'esr_db': float(10 * np.log10(energy[gone].sum() + 1e-3) - 10 * np.log10(energy.sum() + 1e-3)),
                    'lsd_lo': float((lo * gone).sum() / len(slots)), 'lsd_hi': float((hi * gone).sum() / len(slots))}

        curve = {m: [float(np.mean([scores(erase[d][p][slots])[m] for d in range(2)])) for p in ps] for m in R.METRICS}
        for m in R.METRICS:
            assert res['calibration'][c][m] == pytest.approx(curve[m], rel=1e-4, abs=1e-6), (c, m)
        want = {'exact': scores(np.zeros(len(slots), bool)), 'conceal': scores(np.ones(len(slots), bool)),
                'randomfill_5': scores(np.array([(s // 4) % 2 == 1 for s in slots]))}
        for r in res['rows']:
            if r['cls'] != c:
                continue
            for m in R.METRICS:
                assert r[m] == pytest.approx(want[r['strategy']][m], rel=1e-4, abs=1e-5), (c, r['strategy'], m)
                eq = eq_by_walking(want[r['strategy']][m], ps, curve[m])
                got = r['eq_' + m]
                if eq == INF:
                    assert got == INF, (c, r['strategy'], m)
                else:
                    assert got == pytest.approx(eq, rel=0, abs=1e-4), (c, r['strategy'], m, got, eq)
            if r['strategy'] == 'randomfill_5':
                assert all(0 < r['eq_' + m] < 100 and r['eq_' + m] != INF for m in R.METRICS)
                distinct.append((r['eq_esr_db'], r['eq_lsd_lo'], r['eq_lsd_hi']))
    assert len(distinct) == 4 * 2                   # four classes, two draws
    for a, b, c3 in distinct:                      # the test can tell the curves apart: the three readings differ
        assert abs(a - b) > 1e-3 and abs(a - c3) > 1e-3 and abs(b - c3) > 1e-4, (a, b, c3)


# ----------------------------------------------------------------------------------------------------------------
# the decoder wrapper against a stand-in executable (no EVS needed)
# ----------------------------------------------------------------------------------------------------------------
FAKE_DECODER = """#!%s
import json, os, shutil, sys
import numpy as np
log = os.environ.get('FAKE_LOG')
if log:
    with open(log, 'w') as fh:
        json.dump(sys.argv[1:], fh)
    shutil.copy(sys.argv[-2], log + '.stream')
rc = int(os.environ.get('FAKE_RC', '0'))
if rc:
    sys.stderr.write('decoder exploded: bad stream')
    sys.exit(rc)
np.arange(int(os.environ['FAKE_SAMPLES']), dtype='<i2').tofile(sys.argv[-1])
"""


def fake_binary(tmp_path):
    path = tmp_path / 'EVS_dec_fake'
    path.write_text(FAKE_DECODER % sys.executable)
    path.chmod(0o755)
    return path


def test_X1b_decoder_wrapper_runs_the_binary_on_the_g192_stream_and_reads_its_pcm(tmp_path, monkeypatch):
    path = fake_binary(tmp_path)
    dec = R.evs_decoder(path)
    assert dec.sha256 == hashlib.sha256(path.read_bytes()).hexdigest()
    stream, _, _ = toy_stream()
    n = 40                                                                   # 25600 samples: a ramp that fits int16
    frames, keep = stream.frames[:n], stream.keep[:n]
    monkeypatch.setenv('FAKE_SAMPLES', str(n * FRAME))
    monkeypatch.setenv('FAKE_LOG', str(tmp_path / 'log.json'))
    pcm = dec(frames, keep)
    assert pcm.dtype == np.dtype('<i2') and pcm.tolist() == list(range(n * FRAME))
    args = json.loads((tmp_path / 'log.json').read_text())
    assert args[:3] == ['-q', '-no_delay_cmp', '32'] and len(args) == 5
    gka.write_g192(str(tmp_path / 'want.192'), np.ascontiguousarray(frames), keep)
    assert (tmp_path / 'log.json.stream').read_bytes() == (tmp_path / 'want.192').read_bytes()      # kept frames as given, erased elsewhere
    R.evs_decoder(path, rate_khz=16)(frames, keep)
    assert json.loads((tmp_path / 'log.json').read_text())[:3] == ['-q', '-no_delay_cmp', '16']


def test_X1b_decoder_wrapper_raises_when_the_binary_fails_or_writes_the_wrong_length(tmp_path, monkeypatch):
    path = fake_binary(tmp_path)
    dec = R.evs_decoder(path)
    stream, _, _ = toy_stream()
    n = 40                                                                   # 25600 samples: a ramp that fits int16
    frames, keep = stream.frames[:n], stream.keep[:n]
    monkeypatch.setenv('FAKE_SAMPLES', str(n * FRAME - 1))                   # one sample short
    with pytest.raises(RuntimeError, match=r'EVS_dec wrote %d samples for %d frames' % (n * FRAME - 1, n)):
        dec(frames, keep)
    monkeypatch.setenv('FAKE_SAMPLES', str(n * FRAME + 1))                   # one sample long
    with pytest.raises(RuntimeError, match='EVS_dec wrote'):
        dec(frames, keep)
    monkeypatch.setenv('FAKE_SAMPLES', str(n * FRAME))
    assert len(dec(frames, keep)) == n * FRAME
    monkeypatch.setenv('FAKE_RC', '3')
    with pytest.raises(RuntimeError, match='EVS_dec failed: decoder exploded'):
        dec(frames, keep)


def test_X1b_decoder_wrapper_does_not_run_the_binary_for_a_stream_without_a_kept_frame(tmp_path, monkeypatch):
    """EVS_dec writes nothing when it never sees a good frame: the wrapper answers silence of the right length itself."""
    path = fake_binary(tmp_path)
    dec = R.evs_decoder(path)
    monkeypatch.setenv('FAKE_RC', '9')                                       # would raise if the binary were run
    monkeypatch.setenv('FAKE_LOG', str(tmp_path / 'never.json'))
    stream, _, _ = toy_stream()
    pcm = dec(stream.frames[:40], np.zeros(40, bool))
    assert pcm.dtype == np.dtype('int16') and len(pcm) == 40 * FRAME and not pcm.any()
    assert not (tmp_path / 'never.json').exists()


# ----------------------------------------------------------------------------------------------------------------
# command line: draws, report name, decoder
# ----------------------------------------------------------------------------------------------------------------
def write_toy_devsets(tmp_path, names=('toyA',)):
    for seed, name in enumerate(names, start=1):
        counters = np.array([300, 301], np.int64)
        ks = np.stack([np.arange(16, dtype=np.uint8) + seed, np.arange(16, dtype=np.uint8) * 3 + seed])
        pl = [plain_group(seed), plain_group(seed + 10)]
        np.savez(tmp_path / ('%s.npz' % name), counters=counters, du=np.stack([make_du(p, k) for p, k in zip(pl, ks)]), ks=ks,
                 accepted=np.array([True, True]))


def test_X1b_cli_draws_flag_sets_the_number_of_draws_and_the_default_is_three(tmp_path, monkeypatch):
    fake_evs(monkeypatch)
    write_toy_devsets(tmp_path)
    monkeypatch.setattr(R, 'DEVSETS', tmp_path)
    for flags, want in (([], [0, 1, 2]), (['--draws', '1'], [0]), (['--draws', '2'], [0, 1]), (['--draws', '4'], [0, 1, 2, 3])):
        out = tmp_path / 'r.json'
        assert R.main(['--dev', 'toyA', '--arms', 'randomfill_9', '--no-calibration', '--out', str(out)] + flags) == 0
        run = json.loads(out.read_text())['runs'][0]
        assert sorted({r['draw'] for r in run['rows']}) == want, flags
        assert {v['randomfill_9']['draws'] for v in run['summary'].values()} == {len(want)}


def test_X1b_cli_block_reads_report_json_of_the_block_directory_by_default(tmp_path, monkeypatch, capsys):
    fake_evs(monkeypatch)
    b = Block(tmp_path)
    out = tmp_path / 'res.json'
    (b.dir / 'report.json').write_text(json.dumps(b.report))
    other = tmp_path / 'not_the_report.json'                                  # a report of another run: no frequency 6140 is valid
    bad = copy.deepcopy(b.report)
    bad['frequencies']['6140']['valid'] = False
    other.write_text(json.dumps(bad))
    assert R.main(['--block', str(b.dir), '--khz', '6140', '--arms', 'exact', '--no-calibration', '--out', str(out)]) == 0
    run = json.loads(out.read_text())['runs'][0]
    assert run['measured'] is True and run['name'] == 'block-6140' and run['role0_words'] == {
        c: sum(1 for cc in (200, 202) for w in range(0, 60, 4) if exp_class(b.plain[cc][w, 0]) == c) for c in R.CLASSES}
    capsys.readouterr()
    assert R.main(['--block', str(b.dir), '--khz', '6140', '--report', str(other), '--arms', 'exact', '--no-calibration',
                   '--out', str(out)]) == 2                                   # the flag wins over the default file
    assert 'NOT MEASURED (valid_false)' in capsys.readouterr().out
    # a frequency that the report does not list is refused as absent, for that run only
    assert R.main(['--block', str(b.dir), '--khz', '3205', '--arms', 'exact', '--no-calibration', '--out', str(out)]) == 2
    assert capsys.readouterr().out.strip() == 'role-0-as-hidden truth (protocol 6; report only, not a gate): block-3205: NOT MEASURED (frequency_absent)'


def test_X1b_cli_passes_the_decoder_flag_to_the_decoder(tmp_path, monkeypatch):
    seen = []

    def factory(path=None, rate_khz=32):
        seen.append(path)
        noise_pcm.sha256 = 'f' * 64
        return noise_pcm
    monkeypatch.setattr(R, 'evs_decoder', factory)
    write_toy_devsets(tmp_path)
    monkeypatch.setattr(R, 'DEVSETS', tmp_path)
    args = ['--dev', 'toyA', '--arms', 'exact', '--no-calibration']
    assert R.main(args) == 0
    assert R.main(args + ['--decoder', '/some/where/EVS_dec']) == 0
    assert seen == [None, '/some/where/EVS_dec']


def test_X1b_cli_with_a_decoder_flag_runs_that_binary_and_records_its_sha256(tmp_path, monkeypatch):
    path = fake_binary(tmp_path)
    write_toy_devsets(tmp_path)
    monkeypatch.setattr(R, 'DEVSETS', tmp_path)
    monkeypatch.setenv('FAKE_SAMPLES', str(120 * FRAME))                     # two groups: 120 frames
    out = tmp_path / 'r.json'
    assert R.main(['--dev', 'toyA', '--arms', 'exact', '--no-calibration', '--decoder', str(path), '--out', str(out)]) == 0
    run = json.loads(out.read_text())['runs'][0]
    assert run['decoder_sha256'] == hashlib.sha256(path.read_bytes()).hexdigest() and run['measured'] is True
    # the fake decoder writes the same ramp for every stream, so the exact arm scores zero against the truth
    assert all(r['lsd_lo'] == 0.0 for r in run['rows'])


def test_X1b_cli_with_a_decoder_flag_naming_no_file_is_not_measured(tmp_path, monkeypatch, capsys):
    write_toy_devsets(tmp_path)
    monkeypatch.setattr(R, 'DEVSETS', tmp_path)
    out = tmp_path / 'r.json'
    assert R.main(['--dev', 'toyA', '--decoder', str(tmp_path / 'no_such_EVS_dec'), '--out', str(out)]) == 2
    assert capsys.readouterr().out.strip() == 'role-0-as-hidden truth (protocol 6; report only, not a gate): NOT MEASURED (decoder_missing)'
    assert not out.exists()                                                  # nothing is written when no run could start


# ----------------------------------------------------------------------------------------------------------------
# development data: the real decoder against the committed development result
# ----------------------------------------------------------------------------------------------------------------
def need_dev1246():
    if not R.DECODER.is_file():
        pytest.skip('EVS_dec is not built: %s' % R.DECODER)
    if not (R.DEVSETS / 'dev1246.npz').is_file():
        pytest.skip('work/devsets/dev1246.npz is not restored')
    if not FREETRUTH_JSON.is_file():
        pytest.skip('freetruth_role0.json is missing')


def dev_rows():
    return {(r['strategy'], r['draw'], r['cls']): r for r in json.loads(FREETRUTH_JSON.read_text())['rows'] if r['cap'] == 'dev1246'}


def assert_rows_equal_development(res, arms, with_eq=False):
    """tcx20 and hq rows equal the development rows; the development 'acelp' is mode < 0xF8, i.e. our acelp plus other below 0xF8,
    so those are compared by n and by the n-weighted mean of the LSD (esr_db is a log of sums and is not recombined)."""
    ref = dev_rows()
    got = {(r['strategy'], r['draw'], r['cls']): r for r in res['rows']}
    metrics = ('esr_db', 'lsd_lo', 'lsd_hi') + (('eq_esr_db', 'eq_lsd_lo', 'eq_lsd_hi') if with_eq else ())
    checked = 0
    drawn = {r['draw'] for r in res['rows']}
    for (s, d, c), want in ref.items():
        if s not in arms or d not in drawn:
            continue
        if c in ('tcx20', 'hq'):
            g = got[(s, d, c)]
            assert g['n'] == want['n'], (s, d, c)
            for m in metrics:
                if want[m] == float('inf'):
                    assert g[m] == float('inf'), (s, d, c, m)
                else:
                    assert g[m] == pytest.approx(want[m], rel=1e-4, abs=1e-5), (s, d, c, m)
                checked += 1
        else:
            parts = [got[k] for k in ((s, d, 'acelp'), (s, d, 'other')) if k in got]
            n = sum(p['n'] for p in parts)
            assert n == want['n'], (s, d, c)
            for m in ('lsd_lo', 'lsd_hi'):
                assert sum(p[m] * p['n'] for p in parts) / n == pytest.approx(want[m], rel=1e-4, abs=1e-5), (s, d, c, m)
                checked += 1
    assert checked >= 6 * len(arms)


@pytest.mark.devdata
def test_X1b_dev1246_real_decoder_reproduces_the_development_rows():
    """The runner on the development capture dev1246 with the real EVS decoder reproduces the committed rows of the development
    script (exact, conceal, randomfill_4 and randomfill_8, draw 0): the active-frame counts are equal and the scores agree to
    1e-4 relative (float32 means of the development run against float64 here). About 40 s niced."""
    need_dev1246()
    arms = ('exact', 'conceal', 'randomfill_4', 'randomfill_8')
    res = R.run_truth(R.load_dev_stream('dev1246'), R.evs_decoder(), 'dev1246', arms=arms, draws=1, calibrate=False)
    assert_rows_equal_development(res, arms)
    # the role-0 word counts are the accepted role-0 words of the set, by hand from the npz
    with np.load(R.DEVSETS / 'dev1246.npz') as z:
        n_acc = int(z['accepted'].sum())
    assert sum(res['role0_words'].values()) == n_acc * 15


@pytest.mark.devdata
def test_X1b_dev1246_decoder_is_causal_and_leading_erasures_decode_to_silence():
    """Consistency of the decoder wrapper on real frames: the first N frames of a longer decode equal the decode of the first N
    frames; frames erased before the first kept one come out as exact zeros; an all-erased stream is silence of the right
    length."""
    need_dev1246()
    decode = R.evs_decoder()
    s = R.load_dev_stream('dev1246')
    n = 1500
    a = decode(s.frames[:n], s.keep[:n])
    b = decode(s.frames[:2 * n], s.keep[:2 * n])
    assert len(a) == n * FRAME and np.array_equal(a, b[:n * FRAME])
    k = s.keep[:n].copy()
    first = np.flatnonzero(k)[:10]
    k[first] = False
    c = decode(s.frames[:n], k)
    lead = int(np.argmax(k))
    assert lead > 0 and not c[:lead * FRAME].any() and len(c) == n * FRAME
    z = decode(s.frames[:n], np.zeros(n, bool))
    assert len(z) == n * FRAME and not z.any()
    assert decode.sha256 == hashlib.sha256(R.DECODER.read_bytes()).hexdigest()


@pytest.mark.devdata
def test_X1b_dev1246_full_run_with_calibration_reproduces_the_equivalent_erasure():
    """Opt-in (M1_STEP7_FULL=1, about 12 min niced): the full run, 3 draws, all arms and the calibration sweep, reproduces every
    tcx20 and hq row of the development JSON including the equivalent erasure (eq_*), and the calibration curves."""
    import os
    if os.environ.get('M1_STEP7_FULL') != '1':
        pytest.skip('opt-in: set M1_STEP7_FULL=1 (about 12 minutes of decoding)')
    need_dev1246()
    res = R.run_truth(R.load_dev_stream('dev1246'), R.evs_decoder(), 'dev1246')
    assert_rows_equal_development(res, R.ARMS, with_eq=True)
    ref = json.loads(FREETRUTH_JSON.read_text())['calibration']['dev1246']
    for c in ('tcx20', 'hq'):
        for m in R.METRICS:
            assert res['calibration'][c][m] == pytest.approx(ref[c][m], rel=1e-4, abs=1e-5)
