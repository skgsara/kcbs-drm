"""Unit tests for the sealed TEST driver (scripts/run_sealed_test.py) on tiny synthetic data.

No test opens, lists or stats a sealed benchmark file: the dry-run test runs under the driver's own
sealed-path guard, and every other test builds its inputs in a temporary directory."""
import contextlib
import io
import json
import os
from pathlib import Path
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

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
        self.assertEqual(prot['work/benchmark/synthetic/syn-test.npz'], '0o000')
        self.assertEqual(prot['work/carousel-port'], '0o000')
        self.assertEqual(prot['.claude/worktrees'], '0o000')
        self.assertNotIn('work/carousel-port/quarantine', prot)
        reh = [j['name'] for j in doc['rehearsal']['jobs']]
        self.assertEqual(reh, ['rehearsal:rule-prior:main', 'rehearsal:modeprior', 'rehearsal:params:main',
                               'rehearsal:learned-disc:main', 'rehearsal:acoustic:main:01'])
        self.assertEqual(doc['checks']['sealed_stage'], 'deferred (sealed files are not opened in this mode)')
        if 'EVALUATOR_SHA256_TBD' in (rs.REPO/rs.AMENDMENT_REL).read_text():
            self.assertFalse(doc['ready'])


class LeakageClaimTest(unittest.TestCase):
    def test_a_flagged_method_claims_are_not_established_and_retractions_stand(self):
        c = rs.DEFAULT_CONSTANTS

        def res(top1, bits, bytes_):
            r = {'0.995': {'bits': dict(zip(('called', 'correct', 'precision', 'cp95_lower'), bits)),
                           'bytes': dict(zip(('called', 'correct', 'precision', 'cp95_lower'), bytes_))}, 'top1': top1,
                 'top1_on_provided': top1}
            return {'rows': {'pooled': r, 'acoustic_completed': r}}
        results = {'params': res(0.47, (10000, 9990, 0.999, 0.9983), (500, 498, 0.996, 0.9856)),
                   'rule-prior': res(0.15, (2000, 1900, 0.95, 0.94), (12, 9, 0.75, 0.43)),
                   'wg:params': res(0.08, (1, 1, 1.0, 0.1), (1, 1, 1.0, 0.1)),      # wrong-group control above 0.05
                   'wg:rule-prior': res(0.20, (1, 1, 1.0, 0.1), (1, 1, 1.0, 0.1)),
                   'derange:params': res(0.003, (1, 1, 1.0, 0.1), (1, 1, 1.0, 0.1))}
        out = rs.decisions(results, c)
        self.assertTrue(out['leakage']['params']['leakage_suspect'])
        self.assertEqual(out['methods']['params']['bits']['verdict'], 'holds')       # the decision line itself
        self.assertEqual(out['methods']['params']['bits']['claim'], rs.CLAIM_UNDER_LEAKAGE)
        self.assertEqual(out['methods']['params']['bytes']['claim'], rs.CLAIM_UNDER_LEAKAGE)
        self.assertEqual(out['params_top1']['claim'], rs.CLAIM_UNDER_LEAKAGE)
        self.assertEqual(out['methods']['rule-prior']['bits']['claim'], 'retracted')  # a retraction stands
        del results['wg:params']
        out = rs.decisions(results, c)
        self.assertFalse(out['leakage']['params']['leakage_suspect'])
        self.assertEqual(out['methods']['params']['bits']['claim'], 'holds')
        self.assertEqual(out['params_top1']['claim'], 'holds')


def plan_of(names):
    return dict(jobs=[dict(name=n) for n in names])


class PreTruthGateTest(unittest.TestCase):
    NAMES = ['rule-prior:main', 'modeprior', 'params:main', 'learned-disc:main', 'acoustic:main:01', 'params:wrong-group']

    def rec(self, job, status=None, event='job-end'):
        r = dict(event=event, job=job)
        if status:
            r['status'] = status
        return r

    def test_all_complete_passes(self):
        recs = [self.rec(n, 'complete') for n in self.NAMES]
        g = rs.pre_truth_gate(plan_of(self.NAMES), recs)
        self.assertTrue(g['ok'], g)
        self.assertEqual(g['reported_failed_or_missing'], [])

    def test_primary_must_be_complete(self):
        for st in ('failed', 'invalid-output'):
            recs = [self.rec(n, 'complete') for n in self.NAMES if n != 'params:main']
            recs += [self.rec('params:main', st), self.rec('params:main', st)]       # even after a second attempt
            self.assertFalse(rs.pre_truth_gate(plan_of(self.NAMES), recs)['ok'])
        recs = [self.rec(n, 'complete') for n in self.NAMES if n != 'params:main']
        recs.append(self.rec('params:main', event='job-skip-deadline'))
        g = rs.pre_truth_gate(plan_of(self.NAMES), recs)
        self.assertFalse(g['ok'])
        self.assertIn('primary', g['problems'][0])
        self.assertFalse(rs.pre_truth_gate(plan_of(['rule-prior:main']), [self.rec('rule-prior:main', 'complete')])['ok'])
        self.assertTrue(rs.pre_truth_gate(plan_of(['rule-prior:main']), [self.rec('rule-prior:main', 'complete')],
                                          require_primary=False)['ok'])

    def test_first_failure_stops_second_failure_or_deadline_is_reported(self):
        base = [self.rec(n, 'complete') for n in self.NAMES if n != 'learned-disc:main']
        g = rs.pre_truth_gate(plan_of(self.NAMES), base + [self.rec('learned-disc:main', 'failed')])
        self.assertFalse(g['ok'])
        g = rs.pre_truth_gate(plan_of(self.NAMES), base + [self.rec('learned-disc:main', 'failed'),
                                                           self.rec('learned-disc:main', 'killed'),
                                                           self.rec('learned-disc:main', 'invalid-output')])
        self.assertTrue(g['ok'], g)                       # a killed attempt is not a failure; two failures are
        self.assertEqual(g['reported_failed_or_missing'], ['learned-disc:main'])
        g = rs.pre_truth_gate(plan_of(self.NAMES), base + [self.rec('learned-disc:main', 'failed'),
                                                           self.rec('learned-disc:main', 'failed')])
        self.assertTrue(g['ok'])
        g = rs.pre_truth_gate(plan_of(self.NAMES), base + [self.rec('learned-disc:main', event='job-skip-deadline')])
        self.assertTrue(g['ok'])
        g = rs.pre_truth_gate(plan_of(self.NAMES), base + [self.rec('learned-disc:main', 'killed')])
        self.assertFalse(g['ok'])
        g = rs.pre_truth_gate(plan_of(self.NAMES), base)                # never ran
        self.assertFalse(g['ok'])
        g = rs.pre_truth_gate(plan_of(self.NAMES), base + [self.rec('learned-disc:main', 'failed'),
                                                           self.rec('learned-disc:main', 'complete', event='job-end')])
        self.assertTrue(g['ok'])
        self.assertEqual(g['reported_failed_or_missing'], [])


SIGTERM_IGNORING_CHILD = r'''
import signal, sys, time
signal.signal(signal.SIGTERM, signal.SIG_IGN)
open(sys.argv[1], 'w').write('up')
time.sleep(float(sys.argv[3]))
try:
    open(sys.argv[2], 'rb').read()
    open(sys.argv[1], 'w').write('READ-PROTECTED-AFTER-RESTORE')
except Exception as e:
    open(sys.argv[1], 'w').write('denied ' + repr(e))
'''


@unittest.skipUnless(sys.platform.startswith('linux'), 'needs /proc and process groups')
class SignalCleanupTest(unittest.TestCase):
    def test_second_signal_during_cleanup_kills_children_before_restore(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            (d/'prot').mkdir()
            secret = d/'prot'/'truth.bin'
            secret.write_bytes(b'truth')
            os.chmod(secret, 0o644)
            status = d/'child.status'
            job = dict(name='j1', argv=[sys.executable, '-c', SIGTERM_IGNORING_CHILD, str(status), str(secret), '4'],
                       out='jobs/j1/pred.npz', dir='jobs/j1', expect='all')
            plan = dict(jobs=[job], deadline_epoch=time.time() + 600, workers=1)
            run = d/'run'
            log = rs.Logger(run, echo=False)
            ctx = dict(run_dir=run, root=d, nice=0, emp=None, expect={'j1': {}}, split_name='x', task='T1', poll=0.05,
                       kill_grace=1.5, protected=[(secret, 0o000, 'truth file', True)],
                       canary_fail=[(str(secret), 'file')], canary_read=[])

            def signals():
                t_end = time.time() + 20
                while not status.exists() and time.time() < t_end:
                    time.sleep(0.05)
                time.sleep(0.2)
                os.kill(os.getpid(), signal.SIGINT)
                time.sleep(0.5)                        # inside the SIGTERM grace period of the cleanup
                os.kill(os.getpid(), signal.SIGINT)
                time.sleep(0.3)
                os.kill(os.getpid(), signal.SIGTERM)
            th = threading.Thread(target=signals, daemon=True)
            th.start()
            with self.assertRaises(KeyboardInterrupt):
                rs.method_phase(ctx, plan, log)
            th.join(5)
            pids = rs.ledger_job_leaders(log.records())
            self.assertEqual(len(pids), 1)
            self.assertEqual(rs.live_group_members(pids), [])      # the child is gone ...
            self.assertEqual(stat.S_IMODE(os.stat(secret).st_mode), 0o644)
            time.sleep(4.5)
            self.assertEqual(status.read_text(), 'up')             # ... and never ran after the restore
            ev = [r['event'] for r in log.records()]
            self.assertLess(ev.index('jobs-stopped'), ev.index('restore'))
            stopped = [r for r in log.records() if r['event'] == 'jobs-stopped'][0]
            self.assertEqual(stopped['alive'], [])
            sig = [r for r in log.records() if r['event'] == 'signals-during-method-phase'][0]
            self.assertEqual(len(sig['signals']), 3)
            self.assertTrue(rs.load_json(run/'protect.journal.json')['restored'])

    def test_restore_and_resume_refuse_while_a_job_process_is_alive(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            secret = d/'secret.bin'
            secret.write_bytes(b'x')
            os.chmod(secret, 0o640)
            run = d/'run'
            log = rs.Logger(run, echo=False)
            rs.protect([(secret, 0o000, 'truth file', True)], run/'protect.journal.json', log)
            p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'], start_new_session=True)
            try:
                log.event('job-start', job='params:main', pid=p.pid, pgid=p.pid, argv=['x'])
                err = io.StringIO()
                with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
                    rc = rs.main(['--restore-permissions', str(run)])
                self.assertEqual(rc, 3)
                self.assertIn('still alive', err.getvalue())
                self.assertEqual(stat.S_IMODE(os.stat(secret).st_mode), 0o000)
                with self.assertRaises(rs.Refused):
                    rs.refuse_if_processes_alive(run, '--resume')
            finally:
                p.kill()
                p.wait()
            with contextlib.redirect_stdout(io.StringIO()):
                rc = rs.main(['--restore-permissions', str(run)])
            self.assertEqual(rc, 0)
            self.assertEqual(stat.S_IMODE(os.stat(secret).st_mode), 0o640)

    def test_run_lock_is_exclusive(self):
        with tempfile.TemporaryDirectory() as td:
            with rs.run_lock(td):
                with self.assertRaises(rs.Refused):
                    with rs.run_lock(td):
                        pass
            with rs.run_lock(td):
                pass


class PreflightStagesTest(unittest.TestCase):
    def test_stage_one_blockers_mean_no_sealed_file_is_opened(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            split = rs.load_json(rs.REPO/rs.DEFAULT_CONSTANTS['split_json']['path'])
            for rel in [rs.DEFAULT_CONSTANTS['registration']['path'], rs.DEFAULT_CONSTANTS['split_json']['path']] + \
                    list(rs.FREEZE_FILES.values()):
                (root/rel).parent.mkdir(parents=True, exist_ok=True)
                (root/rel).write_bytes((rs.REPO/rel).read_bytes())
            for k in ('inputs', 'truth'):                     # stand-ins at the sealed paths: touching them raises
                p = root/rs.DEFAULT_CONSTANTS[k]
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(b'stand-in')
            c = json.loads(json.dumps(rs.DEFAULT_CONSTANTS))
            c['evaluator']['sha256'] = 'a'*64
            ctx = dict(mode='run', repo=rs.REPO, root=root, constants=c, constants_diffs=[], split=split,
                       amendment_sha256='0'*64, evaluator=root/'scripts/eval_mask_predictions.py')
            with rs.sealed_guard(root, split):
                checks, blockers = rs.preflight(ctx, open_sealed=True)
            self.assertTrue(blockers)
            sealed = [r for r in checks['manifest'] if r['sealed']]
            self.assertEqual(len(sealed), 2)
            self.assertTrue(all(r['status'] == 'not opened (stage-1 blockers)' for r in sealed), sealed)
            self.assertIn('stage 2 not run', checks['sealed_stage'])

    def test_stage_two_hashes_the_sealed_files_after_a_clean_stage_one(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root/'reg.json').write_text('{}')
            (root/'plain.bin').write_bytes(b'plain')
            (root/'sealed.bin').write_bytes(b'sealed')
            rows = [dict(path='plain.bin', sha256=rs.sha256_bytes(b'plain'), source='t', sealed=False, required=True),
                    dict(path='sealed.bin', sha256=rs.sha256_bytes(b'sealed'), source='t', sealed=True, required=True)]
            c = json.loads(json.dumps(rs.DEFAULT_CONSTANTS))
            c['registration']['path'] = 'reg.json'
            calls = []
            real_verify = rs.verify_manifest

            def spy(root_, rows_, open_sealed):
                calls.append((open_sealed, [r['path'] for r in rows_]))
                return real_verify(root_, rows_, open_sealed)
            ctx = dict(mode='self-test', repo=rs.REPO, root=root, constants=c, constants_diffs=[], split={},
                       evaluator=Path(ev.__file__))
            with mock.patch.object(rs, 'FREEZE_FILES', {}), \
                    mock.patch.object(rs, 'build_manifest', lambda *a: (rows, [])), \
                    mock.patch.object(rs, 'find_blob', lambda *a: (Path(ev.__file__).read_bytes(), 'HEAD')), \
                    mock.patch.object(rs, 'verify_manifest', spy):
                checks, blockers = rs.preflight(ctx, open_sealed=True)
            self.assertEqual(blockers, [])
            self.assertEqual(calls, [(False, ['plain.bin', 'sealed.bin']), (True, ['sealed.bin'])])
            self.assertEqual([r['status'] for r in checks['manifest']], ['ok', 'ok'])
            (root/'sealed.bin').write_bytes(b'changed')
            with mock.patch.object(rs, 'FREEZE_FILES', {}), \
                    mock.patch.object(rs, 'build_manifest', lambda *a: (rows, [])), \
                    mock.patch.object(rs, 'find_blob', lambda *a: (Path(ev.__file__).read_bytes(), 'HEAD')):
                checks, blockers = rs.preflight(ctx, open_sealed=True)
            self.assertEqual(len(blockers), 1)
            self.assertIn('sealed.bin: mismatch', blockers[0])


def pinned_evaluator_bytes():
    """The evaluator the amendment pins (from git history) when its hash is filled in, else the local one."""
    sha = rs.parse_constants((rs.REPO/rs.AMENDMENT_REL).read_text(encoding='utf-8'))['evaluator']['sha256']
    if rs.HEX64.match(sha):
        data, _ = rs.find_blob(rs.REPO, rs.DEFAULT_CONSTANTS['evaluator']['path'], sha)
        if data is not None:
            return data, sha
    data = Path(ev.__file__).read_bytes()
    return data, rs.sha256_bytes(data)


class SealedSplitModePriorTest(unittest.TestCase):
    """The scorer's ModePrior equivalence call on a split='test' fixture, with the pinned (patched) evaluator,
    which refuses a sealed split without frozen thresholds."""

    def test_equivalence_runs_on_a_sealed_split(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            data, sha = pinned_evaluator_bytes()
            evp = root/'scripts'/'eval_mask_predictions.py'
            evp.parent.mkdir(parents=True)
            evp.write_bytes(data)
            sj = root/'examples/nov28/blind-mask-benchmark/split.json'
            sj.parent.mkdir(parents=True)
            sj.write_text(json.dumps({'splits': {'dev': {'captures': [{'id': 'devcap', 'output': {'path': 'work/dev.npz'}}]}}}))
            rng = np.random.default_rng(1)
            G = 12
            (root/'work').mkdir()
            mask = rng.integers(0, 256, (G, 44)).astype(np.int16)
            np.savez_compressed(root/'work/dev.npz', capture='devcap', frames=rng.integers(0, 256, (G, 60, 33)).astype(np.uint8),
                                present=np.ones((G, 60), bool), mask_label=mask, labelled=np.ones(G, bool))
            n = 5
            ip, tp = root/'test.T1.inputs.npz', root/'test.T1.truth.npz'
            make_inputs(ip, list(range(n)), split='test', captures=['testcap']*n)
            frames = rng.integers(0, 256, (n, 60, 33)).astype(np.uint8)
            d = dict(np.load(ip))
            d['frames'] = frames
            np.savez_compressed(ip, **d)
            truth = np.full((n, 44), -1, np.int16)
            truth[:, T1] = rng.integers(0, 256, (n, 5))
            np.savez_compressed(tp, split='test', task='T1', group_id=d['group_id'], capture=d['capture'],
                                target=d['target'], truth=truth, strict=np.ones(n, bool))
            mp = root/'mp.npz'
            with contextlib.redirect_stdout(io.StringIO()):
                rs.internal_modeprior(ip, evp, mp)
            thr = rs.write_eval_thresholds(root/'thr.json', {'bytes': {'0.98': np.inf, '0.995': np.inf},
                                                              'bits': {'0.98': 0.99, '0.995': 0.999}}, 2.0)
            eq = rs.modeprior_equivalence(evp, tp, ip, mp, thr, root/'eq')
            self.assertTrue(eq['checked'], eq)
            self.assertTrue(eq['equivalent'], eq)
            self.assertEqual(eq['max_abs_logp_diff'], 0.0)
            if b'SEALED_SPLITS' in data:                  # the patched evaluator: the old call is refused
                r = subprocess.run([sys.executable, str(evp), '--truth', str(tp), '--inputs', str(ip),
                                    '--write-baseline-predictions', str(root/'old'), '--out', str(root/'old.json')],
                                   capture_output=True, text=True)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn('sealed', r.stderr)


class VerifiedPredictionsTest(unittest.TestCase):
    def test_a_changed_prediction_file_is_refused(self):
        with tempfile.TemporaryDirectory() as td:
            run = Path(td)
            (run/'predictions').mkdir()
            f = run/'predictions'/'params.npz'
            f.write_bytes(b'pred')
            doc = dict(predictions={'params': dict(path='predictions/params.npz', sha256=rs.sha256_bytes(b'pred')),
                                    'acoustic': dict(path=None, sha256=None)})
            rs.write_json(run/'predictions.json', doc)
            msha = rs.sha256_file(run/'predictions.json')
            (run/'predictions.sha256').write_text(f'{msha}  predictions.json\n')
            rs.Logger(run, echo=False).event('predictions-hashed', sha256=msha)
            got, sha = rs.verified_predictions(run)
            self.assertEqual(sha, msha)
            f.write_bytes(b'changed')
            with self.assertRaises(rs.Refused):
                rs.verified_predictions(run)
            f.write_bytes(b'pred')
            rs.write_json(run/'predictions.json', dict(doc, extra=1))
            with self.assertRaises(rs.Refused):
                rs.verified_predictions(run)


if __name__ == '__main__':
    unittest.main()
