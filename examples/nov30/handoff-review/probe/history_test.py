"""Does the LR-MDCT pulse vector of an HQ frame depend on decoder history?

    python3 work/handoff-check/probe/history_test.py      (after make_synth.py)

Source analysis (README) predicts: only through st->prev_hqswb_clas and
st->prev_SWB_peak_pos[4], which place the SPT-shortened copies of the last 4 bands of
HQ_NORMAL frames (band widths, bit allocation, decode order and in-band pulse values are
history-free).  Tested here:
  A. synthetic EVS streams (make_synth.py; full ground truth): STREAM with the true
     history vs LIGHT from reset, LIGHT with the STREAM context, LIGHT chain, and STREAM
     after other histories (another stream prepended; every 4th frame erased; decoding
     started mid-stream).
  B. broadcast 05:00 KST dump: role-0 frames of every group with CRC-supported ks[0..10]
     (other roles erased) as one stream vs LIGHT.
  C. exactness of LIGHT on garbage: target-group HQ frames of roles 1-3 with random bytes
     at the unknown mask positions (and fully random masked bytes), LIGHT vs a STREAM
     decode of the single frame from reset; and LIGHT chain vs STREAM on random 60-frame
     candidate groups.
Writes results/history_test.json.
"""
import json
from pathlib import Path
import sys
import time

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
from load import load_groups, claim_mask, TARGET  # noqa: E402
from evs_candidates import group_frames_from_du, known_mask_from_text, unmask_group  # noqa: E402
from pulse import PulseProbe, ctx_from_stream, KEYED  # noqa: E402

OUT = HERE/'results'
FIELDS = ('kind', 'stage', 'pulses', 'pulses_raw', 'band_energy', 'bands', 'hqswb_clas', 'is_transient',
          'bit_env_end', 'bit_tcq_start', 'tcq_bits', 'ar_loaded_raw', 'ar_loaded', 'band_start', 'band_width',
          'npulses', 'k_sort', 'band_ar_loaded', 'p2a_flags', 'Rk_fx', 'bit_hq_end', 'ber_hq', 'spt_shortened')
HISTORY_FREE = tuple(f for f in FIELDS if f not in ('pulses', 'pulses_raw', 'band_start'))


def eq_rows(a, b, fields=FIELDS):
    ok = np.ones(len(a), bool)
    for f in fields:
        x, y = a[f], b[f]
        ok &= (x == y) if x.ndim == 1 else (x == y).reshape(len(x), -1).all(1)
    return ok


def band_relative_equal(a, b):
    """True if two records of the same frame have identical in-band pulse vectors band by band
    (the bands may sit at different bins, e.g. SPT placement)."""
    if a['bands'] != b['bands']:
        return False
    for k in range(int(a['bands'])):
        if a['band_width'][k] != b['band_width'][k]:
            return False
        sa, sb, w = int(a['band_start'][k]), int(b['band_start'][k]), int(a['band_width'][k])
        if not (np.array_equal(a['pulses'][sa:sa + w], b['pulses'][sb:sb + w]) and
                np.array_equal(a['pulses_raw'][sa:sa + w], b['pulses_raw'][sb:sb + w])):
            return False
    return True


def diff_bins_in_last4(a, b):
    """Differing pulse bins all inside the ORIGINAL span of the last 4 bands?"""
    d = np.nonzero(a['pulses'] != b['pulses'])[0]
    if not len(d):
        return True
    nb = int(a['bands'])
    lo = min(int(a['band_start'][nb - 4]), int(b['band_start'][nb - 4])) if nb >= 4 else 0
    return bool(d.min() >= 0 and d.min() >= lo - 64 and
                all(any(min(a['band_start'][k], b['band_start'][k]) <= i <= max(a['band_end'][k], b['band_end'][k])
                        for k in range(nb - 4, nb)) for i in d))


def compare(ref, other, hq):
    """Summary of `other` vs `ref` on frames where ref decoded LR-MDCT pulses."""
    same = eq_rows(ref, other)
    idx = np.nonzero(hq & ~same)[0]
    hist_free_same = eq_rows(ref, other, HISTORY_FREE)
    return dict(hq_frames=int(hq.sum()), identical=int((same & hq).sum()), differ=int(len(idx)),
                differ_with_spt_shortening=int(sum((ref['spt_shortened'][i] != 0) or (other['spt_shortened'][i] != 0)
                                                   for i in idx)),
                differ_history_free_fields_identical=int(hist_free_same[idx].sum()),
                differ_band_relative_identical=int(sum(band_relative_equal(ref[i], other[i]) for i in idx)),
                differ_only_in_last4_bands=int(sum(diff_bins_in_last4(ref[i], other[i]) for i in idx)),
                differ_peak_in=int(sum((ref['prev_peak_in'][i] != other['prev_peak_in'][i]).any() or
                                       ref['prev_clas_in'][i] != other['prev_clas_in'][i] for i in idx)))


def part_a(pp):
    out = {}
    names = ('tonal', 'bright', 'mixed', 'hqspt')
    data = {n: np.load(HERE/'synth'/(n + '.npz')) for n in names}
    for n in names:
        fr, good = data[n]['frames'], data[n]['good']
        pp.reset_stream()
        R, _ = pp.stream(fr, good, pcm=False)
        hq = R['kind'] == 1
        L0 = pp.light(fr, good)
        Lc = pp.light(fr, good, ctx=ctx_from_stream(R))
        Lch = pp.light(fr, good, chain=True)
        Ln = pp.light(fr, good, noskip=True)
        res = dict(frames=int(len(fr)), hq_frames=int(hq.sum()),
                   hq_normal=int((R['hqswb_clas'][hq] == 0).sum()),
                   spt_shortened=int((R['spt_shortened'][hq] != 0).sum()),
                   nonzero_prev_peak_in=int((R['prev_peak_in'][hq] != 0).any(1).sum()),
                   light_reset=compare(R, L0, hq), light_stream_ctx=compare(R, Lc, hq), light_chain=compare(R, Lch, hq),
                   light_peek_vs_noskip_identical_all_frames=int(eq_rows(L0, Ln, FIELDS[2:]).sum()),
                   light_peek_skipped=int((L0['flags'] & 4 != 0).sum()),
                   light_peek_mismatch=int((L0['flags'] & 16 != 0).sum()),
                   noskip_reached_hq_lr_where_peek_skipped=int(((Ln['stage'] > 0) & (L0['flags'] & 4 != 0)).sum()))
        # other histories
        other = data['mixed' if n != 'mixed' else 'tonal']
        pre = other['frames'][:300]
        pp.reset_stream()
        H1, _ = pp.stream(np.concatenate([pre, fr]), np.concatenate([other['good'][:300], good]), pcm=False)
        H1 = H1[300:]
        res['history_other_stream_prepended'] = compare(R, H1, hq)
        g2 = good.copy()
        g2[1::4] = False
        pp.reset_stream()
        H2, _ = pp.stream(fr, g2, pcm=False)
        hq2 = hq & g2
        res['history_every_4th_erased'] = compare(R, H2, hq2)
        res['history_every_4th_erased_vs_light_ctx'] = compare(H2, pp.light(fr, g2, ctx=ctx_from_stream(H2)),
                                                                H2['kind'] == 1)
        res['history_every_4th_erased_vs_light_chain'] = compare(H2, pp.light(fr, g2, chain=True), H2['kind'] == 1)
        hqi = np.nonzero(hq)[0]
        start = max(1, int(np.median(hqi)) - 3) if len(hqi) else len(fr)//2   # mid-stream, inside the HQ part
        pp.reset_stream()
        H3, _ = pp.stream(fr[start:], good[start:], pcm=False)
        res['history_started_mid_stream'] = compare(R[start:], H3, hq[start:])
        res['history_started_mid_stream']['start_frame'] = start
        out[n] = res
        print('A', n, json.dumps({k: (v if not isinstance(v, dict) else
                                      {kk: v[kk] for kk in ('identical', 'differ', 'differ_band_relative_identical')})
                                  for k, v in res.items()}))
    return out


def part_b(pp):
    G, KS = load_groups()
    counters = sorted(c for c in G if c in KS and KS[c][1][:11].all())
    frames, good = [], []
    for c in counters:
        m, k = known_mask_from_text(KS[c][0])
        p = unmask_group(group_frames_from_du(G[c]), m, k)
        g = np.zeros(60, bool)
        g[0::4] = True
        frames.append(p)
        good.append(g)
    fr = np.concatenate(frames)
    gd = np.concatenate(good)
    pp.reset_stream()
    R, _ = pp.stream(fr, gd, pcm=False)
    hq = R['kind'] == 1
    res = dict(groups=len(counters), role0_frames=int(gd.sum()), hq_frames=int(hq.sum()),
               spt_shortened=int((R['spt_shortened'][hq] != 0).sum()),
               nonzero_prev_peak_in=int((R['prev_peak_in'][hq] != 0).any(1).sum()),
               role0_ber_or_bfi=int(((R['ber_detect'] != 0) | (R['bfi_out'] != 0))[gd].sum()),
               light_reset=compare(R, pp.light(fr, gd), hq),
               light_stream_ctx=compare(R, pp.light(fr, gd, ctx=ctx_from_stream(R)), hq),
               light_chain=compare(R, pp.light(fr, gd, chain=True), hq))
    print('B', json.dumps({k: (v if not isinstance(v, dict) else {kk: v[kk] for kk in ('identical', 'differ')})
                           for k, v in res.items()}))
    return res


def part_c(pp, n_random=400, seed=7):
    rng = np.random.default_rng(seed)
    G, KS = load_groups()
    plain = unmask_group(group_frames_from_du(G[TARGET]), claim_mask(), np.ones((4, 11), bool))
    _, known = known_mask_from_text(KS[TARGET][0])
    hq_idx = [f for f in range(24, 60) if f % 4 != 0]           # roles 1-3, cycles 6-14
    cands = []
    for i in range(n_random):
        f = hq_idx[i % len(hq_idx)]
        x = plain[f].copy()
        r = f % 4
        unk = [j for j in range(11) if not known[r, j]]
        if i % 4 == 3:
            unk = list(range(11)) if r != 3 else list(range(10))   # everything masked random
        x[1 + KEYED[unk]] = rng.integers(0, 256, len(unk))
        cands.append(x)
    cands = np.array(cands)
    t0 = time.time()
    ref = []
    for x in cands:
        pp.reset_stream()
        ref.append(pp.stream(x[None], pcm=False)[0][0])
    ref = np.array(ref)
    t_ref = time.time() - t0
    t0 = time.time()
    L = pp.light(cands)
    t_light = time.time() - t0
    Ln = pp.light(cands, noskip=True)
    reached = ref['stage'] > 0
    same = eq_rows(ref, L)
    res = dict(candidates=len(cands), kinds_ref=np.bincount(ref['kind'], minlength=4).tolist(),
               stage_hist_ref=np.bincount(ref['stage'], minlength=10).tolist(),
               ber_hq_ref=int((ref['ber_hq'] == 1).sum()),
               identical_all_fields=int(same.sum()), identical_where_hq_lr_entered=int(same[reached].sum()),
               hq_lr_entered=int(reached.sum()),
               light_vs_noskip_identical=int(eq_rows(L, Ln).sum()),
               single_frame_stream_s=round(t_ref, 2), light_s=round(t_light, 3))
    # chain on random 60-frame candidate groups
    groups = []
    for i in range(20):
        x = plain.copy()
        for r in (1, 2, 3):
            unk = [j for j in range(11) if not known[r, j]]
            vals = rng.integers(0, 256, len(unk)).astype(np.uint8)
            x[r::4, 1 + KEYED[unk]] = vals                    # one candidate mask per role
        groups.append(x)
    groups = np.concatenate(groups)
    pp.reset_stream()
    R, _ = pp.stream(groups, pcm=False)
    Lch = pp.light(groups, chain=True)
    Lc = pp.light(groups, ctx=ctx_from_stream(R))
    entered = R['stage'] > 0
    res['random_groups'] = dict(frames=len(groups), hq_lr_entered=int(entered.sum()), kind1=int((R['kind'] == 1).sum()),
                                stream_ber_frames=int((R['ber_detect'] != 0).sum()),
                                stream_bfi_frames=int((R['bfi_out'] != 0).sum()),
                                chain_identical=int(eq_rows(R, Lch)[entered].sum()),
                                ctx_identical=int(eq_rows(R, Lc)[entered].sum()),
                                spt_shortened=int((R['spt_shortened'][entered] != 0).sum()))
    print('C', json.dumps(res))
    return res


def main():
    OUT.mkdir(exist_ok=True)
    with PulseProbe(rate=48000) as pp:
        res = dict(A_synthetic=part_a(pp), B_broadcast_role0=part_b(pp), C_random=part_c(pp))
    (OUT/'history_test.json').write_text(json.dumps(res, indent=1))


if __name__ == '__main__':
    main()
