"""Compare all ordinary group-six exports to the frozen stock-derived research archives."""
import argparse
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np

from stock import HERE, OUT, ROOT, digest
from receive import STREAMS
sys.path.insert(0,str(ROOT/'scripts'))
from evs_direct_gsc_inactive_band6 import export_gsc_inactive_band6


def run():
    registry = json.loads((HERE/'sealed.json').read_bytes())['sources']
    records = {}
    with TemporaryDirectory(prefix='band6-parity-') as tmp:
        for name, folder in STREAMS.items():
            report = json.loads((folder/'report.json').read_bytes())
            meta = report.get('diversity',{}).get('direct_slots') or report['direct_slots']
            projection = folder/meta['file']
            research = OUT/(name+'.npz')
            assert digest(research)==registry[name]['output_sha256'] and digest(projection)==registry[name]['projection']
            result = Path(tmp)/(name+'.npz')
            stats = export_gsc_inactive_band6(projection,result)
            with np.load(research,allow_pickle=False) as before, np.load(result,allow_pickle=False) as after:
                native = 20*after['ticks'].astype(np.int64)+after['slots']
                np.testing.assert_array_equal(native,before['native'])
                np.testing.assert_array_equal(after['profile'],before['profile'].astype(np.float32))
                for key in ('k','rank_count','possible','first_bounds','occupied_interval'):
                    np.testing.assert_array_equal(after[key],before[key])
                np.testing.assert_array_equal(after['bin_centers_hz'],(96.5+np.arange(16))*25)
            records[name] = dict(archive_sha256=digest(result),rows=stats['layout_slots'],
                                 excluded_slots=stats['slots_with_excluded_bins'])
    return dict(check_sha256=digest(Path(__file__)),module_sha256=digest(ROOT/'scripts/evs_direct_gsc_inactive_band6.py'),
                reference_sha256=digest(HERE/'sealed.json'),sources=records)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('receipt',type=Path)
    args=parser.parse_args()
    receipt=run()
    with args.receipt.open('x') as output:
        json.dump(receipt,output,indent=2)
        output.write('\n')
