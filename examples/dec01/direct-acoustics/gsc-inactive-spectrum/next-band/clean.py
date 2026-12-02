"""Run the ordinary receiver with one IQ recording and compare every group-six field."""
import argparse
import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from stock import HERE, OUT, digest

spec = importlib.util.spec_from_file_location('single_iq_sparse', HERE.parent/'clean.py')
previous = importlib.util.module_from_spec(spec)
spec.loader.exec_module(previous)


def run(iq,dream):
    frozen = json.loads((HERE/'sealed.json').read_bytes())['sources']['nov28-cf32']
    registered = OUT/'nov28-cf32.npz'
    assert digest(registered)==frozen['output_sha256']
    with TemporaryDirectory(prefix='kcbs-inactive-band6-') as tmp:
        stage = Path(tmp)
        old = previous.run(stage,iq,dream)
        receiver = json.loads((stage/'rx/report.json').read_bytes())
        report = receiver['direct_gsc_inactive_band6']
        fresh = stage/'rx'/report['file']
        with np.load(fresh,allow_pickle=False) as z, np.load(registered,allow_pickle=False) as native:
            word = 20*z['ticks'].astype(np.int64)+z['slots']
            np.testing.assert_array_equal(word,native['native'])
            for key in ('k','rank_count','possible','first_bounds','occupied_interval'):
                np.testing.assert_array_equal(z[key],native[key])
            np.testing.assert_array_equal(z['profile'],native['profile'].astype(np.float32))
            np.testing.assert_array_equal(z['bin_centers_hz'],(96.5+np.arange(16))*25)
        archive = digest(fresh)
        earlier = OUT/'single-iq/received/transport'
        files = sorted(p for p in earlier.iterdir() if p.suffix in ('.csv','.npz'))
        for known in files:
            assert digest(known)==digest(stage/'rx/transport'/known.name),known
    return dict(**old,prior_signed_pulse_archive=old['archive'],band6_archive=archive,
                research_field_archive=frozen['output_sha256'],other_native_archives_and_csvs=len(files),
                confirmed_complete_audio_words=receiver['audio']['supplied_words'],
                source_fields=report,band6_check_sha256=digest(Path(__file__)))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('iq',type=Path)
    parser.add_argument('dream',type=Path)
    parser.add_argument('receipt',type=Path)
    args=parser.parse_args()
    record=run(args.iq,args.dream)
    with args.receipt.open('x') as stream:
        json.dump(record,stream,indent=2)
        stream.write('\n')
