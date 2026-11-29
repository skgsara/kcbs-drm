"""Unit tests for the blind mask-recovery evaluator on tiny synthetic inputs."""
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np

import eval_mask_predictions as ev

try:
    from scipy.stats import beta as scipy_beta
except ImportError:                       # pragma: no cover - scipy is in requirements.txt
    scipy_beta = None

EVALUATOR = Path(ev.__file__).resolve()


def items_from(values, groups=None, indices=None, captures=None, strict=None):
    values = np.asarray(values, np.int64)
    n = len(values)
    groups = np.arange(n) if groups is None else np.asarray(groups)
    indices = np.full(n, 11) if indices is None else np.asarray(indices)
    return dict(group=groups, index=indices, role=indices // 11, j=indices % 11, value=values,
                group_id=np.array([f'g{g}' for g in groups]),
                capture=np.array(['cap'] * n) if captures is None else np.asarray(captures),
                strict=np.zeros(n, bool) if strict is None else np.asarray(strict, bool))


def one_hot(values, weight=1.0):
    P = np.full((len(values), 256), (1 - weight)/255)
    P[np.arange(len(values)), values] = weight
    return P


class DistributionTest(unittest.TestCase):
    def test_logp_softmax_accepts_minus_infinity(self):
        logp = np.full(256, -np.inf)
        logp[[3, 4]] = [0.0, np.log(3)]
        p = ev.normalise_logp(logp[None])[0]
        self.assertAlmostEqual(p[3], 0.25)
        self.assertAlmostEqual(p[4], 0.75)
        with self.assertRaises(ValueError):
            ev.normalise_logp(np.full((1, 256), np.nan))

    def test_candidates_with_confidence_keep_rank_order(self):
        p = ev.candidates_to_probs([7, 9, 200], confidence=0.6)
        self.assertAlmostEqual(p.sum(), 1.0)
        self.assertAlmostEqual(p[7], 0.6)
        self.assertGreater(p[9], p[200])
        self.assertGreater(p[200], p[0])
        self.assertAlmostEqual(p[0], p[255])

    def test_candidate_probs_leave_uniform_remainder(self):
        p = ev.candidates_to_probs([1, 2], candidate_probs=[0.5, 0.25])
        self.assertAlmostEqual(p[1], 0.5)
        self.assertAlmostEqual(p[2], 0.25)
        self.assertAlmostEqual(p[0], 0.25/254)
        with self.assertRaises(ValueError):
            ev.candidates_to_probs([1, 1], confidence=0.5)
        with self.assertRaises(ValueError):
            ev.candidates_to_probs([1, 2])

    def test_non_finite_probabilities_rejected(self):
        probs = np.ones((1, 256))
        probs[0, 5] = np.inf
        with self.assertRaises(ValueError):
            ev.normalise_probs(probs)
        with self.assertRaises(ValueError):
            ev.candidates_to_probs([1, 2], candidate_probs=[np.inf, 0.1])

    def test_low_confidence_list_is_scored_as_given(self):
        p = ev.candidates_to_probs([7, 9], confidence=0.003)
        self.assertAlmostEqual(p[7], 0.003)
        self.assertGreater(p[9], p[7])          # documented: c below the rank-2 share


class ByteMetricTest(unittest.TestCase):
    def test_uniform_is_tie_aware(self):
        s = ev.byte_scores(ev.uniform_probs(3), np.array([0, 100, 255]))
        np.testing.assert_allclose(s['topk'][1], 1/256)
        np.testing.assert_allclose(s['topk'][16], 16/256)
        np.testing.assert_allclose(s['rank'], 128.5)
        np.testing.assert_allclose(s['log2_loss'], 8.0)

    def test_ranks_of_truth(self):
        P = np.full((2, 256), 0.001)
        P[0, [5, 6, 7]] = [0.5, 0.3, 0.2]   # truth 7 is third
        P[1, [5, 6]] = [0.4, 0.4]           # truth 6 tied first with 5
        P /= P.sum(axis=1, keepdims=True)
        s = ev.byte_scores(P, np.array([7, 6]))
        np.testing.assert_allclose(s['rank'], [3.0, 1.5])
        np.testing.assert_allclose(s['topk'][1], [0.0, 0.5])
        np.testing.assert_allclose(s['topk'][2], [0.0, 1.0])
        np.testing.assert_allclose(s['topk'][4], [1.0, 1.0])

    def test_coverage_curve(self):
        rows = ev.coverage_curve(np.array([0.99, 0.6, 0.2]), np.array([1.0, 0.0, 1.0]), (0.0, 0.5, 0.95))
        self.assertEqual([r['called'] for r in rows], [3, 2, 1])
        self.assertAlmostEqual(rows[1]['accuracy'], 0.5)
        self.assertEqual(rows[2]['accuracy'], 1.0)


class PrecisionTest(unittest.TestCase):
    def test_largest_set_reaching_target(self):
        conf = np.array([0.99, 0.95, 0.9, 0.8])
        correct = np.array([1.0, 1.0, 0.0, 1.0])
        self.assertEqual(ev.at_precision(conf, correct, 0.98)['called'], 2)
        row = ev.at_precision(conf, correct, 0.7)
        self.assertEqual(row['called'], 4)
        self.assertAlmostEqual(row['precision'], 0.75)
        self.assertEqual(row['threshold'], 0.8)

    def test_never_splits_a_confidence_tie(self):
        conf = np.array([0.9, 0.9, 0.9, 0.5])
        correct = np.array([1.0, 1.0, 0.0, 0.0])
        self.assertEqual(ev.at_precision(conf, correct, 0.98)['called'], 0)
        self.assertEqual(ev.at_precision(conf, correct, 0.6)['called'], 3)

    def test_threshold_application(self):
        row = ev.at_threshold(np.array([0.99, 0.97, 0.5]), np.array([1.0, 0.0, 1.0]), 0.97)
        self.assertEqual(row['called'], 2)
        self.assertAlmostEqual(row['precision'], 0.5)


class BitAndRoleTest(unittest.TestCase):
    def test_bit_marginals_of_a_certain_byte(self):
        p1, conf, correct = ev.bit_scores(one_hot(np.array([0b10100001])), np.array([0b10100001]))
        np.testing.assert_allclose(p1[0], [1, 0, 1, 0, 0, 0, 0, 1])
        np.testing.assert_allclose(conf, 1.0)
        np.testing.assert_allclose(correct, 1.0)

    def test_half_known_byte_gives_four_certain_bits(self):
        P = np.zeros((1, 256))
        P[0, 0xA0:0xB0] = 1/16                  # high nibble 1010 certain, low nibble unknown
        p1, conf, correct = ev.bit_scores(P, np.array([0xA7]))
        np.testing.assert_allclose(conf[0, :4], 1.0)
        np.testing.assert_allclose(conf[0, 4:], 0.5)
        np.testing.assert_allclose(correct[0], [1, 1, 1, 1, .5, .5, .5, .5])

    def test_role_consistency_counts_whole_cells(self):
        items = items_from([1, 2, 3, 4], groups=[0, 0, 1, 1], indices=[11, 12, 11, 12])
        top1 = np.array([1.0, 1.0, 1.0, 0.0])
        conf = np.array([0.999, 0.999, 0.999, 0.999])
        row = ev.role_consistency(items, top1, conf)
        self.assertEqual(row['cells'], 2)
        self.assertEqual(row['all_top1_correct'], 1.0)
        self.assertEqual(row['all_called_at_confidence']['0.995'], dict(called=2, all_correct=1.0))


class SummaryTest(unittest.TestCase):
    def test_perfect_and_uniform(self):
        values = np.array([10, 20, 30, 40])
        items = items_from(values, groups=[0, 0, 1, 1], indices=[11, 12, 11, 12])
        perfect = ev.summarize(one_hot(values), items)
        self.assertEqual(perfect['bytes']['top1_accuracy'], 1.0)
        self.assertEqual(perfect['bits']['at_precision']['0.995']['called'], 32)
        self.assertEqual(perfect['bits']['at_precision']['0.995']['bits_per_group'], 16.0)
        self.assertEqual(set(perfect['per_role_j']), {'r1j0', 'r1j1'})
        flat = ev.summarize(ev.uniform_probs(4), items)
        self.assertEqual(flat['bits']['at_precision']['0.98']['called'], 0)
        self.assertAlmostEqual(flat['bytes']['top1_accuracy'], 1/256, places=6)

    def test_frozen_thresholds_are_applied(self):
        values = np.array([1, 2])
        items = items_from(values)
        P = one_hot(values, 0.9)
        out = ev.summarize(P, items, frozen=dict(bytes={'0.98': 0.95}, bits={'0.98': 0.5}))
        self.assertEqual(out['bytes']['frozen']['0.98']['called'], 0)
        self.assertEqual(out['bits']['frozen']['0.98']['called'], 16)

    def test_strict_subset_reported(self):
        values = np.array([1, 2, 3])
        items = items_from(values, strict=[True, False, True])
        out = ev.evaluate(one_hot(values), items)
        self.assertEqual(out['strict_subset']['items'], 2)


class PredictionFileTest(unittest.TestCase):
    def test_json_and_npz_round_trip(self):
        items = items_from([5, 6, 7])
        with tempfile.TemporaryDirectory() as tmp:
            doc = dict(format=ev.PREDICTION_FORMAT, method='toy', split='dev', task='T1', items=[
                dict(group='g0', role=1, j=0, logp=[None]*5 + [0.0] + [None]*250),
                dict(group='g1', role=1, j=0, candidates=[6, 9], confidence=0.8)])
            path = Path(tmp)/'p.json'
            path.write_text(json.dumps(doc))
            table, meta = ev.read_predictions(path)
            self.assertEqual(meta['method'], 'toy')
            P, provided, unused = ev.align(table, items)
            np.testing.assert_array_equal(provided, [True, True, False])
            self.assertEqual(unused, 0)
            self.assertAlmostEqual(P[0, 5], 1.0)
            self.assertAlmostEqual(P[1, 6], 0.8)
            np.testing.assert_allclose(P[2], 1/256)
            npz = Path(tmp)/'p.npz'
            ev.save_predictions(npz, items, P, 'toy', 'dev', 'T1')
            table2, meta2 = ev.read_predictions(npz)
            self.assertEqual(meta2['task'], 'T1')
            P2, provided2, _ = ev.align(table2, items)
            self.assertTrue(provided2.all())
            np.testing.assert_allclose(P2, P, atol=1e-6)

    def test_duplicates_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'p.json'
            entry = dict(group='g0', role=1, j=0, candidates=[1], confidence=0.5)
            path.write_text(json.dumps(dict(items=[entry, entry])))
            with self.assertRaises(ValueError):
                ev.read_predictions(path)


class ModePriorTest(unittest.TestCase):
    def make_labels(self, path, capture, n_groups, rng, mode=0xF8):
        """Role-0 plaintext whose keyed bytes are always 0x0F for this mode."""
        plain = rng.integers(0, 256, (n_groups, 60, 33), dtype=np.uint8)
        plain[:, :, 0] = mode
        plain[:, :, 1 + ev.KEYED] = 0x0F
        mask = rng.integers(0, 256, (n_groups, 44)).astype(np.int16)
        cipher = plain.copy()
        for role in range(4):
            cipher[:, role::4, 1 + ev.KEYED] ^= mask[:, None, 11*role:11*role + 11].astype(np.uint8)
        np.savez(path, capture=capture, frames=cipher, present=np.ones((n_groups, 60), bool),
                 mask_label=mask, labelled=np.ones(n_groups, bool), group_id=np.array([f'{capture}:{i}' for i in range(n_groups)]))
        return mask

    def test_prior_recovers_mask_of_a_constant_plaintext_mode(self):
        rng = np.random.default_rng(1)
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp)/'a.npz', Path(tmp)/'b.npz'
            self.make_labels(a, 'A', 4, rng)
            mask_b = self.make_labels(b, 'B', 3, rng)
            prior = ev.ModePrior.fit([a, b])
            self.assertEqual(int(prior.total[0xF8].sum()), (4 + 3)*15*88)
            inputs = ev.load_npz(b)
            items = dict(group_id=inputs['group_id'][[0, 1, 2]], capture=np.array(['B']*3),
                         role=np.array([1, 2, 0]), j=np.array([0, 4, 10]),
                         value=np.array([mask_b[0, 11], mask_b[1, 26], mask_b[2, 10]]))
            P, held_out = prior.predict(inputs, items)
            self.assertEqual(held_out, ['B'])           # capture B scored with B left out
            np.testing.assert_array_equal(P.argmax(axis=1), items['value'])
            self.assertTrue((P.max(axis=1) > 0.99).all())

    def test_single_training_capture_is_held_out(self):
        rng = np.random.default_rng(3)
        with tempfile.TemporaryDirectory() as tmp:
            a = Path(tmp)/'a.npz'
            mask = self.make_labels(a, 'A', 3, rng)
            prior = ev.ModePrior.fit([a])
            inputs = ev.load_npz(a)
            items = dict(group_id=inputs['group_id'][[0]], capture=np.array(['A']), role=np.array([1]),
                         j=np.array([0]), value=np.array([mask[0, 11]]))
            P, held_out = prior.predict(inputs, items)
            self.assertEqual(held_out, ['A'])           # never scored in-sample
            np.testing.assert_allclose(P, 1/256)

    def test_unseen_mode_is_uninformative(self):
        rng = np.random.default_rng(2)
        with tempfile.TemporaryDirectory() as tmp:
            a = Path(tmp)/'a.npz'
            self.make_labels(a, 'A', 2, rng, mode=0xF8)
            prior = ev.ModePrior.fit([a])
            frames = rng.integers(0, 256, (15, 33), dtype=np.uint8)
            frames[:, 0] = 0x50
            p = prior.item_probs(frames, np.ones(15, bool), 0, prior.total)
            np.testing.assert_allclose(p, 1/256)


# ------------------------------------------------------------------ readout patch (amendment 1)

def toy_files(tmp, split='toy', truth_name='toy.truth.npz', n_groups=20, provided=19, with_inputs=False):
    """Truth with one role-1 j=0 target per group and predictions: groups 0-9 certain and correct,
    10-14 confidence 0.9 correct, 15-18 confidence 0.9 wrong, the rest missing."""
    tmp = Path(tmp)
    values = (np.arange(n_groups)*7 + 3) % 256
    truth = np.full((n_groups, 44), -1, np.int16)
    truth[:, 11] = values
    gids = np.array([f'cap{i % 2}:{1000 + i}' for i in range(n_groups)])
    truth_path = tmp/truth_name
    np.savez(truth_path, target=truth >= 0, truth=truth, group_id=gids, capture=np.array([f'cap{i % 2}' for i in range(n_groups)]),
             split=split, task='T1', strict=np.arange(n_groups) % 3 != 0)
    P = np.full((provided, 256), 0.1/255)
    for i in range(provided):
        if i < 10:
            P[i] = 0
            P[i, values[i]] = 1
        else:
            P[i, values[i] if i < 15 else (values[i] + 1) % 256] = 0.9
    pred_path = tmp/'pred.npz'
    np.savez(pred_path, group=gids[:provided], role=np.ones(provided, int), j=np.zeros(provided, int), probs=P,
             split=split, task='T1', method='toy')
    if with_inputs:
        frames = np.zeros((n_groups, 60, 33), np.uint8)
        frames[:, 1::4, 0] = np.where(np.arange(n_groups)[:, None] < 6, 0x52, 0xA1)
        np.savez(tmp/truth_name.replace('.truth.npz', '.inputs.npz'), group_id=gids, frames=frames,
                 present=np.ones((n_groups, 60), bool), counters=np.arange(1000, 1000 + n_groups))
    return truth_path, pred_path


def write_thresholds(path, bytes_t, bits_t, extra=None):
    doc = dict(extra or {}, metrics={'method': {
        'bytes': {'at_precision': {t: {'threshold': v} for t, v in bytes_t.items()}},
        'bits': {'at_precision': {t: {'threshold': v} for t, v in bits_t.items()}}}})
    Path(path).write_text(json.dumps(doc))
    return path


def run_cli(*args):
    return subprocess.run([sys.executable, '-B', str(EVALUATOR), *map(str, args)], capture_output=True, text=True)


def drop_extra(block):
    return {k: v for k, v in block.items() if k not in ('exclude_items', 'strata')}


class AbstentionTest(unittest.TestCase):
    """(b) a missing prediction is uniform in log loss, never called, counted in every block."""

    def setUp(self):
        self.values = np.array([10, 20, 30, 40])
        self.items = items_from(self.values, groups=[0, 1, 2, 3], indices=[11, 11, 12, 12],
                                captures=['a', 'a', 'b', 'b'], strict=[True, True, False, True])
        self.P = one_hot(self.values)
        self.P[3] = 1/256                                  # the abstention, as align() leaves it
        self.provided = np.array([True, True, True, False])

    def test_never_called_even_at_thresholds_it_would_pass(self):
        out = ev.evaluate(self.P, self.items, frozen=dict(bytes={'0.995': 0.0}, bits={'0.995': 0.5}),
                          provided=self.provided)
        fb, fbit = out['bytes']['frozen']['0.995'], out['bits']['frozen']['0.995']
        self.assertEqual((fb['called'], fb['correct'], fb['missing_excluded']), (3, 3.0, 1))
        self.assertEqual((fbit['called'], fbit['correct'], fbit['missing_excluded']), (24, 24.0, 8))
        self.assertEqual(fbit['bits_per_group'], 6.0)

    def test_empirical_cut_skips_abstentions(self):
        # 199 certain correct items and 1 abstention: its half-credit bits would keep precision >= 0.995
        values = np.arange(200) % 256
        items = items_from(values)
        P = one_hot(values)
        P[199] = 1/256
        provided = np.arange(200) < 199
        out = ev.summarize(P, items, provided=provided)
        row = out['bytes']['at_precision']['0.995']
        self.assertEqual((row['called'], row['precision'], row['threshold']), (199, 1.0, 1.0))
        bits = out['bits']['at_precision']['0.995']
        self.assertEqual((bits['called'], bits['threshold'], bits['bits_per_group']), (1592, 1.0, 7.96))
        everyone = ev.summarize(P, items)                       # without flags: the registered behaviour
        self.assertEqual(everyone['bytes']['at_precision']['0.995']['called'], 200)
        self.assertEqual(everyone['bits']['at_precision']['0.995']['called'], 1600)

    def test_uniform_in_log_loss_and_counted_in_every_block(self):
        out = ev.evaluate(self.P, self.items, frozen=dict(bytes={'0.995': 0.9}, bits={'0.995': 0.9}),
                          provided=self.provided)
        self.assertAlmostEqual(out['bytes']['mean_log2_loss'], 8/4, places=4)
        self.assertEqual((out['provided'], out['missing']), (3, 1))
        self.assertEqual(out['per_role_j']['r1j1']['missing'], 1)
        self.assertEqual(out['per_role_j']['r1j0']['missing'], 0)
        self.assertEqual(out['per_capture']['b']['missing'], 1)
        self.assertEqual(out['per_capture']['b']['frozen']['bytes']['0.995']['called'], 1)
        self.assertEqual(out['strict_subset']['missing'], 1)

    def test_align_marks_and_counts_missing(self):
        table = {('g0', 1, 0): one_hot(np.array([10]))[0]}
        items = items_from([10, 20])
        P, provided, unused = ev.align(table, items)
        np.testing.assert_array_equal(provided, [True, False])
        np.testing.assert_allclose(P[1], 1/256)
        self.assertEqual(unused, 0)
        table[('g9', 1, 0)] = P[0]
        self.assertEqual(ev.unused_examples(table, items), [['g9', 1, 0]])

    def test_repeated_item_keys_rejected(self):
        items = items_from([1, 2], groups=[0, 0])
        with self.assertRaises(ValueError):
            ev.align({}, items)

    def test_bytes_group_ids_in_npz_are_decoded(self):
        items = items_from([5, 6])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'p.npz'
            np.savez(path, group=np.array([b'g0', b'g1']), role=np.array([1, 1]), j=np.array([0, 0]),
                     probs=one_hot(np.array([5, 6])))
            table, _ = ev.read_predictions(path)
            _, provided, unused = ev.align(table, items)
        self.assertTrue(provided.all())
        self.assertEqual(unused, 0)


class ClopperPearsonTest(unittest.TestCase):
    """(c) CP 95% intervals on frozen rows; scipy and the pure-Python fallback agree."""

    def test_closed_forms(self):
        lo, hi = ev.clopper_pearson(16, 16)
        self.assertEqual(lo, math.floor(0.025**(1/16)*1e6)/1e6)     # Beta(16, 1) quantile = q**(1/16)
        self.assertEqual(hi, 1.0)
        lo, hi = ev.clopper_pearson(0, 10)
        self.assertEqual(lo, 0.0)
        self.assertEqual(hi, math.ceil((1 - 0.025**(1/10))*1e6)/1e6)
        self.assertEqual(ev.clopper_pearson(0, 0), (None, None))

    def test_live_results_bounds(self):
        # live-results.md: params 459/461 -> 0.984, learned-disc 16/16 -> 0.794, rule-prior 8/10 -> 0.444
        self.assertEqual(round(ev.clopper_pearson(459, 461)[0], 3), 0.984)
        self.assertEqual(round(ev.clopper_pearson(16, 16)[0], 3), 0.794)
        self.assertEqual(round(ev.clopper_pearson(8, 10)[0], 3), 0.444)

    def test_beta_cdf_identities(self):
        for x in (0.1, 0.5, 0.93):
            self.assertAlmostEqual(ev.beta_cdf(x, 1.0, 1.0), x, places=12)
            self.assertAlmostEqual(ev.beta_cdf(x, 3.0, 1.0), x**3, places=12)
            self.assertAlmostEqual(ev.beta_cdf(x, 2.5, 4.0) + ev.beta_cdf(1 - x, 4.0, 2.5), 1.0, places=12)

    @unittest.skipIf(scipy_beta is None, 'scipy not installed')
    def test_fallback_matches_scipy(self):
        cases = [(459, 461), (7998, 8016), (16, 16), (8, 10), (0.5, 3), (2.5, 7), (1, 1), (57, 71),
                 (50000, 100000), (99990.5, 100000)]
        for k, n in cases:
            for q, a, b in ((0.025, k, n - k + 1), (0.975, k + 1, n - k)):
                if a <= 0 or b <= 0:
                    continue
                self.assertAlmostEqual(ev.beta_ppf_fallback(q, a, b), float(scipy_beta.ppf(q, a, b)), places=9,
                                       msg=(q, a, b))
            self.assertEqual(ev.clopper_pearson(k, n, ppf=ev.beta_ppf_fallback), ev.clopper_pearson(k, n))

    def test_without_scipy_the_fallback_is_used(self):
        from unittest import mock
        with mock.patch.dict(sys.modules, {'scipy': None, 'scipy.stats': None}):
            self.assertEqual(ev._beta_ppf(0.025, 459, 3), ev.beta_ppf_fallback(0.025, 459, 3))
            lo, hi = ev.clopper_pearson(459, 461)
        self.assertEqual((lo, hi), ev.clopper_pearson(459, 461))

    def test_every_frozen_row_carries_cp(self):
        values = np.array([10, 20, 30, 40, 50, 60])
        items = items_from(values, groups=[0, 1, 2, 3, 4, 5], indices=[11, 12, 11, 12, 11, 12],
                           captures=['a', 'a', 'a', 'b', 'b', 'b'], strict=[True, False]*3)
        P = one_hot(values, 0.97)
        P[5] = one_hot(np.array([61]), 0.97)[0]             # one confident error
        frozen = dict(bytes={'0.98': 0.9, '0.995': 0.99}, bits={'0.98': 0.9, '0.995': 0.99})
        out = ev.evaluate(P, items, frozen)
        rows = []
        for block in [out, out['strict_subset'], *out['per_role_j'].values()]:
            rows += [block[u]['frozen'][t] for u in ('bytes', 'bits') for t in ('0.98', '0.995')]
        for cap in out['per_capture'].values():
            rows += [cap['frozen'][u][t] for u in ('bytes', 'bits') for t in ('0.98', '0.995')]
        for row in rows:
            self.assertIn('cp95_lower', row)
            if row['called']:
                lo, hi = ev.clopper_pearson(row['correct'], row['called'])
                self.assertEqual(row['cp95'], [lo, hi])
                self.assertLessEqual(lo, row['precision'])
                self.assertGreaterEqual(hi, row['precision'])
            else:
                self.assertIsNone(row['cp95'])
        byte_row = out['bytes']['frozen']['0.98']
        self.assertEqual((byte_row['called'], byte_row['correct']), (6, 5.0))

    def test_tie_credit_enters_as_fractional_count(self):
        P = np.zeros((2, 256))
        P[0, [7, 8]] = 0.5                                   # truth 7 tied at the top: 0.5 credit
        P[1, 9] = 1.0
        row = ev.frozen_row(P.max(axis=1), ev.byte_scores(P, np.array([7, 9]))['topk'][1], 0.4)
        self.assertEqual((row['called'], row['correct']), (2, 1.5))
        self.assertEqual(row['cp95'], list(ev.clopper_pearson(1.5, 2)))


class FrozenThresholdFileTest(unittest.TestCase):
    """(e) thresholds: null / Infinity = +inf, validation, target keys, item-4 file, provenance."""

    def test_null_and_infinity_call_nothing_and_serialise(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'t.json'
            path.write_text('{"metrics": {"method": {"bytes": {"at_precision": {"0.98": {"threshold": null}, '
                            '"0.995": {"threshold": Infinity}}}, "bits": {"at_precision": {"0.98": {"threshold": 0.9}, '
                            '"0.995": {"threshold": 0.99}}}}}}')
            frozen, info = ev.load_frozen_thresholds(path, 'method')
        self.assertTrue(math.isinf(frozen['bytes']['0.98']) and math.isinf(frozen['bytes']['0.995']))
        self.assertEqual(info['values']['bytes'], {'0.98': None, '0.995': None})
        self.assertEqual(info['infinite'], ['bytes 0.98', 'bytes 0.995'])
        out = ev.summarize(one_hot(np.array([1, 2])), items_from([1, 2]), frozen)
        for t in ('0.98', '0.995'):
            row = out['bytes']['frozen'][t]
            self.assertEqual((row['threshold'], row['called'], row['cp95']), (None, 0, None))
            self.assertIn('threshold_note', row)
        json.dumps(out, allow_nan=False)

    def test_invalid_values_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            for bad in ('NaN', '-0.1', '"0.9"', 'true'):
                path = Path(tmp)/'t.json'
                path.write_text('{"metrics": {"method": {"bytes": {"at_precision": {"0.995": {"threshold": %s}}}, '
                                '"bits": {"at_precision": {}}}}}' % bad)
                with self.assertRaises(SystemExit, msg=bad):
                    ev.load_frozen_thresholds(path, 'method')
            with self.assertRaises(SystemExit):
                ev.load_frozen_thresholds(write_thresholds(Path(tmp)/'u.json', {}, {}), 'baselines.mode_prior')

    def test_target_keys_normalised_absent_and_ignored_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_thresholds(Path(tmp)/'t.json', {'0.9950': 0.97, '0.99': 0.5}, {'0.995': 0.99, '0.98': 0.9})
            frozen, info = ev.load_frozen_thresholds(path, 'method')
        self.assertEqual(frozen['bytes'], {'0.995': 0.97})
        self.assertEqual(info['absent'], ['bytes 0.98'])
        self.assertEqual(info['ignored'], ['bytes 0.99'])

    def test_item4_file_reads_the_primary_block_only(self):
        doc = {'format': 'kcbs-catchup-B-thresholds/1', 'truth_sha256': 'abc', 'methods': {'params': {
            'source': 'x.npz', 'in_sample': False,
            'primary': {'T': {'bytes': {'0.98': 0.75, '0.995': 0.98}, 'bits': {'0.98': 0.9, '0.995': None}}},
            'sensitivity_excl_tuning': {'T': {'bytes': {'0.98': 0.1, '0.995': 0.1}, 'bits': {'0.98': 0.1, '0.995': 0.1}}}}}}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'thresholds.json'
            path.write_text(json.dumps(doc))
            frozen, info = ev.load_frozen_thresholds(path, 'params')
            with self.assertRaises(SystemExit):
                ev.load_frozen_thresholds(path, 'method')
        self.assertEqual(frozen['bytes'], {'0.98': 0.75, '0.995': 0.98})
        self.assertEqual(frozen['bits']['0.98'], 0.9)
        self.assertTrue(math.isinf(frozen['bits']['0.995']))
        self.assertEqual((info['block'], info['source_truth_sha256']), ('methods.params.primary.T', 'abc'))

    def test_backward_compatible_accessor(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_thresholds(Path(tmp)/'t.json', {'0.98': 0.7, '0.995': 0.9}, {'0.98': 0.8, '0.995': 0.95})
            self.assertEqual(ev.frozen_thresholds(path, 'method'),
                             dict(bytes={'0.98': 0.7, '0.995': 0.9}, bits={'0.98': 0.8, '0.995': 0.95}))


class PrintedSummaryTest(unittest.TestCase):
    """(a) with frozen thresholds the printed summary reports the frozen rows; empirical only as such."""

    def test_frozen_run_prints_frozen_block(self):
        with tempfile.TemporaryDirectory() as tmp:
            truth, pred = toy_files(tmp)
            thr = write_thresholds(Path(tmp)/'t.json', {'0.98': 0.85, '0.995': 0.85}, {'0.98': 0.9, '0.995': 0.9})
            out = Path(tmp)/'r.json'
            r = run_cli('--truth', truth, '--predictions', pred, '--no-baselines', '--frozen-thresholds', thr, '--out', out)
            self.assertEqual(r.returncode, 0, r.stderr)
            brief = json.loads(r.stdout)
            report = json.loads(out.read_text())
        entry = brief['summary']['method']
        frozen = report['metrics']['method']['bytes']['frozen']['0.995']
        self.assertTrue(brief['readout'].startswith('frozen'))
        self.assertNotIn('bits_per_group_995', entry)
        self.assertEqual(entry['frozen']['0.995']['bytes']['called'], frozen['called'])
        self.assertEqual(entry['frozen']['0.995']['bytes']['called'], 19)          # frozen: 0.9 rows called
        self.assertEqual(entry['frozen']['0.995']['bytes']['cp95_lower'], frozen['cp95_lower'])
        self.assertEqual(entry['empirical']['bytes_called_995'], 10)              # oracle: only the certain rows
        self.assertEqual(entry['frozen']['0.995']['bits']['bits_per_group'],
                         report['metrics']['method']['bits']['frozen']['0.995']['bits_per_group'])
        self.assertEqual((entry['provided'], entry['missing']), (19, 1))
        self.assertIn('strict_subset', entry)
        self.assertTrue(any('no prediction' in w for w in brief['warnings']))

    def test_unfrozen_run_keeps_legacy_keys_and_says_so(self):
        with tempfile.TemporaryDirectory() as tmp:
            truth, pred = toy_files(tmp)
            out = Path(tmp)/'r.json'
            r = run_cli('--truth', truth, '--predictions', pred, '--no-baselines', '--out', out)
            self.assertEqual(r.returncode, 0, r.stderr)
            brief = json.loads(r.stdout)
            report = json.loads(out.read_text())
        entry = brief['summary']['method']
        self.assertTrue(brief['readout'].startswith('none'))
        self.assertNotIn('frozen', entry)
        self.assertEqual(entry['bits_per_group_995'], report['metrics']['method']['bits']['at_precision']['0.995']['bits_per_group'])
        self.assertEqual(entry['bits_per_group_995'], entry['empirical']['bits_per_group_995'])


class SealedGuardTest(unittest.TestCase):
    """(e) a sealed split is never scored without frozen thresholds, nor with in-sample thresholds."""

    def test_sealed_file_name_refused_before_anything_is_opened(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp)/'test.T1.truth.npz'          # does not exist: the guard fires first
            r = run_cli('--truth', missing, '--no-baselines', '--out', Path(tmp)/'r.json')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('protocol rule 3', r.stderr)
        self.assertNotIn('Traceback', r.stderr)

    def test_sealed_split_content_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            truth, pred = toy_files(tmp, split='test')
            r = run_cli('--truth', truth, '--predictions', pred, '--no-baselines', '--out', Path(tmp)/'r.json')
            self.assertNotEqual(r.returncode, 0)
            self.assertIn('protocol rule 3', r.stderr)
            self.assertFalse((Path(tmp)/'r.json').exists())

    def test_incomplete_thresholds_refused_on_sealed_split(self):
        with tempfile.TemporaryDirectory() as tmp:
            thr = write_thresholds(Path(tmp)/'t.json', {'0.995': 0.9}, {'0.995': 0.9, '0.98': 0.9})
            r = run_cli('--truth', Path(tmp)/'syn-test.TH.truth.npz', '--frozen-thresholds', thr, '--no-baselines',
                        '--out', Path(tmp)/'r.json')             # refused by name: the file does not exist
            self.assertNotEqual(r.returncode, 0)
            self.assertIn('bytes 0.98', r.stderr)
            truth, pred = toy_files(tmp, split='test')
            r = run_cli('--truth', truth, '--predictions', pred, '--no-baselines', '--frozen-thresholds', thr,
                        '--out', Path(tmp)/'r.json')
            self.assertNotEqual(r.returncode, 0)
            self.assertIn('bytes 0.98', r.stderr)
            truth, pred = toy_files(tmp, split='dev', truth_name='dev.truth.npz')
            r = run_cli('--truth', truth, '--predictions', pred, '--no-baselines', '--frozen-thresholds', thr,
                        '--out', Path(tmp)/'r.json')             # a development split runs, with a warning
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertTrue(any('bytes 0.98' in w for w in json.loads(r.stdout)['warnings']))

    def test_in_sample_thresholds_refused_on_sealed_split_flagged_elsewhere(self):
        for split, refused in (('test', True), ('dev', False)):
            with tempfile.TemporaryDirectory() as tmp:
                truth, pred = toy_files(tmp, split=split)
                sha = hashlib.sha256(truth.read_bytes()).hexdigest()
                thr = write_thresholds(Path(tmp)/'t.json', {'0.995': 0.9}, {'0.995': 0.9},
                                       extra=dict(format=ev.FORMAT, split=split, truth=dict(sha256=sha)))
                out = Path(tmp)/'r.json'
                r = run_cli('--truth', truth, '--predictions', pred, '--no-baselines', '--frozen-thresholds', thr, '--out', out)
                self.assertEqual(r.returncode != 0, refused, r.stderr)
                if not refused:
                    report = json.loads(out.read_text())
                    self.assertTrue(report['frozen_thresholds']['in_sample_on_scored_truth'])
                    self.assertTrue(any('in-sample' in w for w in report['warnings']))

    def test_baseline_only_call_on_sealed_split_needs_frozen_thresholds(self):
        """The sealed-run driver's ModePrior equivalence check calls the baseline mode on the TEST truth copy:
        without --frozen-thresholds that call is refused; with complete frozen thresholds it writes the
        mode_prior baseline predictions (scripts/run_sealed_test.py relies on both)."""
        rng = np.random.default_rng(5)
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            truth, _ = toy_files(tmp, split='test', truth_name='copy.truth.npz', with_inputs=True)
            inputs = tmp/'copy.inputs.npz'
            prior = tmp/'prior.npz'
            ModePriorTest().make_labels(prior, 'A', 3, rng)
            r = run_cli('--truth', truth, '--inputs', inputs, '--prior-train', prior,
                        '--write-baseline-predictions', tmp/'b1', '--out', tmp/'r1.json')
            self.assertNotEqual(r.returncode, 0)
            self.assertIn('protocol rule 3', r.stderr)
            self.assertFalse((tmp/'b1').exists())
            thr = write_thresholds(tmp/'t.json', {'0.995': None, '0.98': None}, {'0.995': 0.9999, '0.98': 0.999})
            r = run_cli('--truth', truth, '--inputs', inputs, '--prior-train', prior, '--frozen-thresholds', thr,
                        '--frozen-key', 'method', '--write-baseline-predictions', tmp/'b2', '--out', tmp/'r2.json')
            self.assertEqual(r.returncode, 0, r.stderr)
            with np.load(tmp/'b2'/'test.T1.mode_prior.npz') as d:
                self.assertEqual(str(d['split']), 'test')
                self.assertEqual(len(d['group']), 20)
                self.assertEqual(d['logp'].shape, (20, 256))
            report = json.loads((tmp/'r2.json').read_text())
            self.assertIn('frozen', report['metrics']['baselines']['mode_prior']['bits'])


class ExtraBlocksTest(unittest.TestCase):
    """(d) --exclude-items and --stratum mode-class add blocks without touching the main block."""

    def test_read_exclude_items_text_and_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            txt = Path(tmp)/'x.txt'
            txt.write_text('counter,role,j\n# comment\n1000 1 0\n1001, 1, 0  # trailing\ncap1:1003 1 0\n1000 1 0\n')
            entries, dup = ev.read_exclude_items(txt)
            self.assertEqual(entries, [('counter', 1000, 1, 0), ('counter', 1001, 1, 0), ('group', 'cap1:1003', 1, 0)])
            self.assertEqual(dup, 1)
            js = Path(tmp)/'x.json'
            js.write_text(json.dumps({'items': [[1000, 1, 0], {'group': 'cap1:1003', 'role': 1, 'j': 0}]}))
            self.assertEqual(ev.read_exclude_items(js)[0], [('counter', 1000, 1, 0), ('group', 'cap1:1003', 1, 0)])
            for bad in ('1000 4 0\n', '1000 1\n', '1000 1 11\n'):
                txt.write_text(bad)
                with self.assertRaises(SystemExit, msg=bad):
                    ev.read_exclude_items(txt)

    def test_match_by_counter_and_group_reports_unmatched_and_ambiguous(self):
        items = items_from([1, 2, 3, 4], groups=[0, 1, 2, 3], indices=[11, 11, 12, 11])
        items['group_id'] = np.array(['capA:100', 'capB:100', 'capA:101', 'capA:102'])
        entries = [('counter', 100, 1, 0), ('group', 'capA:101', 1, 1), ('counter', 102, 0, 3), ('counter', 7, 1, 0)]
        mask, info = ev.match_exclusions(entries, items)
        np.testing.assert_array_equal(mask, [True, True, True, False])
        self.assertEqual((info['matched_entries'], info['excluded_items'], info['excluded_groups']), (2, 3, 3))
        self.assertEqual(info['unmatched_entries'], [{'counter': 102, 'role': 0, 'j': 3}, {'counter': 7, 'role': 1, 'j': 0}])
        self.assertEqual(info['ambiguous_entries'][0]['groups'], ['capA:100', 'capB:100'])

    def test_mode_class_strata(self):
        n = 5
        frames = np.zeros((n, 60, 33), np.uint8)
        present = np.ones((n, 60), bool)
        role1 = frames[:, 1::4, 0]                           # view: the 15 role-1 mode bytes per group
        role1[0, :8] = 0x55                                  # 8/15 in class -> 0x5x
        role1[1, :7] = 0x5F
        present[1, 1 + 4*14] = False                         # 7/14 present in class, exactly 0.5 -> 0x5x
        role1[2, :] = 0x50
        present[2, 1 + 4*np.arange(9)] = False               # 6 of 15 role-1 frames present, all in class
        role1[3, :] = 0x50
        present[3, 1::4] = False                             # no present role-1 frame -> rest
        frames[4, 0::4, 0] = 0x50                            # role-0 frames do not count -> rest
        inputs = dict(frames=frames, present=present)
        items = items_from([1, 2, 3, 4, 5], groups=np.arange(n), indices=[11]*n)
        labels, info = ev.mode_class_strata(inputs, items)
        self.assertEqual(labels.tolist(), ['mode_0x5x', 'mode_0x5x', 'mode_0x5x', 'rest', 'rest'])
        self.assertEqual(info['groups'], {'mode_0x5x': 3, 'rest': 2})
        self.assertEqual(info['rest_groups_without_present_role1_frames'], 1)

    def test_extra_blocks_leave_main_block_unchanged(self):
        values = np.arange(8)*9
        items = items_from(values, groups=np.arange(8), indices=[11, 12]*4, captures=['a']*4 + ['b']*4,
                           strict=[True, False]*4)
        P = one_hot(values, 0.99)
        P[2] = one_hot(np.array([5]), 0.99)[0]
        provided = np.array([True]*7 + [False])
        frozen = dict(bytes={'0.98': 0.9, '0.995': 0.99}, bits={'0.98': 0.9, '0.995': 0.99})
        plain = ev.evaluate(P, items, frozen, provided)
        mask = np.zeros(8, bool)
        mask[[1, 2]] = True
        labels = np.array(['mode_0x5x']*3 + ['rest']*5)
        full = ev.evaluate(P, items, frozen, provided, extra=dict(
            exclude=mask, exclude_info=dict(excluded_items=2), stratum=labels,
            stratum_info=dict(names=['mode_0x5x', 'rest'])))
        self.assertEqual(drop_extra(full), plain)
        self.assertEqual(full['exclude_items']['items'], 6)
        self.assertEqual(full['exclude_items']['bytes']['frozen']['0.995']['called'], 5)
        self.assertEqual(full['exclude_items']['missing'], 1)
        blocks = full['strata']['blocks']
        self.assertEqual(blocks['mode_0x5x']['items'] + blocks['rest']['items'], 8)
        self.assertEqual(blocks['rest']['missing'], 1)
        self.assertEqual(blocks['mode_0x5x']['bytes']['frozen']['0.995']['correct'] +
                         blocks['rest']['bytes']['frozen']['0.995']['correct'],
                         plain['bytes']['frozen']['0.995']['correct'])
        self.assertIn('per_capture', blocks['rest'])

    def test_cli_extra_blocks_and_brief(self):
        with tempfile.TemporaryDirectory() as tmp:
            truth, pred = toy_files(tmp, with_inputs=True)
            thr = write_thresholds(Path(tmp)/'t.json', {'0.98': 0.85, '0.995': 0.85}, {'0.98': 0.9, '0.995': 0.9})
            excl = Path(tmp)/'x.txt'
            excl.write_text('1000 1 0\n1001 1 0\n1015 1 0\n9999 1 0\n')
            base, extra = Path(tmp)/'base.json', Path(tmp)/'extra.json'
            common = ['--truth', truth, '--predictions', pred, '--no-baselines', '--frozen-thresholds', thr]
            self.assertEqual(run_cli(*common, '--out', base).returncode, 0)
            r = run_cli(*common, '--exclude-items', excl, '--stratum', 'mode-class', '--out', extra)
            self.assertEqual(r.returncode, 0, r.stderr)
            a, b = json.loads(base.read_text()), json.loads(extra.read_text())
        self.assertEqual(drop_extra(b['metrics']['method']), a['metrics']['method'])
        self.assertEqual(b['exclude_items']['excluded_items'], 3)
        self.assertEqual(b['exclude_items']['unmatched_entries'], [{'counter': 9999, 'role': 1, 'j': 0}])
        self.assertEqual(b['stratum']['groups'], {'mode_0x5x': 6, 'rest': 14})
        entry = json.loads(r.stdout)['summary']['method']
        self.assertEqual(entry['exclude_items']['items'], 17)
        self.assertEqual(entry['strata']['mode_0x5x']['items'], 6)
        self.assertIn('frozen', entry['strata']['rest'])


if __name__ == '__main__':
    unittest.main()
