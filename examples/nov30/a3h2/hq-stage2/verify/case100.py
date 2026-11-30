"""Verifier: details of the new-role wrong accept (case 100, no floor) from verify/results/rerun/new_case100.npz.
    PYTHONDONTWRITEBYTECODE=1 python3 work/a3h2/hq-stage2/verify/case100.py -> verify/results/case100.json"""
import json
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
Z = np.load(ROOT/'work/a3h/beam/results/cases.npz')
ROWS = json.loads((ROOT/'work/a3h/beam/results/cases.json').read_text())['rows']
z = np.load(HERE/'results/rerun/new_case100.npz')
M = np.concatenate([z[k] for k in z if k.endswith('_masks')]).astype(int)
P = np.concatenate([z[k] for k in z if k.endswith('_prev')]).astype(float)
S = np.concatenate([z[k] for k in z if k.endswith('_self')]).astype(float)
truth = Z['mask'][ROWS[100]['gid']][1].astype(int)
o = np.argsort(-P)
sel = o[0]
d = json.loads([l for l in open(HERE/'results/rerun_new.jsonl') if json.loads(l)['id'] == 100][0])
out = dict(id=100, source=ROWS[100]['source'], n_survivors=int(len(M)), truth_prefix_handed_on=d['truth_prefix_handed_on'],
           rank56_S176=d['stage2']['rank56_S176'],
           survivors=[dict(mask=''.join('%02x' % b for b in M[i]), prev=round(P[i], 4), self=round(S[i], 4),
                           bytes_differing_from_truth=[j for j in range(5, 11) if M[i][j] != truth[j]]) for i in o],
           selected_prev=round(P[sel], 4), floor=0.85152,
           truth_mask=''.join('%02x' % b for b in truth))
(HERE/'results/case100.json').write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
