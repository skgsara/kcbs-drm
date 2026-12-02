"""Fit speaker-disjoint ridge classifiers from the registered donor cohort."""
import argparse
import json
from pathlib import Path

import numpy as np
from sklearn.linear_model import Ridge

from data import PROTOCOL_HASH, cohort, read
from features import ARMS, direct_features


def fit(x, y):
    x = np.stack(x).astype(np.float64)
    mean, scale = x.mean(axis=0), np.maximum(.05, x.std(axis=0))
    normalized = np.clip((x-mean)/scale, -6, 6)
    ridge = Ridge(alpha=100., solver='cholesky').fit(normalized, 2*np.asarray(y)-1)
    return mean, scale, ridge.coef_, ridge.intercept_


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('fold', type=int, choices=range(3))
    p.add_argument('output', type=Path)
    args=p.parse_args()
    donors=[r for r in cohort() if r['fold'] != args.fold]
    prepared = [direct_features(read(r)) for r in donors]
    model = {}
    for arm in ARMS:
        weights = fit([x[arm] for x in prepared], [r['label'] for r in donors])
        for k, values in zip(('mean','scale','coef','intercept'),weights,strict=True):
            model[arm+'_'+k] = values
    metadata = dict(format='ravdess-sentence-ridge-v1', protocol_sha256=PROTOCOL_HASH,
                    donor_actors=sorted({r['actor'] for r in donors}), donor_sources=[r['sha256'] for r in donors])
    with args.output.open('xb') as target:
        np.savez_compressed(target,metadata=json.dumps(metadata),**model)


if __name__ == '__main__':
    main()
