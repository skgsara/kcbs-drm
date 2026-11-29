"""Unit tests for the sealed TEST driver (scripts/run_sealed_test.py) on tiny synthetic data.

No test opens, lists or stats a sealed benchmark file: the dry-run test runs under the driver's own
sealed-path guard, and every other test builds its inputs in a temporary directory."""
import contextlib
import io
import json
import os
from pathlib import Path
import stat
import sys
import tempfile
import time
import unittest

import numpy as np

import eval_mask_predictions as ev
import run_sealed_test as rs

T1 = list(range(11, 16))


def make_inputs(path, groups, split='test', task='T1', captures=None, targets=None):
    """A minimal T1 inputs file: `groups` counters, all target groups unless `targets` (bool per group)."""
    n = len(groups)
    captures = captures or ['capA']*n
    targets = np.ones(n, bool) if targets is None else np.asarray(targets, bool)
    target = np.zeros((n, 44), bool)
    target[np.ix_(targets, T1)] = True
    gid = np.array([f'{c}:{g}' for c, g in zip(captures, groups)])
    np.savez_compressed(path, format='kcbs-blind-mask-benchmark/1', split=split, task=task, group_id=gid,
                        capture=np.array(captures), counters=np.array(groups, np.uint32),
                        run_id=np.zeros(n, np.int32), frames=np.zeros((n, 60, 33), np.uint8),
                        present=np.ones((n, 60), bool), known=np.full((n, 44), -1, np.int16), target=target,
                        labelled=targets)
    return {k: v for k, v in np.load(path).items()}


FAKE_METHOD = r'''
import os, sys
import numpy as np
a = dict(zip(sys.argv[1::2], sys.argv[2::2]))
inp = np.load(a['--inputs'])
if '--fail-once' in a and not os.path.exists(a['--fail-once']):
    open(a['--fail-once'], 'w').write('failed once')
    sys.exit(5)
skip = set(open(a['--exclude']).read().split()) if '--exclude' in a else set()
g, m = np.nonzero(inp['target'])
keep = np.array([str(inp['group_id'][x]) not in skip for x in g], bool)
if '--drop-item' in a:
    keep[0] = False
np.savez_compressed(a['--out'], format='kcbs-mask-predictions/1', split=str(inp['split']), task=str(inp['task']),
                    group=inp['group_id'][g[keep]], role=(m[keep] // 11).astype(np.int8), j=(m[keep] % 11).astype(np.int8),
                    logp=np.zeros((int(keep.sum()), 256)))
'''


class ConstantsTest(unittest.TestCase):
    def test_amendment_block_matches_driver(self):
        text = (rs.REPO/rs.AMENDMENT_REL).read_text(encoding='utf-8')
        found = rs.parse_constants(text)
        self.assertEqual(rs.constants_differences(found), [])
        sha = found['evaluator']['sha256']
        self.assertTrue(sha == 'EVALUATOR_SHA256_TBD' or rs.HEX64.match(sha), sha)

    def test_differences_are_reported_outside_the_allowed_field(self):
        c = json.loads(json.dumps(rs.DEFAULT_CONSTANTS))
        c['evaluator']['sha256'] = 'a'*64
        self.assertEqual(rs.constants_differences(c), [])
        c['deadline_hours'] = 31
        self.assertEqual([d[0] for d in rs.constants_differences(c)], ['deadline_hours'])


class SubsampleAndDerangementTest(unittest.TestCase):
    def test_acoustic_subsample_is_stratified_and_reproducible(self):
        caps = np.array(['b']*50 + ['a']*30 + ['c']*5)
        gid = np.array([f'{c}:{i}' for i, c in enumerate(caps)])
        target = np.zeros((len(caps), 44), bool)
        target[::2, 11] = True                      # every second row is a target group
        s1 = rs.draw_acoustic_subsample(gid, caps, target, 20261130, 10, 4)
        s2 = rs.draw_acoustic_subsample(gid, caps, target, 20261130, 10, 4)
        self.assertEqual(s1, s2)
        self.assertEqual({k: v['drawn'] for k, v in s1['per_capture'].items()}, {'a': 10, 'b': 10, 'c': 3})
        self.assertEqual(len(s1['groups']), 23)
        self.assertEqual(sorted(s1['chunk_order']), sorted(s1['groups']))
        self.assertEqual([len(c) for c in s1['chunks']], [4, 4, 4, 4, 4, 3])
        rows = {g: i for i, g in enumerate(gid)}
        self.assertTrue(all(target[rows[g]].any() for g in s1['groups']))
        # per capture the drawn rows are in file order
        for cap in 'abc':
            r = [rows[g] for g in s1['groups'] if g.startswith(cap + ':')]
            self.assertEqual(r, sorted(r))
        s3 = rs.draw_acoustic_subsample(gid, caps, target, 1, 10, 4)
        self.assertNotEqual(s1['groups'], s3['groups'])

    def test_derangement_is_a_single_cycle_within_each_capture(self):
        caps = np.array(['x']*6 + ['y']*1 + ['z']*3)
        gid = np.array([f'{c}:{i}' for i, c in enumerate(caps)])
        target = np.zeros((len(caps), 44), bool)
        target[:, 11] = True
        donor, skipped = rs.derangement_donors(gid, caps, target, 20261128)
        self.assertEqual(skipped, ['y:6'])
        self.assertEqual(len(donor), 9)
        for t, s in donor.items():
            self.assertNotEqual(t, s)
            self.assertEqual(t.split(':')[0], s.split(':')[0])
        x = [g for g in donor if g.startswith('x:')]
        seen, cur = set(), x[0]
        while cur not in seen:
            seen.add(cur)
            cur = donor[cur]
        self.assertEqual(seen, set(x))               # one cycle through all of capture x


def carousel(n_groups=90, period_groups=30, seed=3):
    """Synthetic text carousel: 8 Hangul units per block, repeating every period_groups*3 blocks."""
    rng = np.random.default_rng(seed)
    units = rng.integers(0xAC00, 0xD7A4, size=period_groups*3*8)
    plain = {}
    for c in range(n_groups):
        for p in range(3):
            b = (3*c + p) % (period_groups*3)
            u = units[8*b:8*b + 8]
            plain[(1000 + c, p)] = np.array([[x & 0xFF, x >> 8] for x in u], np.uint8).ravel()
    keys = {1000 + c: rng.integers(0, 256, 16).astype(np.uint8) for c in range(n_groups)}
    dus = {}
    for (c, p), pt in plain.items():
        du = np.zeros(716, np.uint8)
        du[698:714] = pt ^ keys[c]
        dus[(c, p)] = bytes(du)
    return dus, keys


class CarouselCheckTest(unittest.TestCase):
    def test_correct_labels_confirmed_wrong_key_contradicted_single_unit_not(self):
        dus, keys = carousel()
        labels = {c: k.copy() for c, k in keys.items()}
        wrong = 1045
        labels[wrong][8:12] ^= np.array([1, 2, 3, 4], np.uint8)       # units 4 and 5 wrong
        crc_like = 1050
        labels[crc_like][14] ^= 0x5A                                    # only unit 7 differs
        st, det = rs.carousel_repeat_check(dus, labels, period=90)
        self.assertEqual(st[wrong], 'contradicted')
        self.assertTrue(all(w['differing_units'] >= 2 for w in det[wrong]))
        self.assertEqual(st[crc_like], 'unconfirmed_no_witness')
        others = [c for c in labels if c not in (wrong, crc_like)]
        self.assertTrue(all(st[c] == 'confirmed' for c in others))
        self.assertEqual(rs.estimate_period(dus, labels, lo=50)['period'], 90)

    def test_no_copy_is_not_a_contradiction(self):
        dus, keys = carousel(n_groups=30, period_groups=30)           # one pass only: no copies anywhere
        st, _ = rs.carousel_repeat_check(dus, keys, period=90)
        self.assertEqual(set(st.values()), {'unconfirmed_no_witness'})


class ValidationTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        self.inputs = make_inputs(self.d/'in.npz', [1, 2, 3])
        self.expect = rs.expected_items(self.inputs, rs.target_groups(self.inputs))

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, groups, drop_first=False, split='test'):
        rows = [(g, 1, j) for g in groups for j in range(5)]
        if drop_first:
            rows = rows[1:]
        rs.save_pred(self.d/'p.npz', 'm', split, 'T1', [r[0] for r in rows], [r[1] for r in rows],
                     [r[2] for r in rows], np.zeros((len(rows), 256)))
        return self.d/'p.npz'

    def test_complete_partial_and_wrong_outputs(self):
        v = rs.validate_output(ev, self.write(['capA:1', 'capA:2', 'capA:3']), self.expect, 'test', 'T1')
        self.assertTrue(v['complete'])
        self.assertEqual(v['groups_missing'], 0)
        v = rs.validate_output(ev, self.write(['capA:1', 'capA:3']), self.expect, 'test', 'T1')
        self.assertTrue(v['complete'])                      # a whole group missing is allowed and counted
        self.assertEqual(v['groups_missing'], 1)
        v = rs.validate_output(ev, self.write(['capA:1', 'capA:2'], drop_first=True), self.expect, 'test', 'T1')
        self.assertFalse(v['complete'])                     # a group with a missing item is not per-group complete
        v = rs.validate_output(ev, self.write(['capA:1', 'capB:9']), self.expect, 'test', 'T1')
        self.assertFalse(v['complete'])
        v = rs.validate_output(ev, self.write(['capA:1'], split='dev'), self.expect, 'test', 'T1')
        self.assertFalse(v['complete'])
        (self.d/'bad.npz').write_bytes(b'not an npz')
        self.assertFalse(rs.validate_output(ev, self.d/'bad.npz', self.expect, 'test', 'T1')['complete'])


class ProtectionTest(unittest.TestCase):
    def test_protect_canary_restore(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            run = d/'run'
            (d/'secret.npz').write_bytes(b'truth')
            (d/'keys').mkdir()
            (d/'keys'/'k.npz').write_bytes(b'key')
            (d/'real').mkdir()
            (d/'real'/'dev.npz').write_bytes(b'dev')
            (d/'real'/'test.npz').write_bytes(b'test')
            os.chmod(d/'real', 0o750)
            ents = [(d/'secret.npz', 0o000, 'truth file', True), (d/'real'/'test.npz', 0o000, 'test label file', True),
                    (d/'keys', 0o000, 'label source directory', True), (d/'absent', 0o000, 'quarantine (optional)', False),
                    (d/'real', 0o111, 'directory: no listing', True)]
            log = rs.Logger(run, echo=False)
            rs.protect(ents, run/'journal.json', log)
            try:
                must_fail = [(str(d/'secret.npz'), 'file'), (str(d/'real'/'test.npz'), 'file'), (str(d/'keys'), 'dir'),
                             (str(d/'keys'/'k.npz'), 'file'), (str(d/'real'), 'dir'), (str(d/'absent'), 'dir')]
                res = rs.run_canary(run, must_fail, [str(d/'real'/'dev.npz')], log)
                self.assertEqual({r[2] for r in res['must_fail']}, {'denied', 'absent'})
                with self.assertRaises(rs.Refused):
                    rs.run_canary(run, must_fail, [str(d/'secret.npz')], log)
            finally:
                bad = rs.restore(run/'journal.json', log)
            self.assertEqual(bad, [])
            self.assertEqual(stat.S_IMODE(os.stat(d/'real').st_mode), 0o750)
            self.assertEqual((d/'secret.npz').read_bytes(), b'truth')
            ev_names = [r['event'] for r in log.records()]
            self.assertIn('protect', ev_names)
            self.assertIn('protect-absent', ev_names)
            self.assertIn('restore', ev_names)
            self.assertTrue(rs.load_json(run/'journal.json')['restored'])
            # a second protection archives the restored journal; an unrestored one blocks protection
            rs.protect(ents[:1], run/'journal.json', log)
            self.assertTrue((run/'journal.prev-1.json').exists())
            with self.assertRaises(rs.Refused):
                rs.protect(ents[:1], run/'journal.json', log)
            self.assertEqual(rs.restore(run/'journal.json', log), [])
            self.assertEqual((d/'secret.npz').read_bytes(), b'truth')

    def test_sealed_guard_blocks_named_sealed_paths_only(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            sealed = root/'work/benchmark/tasks/test.T1.truth.npz'
            label = root/'work/benchmark/real/nov26-x.npz'
            ok = root/'work/benchmark/tasks/dev.T1.truth.npz'
            for p in (sealed, label, ok):
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(b'x')
            split = {'task_files': {'test.T1': {'inputs': {'path': 'work/benchmark/tasks/test.T1.inputs.npz'},
                                                'truth': {'path': 'work/benchmark/tasks/test.T1.truth.npz'}}},
                     'splits': {'test': {'captures': [{'id': 'nov26-x', 'output': {'path': 'work/benchmark/real/nov26-x.npz'},
                                                       'inputs': []}]},
                                'transfer': {'captures': []}},
                     'receipts': {'real': {'path': 'work/benchmark/real/receipt.json'}}}
            with rs.sealed_guard(root, split):
                self.assertEqual(ok.read_bytes(), b'x')
                for p in (sealed, label):
                    with self.assertRaises(PermissionError):
                        open(p, 'rb')
                    try:                             # Path.exists raises; os.path.exists would return False
                        self.assertFalse(p.exists())
                    except PermissionError:
                        pass
                with self.assertRaises(PermissionError):
                    np.load(sealed)
                with self.assertRaises(PermissionError):
                    os.listdir(root/'work/benchmark/salvage/nov26-x')
            self.assertEqual(sealed.read_bytes(), b'x')          # guard removed afterwards


class JobRunnerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        self.run = self.d/'run'
        self.inputs_path = self.d/'in.npz'
        self.inputs = make_inputs(self.inputs_path, list(range(10)))
        (self.d/'fake_method.py').write_text(FAKE_METHOD)
        all_t = rs.target_groups(self.inputs)
        self.sub = dict(chunks=[all_t[:4], all_t[4:8], all_t[8:]])
        rs.write_chunk_files(self.run, self.sub, all_t)

    def tearDown(self):
        self.tmp.cleanup()

    def jobs(self, extra=None):
        extra = extra or {}
        fm = str(self.d/'fake_method.py')
        jobs = [dict(name='whole', method='m', kind='main', out='jobs/whole/pred.npz', expect='all', chunk=None,
                     internal=True, dir='jobs/whole',
                     argv=[sys.executable, fm, '--inputs', str(self.inputs_path), '--out',
                           str(self.run/'jobs/whole/pred.npz')] + extra.get('whole', []))]
        for i in range(1, 4):
            jobs.append(dict(name=f'chunk:{i:02d}', method='m', kind='main', out=f'jobs/chunk-{i:02d}/pred.npz',
                             expect=self.sub['chunks'][i - 1], chunk=i, internal=True, dir=f'jobs/chunk-{i:02d}',
                             argv=[sys.executable, fm, '--inputs', str(self.inputs_path), '--exclude',
                                   str(self.run/'chunks'/f'chunk{i:02d}.exclude.txt'), '--out',
                                   str(self.run/f'jobs/chunk-{i:02d}/pred.npz')] + extra.get(f'chunk:{i:02d}', [])))
        return jobs

    def ctx(self, jobs):
        all_t = rs.target_groups(self.inputs)
        return dict(run_dir=self.run, root=self.d, nice=0, emp=ev, split_name='test', task='T1', poll=0.05,
                    expect={j['name']: rs.expected_items(self.inputs, all_t if j['expect'] == 'all' else j['expect'])
                            for j in jobs})

    def starts(self, log):
        return [r['job'] for r in log.records() if r['event'] == 'job-start']

    def test_failed_job_is_rerun_and_completed_jobs_are_not(self):
        jobs = self.jobs({'chunk:02': ['--fail-once', str(self.d/'marker')]})
        plan = dict(jobs=jobs, deadline_epoch=time.time() + 600, workers=2)
        log = rs.Logger(self.run, echo=False)
        rs.JobRunner(self.ctx(jobs), plan, log).run()
        ends = {r['job']: r['status'] for r in log.records() if r['event'] == 'job-end'}
        self.assertEqual(ends, {'whole': 'complete', 'chunk:01': 'complete', 'chunk:02': 'failed', 'chunk:03': 'complete'})
        rs.JobRunner(self.ctx(jobs), plan, log).run()          # resume
        starts = self.starts(log)
        self.assertEqual(starts.count('whole'), 1)
        self.assertEqual(starts.count('chunk:01'), 1)
        self.assertEqual(starts.count('chunk:02'), 2)
        skips = [r['job'] for r in log.records() if r['event'] == 'job-skip-complete']
        self.assertEqual(sorted(skips), ['chunk:01', 'chunk:03', 'whole'])
        self.assertTrue((self.run/'jobs'/'chunk-02.failed-attempt-1').is_dir())
        last = [r for r in log.records() if r['event'] == 'job-end' and r['job'] == 'chunk:02'][-1]
        self.assertEqual(last['status'], 'complete')
        self.assertEqual(last['validation']['groups_covered'], 4)

    def test_incomplete_output_is_invalid_and_complete_leftover_is_recovered(self):
        jobs = self.jobs({'whole': ['--drop-item', '1']})
        plan = dict(jobs=jobs, deadline_epoch=time.time() + 600, workers=1)
        log = rs.Logger(self.run, echo=False)
        rs.JobRunner(self.ctx(jobs), plan, log).run()
        ends = {r['job']: r['status'] for r in log.records() if r['event'] == 'job-end'}
        self.assertEqual(ends['whole'], 'invalid-output')
        # a per-group-complete output left by a killed attempt (no ledger record) is recovered, not rerun
        jobs2 = self.jobs()
        log2 = rs.Logger(self.d/'run2', echo=False)
        ctx2 = self.ctx(jobs2)
        ctx2['run_dir'] = self.d/'run2'
        rs.write_chunk_files(self.d/'run2', self.sub, rs.target_groups(self.inputs))
        out = self.d/'run2'/'jobs/chunk-01/pred.npz'
        out.parent.mkdir(parents=True)
        rows = [(g, 1, j) for g in self.sub['chunks'][0] for j in range(5)]
        rs.save_pred(out, 'm', 'test', 'T1', [r[0] for r in rows], [1]*len(rows), [r[2] for r in rows],
                     np.zeros((len(rows), 256)))
        for j in jobs2:
            j['argv'] = [a.replace(str(self.run), str(self.d/'run2')) for a in j['argv']]
        rs.JobRunner(ctx2, dict(jobs=jobs2, deadline_epoch=time.time() + 600, workers=2), log2).run()
        self.assertNotIn('chunk:01', self.starts(log2))
        rec = [r for r in log2.records() if r['event'] == 'job-end' and r['job'] == 'chunk:01']
        self.assertTrue(rec[0]['recovered'])

    def test_no_job_starts_after_the_deadline(self):
        jobs = self.jobs()
        plan = dict(jobs=jobs, deadline_epoch=time.time() - 1, workers=2)
        log = rs.Logger(self.run, echo=False)
        rs.JobRunner(self.ctx(jobs), plan, log).run()
        self.assertEqual(self.starts(log), [])
        self.assertEqual(len([r for r in log.records() if r['event'] == 'job-skip-deadline']), 4)


class ScoringTest(unittest.TestCase):
    def test_frozen_readout_matches_recomputation_and_missing_items_are_never_called(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            n = 6
            target = np.zeros((n, 44), bool)
            target[:, T1] = True
            truth = np.full((n, 44), -1, np.int16)
            rng = np.random.default_rng(0)
            truth[:, T1] = rng.integers(0, 256, (n, 5))
            gid = np.array([f'c:{i}' for i in range(n)])
            np.savez_compressed(d/'t.truth.npz', split='test', task='T1', group_id=gid, capture=np.array(['c']*n),
                                target=target, truth=truth, strict=np.ones(n, bool))
            tr = {k: v for k, v in np.load(d/'t.truth.npz').items()}
            items = ev.truth_items(tr)
            keep = items['group'] < 5                     # group 5 has no prediction: abstention
            lp = np.full((len(items['value']), 256), -20.0)
            lp[np.arange(len(lp)), items['value']] = 0.0  # confident and right ...
            lp[0] = 0.0                                   # ... except one uniform item
            rs.save_pred(d/'p.npz', 'm', 'test', 'T1', items['group_id'][keep], items['role'][keep], items['j'][keep],
                         lp[keep])
            thr = {'bytes': {'0.98': 0.9, '0.995': np.inf}, 'bits': {'0.98': 0.9, '0.995': 0.99}}
            tp = rs.write_eval_thresholds(d/'thr.json', thr, 2.0)
            rep = rs.evaluator_call(Path(ev.__file__), d/'t.truth.npz', d/'t.truth.npz', d/'p.npz', tp, d/'m.json')
            it = rs.per_item(ev, d/'p.npz', items)
            s = rs.frozen_readout(rep, it, thr, 2.0, n_groups=n, name='m')
            self.assertEqual(s['missing'], 5)
            self.assertEqual(s['frozen']['0.98']['bytes']['called'], 24)
            self.assertEqual(s['frozen']['0.995']['bytes']['called'], 0)
            row = rs.row_metrics(it, thr, np.ones(len(items['value']), bool), 2.0, items)
            self.assertEqual(row['0.98']['bytes']['called'], 24)
            self.assertEqual(row['0.98']['bytes']['precision'], 1.0)
            self.assertAlmostEqual(row['0.98']['bytes']['cp95_lower'], 0.8575, places=3)

    def test_decision_lines(self):
        c = rs.DEFAULT_CONSTANTS

        def res(top1, bits, bytes_):
            r = {'0.995': {'bits': dict(zip(('called', 'correct', 'precision', 'cp95_lower'), bits)),
                           'bytes': dict(zip(('called', 'correct', 'precision', 'cp95_lower'), bytes_))}, 'top1': top1}
            return {'rows': {'pooled': r, 'acoustic_subsample': r, 'acoustic_completed': r}}
        results = {'params': res(0.47, (10000, 9990, 0.999, 0.9983), (500, 498, 0.996, 0.9856)),
                   'learned-disc': res(0.16, (1000, 985, 0.985, 0.975), (20, 18, 0.9, 0.68)),
                   'rule-prior': res(0.15, (2000, 1985, 0.9925, 0.988), (12, 9, 0.75, 0.43)),
                   'acoustic': res(0.10, (0, 0, None, None), (40, 30, 0.75, 0.59))}
        out = rs.decisions(results, c)
        self.assertEqual(out['params_top1']['verdict'], 'holds')
        self.assertEqual(out['methods']['params']['bits']['verdict'], 'holds')
        self.assertEqual(out['methods']['params']['bytes']['verdict'], 'holds')
        self.assertEqual(out['methods']['learned-disc']['bits']['verdict'], 'retracted')
        self.assertTrue(out['methods']['learned-disc']['bytes']['verdict'].startswith('not evaluable'))
        self.assertEqual(out['methods']['rule-prior']['bits']['verdict'], 'inconclusive')
        self.assertTrue(out['methods']['rule-prior']['bytes']['verdict'].startswith('not a claim'))
        self.assertTrue(out['methods']['acoustic']['bits']['verdict'].startswith('not evaluable'))
        self.assertEqual(out['methods']['acoustic']['bytes']['verdict'], 'not a claim')
        results['params'] = res(0.42, (10000, 9890, 0.989, 0.987), (40, 38, 0.95, 0.83))
        out = rs.decisions(results, c)
        self.assertEqual(out['params_top1']['verdict'], 'weakened')
        self.assertEqual(out['methods']['params']['bits']['verdict'], 'retracted')
        self.assertEqual(out['methods']['params']['bytes']['verdict'], 'retracted')
        results['params'] = res(0.39, (10000, 9950, 0.995, 0.9935), (40, 39, 0.975, 0.87))
        out = rs.decisions(results, c)
        self.assertEqual(out['params_top1']['verdict'], 'retracted')
        self.assertEqual(out['methods']['params']['bytes']['verdict'], 'inconclusive')


class DryRunTest(unittest.TestCase):
    def test_dry_run_names_but_never_touches_sealed_files(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td)/'dry.json'
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = rs.main(['--dry-run', '--out', str(out)])
            doc = json.loads(out.read_text())
        self.assertIn(rc, (0, 3))
        sealed = [r for r in doc['checks']['manifest'] if r['sealed']]
        self.assertEqual(len(sealed), 2)
        self.assertTrue(all(r['status'] == 'deferred to the real run' for r in sealed))
        self.assertEqual(doc['acoustic_subsample']['expected_groups'], 400)
        names = [j['name'] for j in doc['jobs']]
        self.assertEqual(names[:4], ['rule-prior:main', 'rule-prior:wrong-group', 'modeprior', 'params:main'])
        self.assertEqual(sum(n.startswith('acoustic:main:') for n in names), 16)
        self.assertEqual(sum(n.startswith('acoustic:wrong-key:') for n in names), 4)
        prot = {p['path']: p['mode'] for p in doc['protected']}
        self.assertEqual(prot['work/benchmark/tasks/test.T1.truth.npz'], '0o000')
        self.assertEqual(prot['work/benchmark/real'], '0o111')
        self.assertNotIn('work/benchmark/tasks/test.T1.inputs.npz', prot)
        self.assertNotIn('work/benchmark/real/nov25-0448+0457-3205-hik.npz', prot)
        if 'EVALUATOR_SHA256_TBD' in (rs.REPO/rs.AMENDMENT_REL).read_text():
            self.assertFalse(doc['ready'])


if __name__ == '__main__':
    unittest.main()
