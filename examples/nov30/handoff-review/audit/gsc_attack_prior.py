"""E3: the handoff's Stage-1 prior 'p3 & 1 (IND_GSC_ATTACK, frame bit 39) is almost always 0 in
INACTIVE GSC (mode 0x74..0x77) frames, and constant within a role'.

    python3 work/handoff-check/audit/gsc_attack_prior.py   -> gsc_attack_prior.json

Source derivation (13.2 kbps SWB INACTIVE, core 11.6 kbps): bits 0-4 signalling index 14,
bit 5 SWB BWE/TBE bit, bits 6-36 LSF (31), bits 37-38 mid-LSF (2), bit 39 = decod_audio()'s
first read = attack_flag (lib_dec/gs_dec.c).  Frame bit 39 = LSB of frame byte 4 = payload
byte 3 = mask index j1.  Data: exact plaintext of roles 0 and 1 (ks[0..15] all CRC-supported)
in the DEV captures.  Control: the other 7 bits of frame byte 4 and bit 39 in non-GSC frames.
"""
import json
import sys
from pathlib import Path

import numpy as np

from dev_load import dev_groups

sys.path.insert(0, '/home/user/kcbs-drm/scripts')
from evs_candidates import group_frames_from_du, known_mask_from_text, unmask_group  # noqa: E402

OUT = Path(__file__).resolve().parent / 'gsc_attack_prior.json'
G, K = dev_groups()
rows = []   # (counter, role, cycle, mode, byte4)
for c, k in K.items():
    if c not in G:
        continue
    fr = group_frames_from_du(G[c])
    m, kn = known_mask_from_text(k)
    p = unmask_group(fr, m, kn)
    for f in range(60):
        r = f % 4
        if r > 1:
            continue
        rows.append((c, r, f // 4, int(p[f, 0]), int(p[f, 4])))
a = np.array(rows, np.int64)
gsc = (a[:, 3] >= 0x74) & (a[:, 3] <= 0x77)
res = {'groups_with_full_ks_and_complete': int(len({r[0] for r in rows})), 'frames_role0_role1': int(len(a))}
for r in (0, 1):
    s = gsc & (a[:, 1] == r)
    b = a[s, 4]
    res['role%d' % r] = {
        'gsc_frames': int(s.sum()),
        'bit39_ones': int((b & 1).sum()),
        'other_bits_of_frame_byte4_one_fraction': [float(((b >> k) & 1).mean()) if len(b) else None for k in range(1, 8)],
    }
    # consistency within a role and group (handoff: consecutive GSC frames of a role agree)
    per = {}
    for c, rr, cyc, mode, b4 in a[s]:
        per.setdefault(int(c), []).append(int(b4 & 1))
    multi = [v for v in per.values() if len(v) >= 2]
    res['role%d' % r]['groups_with_2plus_gsc_frames'] = len(multi)
    res['role%d' % r]['groups_where_bit39_not_constant'] = int(sum(len(set(v)) > 1 for v in multi))
ng = ~gsc
res['non_gsc_frames_bit39_one_fraction'] = float((a[ng, 4] & 1).mean())
modes = {}
for mm in range(0x74, 0x78):
    s = a[:, 3] == mm
    modes['%02x' % mm] = [int(s.sum()), int((a[s, 4] & 1).sum())]
res['by_mode_frames_and_bit39_ones'] = modes
json.dump(res, open(OUT, 'w'), indent=1)
print(json.dumps(res, indent=1))
