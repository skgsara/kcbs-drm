"""Exactness check of envdec.c (envelope + per-band horizons) against the probe
(the reference decoder with hooks), and calibration of bq0.

    python3 validate_envdec.py      # -> results/validate_envdec.json

1. Real frames: every 0xF8 frame of role 0 (full key) and role 1 (j0..j4 known, j5..j10
   left as received) of every full-keyed group; probe LIGHT from reset.
2. Random frames: 20,000 frames with mode 0xF8 and uniformly random payload.
3. Horizon check: for 3,000 random frames and 3,000 real frames, every band k: re-randomise
   all bits >= h[k] (16 draws) and require that band k's energy (probe) is unchanged;
   and require that bits < env_end fix the whole envelope.
Compares band_energy[0..21], bit_env_start, bit_env_end, BER exits (kind 2 at the energy
check) and the class bit.
"""
import json
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from common import load_all, envdec, energies, energy_ber, NCYC  # noqa: E402
from pulse import PulseProbe  # noqa: E402


def probe_env(pp, frames):
    rec = pp.light(frames.reshape(-1, 33), stop_at_pulses=True)
    return rec


def compare(dec, rec, bq0):
    """Per-frame agreement flags between envdec and probe records (non-transient only)."""
    E = energies(dec, bq0)
    have = rec['stage'] >= 3
    Ep = rec['band_energy'][:, :22].astype(np.float64)
    norm = (dec['status'] == 0)
    res = {}
    res['n'] = int(len(rec))
    res['n_transient_bit'] = int((dec['status'] == 1).sum())
    res['probe_is_transient_agrees'] = int(((rec['is_transient'] == 1) == (dec['status'] == 1))[have].sum())
    res['probe_have_env'] = int(have.sum())
    sel = norm & have
    res['n_normal_with_env'] = int(sel.sum())
    res['bands22'] = int((rec['bands'][sel] == 22).sum())
    res['energy_exact'] = int((Ep[sel] == E[sel]).all(1).sum())
    res['env_start_eq'] = int((rec['bit_env_start'][sel] == dec['env_start'][sel]).sum())
    res['env_end_eq'] = int((rec['bit_env_end'][sel] == dec['env_end'][sel]).sum())
    # BER exit at the energy range check (kind 2 and stage == envelope) vs our prediction
    ours_ber = energy_ber(E).any(1) | (dec['ber'] == 1)
    # probe: hq_lr_dec returned before the TCQ (kind 2) with BER_detect set.  This also
    # includes the bit_budget < 2 exit (hq_lr_dec.c:208), which our envelope check cannot see.
    probe_ber = (rec['kind'] == 2) & (rec['ber_hq'] == 1)
    res['ber_pred_eq'] = int((ours_ber[sel] == probe_ber[sel]).sum())
    res['ber_probe_frames'] = int(probe_ber[sel].sum())
    res['ber_ours_frames'] = int(ours_ber[sel].sum())
    res['ber_probe_only'] = int((probe_ber & ~ours_ber)[sel].sum())
    res['ber_ours_only'] = int((~probe_ber & ours_ber)[sel].sum())
    bad = np.where(sel & ~((Ep == E).all(1)))[0]
    res['first_mismatch_rows'] = bad[:5].tolist()
    return res


def main():
    t0 = time.time()
    G, dup = load_all()
    real = []
    for c, g in G.items():
        if not g['full']:
            continue
        fr, ks = g['frames'], g['ks16']
        for cyc in range(NCYC):
            f0 = fr[4*cyc].copy()
            if f0[0] == 0xF8:
                for j in range(11):
                    f0[1 + 3*j] ^= ks[j]
                real.append(f0)
            f1 = fr[4*cyc + 1].copy()
            if f1[0] == 0xF8:
                for j in range(5):
                    f1[1 + 3*j] ^= ks[11 + j]
                real.append(f1)
    real = np.array(real, np.uint8)
    rng = np.random.default_rng(11)
    rnd = rng.integers(0, 256, (20000, 33)).astype(np.uint8)
    rnd[:, 0] = 0xF8
    out = dict(n_groups=len(G), dup_copy_mismatch=dup)
    with PulseProbe() as pp:
        rec_real = probe_env(pp, real)
        dec_real = envdec(real)
        # calibrate bq0 on real frames
        sel = (dec_real['status'] == 0) & (rec_real['stage'] >= 3)
        Ep = rec_real['band_energy'][sel, :22].astype(np.float64)
        best = None
        for bq0 in range(0, 100):
            E = energies({k: v[sel] for k, v in dec_real.items()}, bq0)
            m = int((E == Ep).all(1).sum())
            if best is None or m > best[1]:
                best = (bq0, m)
        bq0 = best[0]
        out['bq0'] = bq0
        out['bq0_matches'] = best[1]
        out['real'] = compare(dec_real, rec_real, bq0)
        rec_rnd = probe_env(pp, rnd)
        dec_rnd = envdec(rnd)
        out['random'] = compare(dec_rnd, rec_rnd, bq0)
        # horizon check
        hz = {}
        for name, fr, dec in (('real', real, dec_real), ('random', rnd, dec_rnd)):
            idx = np.where(dec['status'] == 0)[0]
            idx = rng.choice(idx, min(3000, len(idx)), replace=False)
            viol_band = 0
            checked = 0
            viol_full = 0
            for draw in range(16):
                pert = fr[idx].copy()
                bits = np.unpackbits(pert, axis=1)
                noise = np.unpackbits(rng.integers(0, 256, pert.shape).astype(np.uint8), axis=1)
                base_rec = None
                # whole envelope: bits >= env_end randomised
                b2 = bits.copy()
                pos = np.arange(264)[None, :]
                m = pos >= dec['env_end'][idx][:, None]
                b2[m] = noise[m]
                r2 = probe_env(pp, np.packbits(b2, axis=1))
                d2 = envdec(np.packbits(b2, axis=1))
                orig = (rec_rnd if name == 'random' else rec_real)['band_energy'][idx, :22]
                same = r2['band_energy'][:, :22] == orig
                ok = (d2['status'] == 0) & (r2['stage'] >= 3)
                viol_full += int((~same.all(1) & ok).sum() + (~ok).sum())
                # per band: randomise bits >= h[k] for a random band k per frame
                k = rng.integers(0, 22, len(idx))
                hk = dec['h'][idx, k]
                b3 = bits.copy()
                m3 = pos >= hk[:, None]
                b3[m3] = noise[m3]
                r3 = probe_env(pp, np.packbits(b3, axis=1))
                okk = r3['stage'] >= 3
                e_orig = (rec_rnd if name == 'random' else rec_real)['band_energy'][idx, k]
                viol_band += int(((r3['band_energy'][np.arange(len(idx)), k] != e_orig) | ~okk).sum())
                checked += len(idx)
            hz[name] = dict(frames=int(len(idx)), draws=16, band_checks=checked, band_violations=viol_band,
                            full_env_violations=viol_full)
        out['horizon_check'] = hz
        # horizon / env_end distribution of the real frames
        dr = dec_real
        okr = dr['status'] == 0
        out['real_env_end_quantiles'] = np.percentile(dr['env_end'][okr], [0, 1, 5, 50, 95, 99, 100]).tolist()
        out['real_env_end_gt_104'] = int((dr['env_end'][okr] > 104).sum())
        out['real_env_end_gt_128'] = int((dr['env_end'][okr] > 128).sum())
        out['real_cmode_counts'] = {int(v): int((dr['cmode'][okr] == v).sum()) for v in np.unique(dr['cmode'][okr])}
        out['real_lcmode_counts'] = {int(v): int((dr['lcmode'][okr] == v).sum()) for v in np.unique(dr['lcmode'][okr])}
        out['real_msb_end_quantiles'] = np.percentile(dr['msb_end'][okr & (dr['cmode'] == 1)], [0, 5, 50, 95, 100]).tolist()
        for K in (32, 56, 80, 104):
            out['real_frac_bands_determined_K%d' % K] = float((dr['h'][okr] <= K).mean())
    out['seconds'] = round(time.time() - t0, 1)
    (HERE/'results').mkdir(exist_ok=True)
    (HERE/'results/validate_envdec.json').write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
