"""merge_transports.py: union of data units across receivers, conflicts dropped.

merge_transports.py is now a thin CLI over group_store.GroupStore. test_byte_identical_to_the_old_script
pins the CLI to the script it replaced (embedded below, verbatim from before the refactor): same stdout, same
merge.json bytes, same data_units.npz bytes, on random inputs with conflicts, repeats and empty sources.
"""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np

SCRIPT = Path(__file__).resolve().parent/'merge_transports.py'

OLD_SOURCE = r'''#!/usr/bin/env python3
"""Merge the CRC-checked data units of several receiver transports into one transport, so that
keyed_listen.py --transport (and scheduled_listen.py through it) decodes the union of what two or
more receivers heard of the same broadcast.

    python scripts/merge_transports.py OUT_TRANSPORT IN_TRANSPORT [IN_TRANSPORT ...]

Each IN_TRANSPORT is a receive_drm_iq.py transport directory (data_units.npz with counters, phases,
du). Units are keyed by (counter, phase). A unit that two inputs both hold must be byte-identical:
every unit passed its own data-unit CRC, so a difference means a CRC false pass in one receiver, and
both copies are then dropped and counted. OUT_TRANSPORT gets data_units.npz (sorted by counter and
phase) and merge.json (inputs, their SHA-256, per-input and merged unit and complete-group counts).
Only data_units.npz is merged; the per-receiver estimator archives are not.
"""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np


def main():
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    out, ins = Path(sys.argv[1]), [Path(p) for p in sys.argv[2:]]
    out.mkdir(parents=True, exist_ok=False)
    units, info, conflicts = {}, [], set()
    for t in ins:
        path = t/'data_units.npz'
        with np.load(path) as z:
            c, p, du = z['counters'].astype(np.int64), z['phases'].astype(np.int64), z['du']
        mine = {}
        for ci, pi, d in zip(c, p, du):
            mine.setdefault((int(ci), int(pi)), d)
        for k, d in mine.items():
            if k in units and not np.array_equal(units[k], d):
                conflicts.add(k)
            units.setdefault(k, d)
        groups = {}
        for (ci, pi) in mine:
            groups.setdefault(ci, set()).add(pi)
        info.append(dict(transport=str(t), sha256=hashlib.sha256(path.read_bytes()).hexdigest(), units=len(mine),
                         complete_groups=sum(1 for s in groups.values() if s == {0, 1, 2})))
    for k in conflicts:
        units.pop(k, None)
    keys = sorted(units)
    groups = {}
    for (ci, pi) in keys:
        groups.setdefault(ci, set()).add(pi)
    np.savez_compressed(out/'data_units.npz', counters=np.array([k[0] for k in keys], np.uint32),
                        phases=np.array([k[1] for k in keys], np.uint8),
                        du=np.stack([units[k] for k in keys]) if keys else np.zeros((0, 716), np.uint8))
    rep = dict(inputs=info, merged_units=len(keys), conflicting_units_dropped=len(conflicts),
               merged_complete_groups=sum(1 for s in groups.values() if s == {0, 1, 2}))
    (out/'merge.json').write_text(json.dumps(rep, indent=1) + '\n')
    print(json.dumps(rep, indent=1))


if __name__ == '__main__':
    main()
'''


def save(d, rows):
    d.mkdir(parents=True)
    np.savez(d/'data_units.npz', counters=np.array([c for c, p, v in rows], np.uint32),
             phases=np.array([p for c, p, v in rows], np.uint8),
             du=np.array([np.full(716, v, np.uint8) for c, p, v in rows]))


class MergeTest(unittest.TestCase):
    def test_union_and_conflict(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            save(tmp/'a', [(10, 0, 1), (10, 1, 2), (11, 0, 5), (11, 1, 5), (11, 2, 5), (12, 0, 7)])
            save(tmp/'b', [(10, 1, 2), (10, 2, 3), (12, 0, 8), (12, 1, 9), (12, 2, 9)])
            out = subprocess.run([sys.executable, str(SCRIPT), str(tmp/'m'), str(tmp/'a'), str(tmp/'b')],
                                 check=True, capture_output=True, text=True)
            rep = json.loads(out.stdout)
            self.assertEqual(rep['conflicting_units_dropped'], 1)          # (12, 0) differs
            self.assertEqual(rep['merged_complete_groups'], 2)             # 10 (phases from both) and 11
            self.assertEqual([i['complete_groups'] for i in rep['inputs']], [1, 1])       # a: 11; b: 12
            z = np.load(tmp/'m'/'data_units.npz')
            keys = list(zip(z['counters'].tolist(), z['phases'].tolist()))
            self.assertEqual(keys, [(10, 0), (10, 1), (10, 2), (11, 0), (11, 1), (11, 2), (12, 1), (12, 2)])
            self.assertTrue((z['du'][2] == 3).all())

    def test_byte_identical_to_the_old_script(self):
        rng = np.random.RandomState(20261205)
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            old = tmp/'merge_old.py'
            old.write_text(OLD_SOURCE)
            pool = [rng.randint(0, 256, 716).astype(np.uint8) for _ in range(4)]
            dirs = []
            for i in range(9):
                n = 0 if i == 4 else int(rng.randint(15, 70))                     # one empty input
                rows = [(int(rng.randint(100, 114)), int(rng.randint(0, 3)),
                         pool[rng.randint(0, 4)] if rng.rand() < 0.9 else rng.randint(0, 256, 716).astype(np.uint8))
                        for _ in range(n)]
                d = tmp/f'in{i}'
                d.mkdir()
                np.savez(d/'data_units.npz', counters=np.array([r[0] for r in rows], np.uint32),
                         phases=np.array([r[1] for r in rows], np.uint8),
                         du=np.array([r[2] for r in rows], np.uint8).reshape(-1, 716))
                dirs.append(d)
            cases = {'two': dirs[:2], 'three': dirs[2:5], 'four-with-empty': dirs[3:7], 'all': dirs,
                     'reversed': dirs[::-1], 'one': dirs[1:2], 'same-twice': [dirs[0], dirs[0]],
                     'empty-only': [dirs[4]]}
            for name, ins in cases.items():
                runs = {}
                for tag, script in (('old', old), ('new', SCRIPT)):
                    out = tmp/f'{name}-{tag}'
                    r = subprocess.run([sys.executable, str(script), str(out)] + [str(d) for d in ins],
                                       check=True, capture_output=True, text=True)
                    runs[tag] = (r.stdout, (out/'merge.json').read_bytes(), (out/'data_units.npz').read_bytes())
                self.assertEqual(runs['old'][0], runs['new'][0], name)
                self.assertEqual(runs['old'][1], runs['new'][1], name)
                self.assertEqual(runs['old'][2], runs['new'][2], name)

    def test_invalid_rows_are_rejected_unlike_the_old_script(self):
        """INTENDED: validation is stricter than the old script's (see the comment in merge_transports.py). A phase
        outside 0..2, a du that is not uint8 or not 716 bytes, and a counter >= 2**32 raise ValueError; the old
        script passed such rows through (each bad input is merged alone here: the old np.stack would fail on a mix
        of du lengths, but not on one length). No transport receive_drm_iq.py writes has any of these."""
        good_du = np.zeros((1, 716), np.uint8)
        cases = {                                    # name: (counters, phases, du, does the old script pass it through?)
            'phase 3': (np.array([7], np.uint32), np.array([3], np.uint8), good_du, True),
            'phase 255': (np.array([7], np.uint32), np.array([255], np.uint8), good_du, True),
            'du of 700 bytes': (np.array([7], np.uint32), np.array([1], np.uint8), np.zeros((1, 700), np.uint8), True),
            'du of 717 bytes': (np.array([7], np.uint32), np.array([1], np.uint8), np.zeros((1, 717), np.uint8), True),
            'du int16': (np.array([7], np.uint32), np.array([1], np.uint8), good_du.astype(np.int16), True),
            'du uint16 x 358 (716 bytes)': (np.array([7], np.uint32), np.array([1], np.uint8),
                                            np.zeros((1, 358), np.uint16), True),
            'counter 2**32': (np.array([2**32], np.uint64), np.array([1], np.uint8), good_du, None),   # old: numpy-version dependent
        }
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            old = tmp/'merge_old.py'
            old.write_text(OLD_SOURCE)
            for i, (name, (counters, phases, du_, old_passes)) in enumerate(cases.items()):
                d = tmp/f'bad{i}'
                d.mkdir()
                np.savez(d/'data_units.npz', counters=counters, phases=phases, du=du_)
                new = subprocess.run([sys.executable, str(SCRIPT), str(tmp/f'new{i}'), str(d)],
                                     capture_output=True, text=True)
                self.assertNotEqual(new.returncode, 0, name)
                self.assertIn('ValueError', new.stderr, name)
                self.assertFalse((tmp/f'new{i}'/'data_units.npz').exists(), name)       # nothing half-written
                if old_passes:
                    was = subprocess.run([sys.executable, str(old), str(tmp/f'old{i}'), str(d)],
                                         capture_output=True, text=True)
                    self.assertEqual(was.returncode, 0, (name, was.stderr))               # the old script let it through
                    self.assertTrue((tmp/f'old{i}'/'data_units.npz').exists(), name)
            # the boundary values that stay valid: phase 2, counters 0 and 2**32-1, still identical to the old script
            edge = tmp/'edge'
            edge.mkdir()
            np.savez(edge/'data_units.npz', counters=np.array([0, 2**32 - 1, 2**31], np.uint32),
                     phases=np.array([2, 0, 1], np.uint8), du=np.stack([np.full(716, v, np.uint8) for v in (1, 2, 3)]))
            runs = [subprocess.run([sys.executable, str(sc), str(tmp/f'edge-{tag}'), str(edge)], check=True,
                                   capture_output=True, text=True) for tag, sc in (('old', old), ('new', SCRIPT))]
            self.assertEqual(runs[0].stdout, runs[1].stdout)
            for name in ('merge.json', 'data_units.npz'):
                self.assertEqual((tmp/'edge-old'/name).read_bytes(), (tmp/'edge-new'/name).read_bytes(), name)

    def test_refuses_existing_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            save(tmp/'a', [(1, 0, 1)])
            (tmp/'m').mkdir()
            r = subprocess.run([sys.executable, str(SCRIPT), str(tmp/'m'), str(tmp/'a')], capture_output=True)
            self.assertNotEqual(r.returncode, 0)


if __name__ == '__main__':
    unittest.main()
