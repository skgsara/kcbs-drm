"""Show variability of matched calibration across the three original stock erasure draws."""
import argparse
import json
from pathlib import Path
import numpy as np
from run import PERCENTS,SEEDS,equivalent,save,sha


def measure(results):
    data=json.loads(results.read_bytes())
    out={}
    for name,readings in data['cohorts'].items():
        rows=[r for k,r in readings.items() if k!='full_programme']
        out[name]={}
        for arm in ('source','candidate'):
            table=[]
            for i,seed in enumerate(SEEDS):
                ratios=[];pass25=0
                for r in rows:
                    curve=[r['curve_seed_scores'][str(p)][i] for p in PERCENTS]
                    y=r['arms'][arm]['estoi']
                    pass25+=int(y>=curve[1])
                    v=equivalent(curve,y)['percent']
                    ratios.append(np.inf if v is None else v)
                med=np.median(ratios)
                table.append(dict(seed=seed,median_equivalent=float(med) if np.isfinite(med) else None,
                                  beyond_75=int(np.isinf(ratios).sum()),meets_25=pass25))
            out[name][arm]=table
    return dict(primary_input_sha256=sha(results),cohorts=out)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('results',type=Path);p.add_argument('out',type=Path)
    a=p.parse_args();save(a.out,measure(a.results))
