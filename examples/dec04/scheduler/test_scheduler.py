#!/usr/bin/env python3
"""Unit tests for the per-frame policy and the scheduler's stream assembly (no decoder, no solvers).

    work/venv311/bin/python -m unittest examples/dec04/scheduler/test_scheduler.py -v
"""
import itertools
from pathlib import Path
import sys
import unittest

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
import scheduler as S  # noqa: E402  (sets up the repository paths)
from frame_policy import (ACELP, CONCEAL, EXACT, FILL, GATES, HQ, INACTIVE, MODE_CLASSES, OTHER, SOLVED, TCX20,  # noqa: E402
                          Config, Evidence, decide, gate_pass, is_acelp_class, mode_class)
from keyed_listen import is_acelp, keyed_timeline  # noqa: E402

ALL_EVIDENCE = [Evidence(*bits) for bits in itertools.product((False, True), repeat=8)]


class ModeClass(unittest.TestCase):
    def test_examples(self):
        self.assertEqual(mode_class(0x50), ACELP)      # SWB GEN TBE
        self.assertEqual(mode_class(0x5b), ACELP)      # SWB VOI TBE
        self.assertEqual(mode_class(0x9b), ACELP)      # SWB GEN BWE
        self.assertEqual(mode_class(0x70), INACTIVE)   # SWB INA(GSC)
        self.assertEqual(mode_class(0x77), INACTIVE)
        self.assertEqual(mode_class(0xf8), HQ)
        self.assertEqual(mode_class(0xfa), HQ)
        self.assertEqual(mode_class(0xfc), TCX20)
        self.assertEqual(mode_class(0xff), TCX20)
        self.assertEqual(mode_class(0x2a), OTHER)      # WB GEN
        self.assertEqual(mode_class(0x4d), OTHER)      # WB INA
        self.assertEqual(mode_class(0xa0), OTHER)

    def test_acelp_matches_keyed_listen(self):
        """The ACELP classes are exactly keyed_listen.is_acelp, so treatments match its stream."""
        for m in range(256):
            self.assertEqual(is_acelp_class(mode_class(m)), bool(is_acelp(m)), hex(m))


class Policy(unittest.TestCase):
    def test_missing_and_unkeyed_conceal(self):
        for role in range(4):
            for cls in MODE_CLASSES:
                self.assertEqual(decide(role, cls, Evidence(received=False))[0], CONCEAL)
                self.assertEqual(decide(role, cls, Evidence(keyed=False))[0], CONCEAL)

    def test_role0_exact_whatever_the_mode(self):
        for cls in MODE_CLASSES:
            self.assertEqual(decide(0, cls, Evidence()), (EXACT, 'role0_keyed'))

    def test_role1(self):
        self.assertEqual(decide(1, ACELP, Evidence(), Config('none')), (FILL, 'role1_fill'))
        self.assertEqual(decide(1, INACTIVE, Evidence(), Config('none')), (FILL, 'role1_fill'))
        self.assertEqual(decide(1, ACELP, Evidence(prev_received=False)), (CONCEAL, 'role1_no_donor'))
        for cls in (TCX20, HQ, OTHER):
            self.assertEqual(decide(1, cls, Evidence(live=True, gain_solved=True))[0], CONCEAL)
        ev = Evidence(live=True, gain_solved=True)
        self.assertEqual(decide(1, ACELP, ev, Config('v3')), (FILL, 'role1_fill_gain'))
        self.assertEqual(decide(1, ACELP, ev, Config('none')), (FILL, 'role1_fill'))
        self.assertEqual(decide(1, ACELP, ev, Config('none', role1_gain=True)), (FILL, 'role1_fill_gain'))
        self.assertEqual(decide(1, ACELP, ev, Config('v3', role1_gain=False)), (FILL, 'role1_fill'))
        self.assertEqual(decide(1, ACELP, Evidence(live=False, gain_solved=True), Config('v3')), (FILL, 'role1_fill'))

    def test_hidden_roles_by_gate(self):
        both = Evidence(live=True, lsf_solved=True, v1_pass=True, v3_pass=True)
        only_v3 = Evidence(live=True, lsf_solved=True, v3_pass=True)
        only_v1 = Evidence(live=True, lsf_solved=True, v1_pass=True)
        neither = Evidence(live=True, lsf_solved=True)
        for role in (2, 3):
            for cls in (ACELP, INACTIVE):
                self.assertEqual(decide(role, cls, both, Config('none'))[0], CONCEAL)
                self.assertEqual(decide(role, cls, only_v3, Config('v3'))[0], SOLVED)
                self.assertEqual(decide(role, cls, only_v3, Config('v1'))[0], CONCEAL)
                self.assertEqual(decide(role, cls, only_v1, Config('v1'))[0], SOLVED)
                self.assertEqual(decide(role, cls, only_v1, Config('v3'))[0], CONCEAL)
                self.assertEqual(decide(role, cls, neither, Config('all'))[0], SOLVED)
                self.assertEqual(decide(role, cls, neither, Config('v3')), (CONCEAL, 'hidden_v3_reject'))
                self.assertEqual(decide(role, cls, Evidence(live=True), Config('all')), (CONCEAL, 'hidden_unsolved'))
                self.assertEqual(decide(role, cls, Evidence(live=False, lsf_solved=True, v3_pass=True)),
                                 (CONCEAL, 'hidden_group_incomplete'))

    def test_transform_and_other_never_decoded_in_roles_1_to_3(self):
        """A1: a wrong TCX20/HQ byte costs more than concealment; nothing here gets those bytes exact."""
        for role, cls, ev, gate in itertools.product((1, 2, 3), (TCX20, HQ, OTHER), ALL_EVIDENCE, GATES):
            self.assertEqual(decide(role, cls, ev, Config(gate))[0], CONCEAL)

    def test_role0_exact_iff_received_and_keyed(self):
        for cls, ev, gate in itertools.product(MODE_CLASSES, ALL_EVIDENCE, GATES):
            t, _ = decide(0, cls, ev, Config(gate))
            self.assertEqual(t == EXACT, ev.received and ev.keyed)

    def test_solved_only_with_a_passing_gate(self):
        for role, ev, gate in itertools.product((2, 3), ALL_EVIDENCE, GATES):
            t, _ = decide(role, ACELP, ev, Config(gate))
            self.assertEqual(t == SOLVED, ev.received and ev.keyed and ev.live and gate_pass(gate, ev))

    def test_default_and_validation(self):
        self.assertEqual(Config().gate, 'v3')
        self.assertTrue(Config().use_role1_gain)
        self.assertFalse(Config('none').use_role1_gain)
        with self.assertRaises(ValueError):
            Config('v2')
        with self.assertRaises(ValueError):
            decide(4, ACELP, Evidence())


def synthetic_capture(seed=1, n=12):
    """Random data units for n groups with a missing counter, a missing phase and unkeyed groups.
    Mode bytes are drawn from the KCBS mix (ACELP, inactive, HQ, TCX20, WB)."""
    rng = np.random.default_rng(seed)
    counters = np.array([100 + i for i in range(n + 1) if i != 4], np.int64)
    du = rng.integers(0, 256, (len(counters), 3, 716)).astype(np.uint8)
    pool = np.array([0x50, 0x52, 0x5a, 0x98, 0x72, 0xf8, 0xfa, 0xfc, 0xfe, 0x2a], np.uint8)
    from group_key_audit import MODE_POSITIONS
    for i in range(len(counters)):
        for p in range(3):
            du[i, p, MODE_POSITIONS] = rng.choice(pool, 20)
    present = np.ones((len(counters), 3), bool)
    present[2, 1] = False
    accepted = rng.random(len(counters)) < 0.8
    accepted[0] = True
    ks16 = rng.integers(0, 256, (len(counters), 16)).astype(np.uint8)
    first, frames0, keep0, kind = keyed_timeline(counters, du, present, ks16, accepted, 'fill')
    return dict(counters=counters, du=du, present=present, ks16=ks16, accepted=accepted, first=first,
                frames0=frames0, keep0=keep0, kind=kind)


def v3_splice(K, keys, pitch, gain):
    """hidden_listen_v2.py's assembly of policy solver_p_g, verbatim apart from the I/O."""
    from hidden_listen import live_groups
    from syn_listen import stream
    sel, plain, cipher, _ = live_groups(K['counters'], K['du'], K['present'], K['ks16'], K['accepted'])
    f, good = stream(plain, 'solver_p_g', keys, cipher, pitch, gain)
    f, good = f.reshape(len(sel), 60, 33), good.reshape(len(sel), 60)
    frames, keep = K['frames0'].copy(), K['keep0'].copy()
    for i, g in enumerate(sel):
        base = (int(K['counters'][g]) - K['first'])*60
        gd = good[i].copy()
        role1 = np.arange(60) % 4 == 1
        gd[role1 & ~is_acelp(f[i, :, 0])] = False
        frames[base:base+60] = f[i]
        keep[base:base+60] = gd
    return frames, keep


class Assembly(unittest.TestCase):
    def test_gate_none_is_keyed_listen(self):
        for seed in range(3):
            K = synthetic_capture(seed)
            frames, keep, rows = S.schedule(K, Config('none'))
            np.testing.assert_array_equal(keep, K['keep0'])
            np.testing.assert_array_equal(frames[keep], K['frames0'][K['keep0']])
            self.assertEqual(len(rows), len(keep))

    def test_gate_v3_is_the_v3_listener(self):
        for seed in range(3):
            K = synthetic_capture(seed)
            from hidden_listen import live_groups
            sel = live_groups(K['counters'], K['du'], K['present'], K['ks16'], K['accepted'])[0]
            rng = np.random.default_rng(100 + seed)
            lsf, keys, pitch, gain = {}, {}, {}, {}
            for g in range(len(sel)):
                for r in (1, 2, 3):
                    if rng.random() < 0.9:
                        gain[(g, r)] = int(rng.integers(0, 1 << 13))
                for r in (2, 3):
                    if rng.random() < 0.15:
                        continue      # unsolved role
                    k3, k1 = tuple(int(x) for x in rng.integers(0, 256, 2)), tuple(int(x) for x in rng.integers(0, 256, 2))
                    conf = float(rng.random())
                    lsf[(g, r)] = dict(v3=k3, v1=k1, conf=conf, v3_pass=conf >= 0.7, v1_pass=bool(rng.random() < 0.5))
                    keys[(g, r)] = k3 + (conf >= 0.7,)
                    if rng.random() < 0.8:
                        pitch[(g, r)] = int(rng.integers(0, 256))
            frames, keep, rows = S.schedule(K, Config('v3'), lsf, pitch, gain)
            ref_frames, ref_keep = v3_splice(K, keys, pitch, gain)
            np.testing.assert_array_equal(keep, ref_keep)
            np.testing.assert_array_equal(frames[keep], ref_frames[ref_keep])
            self.assertGreater(sum(r[13] == SOLVED for r in rows), 0)
            # v1: the same assembly with the v1 picks and v1 flags
            keys1 = {k: v['v1'] + (v['v1_pass'],) for k, v in lsf.items()}
            frames, keep, _ = S.schedule(K, Config('v1'), lsf, pitch, gain)
            ref_frames, ref_keep = v3_splice(K, keys1, pitch, gain)
            np.testing.assert_array_equal(keep, ref_keep)
            np.testing.assert_array_equal(frames[keep], ref_frames[ref_keep])

    def test_role1_gain_off(self):
        """--role1-gain off: role-1 words without gain bits, and role 1's gain key kept out of role-2 words."""
        K = synthetic_capture(7)
        from hidden_listen import live_groups
        sel = live_groups(K['counters'], K['du'], K['present'], K['ks16'], K['accepted'])[0]
        rng = np.random.default_rng(77)
        lsf, keys, gain = {}, {}, {}
        for g in range(len(sel)):
            gain[(g, 1)] = int(rng.integers(1, 1 << 13))
            for r in (2, 3):
                k = tuple(int(x) for x in rng.integers(0, 256, 2))
                lsf[(g, r)] = dict(v3=k, v1=k, conf=0.9, v3_pass=True, v1_pass=True)
                keys[(g, r)] = k + (True,)
        frames, keep, rows = S.schedule(K, Config('v3', role1_gain=False), lsf, {}, gain)
        ref_frames, ref_keep = v3_splice(K, keys, {}, {})
        np.testing.assert_array_equal(keep, ref_keep)
        np.testing.assert_array_equal(frames[keep], ref_frames[ref_keep])
        self.assertFalse(any(r[14] == 'role1_fill_gain' for r in rows))
        on, _, _ = S.schedule(K, Config('v3'), lsf, {}, gain)
        self.assertTrue((on != frames).any())      # with gain on, role-1 (and some role-2) words differ

    def test_summary_counts(self):
        K = synthetic_capture(5)
        _, keep, rows = S.schedule(K, Config('none'))
        s = S.summarize(rows)
        self.assertEqual(sum(s['treatments'].values()), len(rows))
        self.assertEqual(s['treatments'][EXACT] + s['treatments'][FILL] + s['treatments'][SOLVED], int(keep.sum()))


class LoadSolvers(unittest.TestCase):
    """The refusals of scheduler.load_solvers on a fake hidden_listen_v2.py output."""

    def setUp(self):
        import json
        import tempfile
        import shutil
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.model = self.tmp/'model.pkl'
        self.model.write_bytes(b'model')
        self.msha = S.sha256(self.model)
        self.json = json

    def write(self, report=True, keyed='k', model='same', gids=(0, 1), conf=0.9):
        d = self.tmp/f'h{len(list(self.tmp.iterdir()))}'
        d.mkdir()
        if report:
            r = dict(keyed_stream_sha256=keyed)
            if model == 'same':
                r['model_sha256'] = self.msha
            elif model is not None:
                r['model_sha256'] = model
            (d/'report.json').write_text(self.json.dumps(r))
        n = len(gids)
        np.savez(d/'joint.npz', gid=np.array(gids), role=np.full(n, 2), k0=np.zeros(n, int), k1=np.zeros(n, int),
                 v1_k0=np.zeros(n, int), v1_k1=np.zeros(n, int), conf=np.full(n, conf), smax=np.ones(n),
                 null_max=np.zeros(n), ev=np.zeros((n, 2), int), od=np.zeros((n, 2), int),
                 top_keys=np.full((n, 32), -1), top_S=np.zeros((n, 32)))
        np.save(d/'pitch.npy', np.array([[0, 2, 5]]))
        np.save(d/'gain.npy', np.array([[0, 1, 7]]))
        return d

    def test_accepts_a_good_run(self):
        lsf, pitch, gain, m = S.load_solvers(self.write(), 'k', self.model, 'v3', 2)
        self.assertEqual(m, self.msha)
        self.assertEqual(len(lsf), 2)
        self.assertTrue(lsf[(0, 2)]['v3_pass'])

    def test_refusals(self):
        cases = [(dict(report=False), 'v3'), (dict(keyed='other'), 'v3'), (dict(model='f'*64), 'v1'),
                 (dict(model=None), 'v3'), (dict(model=None), 'all'), (dict(gids=(0, 5)), 'v3'),
                 (dict(conf=float('nan')), 'v3')]
        for kw, gate in cases:
            with self.assertRaises(SystemExit, msg=str(kw)):
                S.load_solvers(self.write(**kw), 'k', self.model, gate, 2)

    def test_v1_without_model_or_confidences(self):
        lsf, _, _, m = S.load_solvers(self.write(model=None, conf=float('nan')), 'k', self.model, 'v1', 2)
        self.assertIsNone(m)


if __name__ == '__main__':
    unittest.main()
