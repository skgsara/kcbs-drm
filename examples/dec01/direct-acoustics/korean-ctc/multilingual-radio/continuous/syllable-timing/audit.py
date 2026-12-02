"""Independently count broadcast event matches as maximum-cardinality bipartite graphs."""
from hashlib import file_digest
import json
from pathlib import Path
import sys

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import maximum_bipartite_matching


def digest(p):
    with p.open('rb') as f:return file_digest(f,'sha256').hexdigest()


def maximum(ref,hyp,tol):
    adjacency=np.abs(ref[:,None]-hyp[None,:])<=tol+1e-10
    return int(np.sum(maximum_bipartite_matching(csr_matrix(adjacency),perm_type='column')!=-1))


def consensus(upper,lower):
    at=0; points=[]
    for t in upper:
        at=max(at,int(np.searchsorted(lower,t-.04-1e-10)))
        if at<len(lower) and lower[at]<=t+.04+1e-10:
            points.append((t+lower[at])/2);at+=1
    return np.array(points)


def run(folder):
    scores=json.loads((folder/'results.json').read_bytes());seal=json.loads((folder/'receiver-seal.json').read_bytes())
    assert seal['events']==digest(folder/'events.npz') and scores['sideband_events']==digest(folder/'sideband-events.npz')
    findings={}
    with np.load(folder/'events.npz',allow_pickle=False) as dr, np.load(folder/'sideband-events.npz',allow_pickle=False) as am:
        for kind,tol in [('nucleus',.060),('onset',.050)]:
            output={}
            for a,b in [(6,12),(38,51),(54,114)]:
                def cut(v):return v[(v>=a)&(v<b)]
                panel=scores['radio'][kind]['panels'][str(a)]
                u,l=(cut(am[x+'_'+kind]) for x in ('upper','lower')); c=consensus(u,l)
                assert len(c)==maximum(u,l,.04)==panel['sideband_agreement']['matches']
                counts={}
                for arm in ('received','rotated','untreated'):
                    t=cut(dr[arm+'_'+kind]);counts[arm]=[maximum(v,t,tol) for v in (u,l,c)]
                    assert counts[arm]==[panel['arms'][arm][key]['matches'] for key in ('upper','lower','consensus')]
                output[str(a)]=dict(consensus=len(c),upper_lower_consensus_hits=counts)
            findings[kind]=output
    with (folder/'audit.json').open('x') as f:
        json.dump(dict(scorer=digest(Path(__file__)),results=digest(folder/'results.json'),panels=findings),f,indent=2);f.write('\n')


if __name__=='__main__':run(Path(sys.argv[1]))
