"""Export the registered seven-donor bass forest without an executable serialization."""
import argparse
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

import forecast_bass as research


def export(dest):
    seal=research.fit.load(research.HERE/'forecast.json','b4a0678dd0532d162f3e3a79a97a319d9b562935cae4c43bc79aff63e4276d95')
    forest,mean,scale,donors=research.train()
    if donors!=seal['donors'] or research.digest(Path(research.__file__))!=seal['renderer_sha256']:
        raise ValueError('Training code or donors changed')
    roots,features,levels,left,right,leaves=[],[],[],[],[],[]
    nodes=first_leaf=0
    for tree in forest.estimators_:
        branch=tree.tree_
        terminal=branch.children_left<0
        a=branch.children_left.astype('i4')+nodes
        b=branch.children_right.astype('i4')+nodes
        a[terminal]=-1-np.arange(first_leaf,first_leaf+terminal.sum(),dtype='i4')
        b[terminal]=-1
        roots.append(nodes)
        features.append(branch.feature.astype('i2'));levels.append(branch.threshold)
        left.append(a);right.append(b)
        leaves.append(branch.value[terminal,:,0])
        nodes+=len(terminal)
        first_leaf+=int(terminal.sum())
    with dest.open('xb') as out:
        np.savez_compressed(out,mean=mean,scale=scale,roots=np.array(roots,'i4'),
                            feature=np.concatenate(features),threshold=np.concatenate(levels),
                            left=np.concatenate(left),right=np.concatenate(right),values=np.concatenate(leaves))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('new_model',type=Path)
    with threadpool_limits(1): export(p.parse_args().new_model)
