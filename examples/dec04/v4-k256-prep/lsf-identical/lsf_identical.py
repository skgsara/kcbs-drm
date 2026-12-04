#!/usr/bin/env python3
"""v4-k256-prep, prerequisite 2: how LSF-identical keys are scored (development data only; no decoder runs).

DRAFT: not frozen, not registered; needs the owner's go-ahead.

    env PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 nice -n 19 python3 -B lsf_identical.py dev      # DEV, K=32 and K=64
    env PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 nice -n 19 python3 -B lsf_identical.py syn      # synthetic, K=32/64/256
    env PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 nice -n 19 python3 -B lsf_identical.py report   # results.json
    (add --with-pcm to dev / syn to read tie_audio.py's PCM comparisons once they exist; without it the audio
    convention is reported as pending, which is how this role's outputs were made)

Every subcommand is light (well under 60 s of CPU; each records its CPU time). Before it starts it waits until
fewer than 3 processes of this workflow (command line containing `v4-k256-prep`, queue drivers excluded) are
running, or fewer than 1 while a registered evaluation runs (PLAN.md section 2), so it never runs as a fourth one.

Inputs, all existing outputs of the v4-k64 round (nothing is re-run):
  DEV      work/v4-k64/analyse/cvfold-{dev1246,dev0448}.pkl (the K=64 round's fold features), dev64/ and dev32/
           candidate pickles and joints (saved decodes), devtd64/ and devtd32/ (truth-deleted), the frozen
           work/dec03-rerank/rerank-cv-v3.json, examples/dec03/v4-k64/results.json and critique outputs (checks).
  syn      work/v4-k64/{vb05,am02}/joint64.npz and joint32.npz (500 groups), work/v4-k64/critique/feat-{set}.npz
           (64-row features), work/v4-k64/{set}-td{2,3}/joint64.npz, the K=256 stage work/v4-k64/wider/ (first 250
           groups, through wider_analyse.records, fixups included), work/syn/{set}/syn.npz (mode bytes only).
  PCM      only with --with-pcm: tie_audio.py's output (PLAN.md D5, C4; work/v4-k256-prep/ties/dev.json as the plan
           names it, or line D's work/v4-k256-prep/dev-k256/ties/dev.npz). Without it the audio convention is reported
           as pending, bounded by exact (no tie PCM-identical) and lsf (all ties PCM-identical).

Outputs: work/v4-k256-prep/lsf-identical/{dev.json, dev-per-role.npz, syn.json, syn-ties.json, jobs.jsonl} and
examples/dec04/v4-k256-prep/lsf-identical/results.json.
"""
import hashlib
import json
import os
from pathlib import Path
import pickle
import resource
import subprocess
import sys
import time

sys.dont_write_bytecode = True

import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import conventions as CV  # noqa: E402

AN = CV.AN
ROOT = CV.ROOT
W = ROOT/'work/v4-k64'
P = ROOT/'work/v4-k256-prep'
OUT = P/'lsf-identical'
CAPS = ('dev1246', 'dev0448')
SETS = ('vb05', 'am02')
SEED = 20261204
BUSY = 'run_capture_eval2|run_check.sh|recover_carousel_keys'
DRIVERS = ('dev_run.py', 'calib_run.py', 'queue.py', 'jobqueue.py')
PCM_DEV = (P/'ties'/'dev.json', P/'dev-k256'/'ties'/'dev.npz')     # PLAN.md's path; line D's actual output
PCM_SYN = (P/'ties'/'syn.json',)


# ----------------------------------------------------------------------------------------------- housekeeping
def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as fh:
        for b in iter(lambda: fh.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def cpu_s():
    r = resource.getrusage(resource.RUSAGE_SELF)
    return r.ru_utime + r.ru_stime


def workflow_procs():
    """PIDs of running processes of this workflow (python or EVS decoder, command line naming v4-k256-prep, queue
    drivers excluded), other than this process and its ancestors."""
    me = set()
    pid = os.getpid()
    while pid > 1:
        me.add(pid)
        try:
            pid = int(open(f'/proc/{pid}/stat').read().rsplit(')', 1)[1].split()[1])
        except (OSError, ValueError, IndexError):
            break
    out = []
    for d in os.listdir('/proc'):
        if not d.isdigit() or int(d) in me:
            continue
        try:
            cmd = open(f'/proc/{d}/cmdline', 'rb').read().replace(b'\0', b' ').decode(errors='replace')
            comm = open(f'/proc/{d}/comm').read().strip()
        except OSError:
            continue
        if 'v4-k256-prep' in cmd and (comm.startswith('python') or comm.startswith('EVS')) and \
                not any(x in cmd for x in DRIVERS):
            out.append(int(d))
    return out


def wait_for_slot(max_wait=4*3600):
    """PLAN.md section 2: light jobs only run in a free slot, never as a fourth process (one while a registered
    evaluation runs)."""
    t0 = time.time()
    while True:
        busy = subprocess.run(['pgrep', '-f', BUSY], capture_output=True, text=True).stdout.strip() != ''
        cap = 1 if busy else 3
        n = len(workflow_procs())
        if n < cap:
            return dict(waited_s=round(time.time() - t0, 1), workflow_procs_at_start=n, cap=cap, registered_eval_running=busy)
        if time.time() - t0 > max_wait:
            raise SystemExit(f'no free slot after {max_wait} s ({n} workflow processes, cap {cap})')
        time.sleep(20)


def log_job(name, slot, t0, c0, outputs):
    rec = dict(job=name, argv=sys.argv, start=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(t0)),
               end=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), wall_s=round(time.time() - t0, 2),
               cpu_s=round(cpu_s() - c0, 2), slot=slot, outputs_sha256={str(Path(p).relative_to(ROOT)): sha(p) for p in outputs})
    with open(OUT/'jobs.jsonl', 'a') as fh:
        fh.write(json.dumps(rec) + '\n')
    return rec


def jsonable(o):
    if isinstance(o, dict):
        return {str(k): jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [jsonable(v) for v in o]
    if isinstance(o, np.ndarray):
        return jsonable(o.tolist())
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return None if np.isnan(o) else float(o)
    if isinstance(o, float) and np.isnan(o):
        return None
    return o


def gboot_strat(keys, strata, cols, fn, B=10000, seed=SEED):
    """analyse.gboot with resampling done within each stratum (PLAN.md section 4: units (capture, gid), stratified
    by capture). Returns dict(d, lo, hi)."""
    keys, strata, cols = np.asarray(keys), np.asarray(strata), np.asarray(cols, float)
    rng = np.random.default_rng(seed)
    tot = np.zeros((B, cols.shape[1]))
    for s in np.unique(strata):
        m = strata == s
        ug, inv = np.unique(keys[m], return_inverse=True, axis=0) if keys.ndim > 1 else np.unique(keys[m], return_inverse=True)
        G = np.zeros((len(ug), cols.shape[1]))
        np.add.at(G, inv.ravel(), cols[m])
        for b0 in range(0, B, 1000):
            nb = min(1000, B - b0)
            tot[b0:b0 + nb] += rng.multinomial(len(ug), np.full(len(ug), 1/len(ug)), size=nb) @ G
    with np.errstate(invalid='ignore', divide='ignore'):
        est = fn(tot)
        point = float(fn(cols.sum(0)[None])[0])
    lo, hi = np.nanquantile(est, [0.025, 0.975])
    return dict(d=point, lo=float(lo), hi=float(hi))


def paired(keys, strata, a, b):
    a, b = np.asarray(a, bool), np.asarray(b, bool)
    c = np.stack([a, b, np.ones(len(a))], 1).astype(float)
    return dict(a=float(a.mean()), b=float(b.mean()), diff=AN.diff_prop(keys, a, b),
                diff_stratified=gboot_strat(keys, strata, c, lambda S: (S[:, 1] - S[:, 0])/S[:, 2]),
                mcnemar=AN.mcnemar(a, b))


# ----------------------------------------------------------------------------------------------- DEV
def dev_variants():
    """The K=64 round's DEV variants recomputed with analyse.py's own fold code from its fold-feature pickles:
    A (v3 recipe at K=32), B (K=32 weights on K=64 lists), C (K=64 refit on K=64 lists, the round's chosen C)."""
    V = {v: {} for v in 'ABC'}
    TD = {v: {} for v in 'ABC'}
    W_ = {v: {} for v in 'ABC'}
    for test in CAPS:
        with open(W/'analyse'/f'cvfold-{test}.pkl', 'rb') as fh:
            f = pickle.load(fh)
        train = f['train']
        trn, tst, tdr = f['rows'][('dev', train)], f['rows'][('dev', test)], f['rows'][('devtd', test)]
        w32, sd32 = AN.fit_w(AN.cv_rows(trn, 32))
        w64, sd64 = AN.fit_w(AN.cv_rows(trn, 64))
        for name, K, (w, sd) in (('A', 32, (w32, sd32)), ('B', 64, (w32, sd32)), ('C', 64, (w64, sd64))):
            rows = AN.cv_rows(tst, K)
            conf, hit, pick = AN.apply_w(rows, w, sd)
            V[name][test] = dict(conf=conf, hit=hit, pick=pick, K=K, gid=np.array([r['gid'] for r in rows]),
                                 truth=np.array([r['truth'] for r in rows]), inlist=np.array([r['y'] >= 0 for r in rows]))
            W_[name][test] = (w/sd).tolist()
            tdrows = AN.cv_rows(tdr, K)
            c_td, h_td, p_td = AN.apply_w(tdrows, w, sd)
            assert not h_td.any()
            TD[name][test] = dict(conf=c_td, pick=p_td, gid=np.array([r['gid'] for r in tdrows]),
                                  truth=np.array([r['truth'] for r in tdrows]))
    return V, TD, W_


def dev_ties():
    """Per (capture, gid): the decoded LSF-equivalence class over the saved K=64 list (and the K=32 list), the
    table scores, the truth-deleted class size, the role's ACELP mode bytes, and checks of the inference rule
    and of the truth-deleted lists."""
    T = {}
    chk = dict(roles=0, truth_listed64=0, truth_listed32=0, k32_class_equals_k64_prefix=0, class_eq_all_60_frames=0,
               class_members=0, class_members_S_tie=0, inference_vs_decode=[0, 0], td_class_size_equals_decoded=[0, 0],
               td_cands_decoding_to_truth_lsf=0, td_roles_checked=0, td_in_run_full_eq_slots_nonzero=0, td_flagdiff_nonzero=0)
    for cap in CAPS:
        Cs = pickle.load(open(W/'dev64'/f'cands-{cap}-r1.pkl', 'rb'))
        C32 = {int(c['gid']): c for c in pickle.load(open(W/'dev32'/f'cands-{cap}-r1.pkl', 'rb'))}
        Ctd = {int(c['gid']): c for c in pickle.load(open(W/'devtd64'/f'cands-{cap}-r1.pkl', 'rb'))}
        J = dict(np.load(W/'dev64'/f'joint-{cap}-r1.npz'))
        Jt = dict(np.load(W/'devtd64'/f'joint-{cap}-r1.npz'))
        with open(W/'analyse'/f'cvfold-{cap}.pkl', 'rb') as fh:
            frows = {r['gid']: r for r in pickle.load(fh)['rows'][('dev', cap)]}
        for C in Cs:
            g = int(C['gid'])
            i = int(np.flatnonzero(J['gid'] == g)[0])
            it = int(np.flatnonzero(Jt['gid'] == g)[0])
            top = np.asarray(C['top'], np.int64)
            assert np.array_equal(top, J['top_keys'][i][:64])
            cls = CV.lsf_class_decoded(C)
            c32 = CV.lsf_class_decoded(C32[g])
            sl = np.asarray(C['slots'])
            ac = [int(s) for s in sl if CV.acelp(C['modes'][s])]
            modes = [int(C['modes'][s]) for s in ac]
            n_eq_td = int(Jt['x_td_n_equiv'][it])
            chk['roles'] += 1
            chk['td_flagdiff_nonzero'] += int(Jt['x_td_n_flagdiff'][it] != 0)
            chk['td_in_run_full_eq_slots_nonzero'] += int(Jt['x_td_full_eq_slots'][it] != 0)
            rec = dict(cap=cap, gid=g, top=top, cls=cls, S=J['top_S'][i][:64].astype(float), truth=int(C['truth']),
                       truth_score=float(J['truth_score'][i]), truth_rank=int(J['x_truth_rank'][i]), n_equiv_td=n_eq_td,
                       modes=modes, families=sorted({CV.family(m) for m in modes}), xors=[], prior_differs=None)
            if cls is not None:
                chk['truth_listed64'] += 1
                ti = int(np.flatnonzero(top == C['truth'])[0])
                R = C['real']
                eqall = CV.same(R, R[ti][None]).all((1, 2))
                chk['class_members'] += int(cls.sum())
                chk['class_eq_all_60_frames'] += int((cls & eqall).sum())
                chk['class_members_S_tie'] += int((rec['S'][cls] == rec['S'][ti]).sum())
                F = frows[g]['F']
                inf = CV.lsf_class_inferred(top, rec['S'], F, C['truth'])
                chk['inference_vs_decode'][0] += int(np.array_equal(inf, cls))
                chk['inference_vs_decode'][1] += 1
                chk['td_class_size_equals_decoded'][0] += int(n_eq_td == int(cls.sum()))
                chk['td_class_size_equals_decoded'][1] += 1
                rec['xors'] = sorted(int(k) ^ int(C['truth']) for k in top[cls] if k != C['truth'])
                if cls.sum() > 1:
                    rec['prior_differs'] = bool(len(np.unique(F[cls, 2])) > 1)
                # truth-deleted candidates of this role: none may decode to the truth's LSF vectors
                TC = Ctd[g]
                tsl = np.asarray(TC['slots'])
                chk['td_roles_checked'] += 1
                chk['td_cands_decoding_to_truth_lsf'] += int(CV.same(TC['real'][:, tsl], R[ti][sl][None]).all((1, 2)).sum())
            if c32 is not None:
                chk['truth_listed32'] += 1
                chk['k32_class_equals_k64_prefix'] += int(np.array_equal(c32, cls[:32]))
            T[(cap, g)] = rec
    return T, chk


def _modes_hist(recs):
    h = {}
    for r in recs:
        for m in r['modes']:
            h[f'0x{m:02x}'] = h.get(f'0x{m:02x}', 0) + 1
    return dict(sorted(h.items()))


def _set_hist(recs):
    h = {}
    for r in recs:
        k = ','.join(f'0x{m:02x}' for m in sorted(set(r['modes'])))
        h[k] = h.get(k, 0) + 1
    return dict(sorted(h.items()))


def lsf_ok_dev(T, cap, gid, pick):
    """lsf convention on DEV: decoded class where the truth is listed; otherwise decided by the truth-deleted class
    size (1: only the truth) or by the table score (every class member ties with the truth in S; checked), else
    None."""
    r = T[(cap, int(gid))]
    if int(pick) == r['truth']:
        return True, 'exact'
    if r['cls'] is not None:
        return CV.pick_lsf_ok(pick, r['truth'], r['top'], r['cls']), 'decoded'
    if r['n_equiv_td'] == 1:
        return False, 'td class size 1'
    j = np.flatnonzero(r['top'] == int(pick))
    if len(j) and r['S'][j[0]] != r['truth_score']:
        return False, 'table score differs from the truth'
    return None, 'undecidable'


def summarise(ok, conf, cap, inlist, td_conf, td_cap, thr_fixed=CV.THR_V3):
    ok, conf, cap, inlist = np.asarray(ok, bool), np.asarray(conf, float), np.asarray(cap), np.asarray(inlist, bool)
    L = CV.listening(ok, conf)
    thr = L['band_rule_threshold']
    td_conf, td_cap = np.asarray(td_conf, float), np.asarray(td_cap)
    L['top1'] = {c: AN.prop(ok[cap == c]) for c in CAPS} | {'pooled': AN.prop(ok)}
    L['natural_misses_accepted_0p7'] = AN.prop(conf >= thr_fixed, ~inlist)
    L['natural_misses_accepted_thr'] = AN.prop(conf >= thr, ~inlist)
    L['td_accepted_0p7'] = {c: AN.prop(td_conf[td_cap == c] >= thr_fixed) for c in CAPS} | {'pooled': AN.prop(td_conf >= thr_fixed)}
    L['td_accepted_thr'] = {c: AN.prop(td_conf[td_cap == c] >= thr) for c in CAPS} | {'pooled': AN.prop(td_conf >= thr)}
    return L


def cmd_dev():
    t0, c0 = time.time(), cpu_s()
    slot = wait_for_slot()
    OUT.mkdir(parents=True, exist_ok=True)
    V, TD, Wts = dev_variants()
    T, tchk = dev_ties()
    pcm = CV.load_tie_audio(*PCM_DEV) if '--with-pcm' in sys.argv else None
    res = dict(phase='v4-k256-prep prerequisite 2, DEV (existing K=32/K=64 outputs; no decoder run)',
               draft='DRAFT: not frozen, not registered; needs the owner\'s go-ahead.',
               pcm_source=(next(iter(pcm.values()))['source_file'] if pcm else None),
               pcm_note=('PCM comparisons are read only with --with-pcm, from the first existing of ' +
                         ', '.join(str(Path(x).relative_to(ROOT)) for x in PCM_DEV) + ' (tie_audio.py, PLAN.md D5). The '
                         'chain re-score decode context of a DEV candidate does not depend on K (no re-ranker in the DEV '
                         'search), so D5\'s K=256 decodes apply to the K=32 and K=64 picks.'))
    # ---- reproduction checks
    cv = json.loads((ROOT/'work/dec03-rerank/rerank-cv-v3.json').read_text())
    rj = json.loads((ROOT/'examples/dec03/v4-k64/results.json').read_text())['dev_reranker']['variants']
    crit = dict(np.load(W/'critique'/'dev-per-role.npz'))
    rep = {}
    for c in CAPS:
        rep[f'A_{c}_equals_rerank_cv_v3_per_role'] = bool(V['A'][c]['conf'].tolist() == cv[c]['per_role']['conf'] and
                                                         V['A'][c]['hit'].astype(int).tolist() == cv[c]['per_role']['hit'])
    for v in 'ABC':
        hit = np.concatenate([V[v][c]['hit'] for c in CAPS])
        conf = np.concatenate([V[v][c]['conf'] for c in CAPS])
        tdc = np.concatenate([TD[v][c]['conf'] for c in CAPS])
        rep[f'{v}_top1_equals_results_json'] = int(hit.sum()) == rj[v]['top1']['pooled']['k']
        rep[f'{v}_threshold_equals_results_json'] = float(AN.band_threshold(AN.band_table(conf, hit))) == float(rj[v]['band_rule_threshold'])
        rep[f'{v}_td_acc_0p7_equals_results_json'] = int((tdc >= 0.7).sum()) == rj[v]['td_accepted_0p7']['pooled']['k']
        cm = {(str(a), int(g)): int(p) for a, g, p in zip(crit[f'{v}_cap'], crit[f'{v}_gid'], crit[f'{v}_pick'])}
        mine = {(c, int(g)): int(p) for c in CAPS for g, p in zip(V[v][c]['gid'], V[v][c]['pick'])}
        rep[f'{v}_picks_equal_critique'] = mine == cm
    res['reproduction'] = rep
    res['weights_raw_scale'] = Wts
    # ---- tie classes
    ties = {}
    for cap in CAPS:
        recs = [r for (c, g), r in T.items() if c == cap]
        tie = [r for r in recs if r['n_equiv_td'] > 1]
        fams, modes, xors = {}, {}, {}
        for r in tie:
            fams[''.join(r['families'])] = fams.get(''.join(r['families']), 0) + 1
            for m in r['modes']:
                modes[f'0x{m:02x}'] = modes.get(f'0x{m:02x}', 0) + 1
            for x in r['xors']:
                xors[f'0x{x:04x}'] = xors.get(f'0x{x:04x}', 0) + 1
        ties[cap] = dict(roles=len(recs),
                         td_class_size_hist={str(k): int(sum(r['n_equiv_td'] == k for r in recs)) for k in sorted({r['n_equiv_td'] for r in recs})},
                         tie_roles=len(tie), tie_roles_truth_rank_lt32=sum(r['truth_rank'] < 32 for r in tie),
                         tie_roles_truth_rank_lt64=sum(r['truth_rank'] < 64 for r in tie),
                         tie_roles_truth_rank_lt256=sum(r['truth_rank'] < 256 for r in tie),
                         tie_roles_beyond_64=[dict(gid=r['gid'], truth_rank=r['truth_rank']) for r in tie if r['truth_rank'] >= 64],
                         decoded_class_size_hist_truth_listed64={str(k): int(sum(r['cls'] is not None and int(r['cls'].sum()) == k for r in recs))
                                                                 for k in sorted({int(r['cls'].sum()) for r in recs if r['cls'] is not None})},
                         acelp_families_of_tie_roles=fams, acelp_mode_bytes_of_tie_roles=modes,
                         key_xor_truth_of_class_members=xors,
                         tie_roles_with_non_inactive_acelp_frame=sum(any(f != 'I' for f in r['families']) for r in tie),
                         tie_roles_prior_feature_differs_in_class=sum(bool(r['prior_differs']) for r in tie if r['prior_differs'] is not None),
                         tie_roles_with_decoded_class=sum(r['prior_differs'] is not None for r in tie),
                         inactive_only_roles=sum(r['families'] == ['I'] for r in recs),
                         inactive_only_roles_that_are_tie_roles=sum(r['families'] == ['I'] and r['n_equiv_td'] > 1 for r in recs),
                         inactive_only_non_tie_mode_bytes=_modes_hist([r for r in recs if r['families'] == ['I'] and r['n_equiv_td'] == 1]),
                         tie_roles_mode_byte_sets=_set_hist(tie),
                         inactive_only_non_tie_mode_byte_sets=_set_hist([r for r in recs if r['families'] == ['I'] and r['n_equiv_td'] == 1]))
    res['tie_classes'] = dict(per_capture=ties, checks=tchk)
    # ---- per-pick conventions
    per = {}
    for v in 'ABC':
        cap = np.concatenate([[c]*len(V[v][c]['gid']) for c in CAPS])
        gid = np.concatenate([V[v][c]['gid'] for c in CAPS])
        pick = np.concatenate([V[v][c]['pick'] for c in CAPS])
        conf = np.concatenate([V[v][c]['conf'] for c in CAPS])
        hit = np.concatenate([V[v][c]['hit'] for c in CAPS])
        inl = np.concatenate([V[v][c]['inlist'] for c in CAPS])
        truth = np.concatenate([V[v][c]['truth'] for c in CAPS])
        lsf, how = zip(*[lsf_ok_dev(T, c, g, p) for c, g, p in zip(cap, gid, pick)])
        aud = [None if l is None else CV.pick_audio_ok(p, t, l, c, g, 1, pcm) for p, t, l, c, g in zip(pick, truth, lsf, cap, gid)]
        tdcap = np.concatenate([[c]*len(TD[v][c]['gid']) for c in CAPS])
        per[v] = dict(cap=cap, gid=gid, pick=pick, conf=conf, exact=hit, inlist=inl, truth=truth,
                      lsf_raw=np.array(lsf, object), lsf_how=np.array(how), audio_raw=np.array(aud, object),
                      td_conf=np.concatenate([TD[v][c]['conf'] for c in CAPS]), td_cap=tdcap,
                      td_gid=np.concatenate([TD[v][c]['gid'] for c in CAPS]),
                      tie=np.array([T[(c, int(g))]['n_equiv_td'] > 1 for c, g in zip(cap, gid)]))
        assert np.array_equal(hit, pick == truth)
    keys = np.array([[CAPS.index(c), int(g)] for c, g in zip(per['A']['cap'], per['A']['gid'])])
    strata = keys[:, 0]
    for v in 'BC':
        assert np.array_equal(per[v]['gid'], per['A']['gid']) and np.array_equal(per[v]['cap'], per['A']['cap'])
    out_v = {}
    for v in 'ABC':
        d = per[v]
        und = np.array([x is None for x in d['lsf_raw']])
        lsf = np.array([bool(x) for x in d['lsf_raw']])
        aud_pending = np.array([x is None for x in d['audio_raw']])
        aud = np.array([bool(x) for x in d['audio_raw']])
        d['lsf'], d['audio_pending'], d['audio'] = lsf, aud_pending, aud
        R = dict(K=int(V[v][CAPS[0]]['K']), n=int(len(lsf)), lsf_undecidable=int(und.sum()),
                 lsf_decided_by={h: int((d['lsf_how'] == h).sum()) for h in np.unique(d['lsf_how'])},
                 wrong_exact={c: int((~d['exact'] & (d['cap'] == c)).sum()) for c in CAPS},
                 wrong_lsf_equivalent={c: int((lsf & ~d['exact'] & (d['cap'] == c)).sum()) for c in CAPS},
                 wrong_lsf_equivalent_gids={c: sorted(int(g) for g in d['gid'][lsf & ~d['exact'] & (d['cap'] == c)]) for c in CAPS},
                 tie_roles=int(d['tie'].sum()), tie_roles_pick_exact=int((d['tie'] & d['exact']).sum()),
                 tie_roles_pick_lsf_equiv_wrong=int((d['tie'] & lsf & ~d['exact']).sum()),
                 tie_roles_pick_other_wrong=int((d['tie'] & ~lsf).sum()),
                 tie_roles_conf_quantiles=[float(x) for x in np.quantile(d['conf'][d['tie']], [0.0, 0.25, 0.5, 0.75, 1.0])],
                 tie_roles_accepted_0p7=int((d['tie'] & (d['conf'] >= 0.7)).sum()))
        R['exact'] = summarise(d['exact'], d['conf'], d['cap'], d['inlist'], d['td_conf'], d['td_cap'])
        R['lsf'] = summarise(lsf, d['conf'], d['cap'], d['inlist'], d['td_conf'], d['td_cap'])
        if not aud_pending.any():
            R['audio'] = summarise(aud, d['conf'], d['cap'], d['inlist'], d['td_conf'], d['td_cap'])
            R['audio_status'] = 'measured'
        else:
            R['audio'] = None
            R['audio_status'] = (f'pending: {int(aud_pending.sum())} LSF-equivalent wrong picks have no PCM comparison '
                                 f'(tie_audio.py dev, PLAN.md D5); exact <= audio <= lsf role by role')
            R['audio_sensitivity'] = CV.audio_sensitivity(d['exact'], lsf, d['conf'])
        out_v[v] = R
    res['variants'] = out_v
    res['variants_note'] = ('A = v3 recipe at K=32 (reproduces rerank-cv-v3.json); B = K=32 weights on K=64 lists; '
                            'C = K=64 refit on K=64 lists (the K=64 round\'s chosen C, called C64 in PLAN.md). Truth-deleted '
                            'picks are wrong under every convention: no truth-deleted candidate decodes to the truth\'s LSF '
                            'vectors (tie_classes.checks), so td acceptance changes only through the threshold.')
    # ---- paired comparisons
    pc = {}
    for conv in ('exact', 'lsf'):
        for a_, b_ in (('A', 'B'), ('A', 'C'), ('B', 'C')):
            pc[f'{conv}:{b_}-{a_}'] = paired(keys, strata, per[a_][conv], per[b_][conv])
    if all(not per[v]['audio_pending'].any() for v in 'ABC'):
        for a_, b_ in (('A', 'B'), ('A', 'C'), ('B', 'C')):
            pc[f'audio:{b_}-{a_}'] = paired(keys, strata, per[a_]['audio'], per[b_]['audio'])
    res['paired'] = pc
    # ---- dry run of PLAN.md section 4 rules at K=64 with C64 in place of C256 (descriptive; not a K=256 result)
    res['dry_run_rules_at_k64'] = dry_run(per, keys, strata, out_v)
    # ---- the K=64 round's figure for prerequisite 2, recomputed
    res['critique_statement_check'] = dict(
        statement='On DEV, 30 of A\'s 84 wrong picks decode to the truth\'s LSF vectors; counting them as right moves the '
                  'band-rule threshold from 0.7 to 0.0 and flips the policy rule.',
        A_wrong=int((~per['A']['exact']).sum()), A_wrong_lsf_equivalent=int((per['A']['lsf'] & ~per['A']['exact']).sum()),
        A_threshold_exact=out_v['A']['exact']['band_rule_threshold'], A_threshold_lsf=out_v['A']['lsf']['band_rule_threshold'],
        A_policy_exact=out_v['A']['exact']['policy_at_band_threshold']['policy'],
        A_policy_lsf_at_band_threshold=out_v['A']['lsf']['policy_at_band_threshold'],
        A_policy_lsf_if_threshold_0p7=out_v['A']['lsf']['policy_if_threshold_0p7'])
    np.savez_compressed(OUT/'dev-per-role.npz', **{f'{v}_{k}': (np.array([(-1 if x is None else int(x)) for x in a]) if a.dtype == object else a)
                                                   for v in per for k, a in per[v].items()})
    res['cpu_s'] = round(cpu_s() - c0, 2)
    res['slot'] = slot
    (OUT/'dev.json').write_text(json.dumps(jsonable(res), indent=1))
    rec = log_job('dev', slot, t0, c0, [OUT/'dev.json', OUT/'dev-per-role.npz'])
    print_dev(res)
    print('cpu', rec['cpu_s'], 's')


def dry_run(per, keys, strata, out_v):
    """PLAN.md section 4's (b256), (c256-DEV), (d256-DEV) evaluated with the K=64 refit C64 in place of C256, under
    the two bounding outcomes of the audio convention. Descriptive only: it shows how the scoring convention
    interacts with the fixed rules; it is not a result about K=256 and decides nothing."""
    A, C = per['A'], per['C']
    tdA, tdC = A['td_conf'], C['td_conf']
    assert np.array_equal(A['td_gid'], C['td_gid'])
    tkeys = np.array([[CAPS.index(c), int(g)] for c, g in zip(A['td_cap'], A['td_gid'])])
    b_exact = AN.diff_prop(keys, A['exact'], C['exact'])
    b_exact_s = gboot_strat(keys, strata, np.stack([A['exact'], C['exact'], np.ones(len(keys))], 1).astype(float),
                            lambda S: (S[:, 1] - S[:, 0])/S[:, 2])
    out = dict(note='C64 stands in for C256 and A for A; audio is pending, so both bounding outcomes are shown. '
                    'Descriptive only; the rules are applied as PLAN.md section 4 fixes them.', scenarios={})
    # (c) and (d) at every threshold the audio band rule can return for C64 (see variants.C.audio_sensitivity)
    tA0 = tdA >= 0.7
    wil0 = AN.wilson(int(tA0.sum()), len(tA0))
    byt = {}
    for thr in (0.7, 0.6, 0.5, 0.0):
        acc = C['conf'] >= thr
        tC = tdC >= thr
        dd = AN.diff_prop(tkeys, tA0, tC)
        byt[f'{thr}'] = dict(
            C64_accepted=AN.prop(acc), C64_correct_among_accepted_exact=AN.prop(C['exact'], acc),
            C64_correct_among_accepted_lsf=AN.prop(C['lsf'], acc),
            c_diff_vs_A_at_0p7_exact=float(C['exact'][acc].mean() - A['exact'][A['conf'] >= 0.7].mean()),
            c_diff_vs_A_at_0p7_lsf=float(C['lsf'][acc].mean() - A['lsf'][A['conf'] >= 0.7].mean()),
            C64_td_acceptance=AN.prop(tC), A_td_acceptance_0p7=AN.prop(tA0), A_td_wilson_upper=wil0[1],
            td_paired_C64_minus_A=dd, d_passes=not (float(tC.mean()) > wil0[1] or dd['lo'] > 0))
    out['by_threshold'] = byt
    for scen, conv in (('no_tie_pcm_identical (audio == exact)', 'exact'), ('all_ties_pcm_identical (audio == lsf)', 'lsf')):
        aA, aC = A[conv], C[conv]
        thrC = out_v['C'][conv]['band_rule_threshold']
        b_aud = AN.diff_prop(keys, aA, aC)
        b_aud_s = gboot_strat(keys, strata, np.stack([aA, aC, np.ones(len(keys))], 1).astype(float),
                              lambda S: (S[:, 1] - S[:, 0])/S[:, 2])
        b_pass = b_exact['lo'] > 0 and b_aud['lo'] > 0
        accA, accC = A['conf'] >= 0.7, C['conf'] >= thrC
        caa_A = float(aA[accA].mean())
        caa_C = float(aC[accC].mean()) if accC.any() else None
        c_pass = caa_C is not None and caa_C - caa_A >= 0
        tA, tC = tdA >= 0.7, tdC >= thrC
        wil = AN.wilson(int(tA.sum()), len(tA))
        dd = AN.diff_prop(tkeys, tA, tC)
        d_fail = float(tC.mean()) > wil[1] or dd['lo'] > 0
        out['scenarios'][scen] = dict(
            C64_band_rule_threshold=thrC,
            b=dict(exact_C_minus_A=b_exact, exact_C_minus_A_stratified=b_exact_s, audio_C_minus_A=b_aud,
                   audio_C_minus_A_stratified=b_aud_s, passes=b_pass),
            c=dict(C64_correct_among_accepted_at_thr=caa_C, A_correct_among_accepted_at_0p7=caa_A,
                   diff=(None if caa_C is None else caa_C - caa_A), passes=c_pass),
            d=dict(C64_td_acceptance_at_thr=float(tC.mean()), A_td_acceptance_at_0p7=float(tA.mean()), A_wilson_upper=wil[1],
                   paired_C64_minus_A=dd, passes=not d_fail))
    return out


def print_dev(res):
    print(json.dumps(res['reproduction']))
    print(json.dumps(res['tie_classes']['checks']))
    for cap, t in res['tie_classes']['per_capture'].items():
        print(cap, {k: v for k, v in t.items() if k not in ('acelp_mode_bytes_of_tie_roles',)})
    for v, R in res['variants'].items():
        print(v, 'K', R['K'], 'wrong', R['wrong_exact'], 'lsf-equiv wrong', R['wrong_lsf_equivalent'], 'undecidable', R['lsf_undecidable'],
              R['lsf_decided_by'])
        for conv in ('exact', 'lsf'):
            L = R[conv]
            print(f'   {conv}: top1 {L["top1"]["pooled"]["k"]}/{L["top1"]["pooled"]["n"]} thr {L["band_rule_threshold"]} '
                  f'policy {L["policy_at_band_threshold"]["policy"]} (rej {L["policy_at_band_threshold"]["correct_among_rejected"]}) '
                  f'if 0.7: {L["policy_if_threshold_0p7"]["policy"]} {L["policy_if_threshold_0p7"]["correct_among_rejected"]} '
                  f'td@thr {L["td_accepted_thr"]["pooled"]["p"]:.3f} bands {[(b["n"], None if b["correct"] is None else round(b["correct"], 3)) for b in L["bands"]]}')
        if R.get('audio_sensitivity'):
            print('   audio sensitivity', json.dumps(R['audio_sensitivity']))
    for k, p in res['paired'].items():
        print(k, p['diff'], p['diff_stratified'], p['mcnemar'])
    print(json.dumps(res['dry_run_rules_at_k64'], indent=1, default=str))


# ----------------------------------------------------------------------------------------------- synthetic
def k16(Z, a='k0', b='k1'):
    return (np.asarray(Z[a]).astype(np.int64) << 8) | np.asarray(Z[b]).astype(np.int64)


def syn_k64_round(s):
    """500 groups, the K=64 round's runs: v3 at K=32 (exact emulation) and K=64, the K=64 refit at K=64. Classes
    inferred from the saved K=64 lists (table scores of joint64.npz, features of critique/feat-<set>.npz)."""
    J = dict(np.load(W/s/'joint64.npz'))
    Fz = dict(np.load(W/'critique'/f'feat-{s}.npz'))
    td = {r: dict(np.load(W/f'{s}-td{r}'/'joint64.npz')) for r in (2, 3)}
    pos = {(int(g), int(r)): i for i, (g, r) in enumerate(zip(Fz['gid'], Fz['role']))}
    t = k16(J, 't0', 't1')
    picks = {('v3', 32): k16(J, 'x_e_k0', 'x_e_k1'), ('v3', 64): k16(J), ('refit', 64): None}
    confs = {('v3', 32): J['x_e_conf'], ('v3', 64): J['conf'], ('refit', 64): None}
    n = len(t)
    rf = np.zeros(n, np.int64)
    rfc = np.zeros(n)
    cls_all, neq, how = [], np.zeros(n, int), []
    chk = dict(roles=n, truth_listed=0, inferred_class_size_equals_td=[0, 0], v3_pick64_equals_feat=0)
    for i in range(n):
        g, r = int(J['gid'][i]), int(J['role'][i])
        j = pos[(g, r)]
        rf[i], rfc[i] = int(Fz['rf_pick64'][j]), float(Fz['rf_conf64'][j])
        chk['v3_pick64_equals_feat'] += int(Fz['v3_pick64'][j] == picks[('v3', 64)][i])
        T = td[r]
        it = np.flatnonzero((T['gid'] == g) & (T['role'] == r))
        neq[i] = int(T['x_td_n_equiv'][it[0]]) if len(it) else -1
        cls = CV.lsf_class_inferred(J['top_keys'][i][:64], J['top_S'][i][:64], Fz['F'][j], t[i])
        cls_all.append(cls)
        if cls is not None:
            chk['truth_listed'] += 1
            chk['inferred_class_size_equals_td'][0] += int(int(cls.sum()) == neq[i])
            chk['inferred_class_size_equals_td'][1] += 1
    picks[('refit', 64)], confs[('refit', 64)] = rf, rfc
    res = {}
    for (nm, K), p in picks.items():
        ok, hw = [], []
        for i in range(n):
            if K == 32 and J['x_e_src'][i] == 1 and p[i] != t[i]:
                # K=32 track: the K=64 list does not hold this role's K=32 candidates
                o, h = (False, 'td class size 1 (K=64 track)') if neq[i] == 1 else (None, 'undecidable (K=32 track)')
            elif p[i] == t[i]:
                o, h = True, 'exact'
            elif cls_all[i] is not None:
                o, h = CV.pick_lsf_ok(p[i], t[i], J['top_keys'][i][:64], cls_all[i]), 'inferred'
            elif neq[i] == 1:
                o, h = False, 'td class size 1'
            else:
                o, h = None, 'undecidable'
            ok.append(o)
            hw.append(h)
        res[(nm, K)] = dict(pick=p, conf=np.asarray(confs[(nm, K)], float), lsf_raw=ok, how=hw)
    return dict(J=J, t=t, neq=neq, res=res, chk=chk, cls=cls_all, Fz=Fz, pos=pos)


def syn_wider(s, v3, rf):
    """First 250 groups, the K=256 stage: v3 at K=64 (exact emulation) and K=256 (in run), the K=64 refit at K=64
    and K=256 (offline, fixups applied), through wider_analyse.records. Classes inferred from the saved lists:
    K=256 from joint256 (top_S, y_F), K=64 from the emulated joint64e (top_S, y_F), which is the K=64 track."""
    import wider_analyse as WA
    R = WA.records(s, v3, rf)
    J, E, t = R['J'], R['E'], R['t']
    n = len(t)
    td = {r: WA.cat(f'{s}-td{r}', '256') for r in (2, 3)}
    neq = np.zeros(n, int)
    cls = {64: [], 256: []}
    chk = dict(roles=n, truth_listed={64: 0, 256: 0}, inferred_class_size_equals_td={64: [0, 0], 256: [0, 0]},
               td_in_run_full_eq_slots_nonzero=0, td_flagdiff_nonzero=0)
    for i in range(n):
        g, r = int(R['gid'][i]), int(R['role'][i])
        T = td[r]
        it = np.flatnonzero((T['gid'] == g) & (T['role'] == r) & (T['x_null'] == 1))
        neq[i] = int(T['x_td_n_equiv'][it[0]]) if len(it) else -1
        for K, Z in ((256, J), (64, E)):
            c = CV.lsf_class_inferred(Z['top_keys'][i][:K], Z['top_S'][i][:K], Z['y_F'][i], t[i])
            cls[K].append(c)
            if c is not None:
                chk['truth_listed'][K] += 1
                chk['inferred_class_size_equals_td'][K][0] += int(int(c.sum()) == neq[i])
                chk['inferred_class_size_equals_td'][K][1] += 1
    for r in (2, 3):
        T = td[r]
        m = T['x_null'] == 1
        chk['td_in_run_full_eq_slots_nonzero'] += int((T['x_td_full_eq_slots'][m] != 0).sum())
        chk['td_flagdiff_nonzero'] += int((T['x_td_n_flagdiff'][m] != 0).sum())
    res = {}
    for nm, K in (('v3', 64), ('v3', 256), ('refit', 64), ('refit', 256)):
        tag = 'rf' if nm == 'refit' else nm
        p = R[f'p_{tag}'][K]
        c = R[f'c_{tag}'][K]
        Z = J if K == 256 else E
        ok, hw = [], []
        for i in range(n):
            if p[i] == t[i]:
                o, h = True, 'exact'
            elif cls[K][i] is not None:
                o, h = CV.pick_lsf_ok(p[i], t[i], Z['top_keys'][i][:K], cls[K][i]), 'inferred'
            elif neq[i] == 1:
                o, h = False, 'td class size 1'
            else:
                o, h = None, 'undecidable'
            ok.append(o)
            hw.append(h)
        res[(nm, K)] = dict(pick=np.asarray(p), conf=np.asarray(c, float), lsf_raw=ok, how=hw,
                            approx=(R['approx'][K] if nm == 'refit' else np.zeros(n, bool)))
    return dict(R=R, t=t, neq=neq, res=res, chk=chk, cls=cls,
                s_tie_wider=R['tie'])


def syn_block(gid, role, t, res, sel, src=None, pcm=None):
    out = {}
    for (nm, K), d in res.items():
        p, conf = d['pick'], d['conf']
        lraw = np.array([x for x in d['lsf_raw']], object)
        und = np.array([x is None for x in lraw])
        lsf = np.array([bool(x) for x in lraw])
        ex = p == t
        araw = [None if l is None else CV.pick_audio_ok(pp, tt, l, src, g, r_, pcm)
                for pp, tt, l, g, r_ in zip(p, t, lraw, gid, role)]
        apend = np.array([x is None for x in araw])
        aud = np.array([bool(x) for x in araw])
        blk = {}
        for r in (2, 3):
            m = sel & (role == r)
            acc = conf >= 0.7
            blk[f'role{r}'] = dict(
                audio_pending=int((m & apend).sum()),
                top1_audio=(AN.prop(aud, m) if not (m & apend).any() else None),
                correct_among_accepted_0p7_audio=(AN.prop(aud, m & acc) if not (m & apend & acc).any() else None),
                n=int(m.sum()), wrong=int((m & ~ex).sum()), wrong_lsf_equivalent=int((m & lsf & ~ex).sum()),
                wrong_lsf_equivalent_gids=sorted(int(g) for g in gid[m & lsf & ~ex]), lsf_undecidable=int((m & und).sum()),
                top1_exact=AN.prop(ex, m), top1_lsf=AN.prop(lsf, m),
                correct_among_accepted_0p7_exact=AN.prop(ex, m & acc), correct_among_accepted_0p7_lsf=AN.prop(lsf, m & acc),
                lsf_equivalent_wrong_accepted_0p7=int((m & lsf & ~ex & acc).sum()),
                approx_refit_roles=int((m & d.get('approx', np.zeros(len(m), bool))).sum()))
        out[f'{nm}_K{K}'] = blk
    return out


def cmd_syn():
    t0, c0 = time.time(), cpu_s()
    slot = wait_for_slot()
    OUT.mkdir(parents=True, exist_ok=True)
    import wider_analyse as WA
    v3, rf = WA.models()
    pcm = CV.load_tie_audio(*PCM_SYN) if '--with-pcm' in sys.argv else None
    lsfeq = json.loads((W/'critique'/'lsfeq.json').read_text())
    wj = json.loads((ROOT/'examples/dec03/v4-k64/wider.json').read_text())
    res = dict(phase='v4-k256-prep prerequisite 2, synthetic (existing K=32/64/256 outputs; no decoder run)',
               draft='DRAFT: not frozen, not registered; needs the owner\'s go-ahead.',
               method=('No synthetic candidate pickle is kept (deleted after the critique), so LSF equivalence is inferred: '
                       'a listed key is in the truth\'s class iff its table score equals the truth\'s and its feature row equals '
                       'the truth\'s in chain, static, pair, nber, ninv (conventions.lsf_class_inferred). The rule agrees with the '
                       'decoded classes on all 470 DEV roles with the truth listed (dev.json tie_classes.checks) and is checked '
                       'here against the truth-deleted runs\' class sizes and the critique\'s decoded counts.'),
               pcm_source=(next(iter(pcm.values()))['source_file'] if pcm else None),
               audio_status=('read from ' + next(iter(pcm.values()))['source_file'] if pcm else
                             'pending (tie_audio.py syn, PLAN.md C4): exact <= audio <= lsf role by role; '
                             'top1_audio and correct_among_accepted_0p7_audio are null where a tie pick has no PCM comparison'),
               sets={}, ties={})
    syn_ties = {}
    for s in SETS:
        A64 = syn_k64_round(s)
        J = A64['J']
        gid, role, t = J['gid'].astype(int), J['role'].astype(int), A64['t']
        allg = np.ones(len(t), bool)
        blk500 = syn_block(gid, role, t, A64['res'], allg, s, pcm)
        blk250 = syn_block(gid, role, t, A64['res'], gid < 250, s, pcm)
        crit = {f'role{r}': lsfeq[s][f'role{r}']['lsf_equiv_wrong_picks'] for r in (2, 3)}
        mine = {f'role{r}': [blk500['v3_K32'][f'role{r}']['wrong_lsf_equivalent'], blk500['v3_K64'][f'role{r}']['wrong_lsf_equivalent'],
                             blk500['refit_K64'][f'role{r}']['wrong_lsf_equivalent']] for r in (2, 3)}
        Wd = syn_wider(s, v3, rf)
        R = Wd['R']
        blkw = syn_block(R['gid'], R['role'], Wd['t'], Wd['res'], np.ones(len(Wd['t']), bool), s, pcm)
        wt = {f'role{r}': wj['paired'][f'{s}-role{r}']['wrong_pick_table_tie_with_truth'] for r in (2, 3)}
        mine_tie = {f'role{r}': {f'{nm}_k{K}': int((Wd['s_tie_wider'][(nm, K)] & (R['role'] == r)).sum())
                                 for nm in ('v3', 'rf') for K in (64, 256)} for r in (2, 3)}
        # tie roles and their mode bytes (syn.npz plain[:, :, 0] is the mode byte)
        z = np.load(ROOT/'work/syn'/s/'syn.npz')
        plain = z['plain']
        trs = []
        for i in np.flatnonzero(A64['neq'] > 1):
            g, r = int(gid[i]), int(role[i])
            m = [int(x) for x in plain[g][r::4, 0] if CV.acelp(x)]
            c = A64['cls'][i]
            keys = sorted(int(k) for k in J['top_keys'][i][:64][c]) if c is not None else None
            trs.append(dict(gid=g, role=r, truth=int(t[i]), td_class_size=int(A64['neq'][i]), truth_rank=int(J['x_truth_rank'][i]),
                            inferred_class_k64=keys, xors=(sorted(k ^ int(t[i]) for k in keys if k != int(t[i])) if keys else None),
                            prior_feature_distinct_values_in_class=(int(len(np.unique(A64['Fz']['F'][A64['pos'][(g, r)]][:64][c, 2])))
                                                                    if c is not None else None),
                            acelp_families=sorted({CV.family(x) for x in m}), acelp_mode_bytes=sorted({f'0x{x:02x}' for x in m}),
                            picks={f'{nm}_K{K}': int(d['pick'][i]) for (nm, K), d in A64['res'].items()},
                            confs={f'{nm}_K{K}': float(d['conf'][i]) for (nm, K), d in A64['res'].items()}))
            syn_ties[f'{s}:{g}:{r}'] = dict(truth=int(t[i]), class_k64=keys)
        inact = {}
        for r in (2, 3):
            fam = [sorted({CV.family(x) for x in plain[int(g)][r::4, 0] if CV.acelp(x)}) for g in gid[role == r]]
            io = np.array([f == ['I'] for f in fam])
            tie_r = A64['neq'][role == r] > 1
            sets_nt = {}
            for g in gid[role == r][io & ~tie_r]:
                k = ','.join(f'0x{x:02x}' for x in sorted({int(x) for x in plain[int(g)][r::4, 0] if CV.acelp(x)}))
                sets_nt[k] = sets_nt.get(k, 0) + 1
            inact[f'role{r}'] = dict(roles=int(len(io)), inactive_only_roles=int(io.sum()),
                                     inactive_only_roles_that_are_tie_roles=int((io & tie_r).sum()),
                                     tie_roles_not_inactive_only=int((~io & tie_r).sum()),
                                     inactive_only_non_tie_mode_byte_sets=dict(sorted(sets_nt.items())))
        for i in range(len(Wd['t'])):
            c = Wd['cls'][256][i]
            if c is not None and c.sum() > 1:
                g, r = int(R['gid'][i]), int(R['role'][i])
                syn_ties.setdefault(f'{s}:{g}:{r}', dict(truth=int(Wd['t'][i])))['class_k256'] = sorted(
                    int(k) for k in R['J']['top_keys'][i][:256][c])
        res['sets'][s] = dict(
            k64_round_500_groups=blk500, k64_round_first_250_groups=blk250, k256_stage_first_250_groups=blkw,
            checks=dict(k64_round=A64['chk'], k256_stage=Wd['chk'],
                        inferred_wrong_equiv_vs_critique_decoded=dict(mine=mine, critique=crit, equal=mine == crit),
                        wrong_pick_table_tie_vs_wider_json=dict(mine=mine_tie, wider_json=wt, equal=mine_tie == wt)),
            tie_roles_500=trs, inactive_only=inact)
    # truth-deleted nulls are scored wrong under every convention (in-run full-group decode checks)
    nulls = {}
    for s in SETS:
        for r in (2, 3):
            Z = np.load(W/f'{s}-td{r}'/'joint64.npz')
            m = Z['x_null'] == 1
            nulls[f'{s}-td{r}'] = dict(roles=int(m.sum()), td_cands_decoding_to_truth_lsf=int((Z['x_td_full_eq_slots'][m] != 0).sum()),
                                       class_size_hist={str(k): int(v) for k, v in zip(*np.unique(Z['x_td_n_equiv'][m], return_counts=True))})
    res['nulls_k64_round'] = nulls
    res['nulls_note'] = ('x_td_full_eq_slots counts top-K truth-deleted candidates whose whole-group decode equals the truth\'s '
                         'LSF vectors on the role\'s ACELP frames (in-run check). It is 0 for every null role, so null picks are '
                         'wrong under lsf and audio scoring too: null acceptance changes only through the threshold.')
    res['cpu_s'] = round(cpu_s() - c0, 2)
    res['slot'] = slot
    (OUT/'syn.json').write_text(json.dumps(jsonable(res), indent=1))
    (OUT/'syn-ties.json').write_text(json.dumps(jsonable(dict(
        note='Synthetic roles whose truth has LSF-equivalent keys (truth-deleted class size > 1), with the inferred class '
             'inside the saved K=64 (500 groups) and K=256 (first 250 groups) lists; for scoring later picks (C3, C4, C6).',
        roles=syn_ties)), indent=1))
    rec = log_job('syn', slot, t0, c0, [OUT/'syn.json', OUT/'syn-ties.json'])
    for s in SETS:
        S_ = res['sets'][s]
        print(s, json.dumps(S_['checks'], default=str))
        for part in ('k64_round_500_groups', 'k64_round_first_250_groups', 'k256_stage_first_250_groups'):
            for v, b in S_[part].items():
                print(' ', part, v, {r: (x['n'], x['wrong'], x['wrong_lsf_equivalent'], x['wrong_lsf_equivalent_gids'], x['lsf_undecidable'],
                                         x['lsf_equivalent_wrong_accepted_0p7']) for r, x in b.items()})
        for tr in S_['tie_roles_500']:
            print('  tie role', tr)
    print(json.dumps(res['nulls_k64_round']))
    print('cpu', rec['cpu_s'], 's')


# ----------------------------------------------------------------------------------------------- report
INPUTS = ['work/v4-k64/analyse/cvfold-dev1246.pkl', 'work/v4-k64/analyse/cvfold-dev0448.pkl',
          'work/v4-k64/dev64/cands-dev1246-r1.pkl', 'work/v4-k64/dev64/cands-dev0448-r1.pkl',
          'work/v4-k64/dev64/joint-dev1246-r1.npz', 'work/v4-k64/dev64/joint-dev0448-r1.npz',
          'work/v4-k64/dev32/cands-dev1246-r1.pkl', 'work/v4-k64/dev32/cands-dev0448-r1.pkl',
          'work/v4-k64/devtd64/cands-dev1246-r1.pkl', 'work/v4-k64/devtd64/cands-dev0448-r1.pkl',
          'work/v4-k64/devtd64/joint-dev1246-r1.npz', 'work/v4-k64/devtd64/joint-dev0448-r1.npz',
          'work/dec03-rerank/rerank-cv-v3.json', 'work/dec03-rerank/model-v3-signed-nostatic.pkl',
          'work/v4-k64/analyse/model-k64-signed-nostatic.pkl', 'work/v4-k64/critique/dev-per-role.npz',
          'work/v4-k64/critique/lsfeq.json', 'work/v4-k64/critique/feat-vb05.npz', 'work/v4-k64/critique/feat-am02.npz',
          'work/v4-k64/vb05/joint64.npz', 'work/v4-k64/am02/joint64.npz', 'work/v4-k64/vb05/joint32-a.npz', 'work/v4-k64/am02/joint32-a.npz',
          'work/v4-k64/vb05-td2/joint64.npz', 'work/v4-k64/vb05-td3/joint64.npz', 'work/v4-k64/am02-td2/joint64.npz',
          'work/v4-k64/am02-td3/joint64.npz', 'examples/dec03/v4-k64/results.json', 'examples/dec03/v4-k64/wider.json',
          'work/syn/vb05/syn.npz', 'work/syn/am02/syn.npz'] + \
         [f'work/v4-k64/wider/{r}/joint{k}-{p}.npz' for r in ('vb05', 'am02', 'vb05-td3', 'am02-td3', 'vb05-td2', 'am02-td2')
          for k in ('256', '64e') for p in ('a1', 'a2')] + \
         ['work/v4-k64/wider/fixup/' + f for f in ('am02-g31.npz', 'am02-g31-e64.npz', 'am02-td3-g31.npz', 'am02-td3-g31-e64.npz')]


def cmd_report():
    t0, c0 = time.time(), cpu_s()
    slot = wait_for_slot()
    dev = json.loads((OUT/'dev.json').read_text())
    syn = json.loads((OUT/'syn.json').read_text())
    V = dev['variants']
    out = dict(
        phase='v4-k256-prep prerequisite 2: how LSF-identical keys are scored (development data only)',
        draft='DRAFT: not frozen, not registered; needs the owner\'s go-ahead.',
        code=['examples/dec04/v4-k256-prep/lsf-identical/conventions.py', 'examples/dec04/v4-k256-prep/lsf-identical/lsf_identical.py'],
        convention_adopted=dict(
            key_recovery='exact: (b256) (with audio as its second reading), fixed/lost counts, synthetic top-1, the section-7 endpoint',
            listening_rules='audio-identical: band-rule threshold, v2 policy rule, correct among accepted/rejected, (c256)',
            reported='all three (exact, lsf, audio) for every figure; audio pending until tie_audio.py (D5, C4) runs'),
        dev=dict(
            reproduction=dev['reproduction'], tie_classes=dev['tie_classes'],
            per_variant={v: dict(K=R['K'], wrong_exact=R['wrong_exact'], wrong_lsf_equivalent=R['wrong_lsf_equivalent'],
                                 lsf_undecidable=R['lsf_undecidable'], tie_roles=R['tie_roles'],
                                 tie_roles_pick_exact=R['tie_roles_pick_exact'], tie_roles_pick_lsf_equiv_wrong=R['tie_roles_pick_lsf_equiv_wrong'],
                                 tie_roles_pick_other_wrong=R['tie_roles_pick_other_wrong'], tie_roles_conf_quantiles=R['tie_roles_conf_quantiles'],
                                 tie_roles_accepted_0p7=R['tie_roles_accepted_0p7'],
                                 **{conv: (None if R[conv] is None else dict(
                                     top1=R[conv]['top1'], bands=R[conv]['bands'], band_rule_threshold=R[conv]['band_rule_threshold'],
                                     policy_at_band_threshold=R[conv]['policy_at_band_threshold'],
                                     policy_if_threshold_0p7=R[conv]['policy_if_threshold_0p7'],
                                     at_0p7=R[conv]['at_0p7'], at_thr=R[conv]['at_thr'],
                                     td_accepted_0p7=R[conv]['td_accepted_0p7']['pooled'], td_accepted_thr=R[conv]['td_accepted_thr']['pooled'],
                                     natural_misses_accepted_0p7=R[conv]['natural_misses_accepted_0p7'],
                                     natural_misses_accepted_thr=R[conv]['natural_misses_accepted_thr']))
                                    for conv in ('exact', 'lsf', 'audio')},
                                 audio_status=R['audio_status'], audio_sensitivity=R.get('audio_sensitivity'))
                         for v, R in V.items()},
            paired=dev['paired'], dry_run_rules_at_k64=dev['dry_run_rules_at_k64'],
            critique_statement_check=dev['critique_statement_check'], k256='not available yet: PLAN.md D1-D4 (line D)'),
        syn=dict(method=syn['method'], audio_status=syn['audio_status'],
                 per_set={s: dict(k64_round_500_groups=S_['k64_round_500_groups'], k256_stage_first_250_groups=S_['k256_stage_first_250_groups'],
                                  checks=S_['checks'], tie_roles_500=S_['tie_roles_500']) for s, S_ in syn['sets'].items()},
                 nulls_k64_round=syn['nulls_k64_round'], nulls_note=syn['nulls_note']),
        cpu_s=dict(dev=dev['cpu_s'], syn=syn['cpu_s']),
        outputs=['work/v4-k256-prep/lsf-identical/dev.json', 'work/v4-k256-prep/lsf-identical/dev-per-role.npz',
                 'work/v4-k256-prep/lsf-identical/syn.json', 'work/v4-k256-prep/lsf-identical/syn-ties.json',
                 'work/v4-k256-prep/lsf-identical/jobs.jsonl'],
        inputs_sha256={p: sha(ROOT/p) for p in INPUTS})
    (HERE/'results.json').write_text(json.dumps(jsonable(out), indent=1) + '\n')
    out['cpu_s']['report'] = round(cpu_s() - c0, 2)
    (HERE/'results.json').write_text(json.dumps(jsonable(out), indent=1) + '\n')
    rec = log_job('report', slot, t0, c0, [HERE/'results.json'])
    print('results.json written; cpu', rec['cpu_s'], 's')


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'dev':
        cmd_dev()
    elif cmd == 'syn':
        cmd_syn()
    elif cmd == 'report':
        cmd_report()
    else:
        raise SystemExit(__doc__)
