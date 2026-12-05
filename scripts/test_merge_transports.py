"""merge_transports.py: union of data units across receivers, conflicts dropped."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np

SCRIPT = Path(__file__).resolve().parent/'merge_transports.py'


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

    def test_refuses_existing_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            save(tmp/'a', [(1, 0, 1)])
            (tmp/'m').mkdir()
            r = subprocess.run([sys.executable, str(SCRIPT), str(tmp/'m'), str(tmp/'a')], capture_output=True)
            self.assertNotEqual(r.returncode, 0)


if __name__ == '__main__':
    unittest.main()
