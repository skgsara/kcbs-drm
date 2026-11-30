"""Oracle-mode scoring with the frozen params method: 256-way log-probabilities of one mask byte.

    # item list (JSON lines or CSV with columns source,group,role,j,condition)
    python examples/nov30/identifiability/params_bridge/score.py make-items --sources all --groups 20 \
        --roles cycle --j 0-10 --conditions L0 --seed 1 --out work/a2/params/pilot/items.jsonl
    python examples/nov30/identifiability/params_bridge/score.py make-items --design a2 --out items_a2.jsonl
    python examples/nov30/identifiability/params_bridge/score.py score --items work/a2/params/pilot/items.jsonl \
        --out work/a2/params/pilot/L0.npz [--streams work/phase1/streams/eval] [--mask-seed 20261130] [--jobs 2]
        [--shard K/N] [--limit N] [--features] [--warm 2] [--clear43]
    python examples/nov30/identifiability/params_bridge/score.py check-isolation --items ITEMS --out X.npz

Python API for the A2 driver: score.score_items(items, streams, mask_seed, jobs, model_path, workdir)
-> (logp (n, 256), true mask value (n,), pass id (n,), per-pass timing, features or None); items = list of
dicts with keys source, group, role, j, condition.  `make-items --design a2` writes oracle.py's eval_plan
(registered A2 protocol) items, without the null-control items.

Items are (source, group, role, j, condition): group g of the clear syn-dev stream <streams>/<source>.npz
(frames g*60 .. g*60+59), mask byte m = 11*role + j.  Every source gets an independent uniform random 44-byte
mask per group from default_rng([mask_seed, crc32(source)]) (all 44 bytes random; --clear43 sets index 43 = 0 as
in the benchmark, which changes no other byte); cipher = plaintext XOR mask.  The item's inputs are a benchmark-format task file
(kcbs-blind-mask-benchmark/1 fields: format, split, task, group_id, capture, counters, run_id, frames, present,
known, target, labelled) over that ciphertext, with exactly one target byte in the target group:

  L0  every other mask byte of the stream is known (all groups, all 43 other bytes of the target group)
  L1  operational state: in every group role 0, role-1 j0..4 and index 43 are known, everything else unknown,
      except that in the target group the target role's bytes other than j are all known
  L2  prefix: as L1, but in the target group the target role has only bytes < j known (bytes > j unknown,
      even role-0, role-1 j<=4 or role-3 j=10 bytes), as in protocol.md / oracle.py

and is scored with the frozen predict path, mp.predict (reset, warm-up over up to 2 preceding groups of the same
run with every role that has an unknown byte erased, fork-snapshot decode of the 256 candidates, item_features,
conditional logit with the frozen weights from params.freeze.json 'weights_content').  For speed, items of one
condition are packed into shared task files ("passes"): one source = one run, each target group carries one target,
and target groups of a run are >= 4 groups apart, so predict resets the decoder before every target and each item
sees exactly what a one-item file would give it (`check-isolation` compares both; identical logp).

Output npz: source, group, role, j, condition, mask_true (int16), logp (n, 256) float32 indexed by mask value,
top1 (tie-aware 1/k), rank (mid-rank of the truth), pass_id, plus a JSON summary next to it.
Target (3, 10) is allowed (oracle.py scores it); make-items --skip-clear43 leaves it out.
Deviations from the A2 protocol's candidate window that are inherent to frozen params: decoding at 48 kHz, from a
decoder reset + 2 warm-up groups (not the whole history), and only up to the target role's last frame in the group
(no following frames).  --warm N changes the warm-up (not frozen).
"""
import argparse
import csv
import json
import os
import sys
import time
import zlib
from pathlib import Path

import numpy as np

from common import EVAL_STREAMS, MODEL, check_not_sealed, frozen_weight_vector, mp, sha256

FORMAT = 'kcbs-blind-mask-benchmark/1'
CONDITIONS = ('L0', 'L1', 'L2')
FROZEN_WARM = 2          # predict's warm-up groups (frozen parameter warm_groups = 2)
KEYED = np.arange(0, 32, 3)


# ----------------------------------------------------------------------------- data
def load_stream(streams, source):
    check_not_sealed(source)
    fr = np.load(Path(streams)/(source + '.npz'))['frames']
    G = len(fr)//60
    return fr[:G*60].reshape(G, 60, 33)


def source_mask(source, G, mask_seed, clear43=False):
    """(G, 44) int16 uniform random mask bytes; clear43 sets index 43 to 0 as in the benchmark."""
    rng = np.random.default_rng([int(mask_seed), zlib.crc32(source.encode())])
    m = rng.integers(0, 256, (G, 44)).astype(np.int16)
    if clear43:
        m[:, 43] = 0
    return m


def expand_mask(mask):
    """(G, 44) -> (G, 60, 33) uint8 XOR pattern."""
    mask = np.asarray(mask)
    out = np.zeros(mask.shape[:-1] + (60, 33), np.uint8)
    for r in range(4):
        out[..., r::4, 1 + KEYED] = mask[..., None, 11*r:11*r + 11].astype(np.uint8)
    return out


def base_known(cond, mask):
    """Known pattern of NON-target groups (int16, -1 unknown)."""
    G = len(mask)
    known = -np.ones((G, 44), np.int16)
    if cond == 'L0':
        known[:] = mask
    else:
        vis = list(range(16)) + [43]
        known[:, vis] = mask[:, vis]
    return known


def target_known_row(cond, mask_row, role, j):
    """Known row of the target group for item (role, j) under `cond`."""
    m = 11*role + j
    if cond == 'L0':
        row = mask_row.astype(np.int16).copy()
    else:
        row = -np.ones(44, np.int16)
        vis = list(range(16)) + [43]
        row[vis] = mask_row[vis]
        lo = 11*role
        if cond == 'L1':
            row[lo:lo + 11] = mask_row[lo:lo + 11]
        else:                                   # L2: target role only bytes < j known (also (3, 10))
            row[lo:lo + 11] = -1
            row[lo:lo + j] = mask_row[lo:lo + j]
    row[m] = -1
    return row


# ----------------------------------------------------------------------------- items
def read_items(path):
    path = Path(path)
    text = path.read_text()
    if path.suffix == '.csv':
        rows = list(csv.DictReader(text.splitlines()))
    else:
        rows = [json.loads(l) for l in text.splitlines() if l.strip()]
    items = []
    for r in rows:
        it = dict(source=str(r['source']), group=int(r['group']), role=int(r['role']), j=int(r['j']),
                  condition=str(r['condition']))
        if it['condition'] not in CONDITIONS:
            raise SystemExit(f'unknown condition {it["condition"]}')
        if not (0 <= it['role'] < 4 and 0 <= it['j'] < 11):
            raise SystemExit(f'bad target {it}')
        check_not_sealed(it['source'])
        items.append(it)
    return items


def pack_passes(items, warm=FROZEN_WARM):
    """Greedy packing per condition: within a pass each (source, group) holds one target and the target
    groups of one source are >= warm + 2 apart (predict then resets the decoder before every target).
    Returns {condition: [[item index, ...], ...]}."""
    spacing = warm + 2
    out = {}
    for cond in CONDITIONS:
        idx = sorted((i for i, it in enumerate(items) if it['condition'] == cond),
                     key=lambda i: (items[i]['source'], items[i]['group'], items[i]['role'], items[i]['j']))
        passes, used = [], []
        for i in idx:
            s, g = items[i]['source'], items[i]['group']
            for p, u in zip(passes, used):
                if all(abs(g - g2) >= spacing for g2 in u.get(s, ())):
                    p.append(i)
                    u.setdefault(s, []).append(g)
                    break
            else:
                passes.append([i])
                used.append({s: [g]})
        if passes:
            out[cond] = passes
    return out


def build_pass_inputs(path, cond, pass_items, items, streams_cache, masks):
    """Benchmark-format inputs npz of one pass (all sources of the pass, one run each)."""
    sources = sorted({items[i]['source'] for i in pass_items})
    frames, known, target, gid, cap, run = [], [], [], [], [], []
    for r, s in enumerate(sources):
        plain = streams_cache[s]
        mask = masks[s]
        G = len(plain)
        kn = base_known(cond, mask)
        tg = np.zeros((G, 44), bool)
        for i in pass_items:
            it = items[i]
            if it['source'] != s:
                continue
            g = it['group']
            if not 0 <= g < G:
                raise SystemExit(f'{s}: group {g} out of range (0..{G - 1})')
            kn[g] = target_known_row(cond, mask[g], it['role'], it['j'])
            tg[g, 11*it['role'] + it['j']] = True
        frames.append(plain ^ expand_mask(mask))
        known.append(kn)
        target.append(tg)
        gid += [f'{s}:{g}' for g in range(G)]
        cap += [s]*G
        run += [r]*G
    frames = np.concatenate(frames)
    N = len(frames)
    np.savez(path, format=FORMAT, split='a2-oracle-' + cond, task='single-byte', group_id=np.array(gid),
             capture=np.array(cap), counters=np.arange(N, dtype=np.uint32), run_id=np.array(run, np.int32),
             frames=frames, present=np.ones((N, 60), bool), known=np.concatenate(known),
             target=np.concatenate(target), labelled=np.ones(N, bool))
    return path


def tie_scores(logp, truth):
    lt = logp[np.arange(len(truth)), truth]
    greater = (logp > lt[:, None]).sum(1)
    ties = (logp == lt[:, None]).sum(1)
    top1 = np.where(greater == 0, 1.0/ties, 0.0)
    rank = 1 + greater + 0.5*(ties - 1)
    return top1, rank


# ----------------------------------------------------------------------------- commands
def cmd_make_items(a):
    sources = sorted(p.stem for p in Path(a.streams).glob('*.npz')) if a.sources == 'all' else a.sources.split(',')
    for s in sources:
        check_not_sealed(s)
    if a.design == 'a2':
        return make_items_a2(a, sources)
    rng = np.random.default_rng(a.seed)
    js = []
    for part in a.j.split(','):
        lo, _, hi = part.partition('-')
        js += list(range(int(lo), int(hi or lo) + 1))
    # groups: a.groups in total, spread over sources proportionally to their length (at least one each)
    lens = {s: len(np.load(Path(a.streams)/(s + '.npz'))['frames'])//60 for s in sources}
    pool = [(s, g) for s in sources for g in range(lens[s])]
    pick = rng.choice(len(pool), min(a.groups, len(pool)), replace=False)
    chosen = sorted(pool[k] for k in pick)
    items = []
    for k, (s, g) in enumerate(chosen):
        if a.roles == 'group':
            roles = [g % 4]
        elif a.roles == 'cycle':
            roles = [k % 4]
        else:
            roles = [int(x) for x in a.roles.split(',')]
        for r in roles:
            for j in js:
                if (r, j) == (3, 10) and a.skip_clear43:
                    continue
                for c in a.conditions.split(','):
                    items.append(dict(source=s, group=int(g), role=r, j=j, condition=c))
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(''.join(json.dumps(it) + '\n' for it in items))
    print(json.dumps(dict(items=len(items), groups=len(chosen), sources=sorted({s for s, _ in chosen}),
                          out=a.out)))


def make_items_a2(a, sources):
    """Items of oracle.py's eval_plan (registered A2 protocol), without its null-control items."""
    items = []
    for s in sources:
        G = len(np.load(Path(a.streams)/(s + '.npz'))['frames'])//60
        for n, g in enumerate(range(2, G - 1, a.stride)):
            roles = range(4) if n % a.all_roles_every == 0 else [n % 4]
            for r in roles:
                for j in range(11):
                    if (r, j) == (3, 10) and a.skip_clear43:
                        continue
                    conds = ['L0', 'L1'] + (['L2'] if n % a.l2_every == 0 else [])
                    items += [dict(source=s, group=g, role=r, j=j, condition=c) for c in conds]
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(''.join(json.dumps(it) + '\n' for it in items))
    from collections import Counter
    print(json.dumps(dict(items=len(items), by_condition=Counter(it['condition'] for it in items),
                          groups=len({(it['source'], it['group']) for it in items}), out=a.out)))


def score_items(items, streams, mask_seed, jobs, model_path, workdir, log=print, passes=None, warm=FROZEN_WARM,
                features=False, clear43=False):
    """Score items with the frozen predict path.  Returns (logp (n, 256), true mask value (n,), pass id (n,),
    per-pass timing, features (n, 256, len(mp.FEATURES)) or None).  warm != 2 is NOT the frozen method."""
    w = frozen_weight_vector()
    cache = {s: load_stream(streams, s) for s in sorted({it['source'] for it in items})}
    masks = {s: source_mask(s, len(cache[s]), mask_seed, clear43) for s in cache}
    passes = passes or pack_passes(items, warm)
    n = len(items)
    logp = np.zeros((n, 256), np.float32)
    feats = np.zeros((n, 256, len(mp.FEATURES)), np.float32) if features else None
    pass_id = -np.ones(n, np.int64)
    done = np.zeros(n, bool)
    t0 = time.time()
    pid = 0
    timing = []
    workdir.mkdir(parents=True, exist_ok=True)
    for cond, plist in passes.items():
        for pitems in plist:
            path = workdir/f'pass{pid:04d}.{cond}.inputs.npz'
            build_pass_inputs(path, cond, pitems, items, cache, masks)
            t1 = time.time()
            fpath = workdir/f'pass{pid:04d}.feat.npz' if features else None
            arr = mp.predict(path, None, model_path=model_path, weights=w, jobs=jobs, log=None, warm=warm,
                             features_out=fpath)
            dt = time.time() - t1
            X = np.load(fpath)['X'] if features else None
            key = {(g, int(r), int(j)): k for k, (g, r, j) in enumerate(zip(arr['group'], arr['role'], arr['j']))}
            if len(key) != len(pitems):
                raise RuntimeError(f'pass {pid}: {len(key)} predictions for {len(pitems)} items')
            for i in pitems:
                it = items[i]
                k = key[(f"{it['source']}:{it['group']}", it['role'], it['j'])]
                logp[i] = arr['logp'][k]
                if features:
                    feats[i] = X[k]
                pass_id[i] = pid
                done[i] = True
            timing.append(dict(pass_id=pid, condition=cond, items=len(pitems), seconds=round(dt, 2)))
            os.remove(path)
            if fpath:
                os.remove(fpath)
            if log:
                log(f'pass {pid} {cond}: {len(pitems)} items in {dt:.1f} s ({dt/len(pitems):.2f} s/item); '
                    f'{done.sum()}/{n} done, {time.time() - t0:.0f} s')
            pid += 1
    truth = np.array([masks[it['source']][it['group'], 11*it['role'] + it['j']] for it in items], np.int64)
    return logp, truth, pass_id, timing, feats


def cmd_score(a):
    items = read_items(a.items)
    if a.shard:
        k, n = (int(x) for x in a.shard.split('/'))
        items = items[k::n]
    if a.limit:
        items = items[:a.limit]
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    workdir = out.parent/(out.stem + '.passes')
    t0 = time.time()
    logp, truth, pass_id, timing, feats = score_items(items, a.streams, a.mask_seed, a.jobs, Path(a.model), workdir,
                                                      log=lambda m: print(m, flush=True), warm=a.warm,
                                                      features=a.features, clear43=a.clear43)
    elapsed = time.time() - t0
    top1, rank = tie_scores(logp, truth)
    np.savez_compressed(out, source=np.array([it['source'] for it in items]),
                        group=np.array([it['group'] for it in items], np.int64),
                        role=np.array([it['role'] for it in items], np.int64),
                        j=np.array([it['j'] for it in items], np.int64),
                        condition=np.array([it['condition'] for it in items]),
                        mask_true=truth.astype(np.int16), logp=logp, top1=top1, rank=rank, pass_id=pass_id,
                        mask_seed=np.int64(a.mask_seed), warm=np.int64(a.warm), clear43=np.bool_(a.clear43),
                        **(dict(features=feats, feature_names=np.array(mp.FEATURES)) if a.features else {}))
    try:
        workdir.rmdir()
    except OSError:
        pass
    summ = dict(out=str(out), items=len(items), mask_seed=a.mask_seed, clear43=a.clear43, warm=a.warm,
                frozen=a.warm == FROZEN_WARM, streams=str(a.streams),
                model=str(a.model), model_sha256=sha256(a.model), weights='params.freeze.json weights_content',
                seconds=round(elapsed, 1), seconds_per_item=round(elapsed/max(1, len(items)), 3), passes=timing,
                top1=float(top1.mean()), mean_rank=float(rank.mean()),
                mean_log2_loss=float(-(logp[np.arange(len(truth)), truth]).mean()/np.log(2)))
    by = {}
    for key in ('condition', 'j', 'role'):
        vals = np.array([it[key] for it in items])
        by[key] = {str(v): dict(n=int((vals == v).sum()), top1=float(top1[vals == v].mean()),
                                mean_rank=float(rank[vals == v].mean())) for v in np.unique(vals)}
    summ['by'] = by
    fam = np.array([mode_family_of(items[i], a.streams) for i in range(len(items))])
    summ['by']['target_role_main_family'] = {str(v): dict(n=int((fam == v).sum()), top1=float(top1[fam == v].mean()))
                                             for v in np.unique(fam)}
    out.with_suffix('.json').write_text(json.dumps(summ, indent=1))
    print(json.dumps({k: v for k, v in summ.items() if k != 'passes'}, indent=1))


_FAM_CACHE = {}


def mode_family_of(it, streams):
    """Most common coder family among the 15 frames of the item's role (for breakdowns only)."""
    from build_mask_benchmark import mode_family
    s = it['source']
    if s not in _FAM_CACHE:
        _FAM_CACHE[s] = load_stream(streams, s)
    modes = _FAM_CACHE[s][it['group'], it['role']::4, 0]
    fams = [mode_family(m).split('/')[0] for m in modes]
    return max(set(fams), key=fams.count)


def cmd_check_isolation(a):
    """Score a few items alone (one item per task file) and inside packed passes; logp must be identical."""
    items = read_items(a.items)[:a.limit or 6]
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    wd = out.parent/(out.stem + '.passes')
    packed = score_items(items, a.streams, a.mask_seed, a.jobs, Path(a.model), wd, log=None, warm=a.warm,
                         clear43=a.clear43)[0]
    alone = np.zeros_like(packed)
    for i, it in enumerate(items):
        alone[i] = score_items([it], a.streams, a.mask_seed, a.jobs, Path(a.model), wd, log=None, warm=a.warm,
                               clear43=a.clear43)[0][0]
    diff = float(np.abs(packed - alone).max())
    print(json.dumps(dict(items=len(items), max_abs_logp_diff=diff, identical=bool(diff == 0.0))))
    try:
        wd.rmdir()
    except OSError:
        pass


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    mi = sub.add_parser('make-items')
    mi.add_argument('--streams', default=str(EVAL_STREAMS))
    mi.add_argument('--sources', default='all')
    mi.add_argument('--groups', type=int, default=20, help='groups drawn (seeded) over all listed sources')
    mi.add_argument('--roles', default='group', help="'group' = role g%%4 (as oracle.py), 'cycle' = roles 0,1,2,3 in turn over "
                         "the drawn groups, or a list like 0,1,2,3 (every listed role in every group)")
    mi.add_argument('--j', default='0-10')
    mi.add_argument('--conditions', default='L0')
    mi.add_argument('--seed', type=int, default=1)
    mi.add_argument('--skip-clear43', action='store_true', help='leave out target (3, 10)')
    mi.add_argument('--design', choices=['random', 'a2'], default='random',
                    help="a2 = oracle.py eval_plan: target groups 2, 2+stride, ... < G-1; all roles every "
                         "--all-roles-every-th target group, else role n%%4; j 0..10; L0+L1 always, L2 every "
                         "--l2-every-th (null-control items are not generated)")
    mi.add_argument('--stride', type=int, default=4)
    mi.add_argument('--all-roles-every', type=int, default=4)
    mi.add_argument('--l2-every', type=int, default=2)
    mi.add_argument('--out', required=True)
    for name in ('score', 'check-isolation'):
        sp = sub.add_parser(name)
        sp.add_argument('--items', required=True)
        sp.add_argument('--out', required=True)
        sp.add_argument('--streams', default=str(EVAL_STREAMS))
        sp.add_argument('--mask-seed', type=int, default=20261130)
        sp.add_argument('--jobs', type=int, default=2)
        sp.add_argument('--model', default=str(MODEL))
        sp.add_argument('--limit', type=int, default=None)
        sp.add_argument('--shard', default=None, help='K/N: score items K, K+N, K+2N, ... (split long runs)')
        sp.add_argument('--warm', type=int, default=FROZEN_WARM,
                        help='warm-up groups before each target (2 = frozen; anything else is a variant)')
        sp.add_argument('--features', action='store_true', help='also save the (n, 256, 30) feature tensors')
        sp.add_argument('--clear43', action='store_true', help='mask index 43 = 0 (benchmark convention)')
    a = ap.parse_args()
    if a.cmd == 'make-items':
        cmd_make_items(a)
    elif a.cmd == 'score':
        cmd_score(a)
    else:
        cmd_check_isolation(a)


if __name__ == '__main__':
    sys.exit(main())
