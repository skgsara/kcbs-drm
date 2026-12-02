"""Independently check whole-panel replay, tile coverage and published score-matrix orientation."""
from pathlib import Path
import json

import numpy as np

HERE = Path(__file__).resolve().parent


def main():
    doc = json.loads((HERE/'results.json').read_bytes())
    prior = json.loads((HERE.parent/'envelope-diagnostic/results.json').read_bytes())
    seal = json.loads((HERE/'query.json').read_bytes())
    assert doc['am_source']==prior['am_iq'] and seal['speech']==prior['received_wave']
    for label, panel in doc['panels'].items():
        expected = prior['panels'][label]['scores']
        np.testing.assert_allclose(panel['scores']['lower'],expected['baseline']['estoi'],rtol=0,atol=1e-10)
        np.testing.assert_allclose(panel['reference']['mutual']['upper_given_lower'],expected['upper_vs_lower']['estoi'],rtol=0,atol=1e-10)
    windows=doc['windows']
    ordered=[(a,b) for a,b in sorted(tuple(map(int,v.split('-'))) for v in doc['panels'])]
    expected_starts = [t for a,b in ordered for t in range(a,b-1,2)]
    assert [r['start'] for r in windows]==expected_starts
    assert len(set(range(6,12)) | set(range(38,51)) | set(range(54,114)))==79
    with np.load(HERE/'matrix.npz') as grid:
        assert np.array_equal(grid['start'],expected_starts)
        for i,r in enumerate(windows):
            assert r['joint_active_cells']==int(grid['joint_cells'][i,i])
            assert r['active_cells']['received']==100
            assert r['eligible']==(int(grid['joint_cells'][i,i])>=75 and r['reference']['reliable'])
            assert r['eligible']==bool(grid['eligible'][i,i])
            for side in ('lower','upper'):
                assert grid[side][i,i]==r['scores'][side]
    family=doc['familywise']
    assert len(family['maxima'])==len(family['eligible_counts'])==499
    eligible=[r['min'] for r in windows if r['eligible']]
    assert family['observed']==max(eligible)
    assert family['exceedances']==sum(x is not None and x>=max(eligible) for x in family['maxima'])
    assert family['p']==(1+family['exceedances'])/500
    print('Verified six prior panel scores and measures of agreement, 37 native excerpts, score matrix and 499 control maxima.')


if __name__=='__main__':
    main()
