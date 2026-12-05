"""group_store.GroupStore: the merge rule, order independence, events, thread safety, transport files, and the
repeatable --transport argument of keyed_listen.py and the scheduler.

The reference is an embedded copy of the merge loop of the old scripts/merge_transports.py (HEAD before
GroupStore existed), run on in-memory sources.
"""
import contextlib
import copy
import hashlib
import io
import itertools
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

import numpy as np

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
import group_store  # noqa: E402
from group_store import GroupStore, read_transport_units  # noqa: E402

MERGE_SCRIPT = SCRIPTS/'merge_transports.py'
SCHEDULER_DIR = SCRIPTS.parent/'examples/dec04/scheduler'


PHASES_ = group_store.PHASES


def du(v):
    """A 716-byte unit that is identifiable by the value v (0..255)."""
    return bytes([v]) * 716


@contextlib.contextmanager
def chdir(path):
    old = os.getcwd()
    os.chdir(path)
    try:
        yield
    finally:
        os.chdir(old)


def save_transport(d, rows):
    """A transport directory (data_units.npz) holding rows [(counter, phase, du_bytes), ...] in that order."""
    d.mkdir(parents=True)
    np.savez(d/'data_units.npz', counters=np.array([r[0] for r in rows], np.uint32),
             phases=np.array([r[1] for r in rows], np.uint8),
             du=np.array([np.frombuffer(r[2], np.uint8) for r in rows], np.uint8).reshape(-1, 716))
    return d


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

    # ---------------------------------------------------------------- review items: byte comparison

    def test_a_conflict_that_differs_in_one_byte_only(self):
        """The cross-source comparison looks at every byte: first, middle and last each decide alone."""
        for pos in (0, 357, 358, 714, 715):
            other = bytearray(du(1))
            other[pos] ^= 0x01
            s = GroupStore()
            self.assertEqual(s.add('a', 5, 0, du(1)), 'new')
            self.assertEqual(s.add('b', 5, 0, bytes(other)), 'conflict', pos)
            self.assertFalse(s.has_unit(5, 0), pos)
            self.assertEqual(s.conflicts(), [(5, 0)], pos)
            s = GroupStore()                                          # and the same bytes are never a conflict
            s.add('a', 5, 0, du(1))
            self.assertEqual(s.add('b', 5, 0, du(1)), 'duplicate')

    def test_a_late_conflict_that_differs_in_the_last_byte_only(self):
        s = GroupStore()
        for src in 'ab':
            for phase in PHASES_:
                s.add(src, 6, phase, du(phase + 1))
        last = bytearray(du(3))
        last[-1] ^= 0x80
        self.assertEqual(s.add('c', 6, 2, bytes(last)), 'conflict')
        self.assertEqual(s.conflicts(), [(6, 2)])
        self.assertEqual(s.complete_groups(), [])

    # ---------------------------------------------------------------- review items: callbacks

    def test_callback_sees_the_store_already_updated(self):
        seen = []

        def cb(c, src):
            seen.append(dict(src=src, complete=s.is_complete(c), count=s.complete_group_count(),
                             groups=s.complete_groups(), events=s.events, units=[s.has_unit(c, p) for p in PHASES_],
                             unit_count=s.unit_count(), arrays=len(s.arrays()[0]), merged=s.report()['merged_complete_groups']))

        s = GroupStore(on_group_complete=cb)
        for phase in (2, 0, 1):
            s.add('a', 40, phase, du(phase))
        for phase in PHASES_:
            s.add('a', 41, phase, du(phase))
        for phase in PHASES_:                                         # group 42: two sources, the last phase from b
            s.add('a' if phase < 2 else 'b', 42, phase, du(phase))
        self.assertEqual([x['src'] for x in seen], ['a', 'a', 'b'])
        for k, x in enumerate(seen, 1):                               # inside the k-th callback
            self.assertTrue(x['complete'], k)
            self.assertEqual((x['count'], x['merged']), (k, k))
            self.assertEqual(x['groups'], [40 + i for i in range(k)])
            self.assertEqual(x['events'], [(40 + i, ['a', 'a', 'b'][i]) for i in range(k)])    # already recorded
            self.assertEqual(x['units'], [True] * 3)
            self.assertEqual((x['unit_count'], x['arrays']), (3 * k, 3 * k))

    def test_a_raising_callback_leaves_the_store_consistent(self):
        calls = []

        def boom(c, src):
            calls.append((c, src))
            raise RuntimeError('boom')

        s = GroupStore(on_group_complete=boom)
        s.add('a', 1, 0, du(1))
        s.add('a', 1, 1, du(1))
        with self.assertRaises(RuntimeError):
            s.add('a', 1, 2, du(1))
        self.assertTrue(s.is_complete(1))                             # the unit is in, the event is recorded
        self.assertEqual((s.complete_group_count(), s.events, s.stats['new']), (1, [(1, 'a')], 3))
        self.assertEqual(s.add('a', 1, 2, du(1)), 'duplicate')       # a retry is a duplicate and calls nothing
        self.assertEqual(calls, [(1, 'a')])
        s = GroupStore(on_group_complete=boom)                        # add_many stops at the raising row
        with self.assertRaises(RuntimeError):
            s.add_many('a', [5, 5, 5, 6], [0, 1, 2, 0], [du(1)] * 4)
        self.assertEqual((s.unit_count(), s.has_unit(6, 0)), (3, False))
        got = []                                                      # the lock was released: another thread can use the store
        t = threading.Thread(target=lambda: got.append(s.add('b', 6, 0, du(1))), daemon=True)
        t.start()
        t.join(5)
        self.assertEqual(got, ['new'])

    # ---------------------------------------------------------------- review items: aliasing

    def test_inputs_are_copied_not_aliased(self):
        s = GroupStore()
        ba = bytearray(du(1))
        arr = np.full(716, 2, np.uint8)
        backing = bytearray(du(3))
        mv = memoryview(backing)
        mat = np.full((2, 716), 5, np.uint8)
        strided = np.full((716, 2), 6, np.uint8)
        for phase, unit in ((0, ba), (1, arr), (2, mv)):
            s.add('a', 1, phase, unit)
        s.add('a', 2, 0, mat[0])                                      # a row view of a bigger array
        s.add('a', 2, 1, strided[:, 0])                               # a non-contiguous view
        ba[:] = du(9)                                                 # the caller reuses its buffers
        arr[:] = 9
        backing[:] = du(9)
        mat[:] = 9
        strided[:] = 9
        expect = {(1, 0): du(1), (1, 1): du(2), (1, 2): du(3), (2, 0): du(5), (2, 1): du(6)}
        for (c, p), v in expect.items():
            self.assertEqual(s.get_unit(c, p).tobytes(), v, (c, p))
            self.assertEqual(s.add('b', c, p, v), 'duplicate', (c, p))      # a second copy of the original agrees
        counters, phases, rows = s.arrays()
        self.assertEqual([r.tobytes() for r in rows], [expect[k] for k in sorted(expect)])
        self.assertEqual(s.conflicts(), [])

    def test_outputs_are_copies_not_the_internal_state(self):
        s = GroupStore()
        for src in 'ab':
            for c in (50, 51):
                for phase in PHASES_:
                    s.add(src, c, phase, du(c - 49 + phase))
        s.add('c', 51, 1, du(99))                                     # a conflict, so conflicts() is not empty
        before = copy.deepcopy((state(s), s.events, s.conflicts(), s.complete_groups(), s.sources, s.report()))
        counters, phases, rows = s.arrays()
        self.assertTrue(all(a.flags.writeable for a in (counters, phases, rows)))
        counters[:] = 0
        phases[:] = 7
        rows[:] = 0
        ev = s.events
        ev.append(('x', 'y'))
        ev.clear()
        d = s.drain_events()
        d.append(('x', 'y'))
        s.conflicts().append((0, 0))
        s.complete_groups().append(0)
        s.sources.append('z')
        rep = s.report()
        rep['inputs'].append({})
        rep['inputs'][0]['units'] = -1
        rep['merged_units'] = -1
        after = (state(s), s.events, s.conflicts(), s.complete_groups(), s.sources, s.report())
        self.assertEqual(after, before)

    def test_array_inputs_are_checked_by_dtype_not_only_by_length(self):
        """These all have 716 bytes, so only the dtype check can refuse them (np.int64 x 716 is too long anyway)."""
        s = GroupStore()
        for bad in (np.zeros(358, np.uint16), np.zeros(716, np.int8), np.zeros(179, np.float32),
                    np.zeros(179, np.uint32)):
            self.assertEqual(len(bad.tobytes()), 716)
            with self.assertRaises(ValueError):
                s.add('a', 1, 0, bad)
        self.assertEqual((s.unit_count(), s.sources, s.stats['new']), (0, [], 0))   # a refusal registers nothing
        self.assertEqual(s.add('a', 1, 0, np.zeros(716, np.uint8)), 'new')

    def test_arrays_dtypes_and_counters_at_the_uint32_edges(self):
        edges = (0, 2**31 - 1, 2**31, 2**32 - 1)
        s = GroupStore()
        for c in edges:
            for phase in PHASES_:
                s.add('a', c, phase, du((c + phase) % 251))
        s.add('a', np.uint32(2**32 - 1), np.uint8(0), du(0))          # numpy scalars: a repeat of a key already held
        counters, phases, rows = s.arrays()
        self.assertEqual((counters.dtype, phases.dtype, rows.dtype), (np.uint32, np.uint8, np.uint8))
        self.assertEqual(rows.shape, (12, 716))
        self.assertEqual(counters.tolist(), [c for c in edges for _ in PHASES_])
        self.assertEqual(phases.tolist(), [0, 1, 2] * 4)
        self.assertEqual(s.complete_groups(), list(edges))
        self.assertEqual([c for c, _ in s.events], list(edges))
        for bad in (2**32, -1):
            with self.assertRaises(ValueError):
                s.add('a', bad, 0, du(1))
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)/'m'
            s.write_transport(out)
            with np.load(out/'data_units.npz') as z:                  # the file keeps uint32 and the values
                self.assertEqual((z['counters'].dtype, z['counters'].tolist()), (np.uint32, counters.tolist()))
            c2, p2, d2, _ = read_transport_units(out)                 # read back as positive int64, not wrapped
            self.assertEqual((c2.dtype, c2.tolist()), (np.int64, counters.tolist()))
            self.assertEqual(state(GroupStore.from_transports([out])), dict(state(s), conflicts=[]))

    def test_add_many(self):
        counters = np.array([1, 1, 1, 2, 1], np.uint32)
        phases = np.array([0, 1, 2, 0, 0], np.uint8)
        rows = np.stack([np.full(716, v, np.uint8) for v in (1, 2, 3, 4, 9)])
        seen = []
        s = GroupStore(on_group_complete=lambda c, src: seen.append((c, src)))
        tally = s.add_many('a', counters, phases, rows)
        self.assertEqual(tally, dict(new=4, duplicate=1, conflict=0))   # the last row repeats (1, 0): first copy wins
        self.assertEqual(s.get_unit(1, 0).tobytes(), du(1))
        self.assertEqual(seen, [(1, 'a')])                            # callbacks fire from inside add_many
        self.assertEqual(s.add_many('b', [1, 2], [0, 0], [du(1), du(5)]), dict(new=0, duplicate=1, conflict=1))
        self.assertEqual(s.conflicts(), [(2, 0)])
        self.assertEqual(s.add_many('c', [], [], np.zeros((0, 716), np.uint8)), dict(new=0, duplicate=0, conflict=0))
        rng = random.Random(9)                                        # and it is exactly add() in row order
        for trial in range(100):
            sources = random_sources(rng, n_sources=3)
            one, two = GroupStore(), GroupStore()
            for i, srows in enumerate(sources):
                tally = dict.fromkeys(('new', 'duplicate', 'conflict'), 0)
                for c, p, d in srows:
                    tally[one.add(i, c, p, d)] += 1
                self.assertEqual(two.add_many(i, [r[0] for r in srows], [r[1] for r in srows], [r[2] for r in srows]),
                                 tally)
            self.assertEqual((state(one), one.stats, one.conflict_log), (state(two), two.stats, two.conflict_log))

    # ---------------------------------------------------------------- review items: late conflicts, diagnostics

    def test_late_conflict_keeps_the_event_and_uncompletes_the_group(self):
        seen = []
        s = GroupStore(on_group_complete=lambda c, src: seen.append((c, src)))
        for c in (30, 31):
            for phase in PHASES_:
                s.add('a', c, phase, du(phase))
        self.assertEqual(s.drain_events(), [(30, 'a'), (31, 'a')])    # a consumer has already taken both
        self.assertEqual(s.add('b', 30, 1, du(9)), 'conflict')
        self.assertEqual(s.events, [(30, 'a'), (31, 'a')])            # not retracted ...
        self.assertEqual(seen, [(30, 'a'), (31, 'a')])
        self.assertEqual(s.drain_events(), [])                        # ... and nothing new is announced
        self.assertFalse(s.is_complete(30))                           # ... while the state moved on
        self.assertTrue(s.is_complete(31))
        self.assertEqual((s.complete_group_count(), s.complete_groups()), (1, [31]))
        self.assertEqual(len(s.events) - s.complete_group_count(), 1)   # events over-count by the un-completed group
        rep = s.report()
        self.assertEqual((rep['merged_units'], rep['merged_complete_groups'], rep['conflicting_units_dropped']), (5, 1, 1))
        self.assertEqual([(x['units'], x['complete_groups']) for x in rep['inputs']], [(6, 2), (1, 0)])   # a still holds 2
        self.assertEqual((s.source_unit_count('a'), s.source_complete_group_count('a')), (6, 2))
        self.assertEqual(s.stats, dict(new=6, duplicate=0, conflict=1, agreed=0))
        self.assertEqual(s.conflict_log, [(30, 1, 'b')])
        self.assertEqual(s.add('c', 30, 1, du(1)), 'conflict')        # it cannot come back, and no new event
        self.assertEqual((s.events, seen), ([(30, 'a'), (31, 'a')], [(30, 'a'), (31, 'a')]))
        with tempfile.TemporaryDirectory() as tmp:
            s.write_transport(Path(tmp)/'m')
            self.assertEqual(GroupStore.from_transports([Path(tmp)/'m']).complete_groups(), [31])

    def test_stats_conflict_log_and_statuses_depend_on_arrival_order_but_the_merged_set_does_not(self):
        x, y = du(1), du(2)
        results = {}
        for order in itertools.permutations((('a', x), ('b', y), ('c', x))):
            s = GroupStore()
            statuses = [s.add(src, 4, 0, d) for src, d in order]
            results[''.join(src for src, _ in order)] = (statuses, s.conflict_log, dict(s.stats))
            self.assertEqual((s.conflicts(), s.unit_count(), len(s.arrays()[0])), ([(4, 0)], 0, 0))
            self.assertEqual(s.stats['new'], 1)                       # ... which is not the merged-unit count (0)
        self.assertEqual(results['abc'][0], ['new', 'conflict', 'conflict'])         # the module docstring's example
        self.assertEqual(results['acb'][0], ['new', 'duplicate', 'conflict'])
        self.assertEqual(results['acb'][2], dict(new=1, duplicate=1, conflict=1, agreed=1))
        self.assertEqual(results['abc'][2], dict(new=1, duplicate=0, conflict=2, agreed=0))
        self.assertEqual(results['abc'][1], [(4, 0, 'b'), (4, 0, 'c')])
        self.assertEqual(results['bac'][1], [(4, 0, 'a'), (4, 0, 'c')])              # the "wrong" copy is just the later one
        self.assertEqual(results['acb'][1], [(4, 0, 'b')])
        self.assertGreater(len({repr(v) for v in results.values()}), 1)

    # ---------------------------------------------------------------- review items: events, retention, threads

    def test_drain_events_takes_one_length_snapshot(self):
        """An add() that lands between the slice and the bookmark update must be returned by the NEXT drain.
        White box: _events is a list that completes a group right after it has been sliced."""
        for keep in (True, False):
            hooks = []

            class Hook(list):
                def __getitem__(self, i):
                    r = super().__getitem__(i)
                    if isinstance(i, slice) and hooks:
                        hooks.pop()()
                    return r

            s = GroupStore(keep_events=keep)
            for phase in PHASES_:
                s.add('a', 1, phase, du(1))
            s._events = Hook(s._events)
            hooks.append(lambda: [s.add('a', 2, phase, du(1)) for phase in PHASES_])
            first, second, third = s.drain_events(), s.drain_events(), s.drain_events()
            self.assertEqual((first, second, third), ([(1, 'a')], [(2, 'a')], []), keep)

    def test_default_keeps_every_event_and_drain_only_moves_a_bookmark(self):
        s = GroupStore()
        for c in range(3):
            for phase in PHASES_:
                s.add('a', c, phase, du(1))
        self.assertEqual(s.drain_events(), [(0, 'a'), (1, 'a'), (2, 'a')])
        self.assertEqual(s.events, [(0, 'a'), (1, 'a'), (2, 'a')])    # still all of them
        for phase in PHASES_:
            s.add('a', 3, phase, du(1))
        self.assertEqual(s.drain_events(), [(3, 'a')])
        self.assertEqual(len(s.events), 4)

    def test_keep_events_false_releases_drained_events(self):
        s = GroupStore(keep_events=False)
        for c in range(3):
            for phase in PHASES_:
                s.add('a', c, phase, du(1))
        self.assertEqual(s.events, [(0, 'a'), (1, 'a'), (2, 'a')])    # undrained events are visible
        self.assertEqual(s.drain_events(), [(0, 'a'), (1, 'a'), (2, 'a')])
        self.assertEqual(s.events, [])
        self.assertEqual(len(s._events), 0)                           # white box: the memory is really released
        self.assertEqual(s.drain_events(), [])
        for phase in PHASES_:
            s.add('a', 3, phase, du(1))
        self.assertEqual(s.events, [(3, 'a')])
        self.assertEqual(s.drain_events(), [(3, 'a')])
        self.assertEqual((s.events, s.complete_group_count(), s.complete_groups()), ([], 4, [0, 1, 2, 3]))

    def test_readers_and_a_writer_share_a_store(self):
        """One writer, two readers, about two seconds. The store starts with 2000 groups; the writer then keeps
        adding groups and, with each, makes a later source disagree about a unit added at a random earlier time,
        so merged units and masks are deleted while the readers walk them. Without the lock complete_groups()
        dies with RuntimeError (dictionary changed size during iteration) and arrays() with KeyError (a key
        sorted, then dropped); the first exception in any thread ends the run and fails the test."""
        store = GroupStore()
        for c in range(2000):
            for phase in PHASES_:
                store.add('a', c, phase, du(c % 250))
        stop = threading.Event()
        errors, drained = [], [[], []]

        def guarded(fn):
            def run():
                try:
                    fn()
                except BaseException as e:                            # noqa: BLE001 - reported below
                    errors.append(f'{fn.__name__}: {type(e).__name__}: {e}')
                finally:
                    stop.set()
            return run

        def writer():
            rng, dropped, c = random.Random(1), set(), 2000
            deadline = time.monotonic() + 2.0
            while time.monotonic() < deadline and not stop.is_set() and c < 14000:
                for phase in PHASES_:
                    store.add('a', c, phase, du(c % 250))
                k = rng.randrange(c)
                if k not in dropped:
                    dropped.add(k)
                    store.add('b', k, 1, du(251))                     # differs from a's copy: (k, 1) is dropped
                c += 1

        def check_snapshot(counters, phases, rows):
            n = len(counters)
            assert len(phases) == n == len(rows), 'ragged arrays'
            order = counters.astype(np.int64)*4 + phases
            assert (np.diff(order) > 0).all(), 'not sorted by (counter, phase)'
            assert (rows == (counters % 250).astype(np.uint8)[:, None]).all(), 'a row of another unit'

        def reader_groups():
            seen = 0
            while not stop.is_set():
                groups = store.complete_groups()
                assert groups == sorted(set(groups)), 'complete_groups not sorted and unique'
                store.conflicts()
                rep = store.report()
                assert rep['merged_complete_groups']*3 <= rep['merged_units'], rep
                store.is_complete(groups[-1])
                ev = store.events
                assert len(ev) >= seen, 'events shrank'
                seen = len(ev)
                drained[0].extend(store.drain_events())

        def reader_arrays():
            while not stop.is_set():
                check_snapshot(*store.arrays())
                store.unit_count()
                store.has_unit(3, 1)
                store.get_unit(4, 0)
                store.source_unit_count('a')
                drained[1].extend(store.drain_events())

        old = sys.getswitchinterval()
        sys.setswitchinterval(1e-6)                                   # interleave the threads as finely as possible
        threads = [threading.Thread(target=guarded(f), daemon=True) for f in (writer, reader_groups, reader_arrays)]
        try:
            for t in threads:
                t.start()
            for t in threads:
                t.join(60)
        finally:
            sys.setswitchinterval(old)
        self.assertFalse(any(t.is_alive() for t in threads), 'a thread is stuck (deadlock?)')
        self.assertEqual(errors, [])
        check_snapshot(*store.arrays())
        everything = drained[0] + drained[1] + store.drain_events()   # every event came out of exactly one drain
        self.assertEqual(sorted(everything), sorted(store.events))
        self.assertEqual(len(everything), len(set(everything)))
        self.assertGreater(len(everything), 2000)                     # the preloaded groups plus whatever the writer added

    def test_add_transport_provenance_is_the_normalised_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            save_transport(Path(tmp)/'d', [(1, 0, du(1))])
            with chdir(tmp):
                for spelling in ('d', 'd/', './d', 'd//', 'd/.', Path('d/')):
                    s = GroupStore()
                    self.assertEqual(s.add_transport(spelling), 'd')
                    self.assertEqual([x['transport'] for x in s.report()['inputs']], ['d'], spelling)
                    s = GroupStore.from_transports([spelling])
                    self.assertEqual([x['transport'] for x in s.report()['inputs']], ['d'], spelling)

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

        err = io.StringIO()
        try:
            with mock.patch.object(sys, 'argv', ['keyed_listen.py'] + argv), \
                    mock.patch.object(self.kl, 'solve_and_audit', fake_solve), \
                    mock.patch.object(self.kl.TextModel, 'load', return_value=object()), \
                    mock.patch.object(self.kl, 'decode', return_value=np.zeros(16, np.int16)), \
                    contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
                self.kl.main()
        finally:
            self.stderr = err.getvalue()                  # what the run wrote to stderr (also when it exits)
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
                rx = Path(cmd[3])/'transport'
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
            self.assertEqual(self.stderr, '')            # nothing to warn about in recording mode
            out2 = Path(tmp)/'ignored'                   # a recording next to --transport is ignored, as before ...
            with mock.patch.object(self.kl.subprocess, 'run') as run:
                self.run_main(['--transport', str(a), '--transport', str(b), str(Path(tmp)/'in.wav'), str(out2)])
            run.assert_not_called()
            self.assertTrue((out2/'merged-transport'/'merge.json').exists())
            self.assertIn(str(Path(tmp)/'in.wav'), self.stderr)      # ... but no longer silently (see the next test)

    def test_a_stray_positional_next_to_transport_is_warned_about_by_name(self):
        """'keyed_listen.py --transport A B OUT' decodes A only; B is read as a recording. The behaviour stays,
        the silence goes: stderr names B and says that a --transport flag may be missing."""
        with tempfile.TemporaryDirectory() as tmp:
            a, b, c = self.fixture(tmp)
            out = Path(tmp)/'out'
            seen = self.run_main(['--transport', str(a), str(b), str(out)])
            self.assertEqual(seen['counters'].tolist(), [10, 11, 12])            # still A only
            self.assertFalse((out/'merged-transport').exists())
            self.assertTrue(self.stderr.startswith('warning: '), self.stderr)
            self.assertIn(repr(str(b)), self.stderr)                             # names the ignored argument
            self.assertIn('--transport', self.stderr)                            # and the missing flag
            self.assertIn(str(a), self.stderr)                                   # and what is decoded instead
            out2 = Path(tmp)/'out2'                                              # correct usage: no warning
            self.run_main(['--transport', str(a), '--transport', str(b), str(out2)])
            self.assertEqual(self.stderr, '')
            out3 = Path(tmp)/'out3'
            self.run_main(['--transport', str(a), str(out3)])
            self.assertEqual(self.stderr, '')

    def test_merge_json_is_byte_identical_to_merge_transports_for_any_spelling_of_a_path(self):
        """keyed_listen records the inputs as typed; merge_transports.py records str(Path(arg)): 'a/' is 'a'."""
        with tempfile.TemporaryDirectory() as tmp:
            self.fixture(tmp)
            with chdir(tmp):
                for i, spelled in enumerate((('a/', './b'), ('./a', 'b/'), ('a//', 'b/.'), ('a', 'b'))):
                    out = Path(tmp)/f'out{i}'
                    self.run_main(['--transport', spelled[0], '--transport', spelled[1], str(out)])
                    off = f'off{i}'
                    subprocess.run([sys.executable, str(MERGE_SCRIPT), off, *spelled], check=True, capture_output=True)
                    merged = out/'merged-transport'
                    self.assertEqual((Path(tmp)/off/'merge.json').read_bytes(), (merged/'merge.json').read_bytes(), spelled)
                    self.assertEqual((Path(tmp)/off/'data_units.npz').read_bytes(), (merged/'data_units.npz').read_bytes())
                    rep = json.loads((merged/'merge.json').read_text())
                    self.assertEqual([x['transport'] for x in rep['inputs']], ['a', 'b'], spelled)
                    self.assertEqual(json.loads((out/'report.json').read_text())['merge'], rep)

    def test_a_transport_without_data_units_is_refused_before_OUT_exists(self):
        """A failed run must not leave an empty OUT behind: the rerun after fixing the input would then fail
        with FileExistsError."""
        with tempfile.TemporaryDirectory() as tmp:
            a, b, c = self.fixture(tmp)
            empty = Path(tmp)/'empty'
            empty.mkdir()
            for argv in (['--transport', str(a), '--transport', str(empty)],
                         ['--transport', str(empty), '--transport', str(a)],
                         ['--transport', str(empty)],
                         ['--transport', str(Path(tmp)/'missing')]):
                out = Path(tmp)/'out'
                with self.assertRaises(SystemExit) as cm:
                    self.run_main(argv + [str(out)])
                self.assertEqual(cm.exception.code, 2, argv)
                self.assertIn('data_units.npz', self.stderr)
                self.assertTrue(any(x in self.stderr for x in (str(empty), str(Path(tmp)/'missing'))), self.stderr)
                self.assertFalse(out.exists(), argv)
            save_transport(Path(tmp)/'fixed', [(20, 0, du(1)), (20, 1, du(2)), (20, 2, du(3))])
            self.run_main(['--transport', str(a), '--transport', str(Path(tmp)/'fixed'), str(Path(tmp)/'out')])  # rerun
            self.assertTrue((Path(tmp)/'out'/'merged-transport'/'merge.json').exists())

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

    def test_same_transport_twice_fails_early_with_a_clear_message(self):
        """Two spellings of one directory (resolved paths): refused before OUT is made or keyed_listen.py is run."""
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(self.sch.subprocess, 'run') as run:
            out = Path(tmp)/'o'
            for second in ('X', './X', 'X/', 'Y/../X'):
                err = io.StringIO()
                with contextlib.redirect_stderr(err), self.assertRaises(SystemExit) as cm:
                    self.sch.main([str(out), '--gate', 'none', '--role1-gain', 'off', '--transport', 'X',
                                   '--transport', second])
                self.assertEqual(cm.exception.code, 2)
                self.assertIn('--transport names the same directory twice', err.getvalue())
                self.assertFalse(out.exists())
            run.assert_not_called()
            seen = self.capture_args(['--gate', 'none', '--role1-gain', 'off', '--transport', 'X', '--transport', 'Y'])
            self.assertEqual(seen.transport, ['X', 'Y'])                       # distinct directories still pass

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
