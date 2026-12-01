"""Positive/negative controls for the termination-capturing probe and the canonical-termination test.

    python3 work/handoff-check/synthetic/control_termination.py

1. Equality: hq_pulse_probe_term gives records identical to work/handoff-check/probe/hq_pulse_probe
   (every field except pad0 and flags bits 64/128) on the 1500-frame nov27-programme encode.
2. Positive control: every LR-MDCT frame of every music + speech source encoded by stock EVS_cod
   must pass canonical_termination() (it is a property of the encoder).
3. Positive control on broadcast data: role-0 frames of the 05:00 KST dump with full CRC-supported
   ks[0..10] (all 11 role-0 mask bytes known).
4. Negative control: the same genuine F8 frames with uniformly random late bytes j7..j10
   (frame bytes 22, 25, 28, 31) -> per-frame pass rate.
5. Distribution of the TCQ block end (handoff's 'end') for F8 frames: 254 vs 255 vs other.
Writes results/control_termination.json.
"""
import sys
from collections import Counter
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from common import (STREAMS, PulseProbe, term_probe, canonical_termination, KIND_PULSES, KEYED,  # noqa: E402
                    json_dump, sha256, TERM_BINARY)

sys.path.insert(0, str(HERE.parent))


def main():
    rng = np.random.default_rng(11)
    out = {'term_binary_sha256': sha256(TERM_BINARY)}
    (HERE/'results').mkdir(exist_ok=True)
    srcs = sorted(STREAMS.glob('*/*.npz'))
    with term_probe() as tp:
        # 1. equality with the original probe
        eq_src = STREAMS/'eval/nov27-programme.npz'
        fr = np.load(eq_src)['frames'][:1500]
        with PulseProbe() as op:
            a = op.light(fr, chain=True)
        b = tp.light(fr, chain=True)
        diff_fields = []
        for name in a.dtype.names:
            if name in ('pad0', 'flags'):
                continue
            if not np.array_equal(a[name], b[name]):
                diff_fields.append(name)
        flags_eq = bool(np.array_equal(a['flags'], b['flags'] & ~np.int16(64 | 128)))
        out['equality'] = dict(source=eq_src.name, frames=len(fr), differing_fields=diff_fields,
                               flags_equal_after_masking_64_128=flags_eq,
                               lr_frames=int((a['kind'] == KIND_PULSES).sum()))
        print(out['equality'], flush=True)

        # 2. positive control on all encodes
        per_src, all_end, f8_recs, f8_frames = [], Counter(), [], []
        for p in srcs:
            fr = np.load(p)['frames'].astype(np.uint8)
            rec = tp.light(fr, chain=True)
            lr = rec['kind'] == KIND_PULSES
            c = canonical_termination(rec[lr], fr[lr])
            f8 = lr & (fr[:, 0] == 0xF8)
            ends = Counter(rec['bit_tcq_block_end'][f8 & (rec['is_transient'] == 0)].tolist())
            all_end.update(ends)
            per_src.append(dict(source=p.parent.name + '/' + p.stem, frames=len(fr), lr_frames=int(lr.sum()),
                                f8_frames=int(f8.sum()), canonical_ok=int(c['ok'].sum()),
                                reg_fail=int((~c['reg_ok']).sum()), tail_fail=int((~c['tail_ok']).sum()),
                                overflow=int(c['overflow'].sum()),
                                mode_bytes_lr=dict(Counter('%02x' % m for m in fr[lr, 0])),
                                f8_stationary_block_end=dict(sorted(ends.items()))))
            print(per_src[-1], flush=True)
            idx = np.flatnonzero(f8 & (rec['is_transient'] == 0))
            f8_frames.append(fr[idx])
            f8_recs.append(rec[idx])
        out['encodes'] = per_src
        tot_lr = sum(r['lr_frames'] for r in per_src)
        tot_ok = sum(r['canonical_ok'] for r in per_src)
        out['encodes_total'] = dict(lr_frames=tot_lr, canonical_ok=tot_ok,
                                    f8_stationary_block_end=dict(sorted(all_end.items())))
        n_end = sum(all_end.values())
        out['encodes_total']['f8_stationary_end_fraction'] = {
            '<=254': round(sum(v for k, v in all_end.items() if k <= 254)/n_end, 4),
            '==255': round(all_end.get(255, 0)/n_end, 4),
            '>=256': round(sum(v for k, v in all_end.items() if k >= 256)/n_end, 4)}
        print(out['encodes_total'], flush=True)

        # 3. broadcast role-0 frames (CRC-supported ks[0..10])
        from load import load_groups
        from evs_candidates import group_frames_from_du
        G, KS = load_groups()
        bf = []
        for cnt, du in G.items():
            if cnt not in KS:
                continue
            ks, crc = KS[cnt]
            if not np.all(crc[:11]):
                continue
            fr = group_frames_from_du(du)[0::4].copy()          # role-0 frames (15)
            fr[:, 1 + KEYED] ^= np.asarray(ks[:11], np.uint8)
            bf.append(fr)
        bf = np.concatenate(bf) if bf else np.zeros((0, 33), np.uint8)
        rec = tp.light(bf)
        lr = rec['kind'] == KIND_PULSES
        c = canonical_termination(rec[lr], bf[lr])
        f8 = lr & (bf[:, 0] == 0xF8) & (rec['is_transient'] == 0)
        out['broadcast_role0'] = dict(groups=len(bf)//15, frames=len(bf), lr_frames=int(lr.sum()),
                                      canonical_ok=int(c['ok'].sum()), overflow=int(c['overflow'].sum()),
                                      f8_stationary_block_end=dict(sorted(Counter(rec['bit_tcq_block_end'][f8].tolist()).items())))
        print(out['broadcast_role0'], flush=True)

        # 4. negative control: random late bytes on genuine stationary F8 frames
        F = np.concatenate(f8_frames)
        sel = rng.choice(len(F), size=min(20000, len(F)), replace=False)
        F = F[sel].copy()
        late = [1 + 3*j for j in (7, 8, 9, 10)]
        F[:, late] = rng.integers(0, 256, (len(F), 4))
        rec = tp.light(F)
        lr = rec['kind'] == KIND_PULSES
        c = canonical_termination(rec, F)
        out['negative_random_j7_j10'] = dict(frames=len(F), lr_frames=int(lr.sum()),
                                             pass_rate=round(float(c['ok'][lr].mean()), 4),
                                             reg_ok_rate=round(float(c['reg_ok'][lr].mean()), 4),
                                             tail_ok_rate=round(float(c['tail_ok'][lr].mean()), 4))
        # only j10 random (bits 248..255): how much of the constraint sits in p30
        F2 = np.concatenate(f8_frames)[sel].copy()
        F2[:, 31] = rng.integers(0, 256, len(F2))
        rec2 = tp.light(F2)
        c2 = canonical_termination(rec2, F2)
        out['negative_random_j10_only'] = dict(frames=len(F2),
                                               pass_rate=round(float(c2['ok'][rec2['kind'] == KIND_PULSES].mean()), 4))
        print(out['negative_random_j7_j10'], out['negative_random_j10_only'], flush=True)
    json_dump(out, HERE/'results'/'control_termination.json')


if __name__ == '__main__':
    main()
