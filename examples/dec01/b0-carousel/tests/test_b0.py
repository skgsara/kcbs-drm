"""Code checks for B0 (protocol.md section 8).  They read no DEV capture, key or corpus file.

    TMPDIR=<scratch> PYTHONDONTWRITEBYTECODE=1 python3 -m unittest examples/dec01/b0-carousel/tests/test_b0.py -v

Everything runs on synthetic byte arrays and synthetic carousels (counters 5000-9999, far from DEV and from the
sealed TEST window) in temporary directories.  The end-to-end check runs the frozen tool and salvage scripts as
subprocesses on synthetic dumps through run_b0.execute with a synthetic configuration; the driver refuses any
repository path in such a configuration.  The frozen tool's own test module is imported only for its synthetic
Carousel fixture; it is not run (one of its tests globs contrib/).
"""
import contextlib
import io
import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

STUDY = Path(__file__).resolve().parents[1]
ROOT = STUDY.parents[2]
sys.path.insert(0, str(STUDY/'scripts'))
sys.path.insert(0, str(ROOT/'scripts'))
sys.dont_write_bytecode = True

import b0lib as B  # noqa: E402
import run_b0  # noqa: E402
import summarize_b0 as S  # noqa: E402
import recover_carousel_keys as R  # noqa: E402
import test_recover_carousel_keys as T  # noqa: E402  (synthetic Carousel fixture only)

PACKET_HEADERS = (0x80, 0x01, 0x02, 0x43)


def periodic_stream(P0, n_ticks, first_tick, seed=1):
    """Random carousel content repeating exactly every P0 blocks, with a few fill blocks."""
    rng = np.random.default_rng(seed)
    content = rng.integers(0, 256, (P0, 16), dtype=np.uint8)
    content[::17] = 0xBB
    return {first_tick + i: content[i % P0].copy() for i in range(n_ticks)}


def units_from_plain(plain, keys, seed=2):
    rng = np.random.default_rng(seed)
    units = {}
    for t, m in plain.items():
        row = rng.integers(0, 256, 716, dtype=np.uint8)
        row[1] = (t % 3) << 4 | (row[1] & 15)
        row[664:668] = list((t // 3).to_bytes(4, 'big'))
        units[t] = B.with_tail(row, m ^ keys[t // 3])
    return units


class SourceMapTest(unittest.TestCase):
    def test_identity_before_the_edit_and_without_an_edit(self):
        for op in ('del', 'ins'):
            for t in range(100, 200):
                self.assertEqual(B.source_of(t, 200, 70, op, 3), t)
        for t in range(100, 400):
            self.assertEqual(B.source_of(t, 200, 70, None, 0), t)

    def test_delete_skips_k_blocks_in_every_pass_and_gives_period_P0_minus_k(self):
        E, P0 = 1000, 97
        for k in B.KS:
            src = [B.source_of(t, E, P0, 'del', k) for t in range(E, E + 6 * P0)]
            self.assertTrue(all(b > a for a, b in zip(src, src[1:])))
            skipped = sorted(set(range(E, src[-1])) - set(src))
            want = sorted(E + n * P0 + i for n in range(8) for i in range(k) if E + n * P0 + i < src[-1])
            self.assertEqual(skipped, want)
            for j in range(4 * P0):
                self.assertEqual(src[j + P0 - k], src[j] + P0)

    def test_insert_adds_k_fill_slots_per_pass_and_gives_period_P0_plus_k(self):
        E, P0 = 1000, 97
        for k in B.KS:
            src = [B.source_of(t, E, P0, 'ins', k) for t in range(E, E + 6 * (P0 + k))]
            inserted = [j for j, s in enumerate(src) if s is None]
            self.assertEqual(inserted, [n * (P0 + k) + i for n in range(6) for i in range(k)])
            used = [s for s in src if s is not None]
            self.assertEqual(used, list(range(E, E + 6 * P0)))           # every source once, in order
            for j in range(4 * (P0 + k)):
                if src[j] is not None:
                    self.assertEqual(src[j + P0 + k], src[j] + P0)

    def test_bad_arguments(self):
        with self.assertRaises(ValueError):
            B.source_of(5000, 10, 70, 'swap', 1)
        with self.assertRaises(ValueError):
            B.source_of(5000, 10, 3, 'del', 3)


class BuildCellTest(unittest.TestCase):
    def setUp(self):
        self.P0, self.first = 131, 3 * 6000
        n = 3 * 260
        self.plain = periodic_stream(self.P0, n, self.first)
        rng = np.random.default_rng(4)
        groups = sorted({t // 3 for t in self.plain})
        self.keys = {g: rng.integers(0, 256, 16, dtype=np.uint8) for g in groups}
        self.units = units_from_plain(self.plain, self.keys)
        for t in list(self.units)[::29]:                      # some ticks not received
            del self.units[t]
        self.labels = {g: k for g, k in self.keys.items() if rng.random() < 0.85}

    def test_null_is_the_labelled_capture_unchanged(self):
        edited, null, eplain, n = B.build_cell(self.units, self.labels, 0, 0, None, 0)
        self.assertEqual(set(edited), {t for t in self.units if t // 3 in self.labels})
        for t in edited:
            np.testing.assert_array_equal(edited[t], self.units[t])
            np.testing.assert_array_equal(null[t], self.units[t])
        self.assertEqual(B.period_from_plaintext(eplain)[0], self.P0)

    def test_edited_cells_are_reencrypted_with_their_own_key_and_carry_the_planted_period(self):
        E = B.edit_point(sorted(self.units), 0.5)
        plain = B.plaintexts(self.units, self.labels)
        for op in B.OPS:
            for k in B.KS:
                with self.subTest(op=op, k=k):
                    edited, null, eplain, n = B.build_cell(self.units, self.labels, E, self.P0, op, k)
                    self.assertEqual(set(edited), set(null))
                    for t, row in edited.items():
                        g = t // 3
                        self.assertIn(g, self.labels)
                        self.assertTrue(B.du_crc_ok(row) and B.du_crc_ok(null[t]))
                        self.assertEqual(row[1] >> 4, t % 3)
                        np.testing.assert_array_equal(row[:698], self.units[t][:698])
                        s = B.source_of(t, E, self.P0, op, k)
                        want = B.FILL if s is None else plain[s]
                        np.testing.assert_array_equal(row[B.TAIL] ^ self.labels[g], want)
                        np.testing.assert_array_equal(null[t], self.units[t])
                    for t in self.units:                          # absent ticks are absent for a reason
                        if t in edited:
                            continue
                        s = B.source_of(t, E, self.P0, op, k)
                        self.assertTrue(t // 3 not in self.labels or (s is not None and s not in plain))
                    p_new = self.P0 - k if op == 'del' else self.P0 + k
                    for t in edited:
                        if t >= E and t + p_new in edited:
                            np.testing.assert_array_equal(eplain[t], eplain[t + p_new])
                    check = B.construction_check(eplain, E, self.P0, op, k)
                    self.assertEqual((check['status'], check['post_period']), ('ok', p_new))
                    self.assertEqual(B.period_from_plaintext(eplain, lo=None)[0] in (self.P0, p_new), True)

    def test_written_units_load_in_the_frozen_tool(self):
        E = B.edit_point(sorted(self.units), 0.25)
        edited, null, _, _ = B.build_cell(self.units, self.labels, E, self.P0, 'ins', 5)
        with tempfile.TemporaryDirectory() as td:
            info = B.write_units(Path(td)/'edited.npz', edited)
            tails, units, conflicts = R.load_data_units([Path(td)/'edited.npz'])
            self.assertEqual((len(tails), conflicts, info['ticks']), (len(edited), [], len(edited)))
            for t in edited:
                np.testing.assert_array_equal(units[t], edited[t])
            bad = dict(edited)
            t0 = next(iter(bad))
            bad[t0] = bad[t0].copy()
            bad[t0][700] ^= 1
            with self.assertRaises(ValueError):
                B.write_units(Path(td)/'bad.npz', bad)

    def test_construction_check_flags_a_wrong_P0(self):
        E = B.edit_point(sorted(self.units), 0.25)
        edited, _, eplain, _ = B.build_cell(self.units, self.labels, E, self.P0 + 7, 'del', 3)
        self.assertEqual(B.construction_check(eplain, E, self.P0 + 7, 'del', 3)['status'], 'failed')

    def test_sides(self):
        self.assertEqual([B.side_of(c, 300) for c in (98, 99, 100, 101)], ['pre', 'pre', 'post', 'post'])
        self.assertEqual([B.side_of(c, 298) for c in (98, 99, 100)], ['pre', 'straddle', 'post'])
        self.assertEqual([B.side_of(c, 299) for c in (98, 99, 100)], ['pre', 'straddle', 'post'])
        self.assertEqual(B.side_of(99, 297), 'post')


def write_keys_npz(path, counters, ks, kinds):
    counters = np.array(counters, np.uint32)
    ks = np.array(ks, np.uint8).reshape(-1, 16)
    np.savez_compressed(path, format='kcbs-carousel-keys/1', counters=counters, ks=ks,
                        provenance=np.array(kinds, dtype='<U7'), round=np.zeros(len(counters), np.int16),
                        period=np.int32(0), content_sha256=B.keys_content_sha256(counters, ks))


class ScoreTest(unittest.TestCase):
    def test_wrong_keys_sides_and_outside(self):
        rng = np.random.default_rng(8)
        truth = {c: rng.integers(0, 256, 16, dtype=np.uint8) for c in range(5000, 5010)}
        counters = [5000, 5001, 5004, 5007, 5020]
        ks = [truth[5000], truth[5001] ^ np.eye(16, dtype=np.uint8)[3], truth[5004], truth[5007],
              np.zeros(16, np.uint8)]
        with tempfile.TemporaryDirectory() as td:
            write_keys_npz(Path(td)/'k.npz', counters, ks, ['fill', 'phrase', 'xorlink', 'fill', 'phrase'])
            sc = B.score_keys(Path(td)/'k.npz', truth, E=3 * 5004 + 1, suspect={5001})
            self.assertEqual((sc['keys'], sc['in_truth'], sc['agree'], sc['wrong'], sc['outside_truth']),
                             (5, 4, 3, 1, 1))
            self.assertEqual(sc['wrong_list'], [dict(counter=5001, provenance='phrase', bytes_differing=1,
                                                     suspect=True)])
            self.assertEqual(sc['by_side'], dict(pre=dict(keys=2, agree=1, wrong=1),
                                                 straddle=dict(keys=1, agree=1, wrong=0),
                                                 post=dict(keys=1, agree=1, wrong=0)))
            ref = {5020: dict(key=np.zeros(16, np.uint8), supported=np.ones(16, bool), dropped=True, full=True)}
            self.assertEqual(B.compare_outside(Path(td)/'k.npz', truth, ref),
                             {'dropped_agree_on_supported_bytes': 1})
            np.savez_compressed(Path(td)/'bad.npz', counters=np.array(counters, np.uint32),
                                ks=np.array(ks, np.uint8), provenance=np.array(['x'] * 5),
                                content_sha256='0' * 64)
            with self.assertRaises(ValueError):
                B.score_keys(Path(td)/'bad.npz', truth)

    def test_classify_cell(self):
        def sc(pre, post, wrong=0):
            return dict(wrong=wrong, by_side=dict(pre=dict(agree=pre), post=dict(agree=post)))
        self.assertEqual(B.classify_cell(sc(50, 50), sc(60, 60))[0], 'HANDLED')
        self.assertEqual(B.classify_cell(sc(30, 29), sc(60, 60))[0], 'ONE_SIDED')
        self.assertEqual(B.classify_cell(sc(0, 0), sc(60, 60))[0], 'FAILED')
        self.assertEqual(B.classify_cell(sc(50, 50, 1), sc(60, 60))[0], 'WRONG')
        self.assertEqual(B.classify_cell(sc(50, 50), sc(60, 60, 1))[0], 'WRONG')
        self.assertEqual(B.classify_cell(sc(5, 50), sc(9, 60))[0], 'NOT_EVALUABLE')
        self.assertEqual(B.classify_cell(sc(50, 50), sc(60, 60), construction='failed')[0], 'NOT_EVALUABLE')

    def test_tool_summary_signature(self):
        rep = dict(status='no_confirmed_period', period=dict(period=601, confirmed=False,
                                                             gate_a_recurring_records={'601': 541},
                                                             gate_a_controls={'-3': 381, '+1': 2}))
        self.assertTrue(B.tool_summary(rep)['signature_m'])
        rep['period']['gate_a_controls'] = {'-3': 200}
        self.assertFalse(B.tool_summary(rep)['signature_m'])


class LabelsTest(unittest.TestCase):
    def test_registered_checks_in_order(self):
        rng = np.random.default_rng(9)
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            counters = np.arange(5000, 5020, dtype=np.uint32)
            ks = rng.integers(0, 256, (20, 16), dtype=np.uint8)
            sup = np.ones((20, 16), bool)
            sup[3, 5] = False
            np.savez_compressed(td/'keys.npz', counters=counters, ks=ks, crc_supported=sup)
            sha, content = B.sha256_file(td/'keys.npz'), B.npz_content_sha256(td/'keys.npz')
            L, ref, info = B.load_labels(td/'keys.npz', sha, content, dropped=[5007, 5003])
            self.assertEqual((len(L), info['all16_supported'], info['dropped_applied']), (18, 19, 1))
            self.assertEqual(sorted(ref), [5003, 5007])
            self.assertTrue(ref[5007]['dropped'] and not ref[5003]['full'])
            with self.assertRaisesRegex(SystemExit, 'refusing to open'):
                B.load_labels(td/'keys.npz', '0' * 64, content, dropped=[])
            with self.assertRaisesRegex(SystemExit, 'content'):
                B.load_labels(td/'keys.npz', sha, '0' * 64, dropped=[])
            # counters in the sealed window: refused before the key bytes are read (here there are none)
            np.savez_compressed(td/'sealed.npz', counters=np.array([5000, 43_757_000], np.uint32))
            with self.assertRaisesRegex(SystemExit, 'sealed TEST window'):
                B.load_labels(td/'sealed.npz', B.sha256_file(td/'sealed.npz'), '0' * 64, dropped=[])
            # a non-npz file with the wrong hash is refused before np.load ever sees it
            (td/'garbage.npz').write_bytes(b'not a zip')
            with self.assertRaisesRegex(SystemExit, 'refusing to open'):
                B.load_labels(td/'garbage.npz', '0' * 64, '0' * 64, dropped=[])


class FrozenCodeAndRefusalTest(unittest.TestCase):
    def test_frozen_tool_and_dependencies_equal_their_commits(self):
        ok, rows = B.check_frozen_code()
        self.assertTrue(ok, rows)
        self.assertEqual({r['path'] for r in rows}, set(B.FROZEN_CODE))

    def test_registered_run_is_refused_before_any_data_is_read(self):
        if B.committed_unmodified(run_b0.PROTOCOL) and B.committed_unmodified(run_b0.MANIFEST):
            self.skipTest('protocol and manifest are committed; refusal path not reachable')
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(SystemExit, 'refusing the registered'):
            run_b0.main(['--registered'])

    def test_plan_mode(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(run_b0.main(['--plan']), 0)
        d = json.loads(out.getvalue())
        self.assertTrue(d['frozen_code_ok'] and d['split_sha256_ok'])
        self.assertEqual(d['planned_runs'], 2 * (4 + len(B.FRACTIONS) * len(B.OPS) * len(B.KS) * 2))
        self.assertEqual(d['corpus']['3205']['I1'], [B.CORPUS_6140])
        self.assertEqual(d['corpus']['6140']['I1'], [B.CORPUS_3205])

    def test_registered_constants_are_consistent(self):
        own = {'3205': B.CORPUS_3205, '6140': B.CORPUS_6140}
        fake = Path('/nonexistent-b0-root')           # path-pattern check only: nothing under it exists or is read
        for c in B.CAPTURES:
            self.assertIn(c['short'], c['id'])
            self.assertEqual(c['corpus_i1'], tuple(p for p in (B.CORPUS_3205, B.CORPUS_6140) if p != own[c['short']]))
            self.assertEqual(set(c['corpus_i2']), {B.CORPUS_3205, B.CORPUS_6140})
            for p in list(c['corpus_i1']) + list(c['corpus_i2']) + [d[0] for d in c['dumps']] + [c['keys'][0]]:
                self.assertIsNone(R.excluded_reason(fake/p), p)
        for f in B.FRACTIONS:
            self.assertIsNone(R.excluded_reason(f'/x/E-3205-del-k5-{B.frac_tag(f)}.npz'))
        self.assertEqual(B.SEALED_WINDOWS[0][:2], R.SEALED_COUNTER_WINDOWS[0][:2])
        self.assertTrue(set(B.FORBIDDEN_FLAGS).isdisjoint(B.TOOL_FLAGS))


def dump_bytes(rows):
    out = bytearray()
    for du in rows:
        raw = bytearray()
        for q in range(4):
            pkt = bytes([PACKET_HEADERS[q]]) + bytes(du[q * 179:(q + 1) * 179])
            raw += pkt + B.crc16(pkt).to_bytes(2, 'big')
        out += struct.pack('<I', len(raw)) + raw
    return bytes(out)


def synthetic_capture(td, name, first, seed, n_dumps, rng):
    """Synthetic dumps, key archive, items corpus and split entry for one capture (all in td)."""
    car = T.Carousel(seed=seed, items=6, passes=4.3, first=first)
    groups = sorted(car.keys)
    lost = {g for g in groups if rng.random() < 0.05}
    rows = []
    for t in sorted(car.tails):
        if t // 3 in lost:
            continue
        row = rng.integers(0, 256, 716, dtype=np.uint8)
        row[1] = (t % 3) << 4 | (row[1] & 15)
        row[664:668] = list((t // 3).to_bytes(4, 'big'))
        rows.append(B.with_tail(row, car.tails[t]))
    cut = (len(rows) // 3 // 2) * 3
    parts = [rows[:cut], rows[cut:]] if n_dumps == 2 else [rows]
    dumps = []
    for i, part in enumerate(parts):
        p = td/'sf'/f'sf_{name}_{i}.bin'
        p.parent.mkdir(exist_ok=True)
        p.write_bytes(dump_bytes(part))
        dumps.append((str(p), p.stat().st_size, B.sha256_file(p)))
    keyed = [g for g in groups if rng.random() < 0.85]
    sup = np.ones((len(keyed), 16), bool)
    sup[rng.random(len(keyed)) < 0.06, 2] = False
    kp = td/'keys'/f'keys_{name}.npz'
    kp.parent.mkdir(exist_ok=True)
    np.savez_compressed(kp, counters=np.array(keyed, np.uint32), ks=np.stack([car.keys[g] for g in keyed]),
                        crc_supported=sup)
    full = [g for g, s in zip(keyed, sup) if s.all()]
    dropped = full[5:8]
    corpus = td/'corpus'/f'items_{name}.json'
    corpus.parent.mkdir(exist_ok=True)
    corpus.write_text(json.dumps(dict(tag=f'syn-{name}', items=[[dict(text=t, ok=True) for t in it['texts']]
                                                                for it in car.items]), ensure_ascii=False),
                      encoding='utf-8')
    entry = dict(id=f'syn-{name}', inputs=[dict(path=p, bytes=n, sha256=h) for p, n, h in dumps],
                 keys=dict(path=str(kp), sha256=B.sha256_file(kp), content_sha256=B.npz_content_sha256(kp)),
                 labelled=len(full) - len(dropped),
                 label_check=dict(candidates=len(full), dropped_counters=dropped))
    return car, dumps, corpus, entry, full, dropped


class EndToEndSyntheticTest(unittest.TestCase):
    """The whole driver on synthetic dumps: salvage, labels, arm R, arm E, records, then the summarizer."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        td = Path(cls.tmp.name)
        rng = np.random.default_rng(12)
        caps, entries, corpus_sha, corpus_tag = [], [], {}, {}
        built = {}
        for name, first, nd in (('A', 5000, 2), ('B', 8000, 1)):
            car, dumps, corpus, entry, full, dropped = synthetic_capture(td, name, first, 31, nd, rng)
            built[name] = (car, corpus, entry, full, dropped)
            entries.append(entry)
            corpus_sha[str(corpus)] = B.sha256_file(corpus)
            corpus_tag[str(corpus)] = f'syn-{name}'
        for name, other in (('A', 'B'), ('B', 'A')):
            car, corpus, entry, full, dropped = built[name]
            caps.append(dict(id=entry['id'], short=name, dumps=[(i['path'], i['bytes'], i['sha256'])
                                                                for i in entry['inputs']],
                             keys=(entry['keys']['path'], entry['keys']['sha256'], entry['keys']['content_sha256']),
                             candidates=entry['label_check']['candidates'], labelled=entry['labelled'],
                             corpus_i1=[str(built[other][1])], corpus_i2=[str(built['A'][1]), str(built['B'][1])]))
        split = td/'split.json'
        split.write_text(json.dumps(dict(splits=dict(dev=dict(captures=entries)))), encoding='utf-8')
        suspect_label = built['A'][3][10]
        receipt = td/'wrong_key_check.json'
        receipt.write_text(json.dumps(dict(groups={str(suspect_label): dict(capture='syn-A')})), encoding='utf-8')
        cls.suspect = suspect_label
        cls.cfg = dict(registered=False, root=ROOT, split=str(split), split_sha256=B.sha256_file(split),
                       captures=caps, corpus_sha256=corpus_sha, corpus_tag=corpus_tag,
                       suspect_receipt=(str(receipt), B.sha256_file(receipt)),
                       expected_overlap={'A': -1, 'B': -1}, ks=[3], ops=['del', 'ins'], fractions=[0.5],
                       results=td/'results', work=td/'work')
        cls.built = built
        with contextlib.redirect_stdout(io.StringIO()):
            cls.receipt = run_b0.execute(cls.cfg, {})
        cls.plan, cls.records, _ = S.load(td/'results')

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_every_planned_run_has_one_record_and_ran(self):
        ids = [r['run_id'] for r in self.records]
        self.assertEqual(sorted(ids), sorted(p['run_id'] for p in self.plan['runs']))
        self.assertEqual(len(ids), 2 * (4 + 1 * 2 * 1 * 2))
        for r in self.records:
            self.assertEqual(r['run']['returncode'], 0, r['run_id'])
            self.assertEqual(r['score']['wrong'], 0, r['run_id'])
            self.assertEqual(r['tool']['seeds'], 0)                      # the tool reports the seed count
            self.assertFalse(r['tool']['holdout_block'])                 # --holdout is a no-op without seeds
            argv = r['run']['argv']
            self.assertIn('--holdout', argv)
            self.assertTrue(set(B.FORBIDDEN_FLAGS).isdisjoint(argv))

    def test_inputs_labels_and_salvage(self):
        for name in ('A', 'B'):
            car, corpus, entry, full, dropped = self.built[name]
            info = self.receipt['labels'][name]
            self.assertEqual((info['all16_supported'], info['labels']), (len(full), len(full) - len(dropped)))
            self.assertEqual(self.receipt['salvage'][name]['du_conflicts'], 0)
            self.assertEqual(self.receipt['edit_setup'][name]['P0'], car.period)
        self.assertEqual(self.receipt['edit_setup']['A']['suspects_excluded'], [self.suspect])

    def test_reproduction_arm_uses_the_other_capture_corpus_and_is_deterministic(self):
        recs = {r['run_id']: r for r in self.records}
        self.assertEqual(recs['R1-A']['corpus'], self.cfg['captures'][0]['corpus_i1'])
        self.assertEqual(recs['R1-A']['score']['content_sha256'], recs['R1b-A']['score']['content_sha256'])
        self.assertGreater(recs['R1-A']['score']['agree'], 0)

    def test_summarizer_verdicts_on_the_synthetic_run(self):
        recs = {r['run_id']: r for r in self.records}
        expected = {s: recs[f'R1-{s}']['score']['in_truth'] for s in ('A', 'B')}
        s = S.summarize(self.plan, self.records, expected_overlap=expected, ks=[3])
        self.assertEqual((s['overall'], s['reproduction']), ('PASS', 'REPRODUCED_I1'))
        self.assertTrue(all(s['determinism'].values()))
        self.assertEqual(s['edit_cells'], 4)
        self.assertIn(s['edit'], ('EDIT_HANDLED', 'EDIT_NOT_HANDLED', 'EDIT_NOT_EVALUABLE'))
        s2 = S.summarize(self.plan, self.records, expected_overlap={'A': expected['A'] + 1, 'B': expected['B']},
                         ks=[3])
        self.assertEqual(s2['overall'], 'FAIL_REPRO')

    def test_no_overwrite_and_no_repository_paths(self):
        with self.assertRaisesRegex(SystemExit, 'exists'):
            run_b0.execute(self.cfg, {})
        bad = dict(self.cfg, results=STUDY/'results'/'should-not-exist')
        with self.assertRaisesRegex(SystemExit, 'repository paths'):
            run_b0.execute(bad, {})
        self.assertFalse((STUDY/'results'/'should-not-exist').exists())
        with self.assertRaisesRegex(SystemExit, 'preflight'):
            run_b0.execute(dict(self.cfg, registered=True), {})


class SummarizerLogicTest(unittest.TestCase):
    """Every overall and edit verdict branch on fabricated records (no tool runs)."""

    def make(self, overlap=(623, 365), wrong=0, edit=(50, 50, 60, 60), edit_wrong=0, det=True, fail=None,
             not_built=False):
        plan = run_b0.plan(dict(captures=[dict(id='c3205', short='3205'), dict(id='c6140', short='6140')],
                                fractions=[0.5], ops=['del'], ks=[1, 2, 3, 5]))
        recs = []
        for p in plan:
            r = dict(p, run=dict(returncode=0))
            tool = dict(period=700, confirmed=True, recurring_at_period=100, controls={}, xorlink_blocked=False,
                        holdout_block=False, corpus_files=[], seeds=None, signature_m=False, best_control=0)
            if p['arm'] in ('R1', 'R1b', 'R2', 'null'):
                n = overlap[0] if p['short'] == '3205' else overlap[1]
                sha = 'a' if (det or p['arm'] != 'R1b') else 'b'
                r.update(tool=tool, score=dict(in_truth=n, agree=n - wrong, wrong=wrong, keys=n, outside_truth=0,
                                               by_provenance={}, content_sha256=sha + p['short'],
                                               wrong_list=[{}] * wrong))
            else:
                pre, post = (edit[0], edit[1]) if p['arm'] == 'edit' else (edit[2], edit[3])
                w = edit_wrong if p['arm'] == 'edit' else 0
                r.update(tool=dict(tool, signature_m=(p['arm'] == 'edit' and edit[0] == 0)),
                         score=dict(in_truth=pre + post, agree=pre + post, wrong=w, keys=pre + post,
                                    outside_truth=0, content_sha256='x', wrong_list=[{}] * w,
                                    by_side=dict(pre=dict(agree=pre), post=dict(agree=post))),
                         P0=700, E=1000, planted_period=699, post_passes=2.0, pre_passes=2.0,
                         construction=dict(status='ok'))
                if not_built:
                    r = dict(p, status='not_built', reason='no label-derived period')
            if fail == p['run_id']:
                r['run'] = dict(returncode=1)
                r.pop('score', None)
            recs.append(r)
        return dict(runs=plan), recs

    def test_branches(self):
        cases = [
            (dict(), 'PASS', 'EDIT_HANDLED'),
            (dict(edit=(0, 0, 60, 60)), 'PASS', 'EDIT_NOT_HANDLED'),
            (dict(edit=(60, 0, 60, 60)), 'PASS', 'EDIT_NOT_HANDLED'),
            (dict(edit=(50, 50, 5, 60)), 'PASS', 'EDIT_NOT_EVALUABLE'),
            (dict(not_built=True), 'PASS', 'EDIT_NOT_EVALUABLE'),
            (dict(overlap=(622, 365)), 'FAIL_REPRO', 'EDIT_HANDLED'),
            (dict(overlap=(365, 623)), 'PASS', 'EDIT_HANDLED'),               # swapped capture order
            (dict(det=False), 'FAIL_REPRO', 'EDIT_HANDLED'),
            (dict(wrong=1), 'STOP', 'EDIT_HANDLED'),
            (dict(edit_wrong=1), 'STOP', 'EDIT_WRONG'),
            (dict(fail='R2-6140'), 'INCOMPLETE', 'EDIT_HANDLED'),
            (dict(fail='E-3205-del-k3-f50'), 'INCOMPLETE', 'EDIT_INCOMPLETE'),
        ]
        for kwargs, overall, edit in cases:
            with self.subTest(**{k: str(v) for k, v in kwargs.items()}):
                plan, recs = self.make(**kwargs)
                s = S.summarize(plan, recs)
                self.assertEqual((s['overall'], s['edit']), (overall, edit))
                self.assertEqual(s['edit_binding_for_v2_decision'], overall == 'PASS')
        plan, recs = self.make(edit=(0, 0, 60, 60))
        self.assertEqual(len(S.summarize(plan, recs)['edit_signature_m_cells']), 8)
        plan, recs = self.make()
        self.assertEqual(S.summarize(plan, recs[:-1])['overall'], 'INCOMPLETE')   # a missing record


if __name__ == '__main__':
    unittest.main()
