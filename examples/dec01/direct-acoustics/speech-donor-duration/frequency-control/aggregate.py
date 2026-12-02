"""Summarize all fixed region replacements and uniform error corrections."""
import argparse
from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path

import numpy as np

HERE=Path(__file__).resolve().parent
SOURCES=('librivox-ko-hyun-01','librivox-en-spc160-duringmusic','librivox-en-spc160-withaflower',
         'librivox-en-spc160-anticipation','s02','s11','s27','s36')
REGIONS=('0_to_500_hz','500_to_1500_hz','1500_to_4000_hz','4000_to_16000_hz')
WIDTHS=(5,7,7,13)
MASKS=tuple(f'mask_{m:02d}' for m in range(16))
FRACTIONS={0:'mask_00',.25:'mix_25',.5:'mix_50',.75:'mix_75',1:'mask_15'}
PROTOCOL='a1949453b5cb4bc7e85f0e8c1d910885587dd3473281e8dbae6a987715cb0947'


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def contributions(arms, metric):
    effects=np.zeros(4)
    for order in permutations(range(4)):
        mask=0
        for region in order:
            added=mask | (1<<region)
            effects[region]+=(arms[MASKS[added]][metric] - arms[MASKS[mask]][metric])/24
            mask=added
    if not np.isclose(effects.sum(),arms[MASKS[-1]][metric]-arms[MASKS[0]][metric],atol=1e-12,rtol=0):
        raise ValueError('region contributions do not sum to the endpoint gap')
    return {r:float(e) for r,e in zip(REGIONS,effects,strict=True)}


def summarize(sources, metric):
    by_arm={}
    for k in (*MASKS,'mix_25','mix_50','mix_75'):
        v=[sources[name]['arms'][k][metric] for name in SOURCES]
        by_arm[k]=dict(hyun=v[0],a1_median=float(np.median(v[:4])),seoul_median=float(np.median(v[4:])),
                       seoul_worst=min(v[4:]), lowest_of_all=min(v),reaching_060=sum(x>=.60 for x in v))
    tests={'hyun_and_a1_median':lambda d:min(d['hyun'],d['a1_median'])>=.60,
           'hyun':lambda d:d['hyun']>=.60, 'a1_median':lambda d:d['a1_median']>=.60,
           'seoul_median':lambda d:d['seoul_median']>=.60,'seoul_worst':lambda d:d['seoul_worst']>=.60}
    minimum={}
    for label,test in tests.items():
        qualifying=[i for i,k in enumerate(MASKS) if test(by_arm[k])]
        def size(mask):
            return sum(w for i,w in enumerate(WIDTHS) if mask&(1<<i))
        least=min(map(size,qualifying),default=None)
        minimum[label]=dict(minimum_true_column_count=least,
                            minimum_count_masks=[m for m in qualifying if size(m)==least],
                            all_qualifying_masks=qualifying,
                            minimum_uniform_fraction=next((f for f,k in FRACTIONS.items() if test(by_arm[k])),None))
    individual={name:contributions(source['arms'],metric) for name,source in sources.items()}
    medians={p:{r:float(np.median([individual[n][r] for n in names])) for r in REGIONS}
             for p,names in [('a1',SOURCES[:4]),('seoul',SOURCES[4:])]}
    return dict(by_arm=by_arm, thresholds=minimum, shapley_by_source=individual,median_shapley_by_cohort=medians)


def run(directory, output):
    if digest(HERE/'protocol.md')!=PROTOCOL:
        raise ValueError('unregistered design')
    sources={}
    receipts={}
    for name in SOURCES:
        path=directory/(name+'.json')
        row=json.loads(path.read_bytes())
        if row['source']!=name or row['protocol_sha256']!=PROTOCOL or set(row['arms'])!=set(MASKS)|{'mix_25','mix_50','mix_75'}:
            raise ValueError(f'incomplete or inconsistent study receipt for {name}')
        sources[name]=row
        receipts[name]=digest(path)
    scores={name:summarize(sources,name) for name in ('pcm16_estoi','unscaled_estoi')}
    result=dict(protocol_sha256=PROTOCOL,aggregate_code_sha256=digest(Path(__file__)),
                source_receipts_sha256=receipts, regions={name:width for name,width in zip(REGIONS,WIDTHS,strict=True)},
                summary=scores, sources=sources)
    with output.open('x') as f:
        json.dump(result,f,indent=2,allow_nan=False)
        f.write('\n')
    print(json.dumps(scores['pcm16_estoi']['thresholds']),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('directory',type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args();run(a.directory,a.output)
