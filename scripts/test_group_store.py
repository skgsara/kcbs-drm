"""group_store.GroupStore: the merge rule, order independence, events, transport files, and the repeatable
--transport argument of keyed_listen.py and the scheduler.

The reference is an embedded copy of the merge loop of the old scripts/merge_transports.py (HEAD before
GroupStore existed), run on in-memory sources.
"""
import contextlib
import io
import itertools
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
import group_store  # noqa: E402
from group_store import GroupStore, read_transport_units  # noqa: E402

MERGE_SCRIPT = SCRIPTS/'merge_transports.py'
SCHEDULER_DIR = SCRIPTS.parent/'examples/dec04/scheduler'


def du(v):
    """A 716-byte unit that is identifiable by the value v (0..255)."""
    return bytes([v]) * 716


def old_merge(sources):
    """The merge loop of the old merge_transports.py on in-memory sources.

    sources: list of row lists [(counter, phase, du_bytes), ...]. Returns (merged dict, conflicts set,
    per-source [(units, complete_groups)], merged complete-group count)."""
    units, info, conflicts = {}, [], set()
    for rows in sources:
        mine = {}
        for ci, pi, d in rows:
            mine.setdefault((ci, pi), d)
        for k, d in mine.items():
            if k in units and units[k] != d:
                conflicts.add(k)
            units.setdefault(k, d)
        groups = {}
        for (ci, pi) in mine:
            groups.setdefault(ci, set()).add(pi)
        info.append((len(mine), sum(1 for s in groups.values() if s == {0, 1, 2})))
    for k in conflicts:
        units.pop(k, None)
    groups = {}
    for (ci, pi) in units:
        groups.setdefault(ci, set()).add(pi)
    return units, conflicts, info, sum(1 for s in groups.values() if s == {0, 1, 2})


def random_sources(rng, n_sources=None, counters=6, values=3, max_rows=30):
    """Random sources with dense collisions: same-source repeats (same and different bytes), agreeing and
    disagreeing cross-source copies, empty sources."""
    n_sources = n_sources or rng.choice((1, 2, 3))
    return [[(rng.randrange(counters), rng.randrange(3), du(rng.randrange(values)))
             for _ in range(rng.randrange(max_rows + 1))] for _ in range(n_sources)]


def feed(sources, order=None, store=None):
    """Feed sources into a store. order: a list of (source index, row index) to add, default source by source."""
    store = GroupStore() if store is None else store
    for i in range(len(sources)):
        store.register_source(i)
    if order is None:
        order = [(i, j) for i, rows in enumerate(sources) for j in range(len(rows))]
    for i, j in order:
        c, p, d = sources[i][j]
        store.add(i, c, p, d)
    return store


def interleave(rng, sequences):
    """A random interleaving of the sequences that keeps each sequence's own order."""
    queues = [list(s) for s in sequences if s]
    out = []
    while queues:
        q = rng.choice(queues)
        out.append(q.pop(0))
        queues = [x for x in queues if x]
    return out


def state(store):
    """Everything order independence must preserve."""
    counters, phases, arr = store.arrays()
    return dict(keys=list(zip(counters.tolist(), phases.tolist())), du=arr.tobytes(),
                conflicts=store.conflicts(), complete=store.complete_group_count(),
                complete_groups=store.complete_groups())


class GroupStoreTest(unittest.TestCase):
    def check_matches_old(self, store, sources):
        """The store's merged set, conflicts and counts equal the old algorithm's; returns its per-source info."""
        units, conflicts, info, complete = old_merge(sources)
        counters, phases, arr = store.arrays()
        self.assertEqual(list(zip(counters.tolist(), phases.tolist())), sorted(units))
        for (c, p), row in zip(zip(counters.tolist(), phases.tolist()), arr):
            self.assertEqual(row.tobytes(), units[(c, p)])
        self.assertEqual(store.conflicts(), sorted(conflicts))
        self.assertEqual(store.complete_group_count(), complete)
        self.assertEqual(len(store.complete_groups()), complete)
        self.assertEqual(store.unit_count(), len(units))
        return info

    def test_matches_old_algorithm_on_random_inputs(self):
        rng = random.Random(1)
        for trial in range(400):
            sources = random_sources(rng)
            store = feed(sources)
            info = self.check_matches_old(store, sources)
            for i, (units, groups) in enumerate(info):
                self.assertEqual((store.source_unit_count(i), store.source_complete_group_count(i)), (units, groups))
            rep = store.report()
            self.assertEqual([(x['units'], x['complete_groups']) for x in rep['inputs']], info)

    def test_source_order_independence(self):
        rng = random.Random(2)
        for trial in range(200):
            sources = random_sources(rng, n_sources=rng.choice((2, 3)))
            base = state(feed(sources))
            for perm in itertools.permutations(range(len(sources))):
                shuffled = [sources[i] for i in perm]
                store = feed(shuffled)
                self.assertEqual(state(store), base)
                units, conflicts, info, complete = old_merge(shuffled)      # per-source counts follow the source
                for i in range(len(shuffled)):
                    self.assertEqual((store.source_unit_count(i), store.source_complete_group_count(i)), info[i])

    def test_arrival_interleaving_independence(self):
        rng = random.Random(3)
        for trial in range(300):
            sources = random_sources(rng, n_sources=rng.choice((2, 3)))
            base = state(feed(sources))
            order = interleave(rng, [[(i, j) for j in range(len(rows))] for i, rows in enumerate(sources)])
            store = feed(sources, order)
            self.assertEqual(state(store), base)
            self.check_matches_old(store, sources)

    def test_only_per_key_order_inside_a_source_matters(self):
        """Rows of different keys inside one source may be reordered freely; the copies of one key may not."""
        rng = random.Random(4)
        for trial in range(200):
            sources = random_sources(rng, n_sources=rng.choice((2, 3)))
            base = state(feed(sources))
            order = []
            for i, rows in enumerate(sources):
                by_key = {}
                for j, (c, p, d) in enumerate(rows):
                    by_key.setdefault((c, p), []).append((i, j))
                order.append(interleave(rng, list(by_key.values())))
            store = feed(sources, interleave(rng, order))
            self.assertEqual(state(store), base)

    def test_within_source_later_copy_is_ignored_not_a_conflict(self):
        s = GroupStore()
        self.assertEqual(s.add('a', 5, 0, du(1)), 'new')
        self.assertEqual(s.add('a', 5, 0, du(2)), 'duplicate')       # different bytes, same source: ignored
        self.assertEqual(s.add('a', 5, 0, du(1)), 'duplicate')
        self.assertEqual(s.conflicts(), [])
        self.assertEqual(s.get_unit(5, 0).tobytes(), du(1))          # first copy won
        self.assertEqual(s.add('b', 5, 0, du(1)), 'duplicate')       # agrees with the first copy: no conflict
        self.assertEqual(s.conflicts(), [])
        self.assertEqual(s.stats['agreed'], 1)

    def test_within_source_first_wins_decides_the_conflict(self):
        for first, second, expect in ((1, 2, 'duplicate'), (2, 1, 'conflict')):
            s = GroupStore()
            s.add('a', 5, 0, du(1))
            s.add('b', 5, 0, du(first))
            status = s.add('b', 5, 0, du(second))                     # b's later copy never counts
            self.assertEqual(status, 'duplicate')
            self.assertEqual(s.conflicts(), [] if expect == 'duplicate' else [(5, 0)])

    def test_cross_source_difference_drops_every_copy(self):
        s = GroupStore()
        self.assertEqual(s.add('a', 7, 1, du(1)), 'new')
        self.assertEqual(s.add('b', 7, 1, du(2)), 'conflict')
        self.assertFalse(s.has_unit(7, 1))
        self.assertEqual(s.conflicts(), [(7, 1)])
        self.assertEqual(s.unit_count(), 0)
        self.assertEqual(s.conflict_log, [(7, 1, 'b')])
        # the units still count in each source's own totals
        self.assertEqual((s.source_unit_count('a'), s.source_unit_count('b')), (1, 1))

    def test_late_source_agreeing_with_one_side_stays_dropped(self):
        for late_value in (1, 2, 3):                                  # agrees with a, with b, with neither
            s = GroupStore()
            s.add('a', 9, 2, du(1))
            s.add('b', 9, 2, du(2))
            self.assertEqual(s.add('c', 9, 2, du(late_value)), 'conflict')
            self.assertFalse(s.has_unit(9, 2))
            self.assertEqual(s.conflicts(), [(9, 2)])
            self.assertEqual(s.unit_count(), 0)
            self.assertEqual(s.source_unit_count('c'), 1)
        s = GroupStore()                                              # a, b agree; c differs: still a conflict
        s.add('a', 9, 2, du(1))
        s.add('b', 9, 2, du(1))
        self.assertEqual(s.add('c', 9, 2, du(2)), 'conflict')
        self.assertEqual(s.unit_count(), 0)
        self.assertEqual(s.add('d', 9, 2, du(1)), 'conflict')         # a late source that matches the old copy
        self.assertEqual(s.unit_count(), 0)
        self.assertEqual(s.conflicts(), [(9, 2)])

    def test_status_codes(self):
        s = GroupStore()
        self.assertEqual(s.add('a', 1, 0, du(1)), 'new')
        self.assertEqual(s.add('a', 1, 0, du(1)), 'duplicate')
        self.assertEqual(s.add('b', 1, 0, du(1)), 'duplicate')
        self.assertEqual(s.add('b', 1, 1, du(4)), 'new')
        self.assertEqual(s.add('c', 1, 1, du(5)), 'conflict')
        self.assertEqual(s.stats, dict(new=2, duplicate=2, conflict=1, agreed=1))

    def test_completion_event_once_per_group_and_only_with_three_phases(self):
        seen = []
        s = GroupStore(on_group_complete=lambda c, src: seen.append((c, src)))
        s.add('a', 10, 0, du(1))
        s.add('a', 10, 2, du(3))
        self.assertEqual(s.events, [])
        s.add('a', 10, 2, du(3))                                      # repeats add nothing
        s.add('b', 10, 0, du(1))
        self.assertEqual(s.events, [])
        self.assertFalse(s.is_complete(10))
        s.add('b', 10, 1, du(2))                                      # the third phase, from the other source
        self.assertEqual(s.events, [(10, 'b')])
        self.assertEqual(seen, [(10, 'b')])
        for phase in (0, 1, 2):                                       # nothing re-announces the group
            s.add('b', 10, phase, du(1 + phase))
            s.add('c', 10, phase, du(1 + phase))
        self.assertEqual(s.events, [(10, 'b')])
        self.assertEqual(s.drain_events(), [(10, 'b')])
        self.assertEqual(s.drain_events(), [])
        # a second group, filled out of phase order, and a third that never completes
        s.add('a', 11, 2, du(1))
        s.add('a', 11, 0, du(1))
        s.add('a', 11, 1, du(1))
        s.add('a', 12, 0, du(1))
        s.add('a', 12, 1, du(1))
        self.assertEqual(s.drain_events(), [(11, 'a')])
        self.assertEqual(sorted(c for c, _ in s.events), [10, 11])
        self.assertEqual(s.complete_groups(), [10, 11])

    def test_every_group_announced_exactly_once_on_random_input(self):
        rng = random.Random(5)
        for trial in range(200):
            sources = random_sources(rng, n_sources=rng.choice((2, 3)), values=1)    # no conflicts possible
            store = feed(sources)
            announced = [c for c, _ in store.events]
            self.assertEqual(len(announced), len(set(announced)))
            self.assertEqual(sorted(announced), store.complete_groups())
            self.assertEqual(len(announced), store.complete_group_count())

    def test_a_conflict_before_completion_prevents_the_event(self):
        s = GroupStore()
        s.add('a', 20, 0, du(1))
        s.add('a', 20, 1, du(1))
        s.add('b', 20, 1, du(2))                                      # (20, 1) dropped
        s.add('a', 20, 2, du(1))
        s.add('b', 20, 2, du(1))
        self.assertEqual(s.events, [])
        self.assertEqual(s.complete_group_count(), 0)
        self.assertEqual(s.add('c', 20, 1, du(1)), 'conflict')        # cannot complete it later either
        self.assertEqual(s.events, [])

    def test_events_are_advisory_a_later_conflict_leaves_the_event_but_not_the_state(self):
        s = GroupStore()
        for phase in (0, 1, 2):
            s.add('a', 30, phase, du(phase))
        self.assertEqual(s.events, [(30, 'a')])
        self.assertTrue(s.is_complete(30))
        self.assertEqual(s.complete_group_count(), 1)
        self.assertEqual(s.add('b', 30, 1, du(9)), 'conflict')        # b disagrees about phase 1
        self.assertEqual(s.events, [(30, 'a')])                       # the event is not retracted ...
        self.assertFalse(s.is_complete(30))                           # ... the authoritative state moved on
        self.assertEqual(s.complete_group_count(), 0)
        self.assertEqual(s.complete_groups(), [])
        self.assertEqual(s.arrays()[1].tolist(), [0, 2])
        self.assertEqual(s.add('c', 30, 1, du(1)), 'conflict')        # and it cannot come back
        self.assertEqual(s.complete_group_count(), 0)

    def test_complete_count_matches_arrays_after_random_adds(self):
        rng = random.Random(6)
        for trial in range(200):
            store = feed(random_sources(rng, n_sources=3, counters=4))
            counters, phases, _ = store.arrays()
            groups = {}
            for c, p in zip(counters.tolist(), phases.tolist()):
                groups.setdefault(c, set()).add(p)
            self.assertEqual(store.complete_group_count(), sum(1 for g in groups.values() if g == {0, 1, 2}))

    def test_input_validation(self):
        s = GroupStore()
        for args in ((0, 3, du(1)), (-1, 0, du(1)), (1 << 32, 0, du(1)), (0, 0, b'short'),
                     (0, 0, np.zeros(716, np.int64)), (0, 0, b'x' * 717)):
            with self.assertRaises(ValueError):
                s.add('a', *args)
        self.assertEqual(s.unit_count(), 0)
        self.assertEqual(s.add('a', np.uint32(5), np.uint8(1), np.full(716, 7, np.uint8)), 'new')   # numpy scalars and arrays
        self.assertEqual(s.add('b', 5, 1, bytearray(du(7))), 'duplicate')
        with self.assertRaises(ValueError):
            s.register_source('a')

    def test_get_unit_is_read_only_view_of_the_merged_copy(self):
        s = GroupStore()
        s.add('a', 3, 2, du(8))
        self.assertEqual(s.get_unit(3, 2).tobytes(), du(8))
        self.assertIsNone(s.get_unit(3, 1))
        self.assertFalse(s.get_unit(3, 2).flags.writeable)

    def test_write_transport_round_trip(self):
        rng = random.Random(7)
        sources = random_sources(rng, n_sources=3, counters=8, max_rows=40)
        store = feed(sources)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)/'m'
            rep = store.write_transport(out)
            self.assertEqual(rep, json.loads((out/'merge.json').read_text()))
            self.assertTrue((out/'merge.json').read_text().endswith('}\n'))
            with np.load(out/'data_units.npz') as z:
                self.assertEqual(z.files, ['counters', 'phases', 'du'])
                self.assertEqual((z['counters'].dtype, z['phases'].dtype, z['du'].dtype),
                                 (np.uint32, np.uint8, np.uint8))
                self.assertEqual(z['du'].shape, (store.unit_count(), 716))
                keys = list(zip(z['counters'].tolist(), z['phases'].tolist()))
                self.assertEqual(keys, sorted(keys))
                units = old_merge(sources)[0]
                self.assertEqual(keys, sorted(units))
                for k, row in zip(keys, z['du']):
                    self.assertEqual(row.tobytes(), units[k])
            self.assertEqual(sorted(rep), ['conflicting_units_dropped', 'inputs', 'merged_complete_groups',
                                           'merged_units'])
            self.assertEqual(sorted(rep['inputs'][0]), ['complete_groups', 'sha256', 'transport', 'units'])
            self.assertEqual([x['transport'] for x in rep['inputs']], ['0', '1', '2'])
            self.assertTrue(all(x['sha256'] is None for x in rep['inputs']))      # in-memory sources: no file
            counters, phases, du_ = read_transport_units(out)[:3]                 # and it reads back
            self.assertEqual(list(zip(counters.tolist(), phases.tolist())), keys)
            again = GroupStore.from_transports([out])                             # a merged transport is a valid input
            expect = dict(state(store), conflicts=[])                             # conflicted units are not written
            self.assertEqual(state(again), expect)
            with self.assertRaises(FileExistsError):
                store.write_transport(out)

    def test_write_transport_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            GroupStore().write_transport(Path(tmp)/'e')
            with np.load(Path(tmp)/'e'/'data_units.npz') as z:
                self.assertEqual((z['counters'].shape, z['phases'].shape, z['du'].shape), ((0,), (0,), (0, 716)))
                self.assertEqual(z['du'].dtype, np.uint8)

    def test_from_transports_reads_files_and_records_provenance(self):
        import hashlib
        rng = random.Random(8)
        sources = random_sources(rng, n_sources=3, counters=5, max_rows=25)
        with tempfile.TemporaryDirectory() as tmp:
            dirs = []
            for i, rows in enumerate(sources):
                d = Path(tmp)/f'in{i}'
                d.mkdir()
                np.savez(d/'data_units.npz', counters=np.array([r[0] for r in rows], np.uint32),
                         phases=np.array([r[1] for r in rows], np.uint8),
                         du=np.array([np.frombuffer(r[2], np.uint8) for r in rows], np.uint8).reshape(-1, 716))
                dirs.append(d)
            store = GroupStore.from_transports(dirs)
            self.check_matches_old(store, sources)
            rep = store.report()
            for d, x in zip(dirs, rep['inputs']):
                self.assertEqual(x['transport'], str(d))
                self.assertEqual(x['sha256'], hashlib.sha256((d/'data_units.npz').read_bytes()).hexdigest())
            twice = GroupStore.from_transports([dirs[0], dirs[0]])                # same directory twice: two sources
            self.assertEqual(len(twice.report()['inputs']), 2)
            self.assertEqual(twice.conflicts(), [])
            with self.assertRaises(ValueError):
                store.add_transport(dirs[0], source=0)

    def test_importing_has_no_side_effects(self):
        r = subprocess.run([sys.executable, '-c', 'import sys; sys.path.insert(0, %r); import group_store; '
                            'print(sorted(m for m in sys.modules if m.split(".")[0] in ("scipy","torch","matplotlib")))'
                            % str(SCRIPTS)], capture_output=True, text=True, check=True)
        self.assertEqual((r.stdout, r.stderr), ('[]\n', ''))


class KeyedListenTransportArgTest(unittest.TestCase):
    """keyed_listen.main with the solver and the EVS decoder replaced: only the transport handling is real."""

    @classmethod
    def setUpClass(cls):
        import keyed_listen
        cls.kl = keyed_listen

    def make_transport(self, d, rows):
        d.mkdir(parents=True)
        np.savez(d/'data_units.npz', counters=np.array([r[0] for r in rows], np.uint32),
                 phases=np.array([r[1] for r in rows], np.uint8),
                 du=np.array([np.frombuffer(r[2], np.uint8) for r in rows], np.uint8).reshape(-1, 716))
        return d

    def run_main(self, argv):
        seen = {}

        def fake_solve(counters, du_, model, out, present=None, **kw):
            seen['counters'], seen['present'] = counters.copy(), present.copy()
            n = len(counters)
            np.savez(out, ks=np.zeros((n, 16), np.uint8), accepted=present.all(1))
            return dict(fake=True)

        with mock.patch.object(sys, 'argv', ['keyed_listen.py'] + argv), \
                mock.patch.object(self.kl, 'solve_and_audit', fake_solve), \
                mock.patch.object(self.kl.TextModel, 'load', return_value=object()), \
                mock.patch.object(self.kl, 'decode', return_value=np.zeros(16, np.int16)), \
                contextlib.redirect_stdout(io.StringIO()):
            self.kl.main()
        return seen

    def fixture(self, tmp):
        a = [(10, 0, du(1)), (10, 1, du(2)), (11, 0, du(5)), (12, 0, du(7))]
        b = [(10, 2, du(3)), (11, 0, du(5)), (11, 1, du(6)), (12, 0, du(8)), (13, 0, du(9))]
        c = [(11, 2, du(4)), (14, 1, du(1))]
        return [self.make_transport(Path(tmp)/n, rows) for n, rows in (('a', a), ('b', b), ('c', c))]

    def test_one_transport_is_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b, c = self.fixture(tmp)
            out = Path(tmp)/'out'
            seen = self.run_main(['--transport', str(a), str(out)])
            self.assertEqual(sorted(p.name for p in out.iterdir()), ['keyed.192', 'keys.npz', 'report.json'])   # no merged-transport
            rep = json.loads((out/'report.json').read_text())
            self.assertEqual(rep['transport'], str(a))
            self.assertNotIn('merge', rep)
            self.assertEqual(seen['counters'].tolist(), [10, 11, 12])
            self.assertEqual(seen['present'].tolist(), [[True, True, False], [True, False, False], [True, False, False]])

    def test_two_transports_merge_into_out_merged_transport(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b, c = self.fixture(tmp)
            out = Path(tmp)/'out'
            seen = self.run_main(['--transport', str(a), '--transport', str(b), str(out)])
            merged = out/'merged-transport'
            self.assertEqual(sorted(p.name for p in merged.iterdir()), ['data_units.npz', 'merge.json'])
            rep = json.loads((out/'report.json').read_text())
            self.assertEqual(rep['transport'], str(merged.resolve()))
            self.assertEqual(rep['merge'], json.loads((merged/'merge.json').read_text()))
            self.assertEqual(rep['merge']['conflicting_units_dropped'], 1)         # (12, 0) differs between a and b
            self.assertEqual(rep['merge']['merged_units'], 6)
            self.assertEqual(rep['merge']['merged_complete_groups'], 1)            # 10; group 11 lacks phase 2 without c
            self.assertEqual([x['transport'] for x in rep['merge']['inputs']], [str(a), str(b)])
            self.assertEqual(seen['counters'].tolist(), [10, 11, 13])              # 12 had only the conflicted unit
            self.assertEqual(seen['present'].tolist(), [[True, True, True], [True, True, False], [True, False, False]])
            self.assertEqual(rep['complete_groups'], 1)
            # the merged directory is exactly what merge_transports.py makes of the same inputs
            off = Path(tmp)/'offline'
            subprocess.run([sys.executable, str(MERGE_SCRIPT), str(off), str(a), str(b)], check=True,
                           capture_output=True)
            self.assertEqual((off/'merge.json').read_bytes(), (merged/'merge.json').read_bytes())
            self.assertEqual((off/'data_units.npz').read_bytes(), (merged/'data_units.npz').read_bytes())

    def test_three_transports_and_order_independence(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b, c = self.fixture(tmp)
            seen = []
            for i, order in enumerate(((a, b, c), (c, b, a), (b, c, a))):
                out = Path(tmp)/f'out{i}'
                argv = [x for t in order for x in ('--transport', str(t))] + [str(out)]
                seen.append(self.run_main(argv))
                rep = json.loads((out/'report.json').read_text())
                self.assertEqual(rep['merge']['merged_complete_groups'], 2)         # 10, and 11 once c supplies phase 2
                self.assertEqual(rep['complete_groups'], 2)
            self.assertEqual(seen[0]['counters'].tolist(), [10, 11, 13, 14])
            for s in seen[1:]:
                self.assertEqual(s['counters'].tolist(), seen[0]['counters'].tolist())
                self.assertEqual(s['present'].tolist(), seen[0]['present'].tolist())

    def test_same_directory_twice_is_refused_before_anything_is_created(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b, c = self.fixture(tmp)
            out = Path(tmp)/'out'
            with self.assertRaises(SystemExit) as cm, contextlib.redirect_stderr(io.StringIO()):
                self.run_main(['--transport', str(a), '--transport', str(a/'..'/'a'), str(out)])
            self.assertEqual(cm.exception.code, 2)
            self.assertFalse(out.exists())

    def test_recording_mode_still_runs_the_receiver_and_transport_ignores_a_recording(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b, c = self.fixture(tmp)

            def fake_receiver(cmd, check):               # stands in for receive_drm_iq.py: leaves a transport
                rx = Path(cmd[4])/'transport'
                rx.mkdir(parents=True)
                (rx/'data_units.npz').write_bytes((a/'data_units.npz').read_bytes())
                return mock.Mock(returncode=0)

            out = Path(tmp)/'rec'
            with mock.patch.object(self.kl.subprocess, 'run', side_effect=fake_receiver) as run:
                self.run_main([str(Path(tmp)/'in.wav'), str(out)])
            cmd = run.call_args[0][0]
            self.assertEqual([Path(cmd[1]).name, cmd[2], cmd[3]], ['receive_drm_iq.py', str(Path(tmp)/'in.wav'), str(out/'rx')])
            rep = json.loads((out/'report.json').read_text())
            self.assertEqual(rep['transport'], str(out/'rx'/'transport'))
            self.assertNotIn('merge', rep)
            out2 = Path(tmp)/'ignored'                   # a recording next to --transport is ignored, as before
            with mock.patch.object(self.kl.subprocess, 'run') as run:
                self.run_main([str(Path(tmp)/'in.wav'), '--transport', str(a), '--transport', str(b), str(out2)])
            run.assert_not_called()
            self.assertTrue((out2/'merged-transport'/'merge.json').exists())

    def test_existing_output_directory_is_still_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b, c = self.fixture(tmp)
            out = Path(tmp)/'out'
            out.mkdir()
            with self.assertRaises(FileExistsError):
                self.run_main(['--transport', str(a), '--transport', str(b), str(out)])


class SchedulerTransportArgTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(SCHEDULER_DIR))
        try:
            import scheduler
        except ImportError as e:
            raise unittest.SkipTest(f'scheduler not importable: {e}')
        cls.sch = scheduler

    def capture_args(self, argv):
        seen = {}

        def stop(a, out):
            seen['a'] = a
            raise RuntimeError('stop after parsing')

        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(self.sch, 'keyed_from_input', stop), \
                self.assertRaises(RuntimeError):
            self.sch.main([str(Path(tmp)/'o')] + argv)
        return seen['a']

    def test_transport_is_repeatable_and_one_value_stays_a_list_of_one(self):
        a = self.capture_args(['--gate', 'none', '--role1-gain', 'off', '--transport', 'X', '--transport', 'Y'])
        self.assertEqual(a.transport, ['X', 'Y'])
        a = self.capture_args(['--gate', 'none', '--role1-gain', 'off', '--transport', 'X'])
        self.assertEqual(a.transport, ['X'])

    def test_transport_still_excludes_keyed(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stderr(io.StringIO()), \
                self.assertRaises(SystemExit) as cm:
            self.sch.main([str(Path(tmp)/'o'), '--keyed', 'K', '--transport', 'X', '--transport', 'Y'])
        self.assertEqual(cm.exception.code, 2)

    def test_keyed_listen_command(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)/'o'
            out.mkdir()
            ns = lambda *t: mock.Mock(keyed=None, transport=list(t), recording=None, sample_rate=None, offset_hz=None)
            with mock.patch.object(self.sch.subprocess, 'run') as run:
                self.sch.keyed_from_input(ns('rx1/transport'), out)
                one = run.call_args[0][0]
                self.sch.keyed_from_input(ns('rx1/transport', 'rx2/transport'), out)
                two = run.call_args[0][0]
            kl = str(self.sch.ROOT/'scripts/keyed_listen.py')
            self.assertEqual(one, [sys.executable, kl, '--transport', str(Path('rx1/transport').resolve()),
                                   str(out/'keyed')])
            self.assertEqual(two, [sys.executable, kl, '--transport', str(Path('rx1/transport').resolve()),
                                   '--transport', str(Path('rx2/transport').resolve()), str(out/'keyed')])


if __name__ == '__main__':
    unittest.main()
