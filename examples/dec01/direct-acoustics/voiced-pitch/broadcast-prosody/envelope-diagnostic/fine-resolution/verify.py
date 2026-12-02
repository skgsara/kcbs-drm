"""Verify the two-direction numerical bridge and summarize the frozen thresholds independently."""
import hashlib
import json
from pathlib import Path

import numpy as np

HERE=Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    report=json.loads((HERE/'results.json').read_bytes())
    coarse=json.loads((HERE.parent/'resolution/results.json').read_bytes())
    assert report['protocol']==digest(HERE/'protocol.md') and report['scorer']==digest(HERE/'score.py')
    assert report['speech']==coarse['iq_wave'] and report['am_iq']==coarse['am_iq']
    assert report['metadata']['affected_fft_bins']==131
    fields=report['metadata']['fields']
    assert sum(bool(v['fft_frequencies_hz']) for v in fields['third'])==15
    assert len(fields['sixth'])==29
    assert sum(v['fft_frequencies_hz']!=[] for v in fields['bin_matched'])==123
    bridge=[]
    n=0
    for label,panel in report['panels'].items():
        assert panel['received']==panel['native_words']
        assert max(panel['unity_errors'].values())<1e-7
        for guide,d in panel['directions'].items():
            for shift,expected in coarse['panels'][label][guide]['scores'].items():
                observed=d[shift]['cases']['bridge_third_10ms']['estoi']
                bridge.append(abs(observed-expected['15']['10']))
            assert d['noiseless']>.99999
            for shift in ('0','5'):
                for arm in d[shift]['cases'].values():
                    assert arm['peak']<=31456 and not arm['rails']
                    assert arm['maximum_frame_phase_error_rad']<1e-12
                    n+=1
    assert max(bridge)<1e-10
    for arm,summary in report['summary'].items():
        for scope,labels in (('primary',['57-76','95-114']),('all',list(report['panels']))):
            paired=[(d['0']['cases'][arm]['estoi'],d['5']['cases'][arm]['estoi'])
                    for k in labels for d in report['panels'][k]['directions'].values()]
            lo=min(x for x,_ in paired)
            gap=min(x-y for x,y in paired)
            assert summary[scope]['minimum']==lo and summary[scope]['minimum_displacement_gap']==gap
            assert summary[scope]['minimum_060_and_gap']==(lo>=.60 and gap>=.10)
            assert summary[scope]['minimum_062_and_gap']==(lo>=.62 and gap>=.10)
    print(f'{n} signed render checks, {len(bridge)} independently pinned bridge comparisons, maximum absolute difference {max(bridge):.3g}.')


if __name__=='__main__':
    main()
