"""E4: check the handoff's section-2 transport claims on the DEV dumps.

    python3 work/handoff-check/audit/transport_check.py   -> transport_check.json

Claims checked: du[0..1] phase tags 40 00 / 40 10 / 40 20; du[662..663] = 00 00;
phase-0 du[664..667] big-endian counter (+1 per group); phase-1 du[664] = 00;
phase-2 du[697] = 00; aux96 = phase0 du[668:698] + phase1 du[665:698] + phase2 du[664:697];
DU CRC-16 poly 0x1021 init 0xFFFF xorout 0xFFFF over du[0..713], big-endian at du[714..715]
(with wrong-parameter controls).  Also the mask-position rule (offset < 128 and offset % 3 == 1
in a logical 132-byte four-frame cycle) against the README's DU layout.
"""
import binascii
import collections
import json
from pathlib import Path

import numpy as np

from dev_load import dev_dus, dev_groups

OUT = Path(__file__).resolve().parent / 'transport_check.json'


def crc_variants(b):
    b = bytes(b)
    c = binascii.crc_hqx(b, 0xFFFF)
    return {'init_ffff_xor_ffff': c ^ 0xFFFF, 'init_ffff_xor_0': c, 'init_0_xor_0': binascii.crc_hqx(b, 0),
            'init_0_xor_ffff': binascii.crc_hqx(b, 0) ^ 0xFFFF}


res = {'dumps': {}}
tot = collections.Counter()
for name, du, good, dg in dev_dus():
    ok = good & dg
    d = {'records': int(len(du)), 'packet_crc_all_good': int(good.sum()), 'du_crc_good_given_packets': int((good & dg).sum())}
    # CRC parameter controls on DUs whose four packet CRCs pass
    cv = collections.Counter()
    for x in du[good]:
        stored_be = int.from_bytes(bytes(x[714:716]), 'big')
        stored_le = int.from_bytes(bytes(x[714:716]), 'little')
        for k, v in crc_variants(x[:714]).items():
            cv[k + '_be'] += v == stored_be
            cv[k + '_le'] += v == stored_le
    d['crc_variant_matches_over_packet_good_DUs'] = dict(cv)
    sel = du[ok]
    tags = collections.Counter((int(a), int(b)) for a, b in sel[:, :2])
    d['du0_du1_tags'] = {'%02x %02x' % k: v for k, v in sorted(tags.items())}
    d['du662_663_zero'] = int((sel[:, 662:664] == 0).all(1).sum())
    ph = sel[:, 1] >> 4
    d['phase1_du664_zero'] = [int((sel[ph == 1, 664] == 0).sum()), int((ph == 1).sum())]
    d['phase2_du697_zero'] = [int((sel[ph == 2, 697] == 0).sum()), int((ph == 2).sum())]
    d['phase0_n'] = int((ph == 0).sum())
    res['dumps'][name] = d

G, K = dev_groups()
cs = sorted(G)
steps = collections.Counter(int(b - a) for a, b in zip(cs, cs[1:]))
res['groups_complete'] = len(G)
res['counter_steps_between_consecutive_complete_groups'] = {str(k): v for k, v in sorted(steps.items())[:8]}
# aux96 and its bit balance; distinctness
aux = np.stack([np.concatenate([g[0, 668:698], g[1, 665:698], g[2, 664:697]]) for g in G.values()])
res['aux96_len'] = int(aux.shape[1])
res['aux96_distinct'] = [int(len({bytes(a) for a in aux})), int(len(aux))]
res['aux96_bit_one_fraction'] = float(np.unpackbits(aux).mean())
# handoff's 34-byte "aux region" du[664..697] minus counter/zero bytes = 30 + 33 + 33
res['aux96_matches_handoff_partition'] = (30 + 33 + 33) == aux.shape[1]

# Mask-position rule: logical 132-byte cycle (4 x 33-byte frames, frame byte 0 = mode byte)
masked = [(o // 33, (o % 33) - 1) for o in range(132) if o < 128 and o % 3 == 1]
res['mask_rule_positions'] = len(masked)
res['mask_rule_all_payload_bytes_3j'] = all(p >= 0 and p % 3 == 0 for _, p in masked)
res['mask_rule_role3_j10_masked'] = (3, 30) in masked
res['mask_rule_per_role'] = dict(collections.Counter(r for r, _ in masked))
# README DU layout: payload of role r in cycle c at 7 + 33 r + 131 c (role 0 mode byte at du[2+c])
du_off = sorted(7 + 33 * r + p for r, p in masked)
res['mask_rule_du_offsets_in_cycle'] = [du_off[0], du_off[-1], len(du_off), all((o - 7) % 3 == 0 for o in du_off)]
json.dump(res, open(OUT, 'w'), indent=1)
print(json.dumps(res, indent=1))
