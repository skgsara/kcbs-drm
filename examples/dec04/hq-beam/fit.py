"""Envelope plausibility model of one calibration fold (PLAN.md 4.3).

sigma_L,b   mean |E_t,b - E_t+L,b| over true pairs at |lag| L in the calibration fold.
            DEV: the observable true pairs, i.e. every (role-1 truth envelope with j0..j4 known, role-0 anchor) pair
            the anchor rule finds (lags 1 and 3 only); final bands of 22-band classes. DEV has no lag-2 pairs:
            sigma_2,b is the geometric mean of sigma_1,b and sigma_3,b.
            SYN: every word is known, so every pair of exact 22-band envelopes (0xF8/0xF9, NORMAL or HARMONIC, all
            bands final and in range) at slot distance L = 1, 2, 3 in the calibration streams.
            A (lag, band) cell with fewer than MIN_N pairs takes the band's value pooled over lags.
sigma_bg,b  mean |E_b - A_b| between the anchors and the same calibration frames' envelopes under uniform random
            j0..j3 (R = 16 draws per frame, default_rng([20261204, 5, fold])), parsed with j0..j3 known and j4..j10
            unknown; final bands of 22-band parses without a final band outside [-6.7, 45]. A band with fewer than
            MIN_N values takes the mean pooled over bands.
header      log P(bit8, bit9, bit10 | mode octet) from every exact 0xF8/0xF9 word of the calibration fold (DEV:
            role 0 and the role-1 truth; SYN: all roles), Jeffreys (+0.5) counts, minus log(1/8). On 0xF8, bit 8 = 1
            (TRANSIENT): log P(TRANSIENT | 0xF8) - log(1/2) for all four (bit9, bit10), with no anchor term (the
            LLR of the class bit against a uniform random key bit). On 0xF9, bit 8 = 1 (class 3) is -inf (the crib);
            bit 8 = 0 uses the four HARMONIC entries.
"""
import numpy as np

import eb

SEED = 20261204
MIN_N = 30
R_BG = 16
LAGS = (1, 2, 3)


def _fold_seed(fold):
    return sum(ord(c)*(i + 1) for i, c in enumerate(str(fold)))


def fit(roles, calib, fold_label, dev=False):
    nb = eb.NB
    pairs = {L: [[] for _ in range(nb)] for L in LAGS}
    bg = [[] for _ in range(nb)]
    rng = np.random.default_rng([SEED, 5, _fold_seed(fold_label)])
    km3 = eb.known_mask({0, 1, 2, 3})[0]
    tw, tkm, anc = [], [], []
    for ro in roles:
        for fr in ro['frames']:
            if not fr['anchors']:
                continue
            tw.append(fr['pw'])
            tkm.append(ro['truth_km'])
            anc.append(fr)
    tw = np.array(tw, np.uint8)
    p = eb.parse(tw, np.array(tkm, np.uint8))
    if dev:
        for i, fr in enumerate(anc):
            if p['clas'][i] not in (0, 2) or p['range_fail'][i]:
                continue
            nf = min(int(p['n_fin'][i]), nb)
            for L, A in fr['anchors']:
                d = np.abs(p['E'][i, :nf].astype(np.float64) - A[:nf])
                for b in range(nf):
                    pairs[abs(L)][b].append(d[b])
    else:
        for c in calib:
            E, V = c['envE'].astype(np.float64), c['envV']
            for L in LAGS:
                ok = V[:-L] & V[L:]
                d = np.abs(E[:-L][ok] - E[L:][ok])
                for b in range(nb):
                    pairs[L][b].extend(d[:, b].tolist())
    # background: random j0..j3 on the calibration frames (ciphertext of the frame with a random key = random
    # plaintext bytes in j0..j3)
    cw = np.array([fr['cw'] for fr in anc], np.uint8)
    rk = rng.integers(0, 256, (len(cw), R_BG, 4)).astype(np.uint8)
    rw = eb.apply_key(np.repeat(cw, R_BG, 0), rk.reshape(-1, 4))
    q = eb.parse(rw, km3)
    for t in range(len(rw)):
        if q['clas'][t] not in (0, 2) or q['range_fail'][t] or q['status'][t] == 3:
            continue
        fr = anc[t//R_BG]
        nf = min(int(q['n_fin'][t]), nb)
        if nf == 0:
            continue
        for L, A in fr['anchors']:
            d = np.abs(q['E'][t, :nf].astype(np.float64) - A[:nf])
            for b in range(nf):
                bg[b].append(d[b])
    cnt = {L: [len(x) for x in pairs[L]] for L in LAGS}
    sig = {L: np.array([np.mean(x) if len(x) >= MIN_N else np.nan for x in pairs[L]]) for L in LAGS}
    pooled_band = np.array([np.mean(sum((pairs[L][b] for L in LAGS), [])) if sum(cnt[L][b] for L in LAGS) else np.nan
                            for b in range(nb)])
    fallback = []
    if dev:
        sig[2] = np.sqrt(sig[1]*sig[3])
    for L in LAGS:
        bad = ~np.isfinite(sig[L])
        if bad.any():
            fallback.append(dict(lag=L, bands=np.flatnonzero(bad).tolist()))
            sig[L][bad] = pooled_band[bad]
    sigL = np.stack([sig[L] for L in LAGS])
    bcnt = [len(x) for x in bg]
    sB = np.array([np.mean(x) if len(x) >= MIN_N else np.nan for x in bg])
    pooled_bg = np.mean(sum(bg, [])) if sum(bcnt) else 10.0
    bg_fallback = np.flatnonzero(~np.isfinite(sB)).tolist()
    sB[~np.isfinite(sB)] = pooled_bg
    assert np.all(np.isfinite(sigL)) and np.all(sigL > 0) and np.all(sB > 0)
    # header model
    W = np.concatenate([c['words'] for c in calib])
    hidx = ((W[:, 1] >> 7) & 1)*4 + ((W[:, 1] >> 6) & 1)*2 + ((W[:, 1] >> 5) & 1)
    hdr = {}
    counts = {}
    for mode in (0xF8, 0xF9):
        c = np.bincount(hidx[W[:, 0] == mode], minlength=8).astype(float)
        counts[hex(mode)] = c.astype(int).tolist()
        h = np.zeros(8)
        if mode == 0xF8:
            pr = (c + 0.5)/(c.sum() + 4.0)
            h[:4] = np.log(pr[:4]) - np.log(1/8)
            pt = (c[4:].sum() + 0.5)/(c.sum() + 1.0)
            h[4:] = np.log(pt) - np.log(1/2)
        else:
            pr = (c[:4] + 0.5)/(c[:4].sum() + 2.0)
            h[:4] = np.log(pr) - np.log(1/8)
            h[4:] = -np.inf
        hdr[mode] = h
    info = dict(fold=fold_label, pair_counts={str(L): cnt[L] for L in LAGS}, bg_counts=bcnt,
                sigL_fallback=fallback, sigB_fallback_bands=bg_fallback, header_counts=counts,
                calib_frames=len(anc), bg_draws=int(len(rw)), lag2_geomean=bool(dev),
                sigL=sigL.round(4).tolist(), sigB=sB.round(4).tolist(),
                hdr_f8=[float(x) for x in hdr[0xF8]], hdr_f9=[float(x) if np.isfinite(x) else '-inf' for x in hdr[0xF9]])
    return eb.Model(sigL, sB, hdr[0xF8], hdr[0xF9], info)
