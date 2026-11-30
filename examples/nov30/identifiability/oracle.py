"""A2 · identifiability of one mask byte under stated evidence types (oracle ladder), with controls.

    python oracle.py fit   STREAMS OUT                       # priors + per-family weights, prior pool only, leave-one-source-out
    python oracle.py score STREAMS OUT [--stride 4] [--jobs 3] [--all-roles-every 4] [--l2-every 2]
    python oracle.py confusability STREAMS OUT              # pairwise XOR-shift Bhattacharyya tables (no decoding)

What is measured is ACHIEVABILITY with these evidence types, i.e. a lower bound on the true identifiability ceiling;
the only upper-bound statement made is for candidates that decode to bit-identical output and identical decoder state.

Item: (source, target group g, role r, byte j, condition). Candidates v = 0..255 XOR v into payload byte 3j of the 15 role-r
frames (v = 0 is the truth; ranks are tie-aware, so position never favours the truth). Conditions:
  L0  every other byte of the stream known; exact history and following frames
  L1  operational: history and following frames decoded with roles 1-3 erased (role 0 and role-1 j0..4 known, the rest
      unknown); in the target group, frames of roles other than 0 and r are erased; the target role's other bytes known
  L2  as L1, but the target role's bytes after j are unknown (XORed with a random unknown mask value)
Scores (no clean reference audio is used): flags (bfi_out + ber_detect), prior (contextual byte prior, Dirichlet back-off),
diag (log P(next_bit_pos, clas_dec, coder_type | mode byte) from clean prior-pool decodes), acoustic (minus log-spectral jumps
at the role frames' boundaries), combined (conditional logit per core family, fitted leave-one-source-out on the prior pool).
Controls: planted positive 'truth_audio' (minus ESR against the truth decode: truth must rank first among non-identical
candidates); null (target column replaced by uniform random bytes per frame: truth ranks must be uniform).
Per-frame score components are stored so that n-frame curves (n = 3, 5, 8, 11, 15) can be computed post hoc.
"""
import argparse
import json
import pickle
import sys
import time
import zlib
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts'))
from evs_candidates import CandidateDecoder  # noqa: E402
from build_mask_benchmark import mode_family, SOURCES  # noqa: E402

RATE = 32000
L = RATE // 50
KEYED = np.arange(0, 32, 3)
NEXT = 8
WIN = 60 + NEXT
DIAG_KEYS = ('next_bit_pos', 'clas_dec', 'coder_type')
SCORES = ('flags', 'prior', 'diag', 'acoustic')
SEALED = {s['name'] for s in SOURCES if s['split'] == 'syn-test'}
HIDDEN = [(1, j) for j in range(5, 11)] + [(2, j) for j in range(11)] + [(3, j) for j in range(10)]


def core_family(fam):
    return 'TCX' if fam.startswith('TCX') else ('HQ' if fam.startswith('HQ') else 'ACELP')


# ----------------------------------------------------------------------------- priors
def ctx_of(frames, j):
    lo = (frames[:, 3 * j] & 3) if j > 0 else np.zeros(len(frames), np.uint8)
    hi = frames[:, 2 + 3 * j] >> 6
    return (lo.astype(np.int64) << 2) | hi.astype(np.int64)


class BytePrior:
    ALPHA = (4.0, 4.0, 4.0, 1.0)

    def __init__(self):
        self.c = [dict() for _ in range(4)]
        self._cache = {}

    @staticmethod
    def keys(mode, j, ctx):
        return [(int(mode), j, int(ctx)), (int(mode), j), (mode_family(mode), j), (j,)]

    def fit(self, frames):
        for j in range(11):
            cx = ctx_of(frames, j)
            vals = frames[:, 1 + KEYED[j]]
            for f, c, v in zip(frames[:, 0], cx, vals):
                for lvl, k in enumerate(self.keys(f, j, c)):
                    self.c[lvl].setdefault(k, np.zeros(256))[v] += 1
        self._cache = {}

    def p(self, mode, j, ctx):
        key = (int(mode), j, int(ctx))
        if key in self._cache:
            return self._cache[key]
        p = np.full(256, 1 / 256)
        for lvl in (3, 2, 1, 0):
            cnt = self.c[lvl].get(self.keys(mode, j, ctx)[lvl])
            if cnt is not None:
                p = (cnt + self.ALPHA[lvl] * 256 * p) / (cnt.sum() + self.ALPHA[lvl] * 256)
        self._cache[key] = p
        return p


class DiagPrior:
    def __init__(self):
        self.c = {k: {} for k in DIAG_KEYS}

    def fit(self, frames, diag):
        for f, d in zip(frames[:, 0], diag):
            for k in DIAG_KEYS:
                t = self.c[k].setdefault(int(f), {})
                t[int(d[k])] = t.get(int(d[k]), 0) + 1

    def logp_frames(self, modes, dg):
        """modes (F,), dg (K, F) structured -> (K, F) log-probabilities."""
        out = np.zeros(dg.shape)
        for k in DIAG_KEYS:
            for f, m in enumerate(modes):
                t = self.c[k].get(int(m), {})
                n = sum(t.values())
                vals = dg[k][:, f]
                lut = {int(v): np.log(t.get(int(v), 0) + 0.5) - np.log(n + 32.0) for v in np.unique(vals)}
                out[:, f] += np.array([lut[int(v)] for v in vals])
        return out


_DIAG_CACHE = {}


def prior_paths(streams):
    paths = sorted(Path(streams, 'prior').glob('*.npz'))
    assert not any(p.stem in SEALED for p in paths)
    return paths


def build_priors(streams, exclude=None):
    bp, dp = BytePrior(), DiagPrior()
    for p in prior_paths(streams):
        if p.stem == exclude:
            continue
        frames = np.load(p)['frames']
        bp.fit(frames)
        if p not in _DIAG_CACHE:
            with CandidateDecoder(rate=RATE, jobs=1) as dec:
                _DIAG_CACHE[p] = dec.feed(frames)[1].copy()
        dp.fit(frames, _DIAG_CACHE[p])
    return bp, dp


# ----------------------------------------------------------------------------- per-item scoring
def boundary_jumps(pcm, roles):
    """(K, 15): log-spectral jump of each role frame against its two neighbours (lower = smoother)."""
    w = np.hanning(L).astype(np.float32)
    S = np.log(np.abs(np.fft.rfft(pcm.astype(np.float32) * w, axis=2))[:, :, 4:320] + 1.0)
    out = np.zeros((pcm.shape[0], len(roles)), np.float32)
    for i, f in enumerate(roles):
        if f > 0:
            out[:, i] += np.sqrt(((S[:, f] - S[:, f - 1]) ** 2).mean(axis=1))
        if f + 1 < pcm.shape[1]:
            out[:, i] += np.sqrt(((S[:, f + 1] - S[:, f]) ** 2).mean(axis=1))
    return out


def tie_top1(s):
    """Tie-aware top-1 of the truth (index 0), as in scripts/eval_mask_predictions.py: 1/(1+ties) if truth is maximal."""
    if (s[1:] > s[0]).any():
        return 0.0
    return 1.0 / (1 + int((s[1:] == s[0]).sum()))


def tie_rank(s):
    return 1 + int((s[1:] > s[0]).sum()) + 0.5 * int((s[1:] == s[0]).sum())


def make_window(frames, start, r, j, cond, rng):
    win = frames[start:start + WIN].copy()
    good = np.ones(WIN, bool)
    roles = np.arange(r, 60, 4)
    if cond in ('L1', 'L2'):
        idx = np.arange(WIN)
        for rr in (1, 2, 3):
            if rr != r:
                good[idx[(idx % 4 == rr) & (idx < 60)]] = False
        good[60 + np.flatnonzero(np.arange(NEXT) % 4 != 0)] = False   # following frames: operational state
    if cond == 'L2':
        for jj in range(j + 1, 11):
            win[roles, 1 + KEYED[jj]] ^= np.uint8(rng.integers(1, 256))
    return win, good, roles


def score_item(dec, frames, start, r, j, cond, bp, dp, rng, null=False):
    win, good, roles = make_window(frames, start, r, j, cond, rng)
    if null:
        win[roles, 1 + KEYED[j]] = rng.integers(0, 256, len(roles)).astype(np.uint8)
    v = np.arange(256, dtype=np.uint8)
    cands = np.repeat(win[None], 257, axis=0)
    cands[:256, roles, 1 + KEYED[j]] ^= v[:, None]
    g = np.repeat(good[None], 257, axis=0)
    g[256, roles] = False                       # reference: conceal the role's 15 frames
    res = dec.eval(cands, g)
    if (res.status != 0).any():
        raise RuntimeError('decoder status')
    pcm = res.pcm.astype(np.float32)
    dg = res.diag[:256]
    flags_f = -(dg['bfi_out'][:, roles] + dg['ber_detect'][:, roles]).astype(np.float32)
    clear = win[roles, 1 + KEYED[j]]
    cx = ctx_of(win[roles], j)
    prior_f = np.stack([np.log(bp.p(m, j, c))[clear[i] ^ v] for i, (m, c) in enumerate(zip(win[roles, 0], cx))], axis=1)
    diag_f = dp.logp_frames(win[roles, 0], dg[:, roles]).astype(np.float32)
    acoustic_f = -boundary_jumps(pcm[:256], roles)
    e = ((pcm[:256] - pcm[0]) ** 2).sum(axis=(1, 2))
    ref = float((pcm[0] ** 2).sum()) + 1e-3
    esr = (10 * np.log10(e / ref + 1e-12)).astype(np.float32)
    esr_conceal = float(10 * np.log10(((pcm[256] - pcm[0]) ** 2).sum() / ref + 1e-12))
    diag_eq = np.array([(dg[k] == dg[k][0]).all(axis=1) for k in ('next_bit_pos', 'clas_dec', 'coder_type', 'core')]).all(axis=0)
    frame_err = ((pcm[:256] - pcm[0]) ** 2).sum(axis=2)
    return dict(per_frame=dict(flags=flags_f, prior=prior_f.astype(np.float32), diag=diag_f, acoustic=acoustic_f),
                esr=esr, esr_conceal=esr_conceal, identical=int((e == 0)[1:].sum()),
                equivalent=int(((e == 0) & diag_eq)[1:].sum()),
                max_frame_esr=(10 * np.log10(frame_err.max(axis=1) / (float((pcm[0] ** 2).sum(axis=1).max()) + 1e-3)
                                             + 1e-12)).astype(np.float32),
                truth_audio=-esr)


def totals(item):
    return {k: item['per_frame'][k].sum(axis=1) for k in SCORES}


def standardise(s):
    sd = s.std()
    return (s - s.mean()) / sd if sd > 0 else np.zeros_like(s)


def combined(item, weights):
    w = np.asarray(weights.get(core_family(item['family']), weights['ALL']))
    t = totals(item)
    return np.stack([standardise(t[k].astype(np.float64)) for k in SCORES], axis=1) @ w


# ----------------------------------------------------------------------------- drivers
def eval_paths(streams):
    paths = sorted(Path(streams, 'eval').glob('*.npz'))
    assert not any(p.stem in SEALED for p in paths)
    return paths


def run(paths, plan_fn, jobs, bp, dp, log_prefix):
    """plan_fn(source, groups) -> list of (g, r, j, cond, null). Returns item dicts."""
    items = []
    for p in paths:
        frames = np.load(p)['frames']
        plan = plan_fn(p.stem, len(frames) // 60)
        if not plan:
            continue
        rng = np.random.default_rng([20261130, zlib.crc32(p.stem.encode())])
        t0 = time.time()
        op_good = np.ones(len(frames), bool)
        op_good[np.flatnonzero(np.arange(len(frames)) % 4 != 0)] = False   # operational history: roles 1-3 erased
        need_op = any(x[3] != 'L0' for x in plan)
        decs = {'L0': CandidateDecoder(rate=RATE, jobs=jobs)}
        if need_op:
            decs['OP'] = CandidateDecoder(rate=RATE, jobs=jobs)
        fed = dict.fromkeys(decs, 0)
        try:
            for g in sorted({x[0] for x in plan}):
                start = g * 60
                for key in decs:
                    if start > fed[key]:
                        decs[key].feed(frames[fed[key]:start], None if key == 'L0' else op_good[fed[key]:start])
                        fed[key] = start
                win_modes = frames[start:start + 60, 0]
                for (gg, r, j, cond, null) in [x for x in plan if x[0] == g]:
                    roles = np.arange(r, 60, 4)
                    fams = [mode_family(m) for m in win_modes[roles]]
                    fam = max(set(fams), key=fams.count)
                    it = score_item(decs['L0' if cond == 'L0' else 'OP'], frames, start, r, j, cond, bp, dp, rng, null)
                    it.update(source=p.stem, group=g, role=r, j=j, cond=cond, null=null, family=fam,
                              family_share=fams.count(fam) / 15, modes=win_modes[roles].copy())
                    items.append(it)
        finally:
            for d in decs.values():
                d.close()
        print(f'{log_prefix}/{p.stem}: {len(plan)} items {time.time() - t0:.0f} s', flush=True)
    return items


def eval_plan(stride, all_roles_every, l2_every, null_every):
    def plan(source, groups):
        out = []
        for n, g in enumerate(range(2, groups - 1, stride)):
            roles = range(4) if (n % all_roles_every == 0) else [n % 4]   # n, not g: every role is covered
            for r in roles:
                for j in range(11):
                    out.append((g, r, j, 'L0', False))
                    out.append((g, r, j, 'L1', False))
                    if n % l2_every == 0:
                        out.append((g, r, j, 'L2', False))
            if n % null_every == 0:
                out.append((g, n % 4, 5, 'L0', True))
        return out
    return plan


def fit_weights(items):
    by = defaultdict(list)
    for it in items:
        by[core_family(it['family'])].append(it)
        by['ALL'].append(it)
    out = {}
    for fam, its in by.items():
        X = np.stack([np.stack([standardise(totals(it)[k].astype(np.float64)) for k in SCORES], axis=1) for it in its])

        def nll(w):
            s = X @ w
            s = s - s.max(axis=1, keepdims=True)
            return -(s[:, 0] - np.log(np.exp(s).sum(axis=1))).mean() + 0.01 * (w ** 2).sum()
        out[fam] = minimize(nll, np.ones(len(SCORES)), method='L-BFGS-B').x.tolist()
    return out


def save_items(items, path):
    keep = ('source', 'group', 'role', 'j', 'cond', 'null', 'family', 'family_share', 'identical', 'equivalent',
            'esr_conceal', 'modes')
    meta = [{k: (it[k].tolist() if isinstance(it[k], np.ndarray) else it[k]) for k in keep} for it in items]
    np.savez_compressed(path, meta=np.array([json.dumps(m) for m in meta]),
                        **{f'pf_{k}': np.stack([it['per_frame'][k] for it in items]).astype(np.float16) for k in SCORES},
                        esr=np.stack([it['esr'] for it in items]), max_frame_esr=np.stack([it['max_frame_esr'] for it in items]))


def summarise(items, weights):
    cells = defaultdict(lambda: defaultdict(list))
    for it in items:
        key = ('NULL', it['cond']) if it['null'] else (it['family'] if it['family_share'] >= 0.6 else 'mixed', it['j'], it['cond'])
        t = totals(it)
        t['combined'] = combined(it, weights)
        t['truth_audio'] = it['truth_audio']
        for k, s in t.items():
            s = np.asarray(s, np.float64)
            cells[key][k + '_top1'].append(tie_top1(s))
            cells[key][k + '_log2rank'].append(np.log2(tie_rank(s)))
        cells[key]['equivalent'].append(it['equivalent'])
        cells[key]['sources'].append(it['source'])
        cells[key]['wrong_better_than_conceal'].append(float((it['esr'][1:] < it['esr_conceal']).mean()))
        top = int(np.argmax(np.where(np.arange(256) == 0, -np.inf, t['combined'])))
        cells[key]['best_wrong_minus_conceal_db'].append(float(it['esr'][top] - it['esr_conceal']))
    table = {}
    for key, d in sorted(cells.items(), key=lambda kv: str(kv[0])):
        n = len(d['equivalent'])
        row = dict(items=n, sources=len(set(d['sources'])), evaluable=bool(n >= 30 and len(set(d['sources'])) >= 3))
        for k in SCORES + ('combined', 'truth_audio'):
            row[k] = dict(top1=round(float(np.mean(d[k + '_top1'])), 3), mean_log2_rank=round(float(np.mean(d[k + '_log2rank'])), 2))
        row['equivalent_candidates_median'] = float(np.median(d['equivalent']))
        row['wrong_better_than_conceal_median'] = round(float(np.median(d['wrong_better_than_conceal'])), 3)
        row['best_scoring_wrong_minus_conceal_db_median'] = round(float(np.median(d['best_wrong_minus_conceal_db'])), 2)
        table['|'.join(map(str, key))] = row
    return table


def joint(items, weights, score='combined'):
    """All-11 per (group, role) and all-27 per group, strict rank 1 (no ties), per condition."""
    by = defaultdict(dict)
    for it in items:
        if it['null']:
            continue
        s = combined(it, weights) if score == 'combined' else totals(it)[score]
        by[(it['source'], it['group'], it['cond'])][(it['role'], it['j'])] = bool((s[1:] < s[0]).all())
    res = {}
    for cond in ('L0', 'L1', 'L2'):
        roles_all11, groups_all27 = [], []
        for (src, g, c), d in by.items():
            if c != cond:
                continue
            for r in range(4):
                if all((r, j) in d for j in range(11)):
                    roles_all11.append(all(d[(r, j)] for j in range(11)))
            if all(h in d for h in HIDDEN):
                groups_all27.append(all(d[h] for h in HIDDEN))
        res[cond] = dict(role_cells=len(roles_all11), all11=round(float(np.mean(roles_all11)), 3) if roles_all11 else None,
                         groups=len(groups_all27), all27=round(float(np.mean(groups_all27)), 3) if groups_all27 else None)
    return res


def confusability(streams, bp):
    """Pairwise XOR-shift Bhattacharyya distance of the contextual byte prior, per role of every eval group, per (family, j):
    D(d) = sum over the role's 15 frames of -ln BC_i(d); report min over d != 0 and the count of near-invariant directions
    (D < 1 nat). Small D means byte-level statistics cannot separate the truth from truth XOR d."""
    out = defaultdict(lambda: defaultdict(list))
    xs = np.arange(256)
    perm = xs[None, :] ^ xs[:, None]          # perm[d, x] = x ^ d
    bc_cache = {}
    for p in eval_paths(streams):
        frames = np.load(p)['frames']
        for g in range(len(frames) // 60):
            grp = frames[g * 60:(g + 1) * 60]
            for r in range(4):
                roles = np.arange(r, 60, 4)
                fams = [mode_family(m) for m in grp[roles, 0]]
                fam = max(set(fams), key=fams.count)
                for j in range(11):
                    D = np.zeros(256)
                    for m, c in zip(grp[roles, 0], ctx_of(grp[roles], j)):
                        key = (int(m), j, int(c))
                        if key not in bc_cache:
                            sq = np.sqrt(bp.p(m, j, c))
                            bc_cache[key] = -np.log(np.clip((sq[None, :] * sq[perm]).sum(axis=1), 1e-300, 1))
                        D += bc_cache[key]
                    out[(fam, j)]['min_D'].append(float(D[1:].min()))
                    out[(fam, j)]['near_invariant'].append(int((D[1:] < 1).sum()))
    return {f'{k[0]}|{k[1]}': dict(roles=len(v['min_D']), min_D_median=round(float(np.median(v['min_D'])), 3),
                                   near_invariant_directions_median=float(np.median(v['near_invariant'])))
            for k, v in sorted(out.items())}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['fit', 'score', 'confusability'])
    ap.add_argument('streams')
    ap.add_argument('out')
    ap.add_argument('--stride', type=int, default=4)
    ap.add_argument('--jobs', type=int, default=3)
    ap.add_argument('--all-roles-every', type=int, default=4)
    ap.add_argument('--l2-every', type=int, default=2)
    ap.add_argument('--null-every', type=int, default=3)
    ap.add_argument('--fit-groups', type=int, default=6)
    ap.add_argument('--sources')
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    if a.cmd == 'fit':
        items = []
        for p in prior_paths(a.streams):
            lb, ld = build_priors(a.streams, exclude=p.stem)   # leave-one-source-out: the prior never saw this source

            def plan(src, groups, n_max=a.fit_groups * 11):
                return [(g, n % 4, j, 'L0', False) for n, g in enumerate(range(2, groups - 1, 16)) for j in range(11)][:n_max]
            items += run([p], plan, a.jobs, lb, ld, 'fit')
        w = fit_weights(items)
        bp, dp = build_priors(a.streams)
        with open(out / 'model.pkl', 'wb') as f:
            pickle.dump(dict(bp=bp.c, dp=dp.c, weights=w), f)
        (out / 'fit.json').write_text(json.dumps(dict(weights=w, fit_items=len(items), fit_table=summarise(items, w)), indent=1))
        print('weights', json.dumps(w))
        return
    with open(out / 'model.pkl', 'rb') as f:
        m = pickle.load(f)
    bp, dp = BytePrior(), DiagPrior()
    bp.c, dp.c = m['bp'], m['dp']
    if a.cmd == 'confusability':
        res = confusability(a.streams, bp)
        (out / 'confusability.json').write_text(json.dumps(res, indent=1))
        print(json.dumps(res)[:2000])
        return
    paths = eval_paths(a.streams)
    if a.sources:
        paths = [p for p in paths if p.stem in set(a.sources.split(','))]
    items = run(paths, eval_plan(a.stride, a.all_roles_every, a.l2_every, a.null_every), a.jobs, bp, dp, 'eval')
    save_items(items, out / 'items.npz')
    table = summarise(items, m['weights'])
    res = dict(weights=m['weights'], items=len(items), table=table, joint=joint(items, m['weights']),
               joint_prior=joint(items, m['weights'], 'prior'))
    (out / 'summary.json').write_text(json.dumps(res, indent=1))
    print(json.dumps(dict(items=len(items), joint=res['joint'],
                          null={k: v for k, v in table.items() if k.startswith('NULL')}), indent=1))


if __name__ == '__main__':
    main()
