"""Independent count audit of exact, displaced and octave matches from sealed F0 arrays."""
import hashlib
import json
from pathlib import Path

import numpy as np

HERE=Path(__file__).resolve().parent
WORK=HERE.parents[5]/'work/dec02-spectrum/music-period-trajectory/performance-stems'


def checked(path,expected=None):
    with path.open('rb') as f:
        actual=hashlib.file_digest(f,'sha256').hexdigest()
    if expected is not None and expected!=actual:
        raise ValueError(path)
    return actual


def read(name):
    return json.loads((WORK/name).read_bytes())


def load(row):
    path=WORK/row['file']
    checked(path,row['sha256'])
    return np.load(path,allow_pickle=False)


def independent(query,truth,shift=0,octave=0,fold=False):
    n=hits=0
    for i,v in enumerate(query):
        target=truth[(i+shift)%len(truth)]
        if np.isfinite(v) and np.isfinite(target):
            cents=1200*np.log2(float(v)/float(target))+1200*octave
            if fold: cents-=1200*round(cents/1200)
            n+=1
            hits+=int(abs(cents)<=100)
    return n,hits


def main():
    result=read('results.json')
    for seal,digest in result['seals'].items():
        checked(WORK/(seal+'-seal.json'),digest)
    arms=('signed','ordered','tcx')
    tests={'match':(0,0,False),'early':(-100,0,False),'late':(100,0,False),
           'octave_minus':(0,-1,False),'octave_plus':(0,1,False),'folded':(0,0,True)}
    qseal=read('query-seal.json')['rows']; sseal=read('performance-target-seal.json')['rows']
    cseal=read('controls-target-seal.json')['rows']; pseal=read('probe-seal.json')['rows']
    checks=0
    def test(q,t,metrics):
        nonlocal checks
        for k,args in tests.items():
            n,hits=independent(q,t,*args)
            assert (n,hits)==(metrics[k]['joint_words'],metrics[k]['hits'])
            checks+=1
    for key,row in result['sections'].items():
        with load(qseal[key]) as q,load(sseal[key]) as source:
            for arm in arms:
                for role in ('voice','bass'):
                    test(q[arm],source[role],row['arms'][arm][role])
    for key,row in read('probe-key.json').items():
        q=load(pseal[key])
        with load(cseal[row['song']]) as source:
            r=result['calibration']['tracks'][key]['separated']
            for role in ('voice','bass'):
                test(q,source[role],r[role])
    assert checks==444
    receipt=dict(result_sha256=checked(WORK/'results.json'),checks=checks,
                 details='252 performance and 192 known-stem probe exact hit/denominator pairs recomputed with scalar loops on frozen pYIN and ordered query tracks.')
    (HERE/'verification.json').write_text(json.dumps(receipt,indent=2)+'\n')


if __name__=='__main__':
    main()
