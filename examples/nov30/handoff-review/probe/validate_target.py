"""Validation of hq_pulse_probe on group 43752489 (0x029b97e9) under the claimed full key.

    python3 work/handoff-check/probe/validate_target.py

(a) STREAM PCM == evs_candidate_decoder FEED PCM == stock EVS_dec PCM (bit for bit) for
    history (43752488, role-0 frames only, other roles erased) + the 60 target frames;
    also == work/handoff-check/pcm_claimed_all4.npy (earlier session) for the target.
(b) STREAM pulses vs LIGHT (from reset, per frame), LIGHT with the STREAM context,
    LIGHT chain over the same sequence; LIGHT vs LIGHT noskip; rate independence.
(c) Per-frame summary of the role-0 HQ frames (exact truth: CRC-supported ks[0..10]).
Writes results/target_validation.json and results/target_frames.tsv.
"""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
from load import load_groups, claim_mask, TARGET, DUMP, KEYS  # noqa: E402
from evs_candidates import (CandidateDecoder, group_frames_from_du, known_mask_from_text,  # noqa: E402
                            unmask_group, write_g192)
from pulse import PulseProbe, pulse_matrix, ctx_from_stream, band_energies, band_horizon  # noqa: E402

ROOT = HERE.parents[2]
EVS_DEC = ROOT/'work/evs_gcc_independent/EVS_dec'
OUT = HERE/'results'


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def same_pulses(a, b, fields=('kind', 'pulses', 'pulses_raw', 'band_energy', 'bands', 'hqswb_clas',
                              'bit_tcq_start', 'tcq_bits', 'ar_loaded', 'band_start', 'band_width',
                              'npulses', 'band_ar_loaded', 'bit_hq_end', 'ber_hq')):
    """Per-frame bool: identical probe outputs on frames where either reached hq_lr_dec."""
    ok = np.ones(len(a), bool)
    for f in fields:
        x, y = a[f], b[f]
        eq = (x == y) if x.ndim == 1 else (x == y).reshape(len(x), -1).all(1)
        ok &= eq
    return ok


def main():
    OUT.mkdir(exist_ok=True)
    G, KS = load_groups()
    fr = group_frames_from_du(G[TARGET])
    plain = unmask_group(fr, claim_mask(), np.ones((4, 11), bool))
    hc = TARGET - 1
    hm, hk = known_mask_from_text(KS[hc][0])
    hist = unmask_group(group_frames_from_du(G[hc]), hm, hk)
    hgood = np.zeros(60, bool)
    hgood[0::4] = True
    seq = np.concatenate([hist, plain])
    good = np.concatenate([hgood, np.ones(60, bool)])
    res = dict(inputs=dict(dump=DUMP, dump_sha256=sha(DUMP), keys=KEYS, keys_sha256=sha(KEYS),
                           target=TARGET, history_counter=hc,
                           claimed_mask=[bytes(r).hex() for r in claim_mask()],
                           probe_sha256=sha(HERE/'hq_pulse_probe'), evs_dec_sha256=sha(EVS_DEC)))

    # ---------------- (a) PCM exactness ----------------
    with PulseProbe(rate=48000) as pp:
        rec, pcm = pp.stream(seq, good)
    with CandidateDecoder(rate=48000, jobs=1) as cd:
        pcm_cd, diag_cd = cd.feed(seq, good)
    with tempfile.TemporaryDirectory() as tmp:
        g192 = Path(tmp)/'in.192'
        raw = Path(tmp)/'out.raw'
        write_g192(g192, seq, good)
        subprocess.run([str(EVS_DEC), '-q', '-no_delay_cmp', '48', str(g192), str(raw)], check=True,
                       capture_output=True)
        pcm_ref = np.fromfile(raw, '<i2').reshape(-1, 960)
    old = np.load(HERE.parent/'pcm_claimed_all4.npy')
    a = dict(frames=int(len(seq)), samples=int(pcm.size),
             probe_vs_candidate_identical=bool(np.array_equal(pcm, pcm_cd)),
             probe_vs_EVS_dec_identical=bool(pcm_ref.shape == pcm.shape and np.array_equal(pcm, pcm_ref)),
             probe_target_vs_pcm_claimed_all4_identical=bool(np.array_equal(pcm[60:], old)),
             diag_bfi_out_identical=bool(np.array_equal(rec['bfi_out'], diag_cd['bfi_out'])),
             diag_ber_identical=bool(np.array_equal(rec['ber_detect'], diag_cd['ber_detect'])),
             diag_next_bit_pos_identical=bool(np.array_equal(rec['next_bit_pos'], diag_cd['next_bit_pos'])),
             target_flags=dict(bfi_out=int(rec['bfi_out'][60:].sum()), ber_detect=int(rec['ber_detect'][60:].sum()),
                               clip_count=int(rec['clip_count'][60:].sum())))
    res['a_pcm'] = a
    print('(a)', json.dumps(a))

    # ---------------- (b) stateful vs stateless ----------------
    tgt = rec[60:]
    with PulseProbe(rate=48000) as pp:
        light_reset = pp.light(plain)
        light_ctx = pp.light(plain, ctx=ctx_from_stream(rec)[60:])
        light_chain = pp.light(seq, good, chain=True)[60:]
        light_noskip = pp.light(plain, noskip=True)
        # the target group alone, from a reset stream
        pp.reset_stream()
        rec_alone, _ = pp.stream(plain, pcm=False)
    hq = tgt['kind'] == 1
    b = dict(hq_frames=int(hq.sum()),
             spt_shortened_frames=int((tgt['spt_shortened'][hq] != 0).sum()),
             frames_with_nonzero_prev_peak_in=int((tgt['prev_peak_in'][hq] != 0).any(1).sum()),
             light_reset_equal=int(same_pulses(tgt, light_reset)[hq].sum()),
             light_ctx_equal=int(same_pulses(tgt, light_ctx)[hq].sum()),
             light_chain_equal=int(same_pulses(tgt, light_chain)[hq].sum()),
             light_noskip_equal_light=int(same_pulses(light_reset, light_noskip).sum()),
             stream_group_alone_equal=int(same_pulses(tgt, rec_alone)[hq].sum()),
             kinds_stream=np.bincount(tgt['kind'], minlength=4).tolist(),
             kinds_light=np.bincount(light_reset['kind'], minlength=4).tolist(),
             peek_skipped_non_hq=int((light_reset['flags'] & 4 != 0).sum()),
             peek_mismatch=int((light_reset['flags'] & 16 != 0).sum()),
             noskip_non_hq_reaching_hq_lr=int(((light_noskip['stage'] > 0) & (tgt['kind'] != 1)).sum()))
    # rate independence of the pulses
    rate_eq = {}
    for rate in (8000, 16000, 32000):
        with PulseProbe(rate=rate) as pp:
            r2, _ = pp.stream(seq, good, pcm=False)
        rate_eq[rate] = int(same_pulses(rec, r2)[rec['kind'] == 1].sum())
    b['stream_pulses_equal_vs_48k_at_rate'] = rate_eq
    b['hq_frames_total_with_history'] = int((rec['kind'] == 1).sum())
    res['b_state'] = b
    print('(b)', json.dumps(b))

    # ---------------- (c) role-0 HQ frames ----------------
    rows = []
    E = band_energies(tgt)
    H = band_horizon(tgt)
    for f in range(60):
        r = tgt[f]
        if r['kind'] != 1:
            continue
        P = r['pulses']
        nb = int(r['bands'])
        rows.append(dict(frame=f, role=f % 4, cycle=f // 4, mode='%02x' % plain[f, 0], hqswb_clas=int(r['hqswb_clas']),
                         bands=nb, nz=int(r['nz']), sum_abs=int(np.abs(P).sum()), max_abs=int(np.abs(P).max()),
                         bit_env_end=int(r['bit_env_end']), bit_tcq_start=int(r['bit_tcq_start']),
                         tcq_bits=int(r['tcq_bits']), bit_tcq_block_end=int(r['bit_tcq_block_end']),
                         bit_ar_end=int(r['bit_ar_end']), bit_hq_end=int(r['bit_hq_end']),
                         ar_loaded_raw=int(r['ar_loaded_raw']), ar_loaded=int(r['ar_loaded']),
                         band_energy=[round(float(x), 3) for x in E[f, :nb]],
                         npulses=r['npulses'][:nb].tolist(),
                         band_horizon=H[f, :nb].tolist(),
                         first_bin_horizon_le_176=int(sum(int(r['band_width'][k]) for k in range(nb)
                                                          if 0 <= H[f, k] <= 176)),
                         nz_bins_horizon_le_176=int(sum(int((P[r['band_start'][k]:r['band_end'][k] + 1] != 0).sum())
                                                        for k in range(nb) if 0 <= H[f, k] <= 176))))
    res['c_hq_frames'] = rows
    with open(OUT/'target_frames.tsv', 'w') as fh:
        cols = ['frame', 'role', 'cycle', 'mode', 'hqswb_clas', 'bands', 'nz', 'sum_abs', 'max_abs', 'bit_env_end',
                'bit_tcq_start', 'tcq_bits', 'bit_tcq_block_end', 'bit_ar_end', 'bit_hq_end', 'nz_bins_horizon_le_176']
        fh.write('\t'.join(cols) + '\n')
        for row in rows:
            fh.write('\t'.join(str(row[c]) for c in cols) + '\n')
    role0 = [r for r in rows if r['role'] == 0]
    print('(c) role-0 HQ frames:')
    for r in role0:
        print('  f%02d cyc%02d clas%d bands%d nz%3d sum|p|%4d max%3d env_end%3d tcq[%3d,+%3d)=%3d ar_end%3d hq_end%3d'
              % (r['frame'], r['cycle'], r['hqswb_clas'], r['bands'], r['nz'], r['sum_abs'], r['max_abs'],
                 r['bit_env_end'], r['bit_tcq_start'], r['tcq_bits'], r['bit_tcq_block_end'], r['bit_ar_end'],
                 r['bit_hq_end']))
    (OUT/'target_validation.json').write_text(json.dumps(res, indent=1))
    np.save(OUT/'target_stream_records.npy', tgt)


if __name__ == '__main__':
    main()
