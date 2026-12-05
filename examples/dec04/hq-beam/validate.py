#!/usr/bin/env python3
"""P0 of the hq-beam study (PLAN.md 4.2 validation, 4.6 gate power): the parser against the references, and the
pointer-at-264 gate.

    H=examples/dec04/hq-beam; PY=work/venv311/bin/python
    python3 $H/heavy.py --label p0-parser -- $PY $H/validate.py parser
    python3 $H/heavy.py --label p0-gate   -- $PY $H/validate.py gate
    python3 $H/heavy.py --label p0-h3     -- $PY $H/validate.py h3check
    python3 $H/heavy.py --label p0-beamcheck -- $PY $H/validate.py beamcheck

parser   (hard gate; any mismatch is an error):
  (a) every DEV role-0 and role-1 0xF8 NORMAL word (as rebuilt from the npz; role 1 with j5..j10 ciphertext) against
      envdec.c: class, env_start, env_end, deng_cmode, LCmode, MSB end, BER, the 22 band energies (float, exact), and
      the band horizons h[k] (for X in 16..136 step 8, and 104/128: band k is final with every bit >= X unknown
      exactly when h[k] <= X);
  (b) 10,000 seeded random 0xF8 words (default_rng(20261204)), plus 10,000 with word bit 8 forced to 0 (NORMAL),
      against envdec.c the same way (class only for TRANSIENT words, which envdec does not decode);
  (c) incremental parses (the state resumed through the key masks j0 / j0..j1 / j0..j2 / j0..j3 / j0..j4 / all)
      equal one-shot parses under each mask, on all words of (a) and (b) and on the 0xF9 words.
gate     the gate decoder's own dequantised band energies and pointer after the envelope against the parser, on every
         DEV role-0/1 0xF8/0xF9 word with all their known bits (NORMAL, HARMONIC and TRANSIENT; decides whether
         HARMONIC envelopes are scored, PLAN 4.2); then G264 power (PLAN 4.6 P0 measures 1-3): truth pass rate with
         ciphertext j4..j10 on every DEV role-1 0xF8/0xF9 word; 200 seeded random j0..j3 per word on 500 seeded
         words; 32 near misses per word (truth with one of j0..j3 replaced) on the same 500 words. Also on SYN
         hidden-role words.
h3check  the gate copy against the H3 binary work/h3/EVS_dec_h3 (run read-only, never rebuilt): PCM of a stream with
         no side file must be identical; H3 mode-1 log rows on lost role-1 frames must match the gate's rows for the
         same words.
beamcheck the beam's stage-1 scores and truth rank, and the Q2 helper eb.emax, against brute force by one-shot scoring.
Writes work/hq-beam/p0-<cmd>.json.
"""
import json
import pickle
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT/'scripts'))
import eb  # noqa: E402

WORK = ROOT/'work/hq-beam'
SEED = 20261204
KO = eb.KEY_OCT


def dev_words():
    """All DEV role-0 (exact) and role-1 (j0..j4 unmasked, j5..j10 ciphertext) words of accepted groups."""
    from keyed_listen import words as group_words
    out = []
    for cap in ('dev0448', 'dev1246'):
        z = np.load(ROOT/'work/devsets'/f'{cap}.npz')
        for i in np.flatnonzero(z['accepted']):
            modes, payload = group_words(z['du'][i])
            w = np.concatenate([modes[:, None], payload], 1).astype(np.uint8)
            w[0::4, KO] ^= z['ks'][i][:11]
            w[1::4, KO[:5]] ^= z['ks'][i][11:16]
            for s in range(60):
                if s % 4 in (0, 1):
                    out.append((cap, int(z['counters'][i]), s, s % 4, w[s]))
    return out


def mask_from(X):
    """bits < X known, bits >= X unknown"""
    bits = (np.arange(264) < X).astype(np.uint8)
    return np.packbits(bits)


def compare_envdec(words, label, res, bad):
    W = np.asarray(words, np.uint8).reshape(-1, 33)
    d = eb.envdec(W)
    p = eb.parse(W, np.full((len(W), 33), 0xFF, np.uint8))
    n = len(W)
    clas_ok = (p['clas'] == d['clas'])
    nor = (d['status'] == 0)
    E_ref = eb.envdec_energies(d['bq2'])
    chk = dict(
        n=n, class_agree=int(clas_ok.sum()), normal=int(nor.sum()),
        transient=int((d['status'] == 1).sum()),
    )
    m = nor
    fields = dict(
        env_end=(p['env_end'] == d['env_end']),
        cmode=(p['cmode'] == d['cmode']),
        lcmode=np.where(d['cmode'] == 1, p['lc_ns2'] == d['lcmode'], True),
        msb_end=np.where(d['cmode'] == 1, p['msb_end'] == d['msb_end'], True),
        ber=(p['ber'] == d['ber']),
        energies=np.all(p['E'][:, :22] == E_ref, axis=1),
        status_done=(p['status'] == 2),
        n_fin_22=(p['n_fin'] == 22),
    )
    for k, v in fields.items():
        chk[k] = int((v & m).sum())
    # horizons: band k final with bits >= X unknown  <=>  h[k] <= X
    hz_ok = np.ones(n, bool)
    for X in list(range(16, 137, 8)) + [104, 128]:
        km = np.broadcast_to(mask_from(X), (n, 33))
        q = eb.parse(W, km)
        expect = (d['h'] <= X).sum(1)
        hz_ok &= (q['n_fin'] == expect) | ~m
    chk['horizons'] = int((hz_ok & m).sum())
    ok_all = clas_ok & (~m | (np.all(np.stack(list(fields.values())), 0) & hz_ok))
    chk['all_ok'] = int(ok_all.sum())
    for i in np.flatnonzero(~ok_all)[:10]:
        bad.append(dict(set=label, i=int(i), word=W[i].tobytes().hex(), envdec=dict(
            clas=int(d['clas'][i]), env_end=int(d['env_end'][i]), cmode=int(d['cmode'][i]), ber=int(d['ber'][i])),
            parser=dict(clas=int(p['clas'][i]), env_end=int(p['env_end'][i]), cmode=int(p['cmode'][i]),
                        ber=int(p['ber'][i]), status=int(p['status'][i]))))
    res[label] = chk
    return int((~ok_all).sum())


STAGE_SETS = [{0}, {0, 1}, {0, 1, 2}, {0, 1, 2, 3}, {0, 1, 2, 3, 4}, set(range(11))]


def compare_incremental(words, label, res, bad):
    W = np.asarray(words, np.uint8).reshape(-1, 33)
    kms = np.concatenate([eb.known_mask(s) for s in STAGE_SETS])
    inc = eb.parse_stages(W, kms)
    nbad = 0
    per = []
    for g in range(len(STAGE_SETS)):
        one = eb.parse(W, np.broadcast_to(kms[g], W.shape))
        ok = np.ones(len(W), bool)
        for k in eb.META + ('bq1', 'mu', 'var'):
            a, b = inc[k][:, g], one[k]
            ok &= (a == b).reshape(len(W), -1).all(1)
        ok &= (inc['E'][:, g].view(np.uint32) == one['E'].view(np.uint32)).all(1)
        per.append(int((~ok).sum()))
        nbad += int((~ok).sum())
        for i in np.flatnonzero(~ok)[:5]:
            bad.append(dict(set=label, stage=g, i=int(i), word=W[i].tobytes().hex()))
    res[label] = dict(n=len(W), stages=len(STAGE_SETS), mismatches_per_stage=per)
    return nbad


def cmd_parser():
    res, bad = dict(envdec={}, incremental={}), []
    recs = dev_words()
    W = np.array([r[4] for r in recs], np.uint8)
    role = np.array([r[3] for r in recs])
    f8 = W[:, 0] == 0xF8
    f9 = W[:, 0] == 0xF9
    nerr = 0
    for r in (0, 1):
        nerr += compare_envdec(W[f8 & (role == r)], f'dev_role{r}_F8', res['envdec'], bad)
    rng = np.random.default_rng(SEED)
    R = rng.integers(0, 256, (10000, 33)).astype(np.uint8)
    R[:, 0] = 0xF8
    R2 = rng.integers(0, 256, (10000, 33)).astype(np.uint8)
    R2[:, 0] = 0xF8
    R2[:, 1] &= 0x7F
    nerr += compare_envdec(R, 'random_F8', res['envdec'], bad)
    nerr += compare_envdec(R2, 'random_F8_normal', res['envdec'], bad)
    R3 = rng.integers(0, 256, (10000, 33)).astype(np.uint8)
    R3[:, 0] = 0xF9
    for label, X in (('dev_F8', W[f8]), ('dev_F9', W[f9]), ('random_F8', R), ('random_F8_normal', R2),
                     ('random_F9', R3)):
        nerr += compare_incremental(X, label, res['incremental'], bad)
    # descriptive: class mix and how often a TRANSIENT / cmode 0 path was exercised by the random words
    p = eb.parse(R, np.full(R.shape, 0xFF, np.uint8))
    res['random_F8_paths'] = dict(transient=int((p['clas'] == 1).sum()), cmode0=int((p['cmode'] == 0).sum()),
                                  shift_mode=int(((p['cmode'] == 0) & (p['lc_ns2'] == 1)).sum()),
                                  ber=int(p['ber'].sum()))
    pd = eb.parse(W[f8 | f9], np.full((int((f8 | f9).sum()), 33), 0xFF, np.uint8))
    res['dev_paths'] = dict(words=int((f8 | f9).sum()), transient=int((pd['clas'] == 1).sum()),
                            harmonic=int((pd['clas'] == 2).sum()), cmode0=int((pd['cmode'] == 0).sum()),
                            shift_mode=int(((pd['cmode'] == 0) & (pd['lc_ns2'] == 1)).sum()))
    res['errors'] = nerr
    res['examples'] = bad[:40]
    res['verdict'] = 'PASS' if nerr == 0 else 'FAIL'
    (WORK/'p0-parser.json').write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps({k: v for k, v in res.items() if k != 'examples'}, indent=1))
    if nerr:
        print(json.dumps(bad[:10], indent=1))
        raise SystemExit(1)


def cmd_gate():
    import gate
    res = {}
    recs = dev_words()
    W = np.array([r[4] for r in recs], np.uint8)
    hq = np.isin(W[:, 0], (0xF8, 0xF9))
    Wd = W[hq]
    role = np.array([r[3] for r in recs])[hq]
    # parser vs decoder: role 0 with every bit known; role 1 with j0..j4 known (j5.. unknown -> compare final bands)
    g = gate.run_gate(Wd, energies=True, tag='p0-energies')
    km = np.where((role == 0)[:, None], np.full((len(Wd), 33), 0xFF, np.uint8), eb.known_mask(set(range(5))))
    p = eb.parse(Wd, km)
    out = {}
    for cname, cl in (('NORMAL', 0), ('TRANSIENT', 1), ('HARMONIC', 2)):
        for r in (0, 1):
            sel = (p['clas'] == cl) & (role == r)
            n = int(sel.sum())
            if not n:
                continue
            nf = p['n_fin'][sel]
            Eg = g['E'][sel]
            Ep = p['E'][sel]
            bands = p['bands'][sel]
            # final bands must equal the decoder's dequantised energies exactly; TRANSIENT energies are compared after
            # the decoder's reordering, so only where all 32 are final
            eq = np.array([np.array_equal(Ep[i, :nf[i]].view(np.uint32), Eg[i, :nf[i]].view(np.uint32))
                           if cl != 1 else (nf[i] < bands[i] or np.array_equal(Ep[i, :32].view(np.uint32),
                                                                                Eg[i, :32].view(np.uint32)))
                           for i in range(n)])
            env_eq = (p['env_end'][sel] == g['ptr_after_env'][sel]) | (p['n_fin'][sel] < p['bands'][sel])
            cls_eq = (g['clas'][sel] == cl)
            out[f'{cname}_role{r}'] = dict(words=n, class_agree=int(cls_eq.sum()), final_bands_exact=int(eq.sum()),
                                          env_end_agree_where_complete=int(env_eq.sum()),
                                          all_final=int((nf == bands).sum()))
    res['parser_vs_decoder'] = out
    res['harmonic_scored'] = bool(all(v['final_bands_exact'] == v['words'] and v['class_agree'] == v['words']
                                      for k, v in out.items() if k.startswith('HARMONIC')))
    res['parser_vs_decoder_all_exact'] = bool(all(v['final_bands_exact'] == v['words'] and v['class_agree'] == v['words']
                                                  for v in out.values()))
    # G264 power
    d = pickle.load(open(WORK/'data-dev.pkl', 'rb'))
    s = pickle.load(open(WORK/'data-syn.pkl', 'rb'))
    pw = {}
    for name, roles in (('dev', d['roles']), ('syn', s['roles'])):
        cw = np.array([fr['cw'] for ro in roles for fr in ro['frames']], np.uint8)
        tk = np.array([ro['truth'] for ro in roles for fr in ro['frames']], np.uint8)
        truth_words = eb.apply_key(cw, tk)
        gt = gate.run_gate(truth_words, tag=f'p0-truth-{name}')
        pas = gate.passes(gt)
        rng = np.random.default_rng([SEED, 64, len(name)])
        pick = rng.choice(len(cw), size=min(500, len(cw)), replace=False)
        rk = rng.integers(0, 256, (len(pick), 200, 4)).astype(np.uint8)
        rw = eb.apply_key(np.repeat(cw[pick], 200, 0), rk.reshape(-1, 4))
        grr = gate.run_gate(rw, tag=f'p0-random-{name}')
        gr = gate.passes(grr)
        nm_keys = np.repeat(tk[pick][:, None, :], 32, 1).copy()
        jj = rng.integers(0, 4, (len(pick), 32))
        vv = rng.integers(1, 256, (len(pick), 32)).astype(np.uint8)
        for a in range(len(pick)):
            for b in range(32):
                nm_keys[a, b, jj[a, b]] ^= vv[a, b]
        nw = eb.apply_key(np.repeat(cw[pick], 32, 0), nm_keys.reshape(-1, 4))
        gnr = gate.run_gate(nw, tag=f'p0-nearmiss-{name}')
        gn = gate.passes(gnr)

        def why(rec):
            ok_ = gate.passes(rec)
            out_ = {gate.REASONS[int(r_)]: int(c_) for r_, c_ in zip(*np.unique(rec['reason'][~ok_], return_counts=True))}
            out_['ok_but_ptr_end_not_264'] = int(((rec['reason'] == 0) & (rec['ptr_end'] != 264)).sum())
            return out_
        reasons = {}
        for r_, c_ in zip(*np.unique(gt['reason'], return_counts=True)):
            reasons[gate.REASONS[int(r_)]] = int(c_)
        fail_idx = np.flatnonzero(~pas)
        # state sensitivity (PLAN 4.6): the same truth words gated from two other priming states; the words whose
        # record (reason, class, pointers, budgets) changes are the state-affected frames, listed
        diff_idx = set()
        for alt in gate.ALT_PRIMES:
            ga = gate.run_gate(truth_words, tag=f'p0-truth-{name}-alt', priming=alt)
            for f_ in ('reason', 'clas', 'ptr_after_env', 'ptr_after_flags', 'budget_pre', 'budget_post', 'ptr_end'):
                diff_idx |= set(np.flatnonzero(ga[f_] != gt[f_]).tolist())
        owners = [(ro['unit'], int(ro['group']), int(ro['role']), int(fr['slot'])) for ro in roles for fr in ro['frames']]
        state_dep = [dict(unit=owners[i][0], group=owners[i][1], role=owners[i][2], slot=owners[i][3],
                          ptr_after_flags=int(gt['ptr_after_flags'][i]), budget_post=int(gt['budget_post'][i]))
                     for i in sorted(diff_idx)]
        pw[name] = dict(truth_words=len(cw), truth_pass=int(pas.sum()), truth_pass_rate=round(float(pas.mean()), 5),
                        state_dependent_words=len(state_dep), state_dependent_list=state_dep,
                        truth_reasons=reasons,
                        truth_fail_ptr_end=[int(x) for x in gt['ptr_end'][fail_idx][:20]],
                        random_words=len(gr), random_pass_rate=round(float(gr.mean()), 5),
                        random_fail_reasons=why(grr),
                        nearmiss_words=len(gn), nearmiss_pass_rate=round(float(gn.mean()), 5),
                        nearmiss_fail_reasons=why(gnr),
                        roles=len(roles), roles_truth_pass=int(sum(
                            all(pas[o:o + len(ro['frames'])]) for o, ro in zip(
                                np.cumsum([0] + [len(r['frames']) for r in roles[:-1]]), roles))))
    res['g264_power'] = pw
    res['g264_rule'] = ('as planned: every searched frame reason ok and ptr_end 264' if pw['dev']['truth_pass_rate'] >= 0.99
                        else 'fallback (PLAN 4.6): passes for at least one of the 256 j4 values, top 8 candidates')
    (WORK/'p0-gate.json').write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps(res, indent=1))


def cmd_h3check():
    import gate
    res = gate.h3_crosscheck()
    (WORK/'p0-h3check.json').write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps(res, indent=1))


def _splitmix(x):
    M = 0xFFFFFFFFFFFFFFFF
    x = (x + 0x9E3779B97F4A7C15) & M
    x = ((x ^ (x >> 30))*0xBF58476D1CE4E5B9) & M
    x = ((x ^ (x >> 27))*0x94D049BB133111EB) & M
    return x ^ (x >> 31)


def cmd_beamcheck():
    """The beam's internal scoring and ranking against brute force with one-shot scoring (eb.score):
    (1) stage 1: all 65,536 (j0,j1) scored one-shot with j0,j1 known; the truth's stage-1 score must equal tS[0] and
        its rank under (score desc, seeded tie key asc) must equal the beam's info[0];
    (2) eb.emax (the Q2 helper): for the true (j0,j1), the max over all 65,536 (j2,j3) by one-shot scoring must equal
        emax's value, and must be >= the truth's stage-3 score.
    On 6 seeded SYN roles and 4 seeded DEV roles with 1-4 frames, fold models as in beam.py."""
    import fit
    res = []
    for setname, nsel in (('syn', 6), ('dev', 4)):
        data = pickle.load(open(WORK/f'data-{setname}.pkl', 'rb'))
        folds = ('dev0448', 'dev1246') if setname == 'dev' else ('A', 'B')
        rng = np.random.default_rng([SEED, 11, len(setname)])
        cand = [i for i, r in enumerate(data['roles']) if 1 <= len(r['frames']) <= 4]
        for i in rng.choice(cand, size=nsel, replace=False):
            ro = data['roles'][i]
            cal = [f for f in folds if f != ro['fold']][0]
            model = fit.fit([r for r in data['roles'] if r['fold'] == cal], [c for c in data['calib'] if c['fold'] == cal],
                            cal, dev=(setname == 'dev'))
            cw = np.array([fr['cw'] for fr in ro['frames']], np.uint8)
            anchors = [dict(anchors=fr['anchors']) for fr in ro['frames']]
            nF = len(cw)
            b = eb.beam(cw, anchors, model, truth=ro['truth'].astype(np.int32))
            # (1) stage 1 brute force
            j01 = np.arange(65536)
            keys = np.stack([j01 >> 8, j01 & 255], 1).astype(np.uint8)
            # rows: frame-major blocks of 65,536 (np.repeat orders frame by frame), keys cycling inside each block
            W = eb.apply_key(np.repeat(cw, 65536, 0), keys[np.tile(np.arange(65536), nF)], js=(0, 1))
            fr_ctx = [anchors[f] for f in range(nF) for _ in range(65536)]
            sc = eb.score(W, eb.known_mask({0, 1})[0], fr_ctx, model).reshape(nF, 65536).sum(0)
            tkey = int(ro['truth'][0])*256 + int(ro['truth'][1])
            seed = 20261204
            tk = np.array([_splitmix(seed ^ (k << 16) ^ 0x1000000000) for k in range(65536)], dtype=np.uint64)
            ts = sc[tkey]
            better = (sc > ts) | ((sc == ts) & (tk < tk[tkey]))
            r1 = int(better.sum()) + 1
            # (2) emax brute force over (j2, j3) at the true (j0, j1)
            em, arg = eb.emax(cw, anchors, model, ro['truth'][0], ro['truth'][1])
            j23 = np.arange(65536)
            k4 = np.stack([np.full(65536, ro['truth'][0]), np.full(65536, ro['truth'][1]), j23 >> 8, j23 & 255], 1)
            W4 = eb.apply_key(np.repeat(cw, 65536, 0), k4.astype(np.uint8)[np.tile(np.arange(65536), nF)])
            sc4 = eb.score(W4, eb.known_mask({0, 1, 2, 3})[0], fr_ctx, model).reshape(nF, 65536).sum(0)
            res.append(dict(role=f"{ro['set']}:{ro['unit']}:{ro['group']}:r{ro['role']}", n_frames=nF,
                            stage1_truth_score_equal=bool(abs(ts - b['tS'][0]) <= 1e-9*max(1, abs(ts)) or
                                                          (np.isneginf(ts) and np.isneginf(b['tS'][0]))),
                            stage1_rank_bruteforce=r1, stage1_rank_beam=int(b['info'][0]),
                            emax=em, emax_bruteforce=float(sc4.max()), emax_equal=bool(em == float(sc4.max())),
                            emax_arg_score=float(sc4[arg[0]*256 + arg[1]]),
                            emax_ge_truth=bool(em >= b['tS'][2] or np.isneginf(b['tS'][2]))))
    ok = all(r['stage1_truth_score_equal'] and r['stage1_rank_bruteforce'] == r['stage1_rank_beam'] and r['emax_equal']
             and r['emax_ge_truth'] and r['emax_arg_score'] == r['emax'] for r in res)
    out = dict(roles=res, verdict='PASS' if ok else 'FAIL')
    (WORK/'p0-beamcheck.json').write_text(json.dumps(out, indent=1) + '\n')
    print(json.dumps(out, indent=1))
    if not ok:
        raise SystemExit(1)


if __name__ == '__main__':
    {'parser': cmd_parser, 'gate': cmd_gate, 'h3check': cmd_h3check, 'beamcheck': cmd_beamcheck}[sys.argv[1]]()
