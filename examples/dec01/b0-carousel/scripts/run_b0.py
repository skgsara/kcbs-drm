"""B0 driver: frozen carousel tool v1 on DEV (reproduction arm R, planted-edit arm E, oracle-split arm S).

Registered run (refused unless protocol.md and MANIFEST.sha256 are committed and unmodified and every pinned hash
matches; one process; about 1 h):
    PYTHONDONTWRITEBYTECODE=1 python3 examples/dec01/b0-carousel/scripts/run_b0.py --registered
then
    python3 examples/dec01/b0-carousel/scripts/summarize_b0.py
Plan only (reads scripts, git and split.json; no capture, key or corpus file):
    python3 examples/dec01/b0-carousel/scripts/run_b0.py --plan

Order of a registered run (each step refuses on failure before the next reads anything; protocol.md section 3):
  1. preflight: protocol.md and MANIFEST.sha256 committed and unmodified; every manifest entry matches
     (scripts/preflight.py); the four frozen scripts equal their commits' blobs (996bbe4 for the tool and its two
     imports, 9ad95df for salvage); split.json has its registered sha256; no earlier results or work folder.
  2. inputs, checked before they are parsed: each DEV dump's name, size and sha256 against split.json and b0lib;
     the key files' registration (path, sha256, content hash) against split.json; each corpus file tracked,
     unmodified and equal to its pinned git blob (then its sha256 and 'tag' are recorded); the suspect-key receipt
     against its pinned sha256.
  3. salvage each DEV capture with scripts/salvage_msc_packets.py (explicit file names, --transport-only
     --save-packets, as build_mask_benchmark.py did); the benchmark group set must have split.json's size.
  4. labels: each key file's sha256 (before np.load), its counters against the sealed TEST window (before its key
     bytes are read), its content hash; candidates and labels must equal split.json's.
  5. arm R: per capture, the tool seedless with the I1 corpus (the other capture's items file) at PYTHONHASHSEED 0
     and 1, and with the I2 corpus (both DEV items files, i.e. the default corpus listed explicitly) at 0.
  6. arm E: per capture, the labelled-only null, then for every fraction, op and k the edited capture and its
     matched null, each through the tool with the I1 corpus.  Arm S (descriptive): at f = 0.5, the part before
     the edit point once, and the part from the edit point of every edited capture and of its matched null.
The tool is always run as a subprocess of the frozen file with only --data-units, --phrase-corpus (explicit files),
--holdout 0.5 and --out; never --allow-sealed-input or --seeds.  Every tool run has a 600 s timeout.
Writes results/b0_plan.json, results/b0_records.jsonl, results/b0_run.json, results/runs/<id>/ (the tool's
keys.npz and report.json) and results/logs/; bulky intermediates go to work/run/ (gitignored).
"""
import argparse
import datetime as dt
import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True

import numpy as np  # noqa: E402

import b0lib as B  # noqa: E402
import preflight  # noqa: E402

PROTOCOL = 'examples/dec01/b0-carousel/protocol.md'
MANIFEST = 'examples/dec01/b0-carousel/MANIFEST.sha256'


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')


def tool_module(root):
    """The frozen tool, imported read-only for its loader and path guard (after the hash checks)."""
    sys.path.insert(0, str(Path(root)/'scripts'))
    import recover_carousel_keys as R
    return R


# ----------------------------------------------------------------------------------------------- configuration

def registered_config():
    caps = []
    for c in B.CAPTURES:
        caps.append(dict(id=c['id'], short=c['short'], dumps=[tuple(d) for d in c['dumps']], keys=tuple(c['keys']),
                         groups=c['groups'], candidates=c['candidates'], labelled=c['labelled'],
                         corpus_i1=list(c['corpus_i1']), corpus_i2=list(c['corpus_i2'])))
    return dict(registered=True, root=B.ROOT, corpus_root=B.ROOT, split=B.SPLIT, split_sha256=B.SPLIT_SHA256,
                captures=caps, corpus_blob=dict(B.CORPUS_BLOB), corpus_tag=dict(B.CORPUS_TAG),
                suspect_receipt=(B.SUSPECT_RECEIPT, B.SUSPECT_SHA256), expected_overlap=dict(B.EXPECTED_OVERLAP),
                expected_holdout=dict(B.EXPECTED_HOLDOUT_GROUPS),
                ks=list(B.KS), ops=list(B.OPS), fractions=list(B.FRACTIONS), split_fraction=B.SPLIT_FRACTION,
                results=B.STUDY/'results', work=B.STUDY/'work'/'run')


def path_of(cfg, p):
    return Path(cfg['root'])/p          # an absolute p stays as it is


def corpus_path(cfg, p):
    return Path(cfg['corpus_root'])/p


def shown(cfg, p):
    p = Path(p).resolve()
    try:
        return p.relative_to(Path(cfg['root']).resolve()).as_posix()
    except ValueError:
        return str(p)


def cell_id(kind, short, op, k, f):
    return f'{kind}-{short}-{op}-k{k}-{B.frac_tag(f)}'


def plan(cfg):
    runs = []
    sf = cfg.get('split_fraction')
    for c in cfg['captures']:
        s = c['short']
        runs += [dict(run_id=f'R1-{s}', arm='R1', capture=c['id'], short=s, interpretation='I1', hashseed=0),
                 dict(run_id=f'R1b-{s}', arm='R1b', capture=c['id'], short=s, interpretation='I1', hashseed=1),
                 dict(run_id=f'R2-{s}', arm='R2', capture=c['id'], short=s, interpretation='I2', hashseed=0),
                 dict(run_id=f'N-{s}', arm='null', capture=c['id'], short=s, interpretation='I1', hashseed=0)]
        for f in cfg['fractions']:
            for op in cfg['ops']:
                for k in cfg['ks']:
                    for kind, arm in (('E', 'edit'), ('M', 'mnull')):
                        runs.append(dict(run_id=cell_id(kind, s, op, k, f), arm=arm, capture=c['id'], short=s,
                                         interpretation='I1', hashseed=0, op=op, k=k, f=f,
                                         cell=cell_id('C', s, op, k, f)))
        if sf is not None and sf in cfg['fractions']:
            runs.append(dict(run_id=f'S-pre-{s}-{B.frac_tag(sf)}', arm='split_pre', capture=c['id'], short=s,
                             interpretation='I1', hashseed=0, f=sf))
            for op in cfg['ops']:
                for k in cfg['ks']:
                    for kind, arm in (('SE', 'split_edit'), ('SM', 'split_mnull')):
                        runs.append(dict(run_id=cell_id(kind, s, op, k, sf), arm=arm, capture=c['id'], short=s,
                                         interpretation='I1', hashseed=0, op=op, k=k, f=sf,
                                         cell=cell_id('C', s, op, k, sf)))
    return runs


# ----------------------------------------------------------------------------------------------- checks

def registered_preflight(cfg):
    """Step 1.  Exits on any failure; returns the receipt."""
    if not B.committed_unmodified(PROTOCOL):
        sys.exit(f'refusing the registered run: {PROTOCOL} is not committed or differs from HEAD')
    if not B.committed_unmodified(MANIFEST):
        sys.exit(f'refusing the registered run: {MANIFEST} is not committed or differs from HEAD')
    pre = preflight.check(strict=True)
    ok, code = B.check_frozen_code()
    if not ok:
        sys.exit('refusing the registered run: a frozen script differs from its commit:\n'
                 + json.dumps([r for r in code if not r['ok']], indent=1))
    split_sha = B.sha256_file(path_of(cfg, cfg['split']))
    if split_sha != cfg['split_sha256']:
        sys.exit(f'refusing the registered run: split.json sha256 {split_sha} != {cfg["split_sha256"]}')
    head = B.git('rev-parse', 'HEAD').stdout.strip()
    return dict(preflight=pre, frozen_code=code, frozen_code_ok=ok, split_sha256=split_sha, git_head=head,
                protocol_committed=True, manifest_committed=True)


def guard_paths(cfg):
    """A synthetic (non-registered) configuration may not name any file inside the repository."""
    if cfg['registered']:
        return
    root = Path(cfg['root']).resolve()
    names = [path_of(cfg, d[0]) for c in cfg['captures'] for d in c['dumps']]
    names += [path_of(cfg, c['keys'][0]) for c in cfg['captures']]
    names += [corpus_path(cfg, p) for p in cfg['corpus_blob']] + [Path(cfg['corpus_root'])]
    names += [path_of(cfg, cfg['suspect_receipt'][0]), path_of(cfg, cfg['split'])]
    names += [Path(cfg['results']), Path(cfg['work'])]
    for n in names:
        p = Path(n).resolve()
        if p == root or root in p.parents:
            sys.exit(f'a synthetic configuration may not use repository paths: {p}')


def dev_entries(cfg):
    split = json.loads(path_of(cfg, cfg['split']).read_text(encoding='utf-8'))
    return {c['id']: c for c in split['splits']['dev']['captures']}


def check_capture_inputs(cfg, cap, entry):
    """Step 2 for one capture: dumps (names, sizes, sha256) and the key-file registration against split.json and
    the configuration, before any parser opens them.  Returns (receipt rows, dropped counters)."""
    want = [(i['path'], int(i['bytes']), i['sha256']) for i in entry['inputs']]
    have = [(p, int(n), h) for p, n, h in cap['dumps']]
    if want != have:
        sys.exit(f'{cap["id"]}: dumps differ from split.json: {want} != {have}')
    rows = []
    for p, n, h in have:
        path = path_of(cfg, p)
        size = path.stat().st_size
        sha = B.sha256_file(path)
        if size != n or sha != h:
            sys.exit(f'{p}: size {size} / sha256 {sha} differ from the registration ({n} / {h}); not parsed')
        rows.append(dict(path=p, bytes=size, sha256=sha))
    k = entry['keys']
    if (k['path'], k['sha256'], k['content_sha256']) != tuple(cap['keys']):
        sys.exit(f'{cap["id"]}: key file registration differs from split.json')
    lc = entry['label_check']
    if (int(entry['groups']), lc['candidates'], entry['labelled']) != (cap['groups'], cap['candidates'],
                                                                       cap['labelled']):
        sys.exit(f'{cap["id"]}: groups/candidates/labelled differ from split.json')
    if len(lc['dropped_counters']) != cap['candidates'] - cap['labelled']:
        sys.exit(f'{cap["id"]}: dropped counters do not account for candidates - labelled')
    return rows, list(lc['dropped_counters'])


def check_static_inputs(cfg, R):
    rows = []
    for p, blob in cfg['corpus_blob'].items():
        path = corpus_path(cfg, p)
        if R.excluded_reason(path) is not None:
            sys.exit(f'{p} is on the tool\'s exclusion list: {R.excluded_reason(path)}')
        ok, row = B.check_corpus_blob(p, blob, root=cfg['corpus_root'])
        if not ok:
            sys.exit(f'{p}: not the pinned committed file: {json.dumps(row)}')
        tag = json.loads(path.read_text(encoding='utf-8')).get('tag')
        if tag != cfg['corpus_tag'][p]:
            sys.exit(f'{p}: tag {tag!r} != {cfg["corpus_tag"][p]!r}')
        rows.append(dict(row, sha256=B.sha256_file(path), tag=tag))
    p, h = cfg['suspect_receipt']
    sha = B.sha256_file(path_of(cfg, p))
    if sha != h:
        sys.exit(f'{p}: sha256 {sha} != {h}')
    rows.append(dict(path=p, sha256=sha))
    return rows


# ----------------------------------------------------------------------------------------------- steps

def salvage(cfg, cap, receipt):
    out = Path(cfg['work'])/'salvage'/cap['short']
    argv = [sys.executable, str(path_of(cfg, B.SALVAGE))]
    argv += [str(path_of(cfg, p)) for p, _, _ in cap['dumps']] + ['--out', str(out)] + list(B.SALVAGE_FLAGS)
    r = subprocess.run(argv, cwd=cfg['root'], capture_output=True, text=True, timeout=B.TOOL_TIMEOUT_S,
                       env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1'))
    if r.returncode:
        sys.exit(f'salvage of {cap["id"]} failed:\n{r.stderr[-2000:]}')
    report = json.loads((out/'report.json').read_text(encoding='utf-8'))
    du = out/'data_units.npz'
    receipt['salvage'][cap['short']] = dict(argv=[shown(cfg, a) if os.sep in a else a for a in argv[1:]],
                                            report={k: v for k, v in report.items()
                                                    if k not in ('missing_baseline_groups', 'conflicting_data_units')},
                                            missing_baseline_groups=len(report.get('missing_baseline_groups', [])),
                                            conflicting_data_units=len(report.get('conflicting_data_units', [])),
                                            data_units=dict(path=shown(cfg, du), sha256=B.sha256_file(du)))
    return du, out/'packets.npz'


def run_tool(cfg, R, run_id, data_units, corpus, hashseed):
    out = Path(cfg['results'])/'runs'/run_id
    if out.exists():
        sys.exit(f'{out} exists; a registered run never overwrites')
    argv = [sys.executable, str(path_of(cfg, B.TOOL)), '--data-units', str(data_units), '--phrase-corpus']
    argv += [str(corpus_path(cfg, p)) for p in corpus] + list(B.TOOL_FLAGS) + ['--out', str(out)]
    for flag in B.FORBIDDEN_FLAGS:
        if flag in argv:
            sys.exit(f'internal error: {flag} in a tool command line')
    for p in [data_units, out] + [corpus_path(cfg, q) for q in corpus]:
        if R.excluded_reason(p) is not None:
            sys.exit(f'internal error: {p} matches the tool\'s exclusion list ({R.excluded_reason(p)})')
    env = dict(os.environ, PYTHONHASHSEED=str(hashseed), PYTHONDONTWRITEBYTECODE='1')
    t0 = time.time()
    try:
        r = subprocess.run(argv, cwd=cfg['root'], env=env, capture_output=True, text=True,
                           timeout=B.TOOL_TIMEOUT_S)
        rc, so, se = r.returncode, r.stdout, r.stderr
    except subprocess.TimeoutExpired as x:
        dec = (lambda b: b.decode('utf-8', 'replace') if isinstance(b, bytes) else (b or ''))
        rc, so, se = 'timeout', dec(x.stdout), dec(x.stderr)
    secs = round(time.time() - t0, 2)
    logs = Path(cfg['results'])/'logs'
    logs.mkdir(parents=True, exist_ok=True)
    (logs/f'{run_id}.stdout.txt').write_text(so, encoding='utf-8')
    (logs/f'{run_id}.stderr.txt').write_text(se, encoding='utf-8')
    report = None
    if rc == 0 and (out/'report.json').exists():
        report = json.loads((out/'report.json').read_text(encoding='utf-8'))
    meta = dict(argv=[shown(cfg, a) if os.sep in a else a for a in argv[1:]], hashseed=hashseed, returncode=rc,
                seconds=secs, out=shown(cfg, out))
    return meta, report, out


def to_json(o):
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (set, frozenset)):
        return sorted(o)
    if isinstance(o, Path):
        return str(o)
    return str(o)


def append(cfg, rec):
    with open(Path(cfg['results'])/'b0_records.jsonl', 'a', encoding='utf-8') as f:
        f.write(json.dumps(rec, ensure_ascii=False, default=to_json) + '\n')


def input_info(cfg, path, extra):
    return dict(path=shown(cfg, path), sha256=B.sha256_file(path), **extra)


def log_line(rid, meta, rec, extra=''):
    sc = rec.get('score') or {}
    t = rec.get('tool') or {}
    print(f'[{now()}] {rid}: rc={meta["returncode"]} {meta["seconds"]}s period={t.get("period")} '
          f'confirmed={t.get("confirmed")} agree={sc.get("agree")}/{sc.get("in_truth")} wrong={sc.get("wrong")}'
          f'{extra}', flush=True)


def edit_run(cfg, R, by_id, rid, cells, truth, corpus, edits, common, E=None, suspects=()):
    path = edits/f'{rid}.npz'
    winfo = B.write_units(path, cells)
    meta, report, out = run_tool(cfg, R, rid, path, corpus, 0)
    rec = dict(by_id[rid], corpus=list(corpus), input=input_info(cfg, path, winfo), run=meta,
               tool=B.tool_summary(report) if report else None, **common)
    if report:
        rec['score'] = B.score_keys(out/'keys.npz', truth, E=E, suspect=suspects)
        if common.get('planted_period') is not None:
            rec['planted_control'] = B.planted_control(rec['tool'], common['planted_period'])
    append(cfg, rec)
    log_line(rid, meta, rec)
    return rec


def execute(cfg, receipt):
    """Steps 2-6.  cfg is registered_config() (after registered_preflight) or a synthetic configuration whose
    files all lie outside the repository (code checks)."""
    if cfg['registered'] and not (receipt.get('frozen_code_ok') and receipt.get('preflight', {}).get('frozen')
                                  and not receipt['preflight'].get('mismatches')):
        sys.exit('execute: a registered configuration needs a passed preflight receipt')
    guard_paths(cfg)
    results, work = Path(cfg['results']), Path(cfg['work'])
    for p in (results/'b0_records.jsonl', results/'b0_run.json', results/'b0_plan.json', results/'runs', work):
        if p.exists():
            sys.exit(f'{p} exists; move the earlier attempt away first (a registered run never overwrites)')
    results.mkdir(parents=True, exist_ok=True)
    work.mkdir(parents=True)
    R = tool_module(cfg['root'])
    planned = plan(cfg)
    (results/'b0_plan.json').write_text(json.dumps(dict(created=now(), runs=planned), indent=1, default=to_json),
                                        encoding='utf-8')
    receipt.update(started=now(), python=platform.python_version(), numpy=np.__version__,
                   platform=platform.platform(), salvage={}, labels={}, inputs={}, edit_setup={})
    t_start = time.time()

    def save_receipt():
        (results/'b0_run.json').write_text(json.dumps(receipt, indent=1, ensure_ascii=False, default=to_json),
                                           encoding='utf-8')

    # step 2: inputs ---------------------------------------------------------------------------------------
    entries = dev_entries(cfg)
    dropped = {}
    for cap in cfg['captures']:
        if cap['id'] not in entries:
            sys.exit(f'{cap["id"]} is not a DEV capture in split.json')
        rows, dropped[cap['short']] = check_capture_inputs(cfg, cap, entries[cap['id']])
        receipt['inputs'][cap['short']] = dict(dumps=rows)
    receipt['inputs']['static'] = check_static_inputs(cfg, R)
    suspects = B.suspects_from_receipt(path_of(cfg, cfg['suspect_receipt'][0]))
    receipt['suspects'] = sorted(suspects)

    # steps 3-4: salvage, benchmark groups, labels ----------------------------------------------------------
    units, labels, reference = {}, {}, {}
    for cap in cfg['captures']:
        s = cap['short']
        du, packets = salvage(cfg, cap, receipt)
        try:
            _, u, conflicts = R.load_data_units([du])
        except PermissionError as exc:
            sys.exit(f'{cap["id"]}: {exc}')
        groups = B.benchmark_groups(packets)
        if len(groups) != cap['groups']:
            sys.exit(f'{cap["id"]}: salvage gives {len(groups)} benchmark groups, split.json registers '
                     f'{cap["groups"]}; labels not read')
        kp, ksha, kcontent = cap['keys']
        L, ref, info = B.load_labels(path_of(cfg, kp), ksha, kcontent, dropped[s], groups)
        info['path'] = kp
        if (info['candidates'], info['labels'], info['dropped_applied']) != (
                cap['candidates'], cap['labelled'], cap['candidates'] - cap['labelled']):
            sys.exit(f'{cap["id"]}: {info["candidates"]} candidates / {info["labels"]} labels / '
                     f'{info["dropped_applied"]} dropped differ from the registered {cap["candidates"]} / '
                     f'{cap["labelled"]} / {cap["candidates"] - cap["labelled"]}')
        units[s], labels[s], reference[s] = u, L, ref
        du_groups = {t // 3 for t in u}
        receipt['labels'][s] = info
        receipt['salvage'][s].update(
            ticks=len(u), du_groups=len(du_groups), benchmark_groups=len(groups), du_conflicts=len(conflicts),
            counter_min=min(du_groups), counter_max=max(du_groups),
            labels_with_du=len(set(L) & du_groups),
            labels_ge2_phases=sum(1 for c in L if sum((3 * c + p) in u for p in range(3)) >= 2))
    save_receipt()

    # step 5: arm R ----------------------------------------------------------------------------------------
    by_id = {r['run_id']: r for r in planned}
    for cap in cfg['captures']:
        s = cap['short']
        du = Path(cfg['work'])/'salvage'/s/'data_units.npz'
        held = B.holdout_half(labels[s], {t // 3 for t in units[s]})
        for arm, corpus, seed in (('R1', cap['corpus_i1'], 0), ('R1b', cap['corpus_i1'], 1),
                                  ('R2', cap['corpus_i2'], 0)):
            rid = f'{arm}-{s}'
            meta, report, out = run_tool(cfg, R, rid, du, corpus, seed)
            rec = dict(by_id[rid], corpus=list(corpus), input=input_info(cfg, du, dict(ticks=len(units[s]))),
                       run=meta, tool=B.tool_summary(report) if report else None,
                       expected_overlap=cfg['expected_overlap'].get(s),
                       expected_holdout_groups=cfg['expected_holdout'].get(s))
            if report:
                rec['score'] = B.score_keys(out/'keys.npz', labels[s], suspect=suspects, subset=held)
                rec['outside'] = B.compare_outside(out/'keys.npz', labels[s], reference[s])
            append(cfg, rec)
            log_line(rid, meta, rec, f' held-out half {len(held)}')

    # step 6: arms E and S ---------------------------------------------------------------------------------
    edits = Path(cfg['work'])/'edits'
    sf = cfg.get('split_fraction')
    for cap in cfg['captures']:
        s = cap['short']
        u = units[s]
        corpus = cap['corpus_i1']
        lab = {c: k for c, k in labels[s].items() if c not in suspects}
        null_units, _, null_plain, counts = B.build_cell(u, lab, 0, 0, None, 0)
        P0, hist = B.period_from_plaintext(null_plain)
        setup = dict(labels_used=len(lab), suspects_excluded=sorted(set(labels[s]) & set(suspects)),
                     null=dict(counts), P0=P0, P0_histogram_top=hist,
                     tick_min=min(null_units) if null_units else None,
                     tick_max=max(null_units) if null_units else None,
                     edit_points={B.frac_tag(f): (B.edit_point(sorted(null_units), f) if null_units else None)
                                  for f in cfg['fractions']})
        receipt['edit_setup'][s] = setup
        save_receipt()
        truth_all = {c: lab[c] for c in {t // 3 for t in null_units}}
        edit_run(cfg, R, by_id, f'N-{s}', null_units, truth_all, corpus, edits, dict(P0=P0), suspects=suspects)
        if sf is not None and sf in cfg['fractions']:
            E = setup['edit_points'][B.frac_tag(sf)]
            rid = f'S-pre-{s}-{B.frac_tag(sf)}'
            pre, _ = B.split_at(null_units, E) if E is not None else ({}, {})
            if P0 is None or not pre:
                append(cfg, dict(by_id[rid], status='not_built', P0=P0, E=E, reason='no label-derived period'))
            else:
                edit_run(cfg, R, by_id, rid, pre, {c: lab[c] for c in {t // 3 for t in pre}}, corpus, edits,
                         dict(P0=P0, E=E), suspects=suspects)
        for f in cfg['fractions']:
            E = setup['edit_points'][B.frac_tag(f)]
            for op in cfg['ops']:
                for k in cfg['ks']:
                    ids = [cell_id('E', s, op, k, f), cell_id('M', s, op, k, f)]
                    split_ids = ([cell_id('SE', s, op, k, f), cell_id('SM', s, op, k, f)] if f == sf else [])
                    if P0 is None or E is None or (op == 'del' and P0 - k < B.MIN_PERIOD_DISTANCE):
                        for rid in ids + split_ids:
                            append(cfg, dict(by_id[rid], status='not_built', P0=P0, E=E,
                                             reason='no label-derived period' if P0 is None else 'P0 too short'))
                        continue
                    edited, mnull, eplain, counts = B.build_cell(u, lab, E, P0, op, k)
                    if set(edited) != set(mnull):
                        sys.exit('internal error: edited and matched null differ in present ticks')
                    check = B.construction_check(eplain, E, P0, op, k)
                    truth = {c: lab[c] for c in {t // 3 for t in edited}}
                    last = max(edited) if edited else E
                    p_new = check['expected_post_period']
                    common = dict(P0=P0, E=E, planted_period=p_new, construction=check, counts=counts,
                                  post_passes=round((last - E + 1) / p_new, 3),
                                  pre_passes=round((E - min(edited)) / P0, 3) if edited else None)
                    for rid, cells in zip(ids, (edited, mnull)):
                        edit_run(cfg, R, by_id, rid, cells, truth, corpus, edits, common, E=E, suspects=suspects)
                    for rid, cells in zip(split_ids, (edited, mnull)):
                        _, post = B.split_at(cells, E)
                        edit_run(cfg, R, by_id, rid, post, {c: lab[c] for c in {t // 3 for t in post}}, corpus,
                                 edits, common, suspects=suspects)
    receipt.update(finished=now(), seconds=round(time.time() - t_start, 1))
    save_receipt()
    return receipt


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument('--registered', action='store_true',
                      help='the registered B0 run (refused unless protocol.md and MANIFEST.sha256 are committed, '
                           'unmodified and every pinned hash matches)')
    mode.add_argument('--plan', action='store_true',
                      help='print the planned runs and check the frozen scripts and split.json only; reads no '
                           'capture, key or corpus file')
    a = ap.parse_args(argv)
    cfg = registered_config()
    if a.plan:
        ok, code = B.check_frozen_code()
        split_ok = B.sha256_file(path_of(cfg, cfg['split'])) == cfg['split_sha256']
        runs = plan(cfg)
        print(json.dumps(dict(frozen_code_ok=ok, frozen_code=code, split_sha256_ok=split_ok,
                              protocol_committed_unmodified=B.committed_unmodified(PROTOCOL),
                              manifest_committed_unmodified=B.committed_unmodified(MANIFEST),
                              planned_runs=len(runs), runs_by_arm={a: sum(r['arm'] == a for r in runs)
                                                                    for a in sorted({r['arm'] for r in runs})},
                              tool_flags=list(B.TOOL_FLAGS), salvage_flags=list(B.SALVAGE_FLAGS),
                              corpus={c['short']: dict(I1=c['corpus_i1'], I2=c['corpus_i2'])
                                      for c in cfg['captures']}), indent=1))
        return 0
    receipt = registered_preflight(cfg)
    execute(cfg, receipt)
    print('done; now run: python3 examples/dec01/b0-carousel/scripts/summarize_b0.py')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
