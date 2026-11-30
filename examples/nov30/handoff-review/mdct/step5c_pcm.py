"""Step 5c: PCM-domain continuity (not used by the handoff's selection).

Full 60-frame decode of 43752489 (history 43752488 role 0; candidate decoder at 32 kHz, the
SWB internal rate) with the claimed key for every role except one, which takes candidate
bytes.  On the output PCM of cycles 6..14 (frames 24..59) we measure, between consecutive
20 ms output frames (640 samples, Hann window, 50 Hz bins, 100 Hz .. 16 kHz):
  lsd   mean log-spectral distance in dB (lower = smoother)
  scos  mean cosine of smooth3 magnitude spectra (higher = more similar)
Candidates per role r (all restricted to decodes with bfi_out = BER_detect = 0 on all 60 frames):
  N_a4   random j4..j10 (role 3: j4..j9), the step-3 (b) null (first 2000 flag-free draws)
  N_late random j7..j10 (role 3: j7..j9) with the claimed j0..j6
  L0late every flag-free single-byte alternative of j7..j10 (role 3: j7..j9)
  adv    the wrong keys from steps 5a/5b (beam + adversarial coordinate ascent)
   python3 work/handoff-check/mdct/step5c_pcm.py
"""
import json
import time

import numpy as np
from common import Setup, PulseProbe, dump_json, role_candidates, rank_desc, rank_asc, smooth3, cosine, RESULTS, HC
from evs_candidates import CandidateDecoder

SEED = 99
RATE = 32000
L = RATE//50
WIN = np.hanning(L)
FREQ = np.fft.rfftfreq(L, 1/RATE)
BAND = (FREQ >= 100) & (FREQ <= 16000)
F0, F1 = 24, 60          # frames of cycles 6..14


def measures(pcm):
    """pcm (K, 60, L) int16 -> lsd (K,), scos (K,) over consecutive frames F0..F1-1."""
    x = pcm[:, F0 - 1:F1].astype(np.float64)*WIN
    X = np.abs(np.fft.rfft(x, axis=-1))[..., BAND]
    Pw = 10*np.log10(X**2 + 1e2)
    d = Pw[:, 1:] - Pw[:, :-1]
    lsd = np.sqrt((d**2).mean(-1)).mean(-1)
    S3 = smooth3(X, -1)
    scos = cosine(S3[:, 1:], S3[:, :-1]).mean(-1)
    return lsd, scos


def run(dec, S, r, masks, batch=200):
    """masks (K, 11) for role r -> (lsd, scos, flagfree) arrays."""
    idx = np.arange(r, 60, 4)
    lsd, scos, ff = [], [], []
    for s in range(0, len(masks), batch):
        m = masks[s:s + batch]
        cand = np.repeat(S.plain[None], len(m), 0)
        cand[:, idx] = role_candidates(S, r, idx, m[:, :], list(range(11)))
        res = dec.eval(cand, None, pcm=True)
        bad = ((res.diag['bfi_out'] != 0) | (res.diag['ber_detect'] != 0)).any(1)
        a, b = measures(res.pcm)
        lsd.append(a)
        scos.append(b)
        ff.append(~bad)
    return np.concatenate(lsd), np.concatenate(scos), np.concatenate(ff)


def summarize(cv, null, higher_better):
    null = np.asarray(null)
    rk, ties = (rank_desc if higher_better else rank_asc)(cv, null)
    z = (cv - null.mean())/null.std(ddof=1)
    return dict(n=int(len(null)), claimed=round(float(cv), 5), null_mean=round(float(null.mean()), 5),
                null_sd=round(float(null.std(ddof=1)), 5), z=round(float(z), 2), rank=rk, ties=ties,
                null_best=round(float(null.max() if higher_better else null.min()), 5))


def main(n=2000):
    rng = np.random.default_rng(SEED)
    nul = np.load(RESULTS/'step3_nulls.npz')
    sweep = {(d['role'], d['j']): d for d in json.loads((HC/'byte_sweep.json').read_text())}
    beam = json.loads((RESULTS/'step5a_beam.json').read_text())
    adv = json.loads((RESULTS/'step5b_adversarial.json').read_text()) if (RESULTS/'step5b_adversarial.json').exists() else {}
    out = dict(rate=RATE, n=n, seed=SEED)
    t0 = time.time()
    with PulseProbe() as pp:
        S = Setup(pp)
    with CandidateDecoder(rate=RATE, jobs=2) as dec:
        dec.feed(S.hist, S.hgood)
        cl, cs, cf = run(dec, S, 1, S.M[1][None])
        assert cf[0]
        out['claimed'] = dict(lsd=round(float(cl[0]), 5), scos=round(float(cs[0]), 5))
        for r in (1, 2, 3):
            js_a = list(range(4, 11)) if r != 3 else list(range(4, 10))
            js_late = [7, 8, 9, 10] if r != 3 else [7, 8, 9]
            sets = {}
            key = 'role%d_a' % r
            v = nul[key + '_vals'][nul[key + '_flagfree']][:n]
            m = np.repeat(S.M[r][None], len(v), 0)
            m[:, js_a] = v
            sets['N_a4'] = m
            v = rng.integers(0, 256, (n, len(js_late))).astype(np.uint8)
            m = np.repeat(S.M[r][None], n, 0)
            m[:, js_late] = v
            sets['N_late'] = m
            rows, rows_j = [], []
            for j in js_late:
                for val in sweep[(r, j)]['zero_flag_values']:
                    if val != S.M[r][j]:
                        mm = S.M[r].copy()
                        mm[j] = val
                        rows.append(mm)
                        rows_j.append(j)
            sets['L0late'] = np.array(rows)
            rows_j = np.array(rows_j)
            advm = []
            for k, e in list(beam.items()) + list(adv.items()):
                if k.startswith('role%d_' % r) and isinstance(e, dict):
                    if 'best_mask' in e:
                        advm.append(bytes.fromhex(e['best_mask']))
                    for run_ in e.get('runs', []):
                        advm.append(bytes.fromhex(run_['result']))
            if advm:
                sets['adv'] = np.array([np.frombuffer(b, np.uint8) for b in advm])
            ent = {}
            for name, m in sets.items():
                lsd, scos, ff = run(dec, S, r, m)
                ent[name] = dict(n_total=int(len(m)), n_flag_free=int(ff.sum()),
                                 lsd=summarize(cl[0], lsd[ff], False), scos=summarize(cs[0], scos[ff], True))
                if name == 'L0late':
                    ent[name]['per_j'] = {int(j): dict(lsd=summarize(cl[0], lsd[ff & (rows_j == j)], False),
                                                      scos=summarize(cs[0], scos[ff & (rows_j == j)], True))
                                          for j in js_late}
                if name == 'adv':
                    ent[name]['values'] = [dict(mask=bytes(m[i]).hex(), lsd=round(float(lsd[i]), 4), scos=round(float(scos[i]), 4),
                                                flag_free=bool(ff[i])) for i in range(len(m))]
                print('role', r, name, 'ff', ff.sum(), '/', len(m), 'lsd', ent[name]['lsd'], 'scos', ent[name]['scos'],
                      '%.0fs' % (time.time() - t0), flush=True)
            out['role%d' % r] = ent
    dump_json('step5c_pcm.json', out)


if __name__ == '__main__':
    main()
