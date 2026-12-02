"""Check the revised onset counts using a maximum-cardinality bipartite matcher."""
from pathlib import Path
import json
import sys

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from audit import consensus, digest, maximum


def run(folder):
    info=json.loads((folder/'results.json').read_bytes());frozen=json.loads((folder/'seal.json').read_bytes())
    assert info['sideband_events']==digest(folder/'sideband-events.npz') and frozen['events']==digest(folder/'events.npz')
    report={}
    with np.load(folder/'events.npz',allow_pickle=False) as receiver,np.load(folder/'sideband-events.npz',allow_pickle=False) as am:
        for a,b in ((6,12),(38,51),(54,114)):
            def cut(x):return x[(x>=a)&(x<b)]
            u,l=[cut(am[s+'_onset']) for s in ('upper','lower')];c=consensus(u,l)
            registered=info['radio']['panels'][str(a)]
            assert len(c)==maximum(u,l,.040)==registered['sideband_agreement']['matches']
            result={}
            for arm in ('untreated','received','rotated'):
                h=cut(receiver[arm+'_onset']);counts=[maximum(v,h,.05) for v in (u,l,c)]
                assert counts==[registered['arms'][arm][k]['matches'] for k in ('upper','lower','consensus')]
                result[arm]=counts
            report[a]=dict(consensus=len(c),upper_lower_consensus_hits=result)
    with (folder/'audit.json').open('x') as f:
        json.dump(dict(code=digest(Path(__file__)),score=digest(folder/'results.json'),panels=report),f,indent=2);f.write('\n')


if __name__=='__main__':run(Path(sys.argv[1]))
