#!/usr/bin/env python3
"""Scoring conventions for hidden-role key picks (v4-k256-prep, prerequisite 2; development only).

DRAFT: not frozen, not registered; needs the owner's go-ahead.

PLAN.md section 5 defines three conventions for whether a pick (k0, k1) of a role is right:

  exact   the pick equals the truth.
  lsf     exact, or the pick's whole-group decode (the chain re-score's decode, `decode_real`) gives the truth's
          LSF vectors on every ACELP frame of the role. This is the critique's `lsf_ok` and the truth-deleted
          null's class.
  audio   exact, or lsf-equivalent AND the pick's decode gives int16 PCM bit-identical to the truth's over all
          60 frames, in the same context. It needs the decoder: `tie_audio.py` (PLAN.md jobs D5 and C4).

Adopted (PLAN.md section 5, fixed before any measurement):
  * exact for key recovery: (b256) (together with audio, see section 4), every fixed/lost count, synthetic
    top-1, the section-7 endpoint;
  * audio for the listening rules: band-rule threshold, v2's policy rule, correct among accepted/rejected, (c256).
All three are reported for every figure.

This module only scores; it runs no decoder. Where the PCM comparison of a tie is not available yet, `audio`
is None ("pending"). Then exact <= audio <= lsf holds role by role, so the two other conventions bound it.

Two ways to find the keys LSF-equivalent to the truth inside a saved candidate list:
  * `lsf_class_decoded(C)`: from a candidate pickle's saved decodes (C['real'], (K, 60, 16) float32), exactly
    the critique's test: real[:, slots] equal to the truth's, NaN equal to NaN. Used for DEV.
  * `lsf_class_inferred(top, S, F, truth)`: when no pickle is kept (synthetic runs): same table score S as the
    truth and the same feature-matrix row in the columns that come from the decode alone (chain, static, pair,
    nber, ninv). An inference, not a decode. Checked against `lsf_class_decoded` on all 470 DEV roles with the
    truth listed (lsf_identical.py dev, `tie_classes.inference_vs_decode`).

The band rule, the statistics and the bootstrap are the frozen `examples/dec03/v4-k64/analyse.py` functions,
imported read-only (PLAN.md section 0 lists analyse.py's gboot and band rule among the tools used unchanged).
"""
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True

import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
V4K64 = ROOT/'examples/dec03/v4-k64'
sys.path.insert(0, str(ROOT/'examples/dec03/lsf-pair'))
sys.path.insert(0, str(V4K64))
import analyse as AN  # noqa: E402  (read-only: band rule, prop, gboot, diff_prop, diff_ratio, mcnemar, wilson)

CONVENTIONS = ('exact', 'lsf', 'audio')
THR_V3 = 0.7
DECODE_COLS = [1, 3, 4, 5, 6]        # chain, static, pair, nber, ninv: computed from the candidate's decode only
                                    # (table S is column 0 and is compared separately; prior, column 2, depends on
                                    # the plaintext and differs inside a tie class)


def same(a, b):
    """Elementwise equality with NaN equal to NaN."""
    return (a == b) | (np.isnan(a) & np.isnan(b))


def acelp(m):
    m = np.asarray(m).astype(int)
    return (m >= 0x50) & (m < 0xa0)


def family(m):
    """lsf_joint_k.family: coder family of a mode byte (I = 0x70-0x77, the INACTIVE modes)."""
    m = int(m)
    return 'G' if 0x50 <= m <= 0x53 or 0x98 <= m <= 0x9b else 'V' if 0x58 <= m <= 0x5b else \
        'T' if 0x60 <= m <= 0x63 else 'I' if 0x70 <= m <= 0x77 else 'O'


# ----------------------------------------------------------------------------------------------- tie classes
def lsf_class_decoded(C):
    """Bool over C['top']: candidates whose saved whole-group decode equals the truth's on the role's slots (the
    truth itself included). None if the truth is not in this saved list."""
    top = np.asarray(C['top'], np.int64)
    ti = np.flatnonzero(top == int(C['truth']))
    if not len(ti):
        return None
    sl = np.asarray(C['slots'])
    R = C['real']
    return same(R[:, sl], R[ti[0]][sl][None]).all((1, 2))


def lsf_class_inferred(top, S, F, truth):
    """Bool over `top`: candidates with the truth's table score (exact float equality) and the truth's feature row
    in DECODE_COLS (NaN equal to NaN). None if the truth is not listed."""
    top = np.asarray(top, np.int64)
    ti = np.flatnonzero(top == int(truth))
    if not len(ti):
        return None
    ti = ti[0]
    S = np.asarray(S)[:len(top)]
    F = np.asarray(F)[:len(top)]
    return (S == S[ti]) & same(F[:, DECODE_COLS], F[ti, DECODE_COLS][None]).all(1)


def pick_lsf_ok(pick, truth, top, cls):
    """lsf convention for one pick: True / False, or None when undecidable from the list (truth not listed and the
    pick is not the truth)."""
    if int(pick) == int(truth):
        return True
    if cls is None:
        return None
    j = np.flatnonzero(np.asarray(top, np.int64) == int(pick))
    return bool(cls[j[0]]) if len(j) else False


# ----------------------------------------------------------------------------------------------- PCM (tie_audio)
def load_tie_audio(*paths):
    """{(source, gid, role, key16): record} from the first existing tie_audio output (PLAN.md D5 / C4), or None.

    Accepted layouts:
      * .npz as line D's examples/dec04/v4-k256-prep/dev-k256/tie_audio.py writes it: arrays cap (index into
        caps), gid, role, key, pcm_equal, lsf_equal_slots, n_diff_frames, snr_db (one entry per decoded key);
      * .json: a list of records, or a dict with a 'records' list; each record carries 'gid', 'role', the key as
        'key' (key16) or 'k0'/'k1', the source as 'source', 'cap' or 'set', and 'pcm_equal'; 'lsf_equal',
        'snr_db' and 'n_diff_frames' are kept when present."""
    for path in paths:
        p = Path(path)
        if not p.exists():
            continue
        out = {}
        if p.suffix == '.npz':
            z = np.load(p)
            caps = [str(c) for c in z['caps']]
            for i in range(len(z['key'])):
                r = dict(pcm_equal=bool(z['pcm_equal'][i]), lsf_equal=bool(z['lsf_equal_slots'][i]),
                         n_diff_frames=int(z['n_diff_frames'][i]), snr_db=float(z['snr_db'][i]), source_file=str(p))
                out[(caps[int(z['cap'][i])], int(z['gid'][i]), int(z['role'][i]), int(z['key'][i]))] = r
            return out
        d = json.loads(p.read_text())
        recs = d['records'] if isinstance(d, dict) else d
        for r in recs:
            src = r.get('source', r.get('cap', r.get('set')))
            key = int(r['key']) if 'key' in r else (int(r['k0']) << 8) | int(r['k1'])
            out[(str(src), int(r['gid']), int(r['role']), key)] = dict(r, source_file=str(p))
        return out
    return None


def pick_audio_ok(pick, truth, lsf_ok, src, gid, role, pcm):
    """audio convention for one pick: True / False, or None while the tie's PCM comparison is pending."""
    if int(pick) == int(truth):
        return True
    if not lsf_ok:
        return False
    if pcm is None:
        return None
    r = pcm.get((str(src), int(gid), int(role), int(pick)))
    if r is None:
        return None
    return bool(r['pcm_equal']) and bool(r.get('lsf_equal', True))


# ----------------------------------------------------------------------------------------------- listening rules
def policy_rule(ok, conf, thr):
    """v2's policy rule as analyse.dev_analysis applies it: solver_all_p_g if at least half of the roles rejected at
    the band-rule threshold are right, else solver_p_g. With nothing rejected (threshold 0.0) it returns solver_p_g,
    which then equals solver_all_p_g (PLAN.md section 4)."""
    ok, rej = np.asarray(ok, bool), np.asarray(conf) < thr
    n = int(rej.sum())
    k = int((ok & rej).sum())
    pol = 'solver_all_p_g' if (n and k/n >= 0.5) else 'solver_p_g'
    return dict(policy=pol, correct_among_rejected=dict(k=k, n=n, p=(k/n if n else None)),
                note=('nothing rejected: solver_p_g == solver_all_p_g' if n == 0 else None))


def listening(ok, conf, thr_fixed=THR_V3):
    """Band table, band-rule threshold, policy rule (at the band threshold, and read at 0.7 as the critique did),
    and the accept statistics at 0.7 and at the band threshold, for one boolean scoring of the picks."""
    ok = np.asarray(ok, bool)
    conf = np.asarray(conf, float)
    bt = AN.band_table(conf, ok)
    thr = float(AN.band_threshold(bt))
    return dict(bands=bt, band_rule_threshold=thr,
                policy_at_band_threshold=policy_rule(ok, conf, thr),
                policy_if_threshold_0p7=policy_rule(ok, conf, thr_fixed),
                at_0p7=AN.accept_stats(ok, conf, thr_fixed), at_thr=AN.accept_stats(ok, conf, thr))


def audio_sensitivity(exact, lsf, conf):
    """For a pending audio convention: the band rule when none / all of the LSF-equivalent wrong picks are
    PCM-identical (audio == exact / audio == lsf), the per-band counts, and the fewest PCM-identical tie picks
    (taken where they help most) that would move the band-rule threshold below its exact-scoring value, and to 0.0.
    """
    exact, lsf, conf = np.asarray(exact, bool), np.asarray(lsf, bool), np.asarray(conf, float)
    tie = lsf & ~exact
    rows = []
    for lo, hi in AN.BANDS:
        m = (conf >= lo) & ((conf < hi) if hi is not None else True)
        rows.append(dict(lo=lo, hi=hi, n=int(m.sum()), exact_right=int((exact & m).sum()),
                         lsf_equiv_wrong=int((tie & m).sum()), lsf_right=int((lsf & m).sum())))

    def thr_with(extra):
        """band-rule threshold with extra[b] tie picks of band b counted right."""
        t = 1.0 + 1e-9
        for r, e in zip(rows, extra):
            if r['n'] and (r['exact_right'] + e)/r['n'] < 0.40:
                break
            t = r['lo']
        return t
    t_none, t_all = thr_with([0]*len(rows)), thr_with([r['lsf_equiv_wrong'] for r in rows])
    # fewest tie picks needed: scan bands from the top; each band below 0.40 needs ceil(0.4 n) - exact_right
    need, extra, steps = 0, [0]*len(rows), []
    for b, r in enumerate(rows):
        if not r['n']:
            continue
        want = int(np.ceil(0.40*r['n'] - 1e-12)) - r['exact_right']
        if want > 0:
            if want > r['lsf_equiv_wrong']:
                break
            extra[b] = want
            need += want
            steps.append(dict(threshold=thr_with(extra), tie_picks_needed=need))
    return dict(bands=rows, threshold_if_no_tie_identical=float(t_none), threshold_if_all_ties_identical=float(t_all),
                lsf_equiv_wrong_total=int(tie.sum()),
                fewest_identical_tie_picks_per_threshold=steps)
