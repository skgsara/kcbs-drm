#!/usr/bin/env python3
"""D8 check (PLAN.md section 4): the K=256 both-capture refit has the same densities and prior as v3 (same data, same
seed), compared exactly as analyse.densities_equal does for wider.json `densities_equal_v3_refit`; writes the weights.

    python3 check_model.py MODEL.pkl OUT.json
"""
import json
from pathlib import Path
import pickle
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT/'examples/dec03/lsf-pair'))
sys.path.insert(0, str(ROOT/'examples/dec03/v4-k64'))
V3 = ROOT/'work/dec03-rerank/model-v3-signed-nostatic.pkl'
K64 = ROOT/'work/v4-k64/analyse/model-k64-signed-nostatic.pkl'


def densities_equal(a, b):                      # analyse.densities_equal, statement for statement
    def gm(x, y):
        return all(np.array_equal(getattr(x, f), getattr(y, f)) for f in ('weights_', 'means_', 'covariances_', 'precisions_cholesky_'))
    ok = gm(a['static'], b['static']) and set(a['pair']) == set(b['pair']) and all(gm(a['pair'][L], b['pair'][L]) for L in a['pair'])
    return bool(ok and set(a['prior']) == set(b['prior']) and all(np.array_equal(a['prior'][f], b['prior'][f]) for f in a['prior']))


def main():
    m = pickle.load(open(sys.argv[1], 'rb'))
    v3 = pickle.load(open(V3, 'rb'))
    k64 = pickle.load(open(K64, 'rb'))
    r = dict(model=sys.argv[1], densities_equal_v3=densities_equal(m, v3), densities_equal_k64_refit=densities_equal(m, k64),
             same_options=dict(caps=m['caps'] == v3['caps'], lag2=m['lag2'] == v3['lag2'], signed=m['signed'] == v3['signed'],
                               drop=m['drop'] == v3['drop'], feats=list(m['feats']) == list(v3['feats'])),
             weights_k256=dict(zip(m['feats'], np.asarray(m['w']).tolist())),
             weights_v3=dict(zip(v3['feats'], np.asarray(v3['w']).tolist())),
             weights_k64_refit=dict(zip(k64['feats'], np.asarray(k64['w']).tolist())))
    r['pass'] = bool(r['densities_equal_v3'] and all(r['same_options'].values()))
    Path(sys.argv[2]).write_text(json.dumps(r, indent=1))
    print('model check', 'PASS' if r['pass'] else 'FAIL', json.dumps(r['weights_k256']))
    sys.exit(0 if r['pass'] else 1)


if __name__ == '__main__':
    main()
