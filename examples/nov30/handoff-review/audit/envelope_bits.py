"""E7: where do the 22-band envelope and the TCQ block start/end on exact DEV role-0 0xF8 frames?

    python3 work/handoff-check/audit/envelope_bits.py   -> envelope_bits.json
Frame bits are counted from the mode byte's MSB (bit 0); payload byte p starts at bit 8 + 8p,
so p12 starts at bit 104, p21 at 176, p30 at 248.
"""
import json, sys
from pathlib import Path
import numpy as np
from dev_load import dev_groups
sys.path.insert(0, '/home/user/kcbs-drm/scripts'); sys.path.insert(0, '/home/user/kcbs-drm/work/handoff-check/probe')
from evs_candidates import group_frames_from_du, known_mask_from_text, unmask_group
from pulse import PulseProbe, KIND_PULSES
G, K = dev_groups()
T = []
for c in sorted(K):
    if c in G:
        p = unmask_group(group_frames_from_du(G[c]), *known_mask_from_text(K[c]))
        T += [p[f] for f in range(0, 60, 4) if p[f, 0] == 0xF8]
T = np.array(T, np.uint8)
with PulseProbe() as pp:
    rec = pp.light(T)
v = (rec['kind'] == KIND_PULSES)
nt = v & (rec['is_transient'] == 0)
tr = v & (rec['is_transient'] == 1)
def q(x):
    return {'min': int(x.min()), 'p1': float(np.percentile(x, 1)), 'median': float(np.median(x)), 'p99': float(np.percentile(x, 99)), 'max': int(x.max())}
res = {'frames': int(len(T)), 'nontransient_reaching_tcq': int(nt.sum()), 'transient_reaching_tcq': int(tr.sum()),
       'bit_hq_start_values': sorted(set(int(x) for x in rec['bit_hq_start'][v])),
       'bit_env_start_values_nontransient': sorted(set(int(x) for x in rec['bit_env_start'][nt])),
       'env_end_nontransient': q(rec['bit_env_end'][nt]), 'env_end_transient': q(rec['bit_env_end'][tr]) if tr.any() else None,
       'frac_env_end_gt_104_nontransient': float((rec['bit_env_end'][nt] > 104).mean()),
       'tcq_start_nontransient': q(rec['bit_tcq_start'][nt]),
       'frac_tcq_start_gt_104_nontransient': float((rec['bit_tcq_start'][nt] > 104).mean()),
       'tcq_block_end_hist': {str(a): int(b) for a, b in zip(*np.unique(rec['bit_tcq_block_end'][v], return_counts=True))},
       'frac_block_end_le_254': float((rec['bit_tcq_block_end'][v] <= 254).mean()),
       'bands_nontransient': sorted(set(int(x) for x in rec['bands'][nt])), 'bands_transient': sorted(set(int(x) for x in rec['bands'][tr]))}
json.dump(res, open(Path(__file__).resolve().parent / 'envelope_bits.json', 'w'), indent=1)
print(json.dumps(res, indent=1))
