"""B0 driver: frozen carousel tool v1 on DEV (reproduction arm R, planted-edit arm E, oracle-split arm S).

Registered run.  B0 is scheduled after E1 finishes (protocol section 10): the driver refuses to start unless BOTH
(a) no python process (argv[0] basename python, python3 or python3.N) whose argv names e1_adapter.py is running (read
from /proc; this process and its ancestors are never counted; a /proc that does not list this process, such as one of
another PID namespace, refuses) AND (b) E1's completion receipt examples/dec01/a3t-v2-e1/results/dev_summary.json
exists (existence only: never opened or hashed).  --allow-beside-e1 bypasses both; it is recorded in
results/b0_run.json and listed by the summarizer as a departure that needs the owner's explicit OK.  Do not resume E1
while a registered B0 run is in progress.  The run is refused unless protocol.md and MANIFEST.sha256 are committed
and unmodified and every pinned hash matches.  One process, one tool subprocess at a time, about 40-75 min:
    PYTHONDONTWRITEBYTECODE=1 nice -n 10 python3 examples/dec01/b0-carousel/scripts/run_b0.py --registered
After an interruption (container restart, environment halt) resume it with (protocol section 3.5)
    PYTHONDONTWRITEBYTECODE=1 nice -n 10 python3 examples/dec01/b0-carousel/scripts/run_b0.py --registered --resume
then
    python3 examples/dec01/b0-carousel/scripts/summarize_b0.py
Plan only (reads scripts, git and split.json; no capture, key or corpus file):
    python3 examples/dec01/b0-carousel/scripts/run_b0.py --plan

Order of a registered run (each step refuses on failure before the next reads anything; protocol.md section 3):
  0. E1 has finished: no python process running e1_adapter.py and E1's completion receipt exists (or
     --allow-beside-e1, recorded as a departure).
  1. preflight: protocol.md and MANIFEST.sha256 committed and unmodified; every manifest entry matches
     (scripts/preflight.py); the four frozen scripts equal their commits' blobs (996bbe4 for the tool and its two
     imports, 9ad95df for salvage); split.json has its registered sha256; no earlier results or work folder (a resume
     instead needs them, an unchanged plan and an unchanged manifest).
  2. inputs, checked before they are parsed: each DEV dump's name, size and sha256 against split.json and b0lib;
     the key files' registration (path, sha256, content hash) against split.json; each corpus file tracked,
     unmodified and equal to its pinned git blob (then its sha256 and 'tag' are recorded; the tag is descriptive);
     the suspect-key receipt against its pinned sha256.
  3. salvage each DEV capture with scripts/salvage_msc_packets.py (explicit file names, --transport-only
     --save-packets, as build_mask_benchmark.py did); the benchmark group set must have split.json's size.
  4. labels: each key file's sha256 (before np.load), its counters against the sealed TEST window (before its key
     bytes are read: a hit is the HALT_SEALED_WINDOW outcome, recorded, and B0 stops), its content hash; candidates
     and labels must equal split.json's.
  5. edit setup for both captures: P0, the edit points and the mechanical prediction of every cell (b0lib.
     predict_cell), written to results/b0_run.json before any tool run.
  6. the planned runs in plan order: arm R for both captures (I1 corpus at PYTHONHASHSEED 0 and 1, I2 at 0); then per
     capture the labelled-only null, the split-arm pre part, and per (f, op, k) the edited capture, its matched null
     and (at f = 0.5) their parts from the edit point.
A failed tool run (non-zero exit, timeout, no report) is retried once at once; failing twice it is recorded as failed
reproducibly and the driver goes on.  An unbroken run of such failures halts the run (resumable) once MAX_FAILED_STREAK
of them have pairwise distinct inputs (data-unit file and cell or arm input; protocol section 3.4), so a deterministic
failure on one input never halts; inputs named in an earlier halt never count again, so a resume cannot halt again on
them.  Too little free disk before a run also halts (resumable).  The tool is always run as a subprocess of the frozen
file with only --data-units, --phrase-corpus (explicit files), --holdout 0.5 and --out; never --allow-sealed-input or
--seeds.  Every tool run has a 600 s timeout.
Writes results/b0_plan.json, results/b0_records.jsonl, results/b0_run.json, results/runs/<id>/ (the tool's keys.npz
and report.json), results/logs/ and results/resume/<n>/; bulky intermediates go to work/run/ (gitignored).
"""
import argparse
import datetime as dt
import json
import os
import platform
import re
import shutil
import stat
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
E1_SCRIPT = 'e1_adapter.py'
E1_RECEIPT = 'examples/dec01/a3t-v2-e1/results/dev_summary.json'    # E1's completion receipt (existence only)
E1_METHOD = ('/proc: python processes (argv[0] basename python, python3 or python3.N) whose argv names e1_adapter.py, '
             'excluding this process and its ancestors (refused if /proc does not list this process); and the '
             'existence (os.stat only) of E1\'s completion receipt ' + E1_RECEIPT)
_PYTHON = re.compile(r'python[0-9.]*$')


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')


def tool_module(root):
    """The frozen tool, imported read-only for its loader and path guard (after the hash checks)."""
    sys.path.insert(0, str(Path(root)/'scripts'))
    import recover_carousel_keys as R
    return R


# ----------------------------------------------------------------------------------------------- E1 guard

def ancestors():
    """PIDs of this process and its ancestors (walking the ppid field of /proc/<pid>/stat).  They are never counted
    as E1, so a shell or wait loop whose command line mentions e1_adapter cannot block B0."""
    out, pid = set(), os.getpid()
    while pid > 1 and pid not in out:
        out.add(pid)
        try:
            pid = int(Path(f'/proc/{pid}/stat').read_text().rsplit(')', 1)[1].split()[1])
        except (OSError, ValueError, IndexError):
            break
    return out


def is_e1_argv(argv):
    """True for a python process whose argv names e1_adapter.py (the registered E1 run's command line,
    `python3 examples/dec01/a3t-v2-e1/scripts/e1_adapter.py --arm dev --workers 3`, and its forked workers): argv[0]'s
    basename is python, python3 or python3.N (as a3s-fill's gate) and a later argument's basename is e1_adapter.py."""
    return (bool(argv) and bool(_PYTHON.match(Path(argv[0]).name))
            and any(Path(a).name == E1_SCRIPT for a in argv[1:]))


def e1_processes(proc='/proc'):
    """PIDs of running E1 processes: python processes whose argv names e1_adapter.py (read from <proc>/<pid>/cmdline),
    other than this process and its ancestors.  None if the check cannot be made (it then refuses): the process table
    cannot be listed, or it does not list this process (for example a /proc of another PID namespace)."""
    try:
        entries = [d for d in Path(proc).iterdir() if d.name.isdigit()]
    except OSError:
        return None
    if os.getpid() not in {int(d.name) for d in entries}:
        return None
    skip = ancestors()
    pids = []
    for d in entries:
        if int(d.name) in skip:
            continue
        try:
            raw = (d/'cmdline').read_bytes()
        except OSError:
            continue                    # exited meanwhile, or not readable
        if is_e1_argv([a.decode('utf-8', 'replace') for a in raw.split(b'\0') if a]):
            pids.append(int(d.name))
    return sorted(pids)


def e1_receipt_exists(path=None):
    """True if E1's completion receipt (E1_RECEIPT under the repository root, or path) exists as a regular file,
    False if it does not, None if that cannot be checked.  Existence only (os.stat): never opened or hashed."""
    path = Path(path) if path is not None else Path(B.ROOT)/E1_RECEIPT
    try:
        return stat.S_ISREG(os.stat(path).st_mode)
    except (FileNotFoundError, NotADirectoryError):
        return False
    except OSError:
        return None


def check_e1(allow):
    """Step 0: refuse unless E1 has finished, that is BOTH no E1 process runs AND E1's completion receipt exists,
    unless --allow-beside-e1 (bypasses both; a departure needing the owner's explicit OK).  Returns the record."""
    pids = e1_processes()
    receipt = e1_receipt_exists()
    rec = dict(checked=now(), method=E1_METHOD, e1_pids=pids, e1_receipt=E1_RECEIPT, e1_receipt_exists=receipt,
               allow_beside_e1=bool(allow), ran_beside_e1=bool(pids))
    if allow:
        return rec
    why = []
    if pids is None:
        why.append('cannot check for a running E1 (/proc is not readable or does not list this process)')
    elif pids:
        why.append(f'an e1_adapter.py process is running (pids {pids})')
    if receipt is None:
        why.append(f'cannot check for E1\'s completion receipt {E1_RECEIPT}')
    elif not receipt:
        why.append(f'E1\'s completion receipt {E1_RECEIPT} does not exist (E1 has not finished)')
    if why:
        sys.exit('refusing the registered run: ' + '; '.join(why) + '. B0 is scheduled after E1 finishes (protocol '
                 'section 10); --allow-beside-e1 bypasses this only with the owner\'s explicit OK, and it is recorded '
                 'and listed as a departure.')
    return rec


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
    """The planned runs in execution order (protocol section 3.1): arm R for every capture; then per capture the
    labelled-only null, the split-arm pre part, and per (f, op, k) the edited capture, its matched null and, at the
    split fraction, their parts from the edit point."""
    runs = []
    sf = cfg.get('split_fraction')
    split = sf is not None and sf in cfg['fractions']
    for c in cfg['captures']:
        s = c['short']
        runs += [dict(run_id=f'R1-{s}', arm='R1', capture=c['id'], short=s, interpretation='I1', hashseed=0),
                 dict(run_id=f'R1b-{s}', arm='R1b', capture=c['id'], short=s, interpretation='I1', hashseed=1),
                 dict(run_id=f'R2-{s}', arm='R2', capture=c['id'], short=s, interpretation='I2', hashseed=0)]
    for c in cfg['captures']:
        s = c['short']
        runs.append(dict(run_id=f'N-{s}', arm='null', capture=c['id'], short=s, interpretation='I1', hashseed=0))
        if split:
            runs.append(dict(run_id=f'S-pre-{s}-{B.frac_tag(sf)}', arm='split_pre', capture=c['id'], short=s,
                             interpretation='I1', hashseed=0, f=sf))
        for f in cfg['fractions']:
            for op in cfg['ops']:
                for k in cfg['ks']:
                    kinds = [('E', 'edit'), ('M', 'mnull')]
                    if split and f == sf:
                        kinds += [('SE', 'split_edit'), ('SM', 'split_mnull')]
                    for kind, arm in kinds:
                        runs.append(dict(run_id=cell_id(kind, s, op, k, f), arm=arm, capture=c['id'], short=s,
                                         interpretation='I1', hashseed=0, op=op, k=k, f=f,
                                         cell=cell_id('C', s, op, k, f)))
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
        data = json.loads(path.read_text(encoding='utf-8'))
        tag = data.get('tag') if isinstance(data, dict) else None
        want = cfg['corpus_tag'].get(p)
        rows.append(dict(row, sha256=B.sha256_file(path), tag=tag, tag_from_name=want, tag_matches_name=tag == want))
    p, h = cfg['suspect_receipt']
    sha = B.sha256_file(path_of(cfg, p))
    if sha != h:
        sys.exit(f'{p}: sha256 {sha} != {h}')
    rows.append(dict(path=p, sha256=sha))
    return rows


# ----------------------------------------------------------------------------------------------- files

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


def normal(o):
    """o as it reads back from JSON (for comparisons with a stored receipt)."""
    return json.loads(json.dumps(o, ensure_ascii=False, default=to_json))


def write_json(path, obj):
    """Write whole or not at all (a container restart never leaves a half-written receipt)."""
    path = Path(path)
    tmp = path.with_name(path.name + '.tmp')
    tmp.write_text(json.dumps(obj, indent=1, ensure_ascii=False, default=to_json), encoding='utf-8')
    os.replace(tmp, path)


def append(cfg, rec):
    with open(Path(cfg['results'])/'b0_records.jsonl', 'a', encoding='utf-8') as f:
        f.write(json.dumps(rec, ensure_ascii=False, default=to_json) + '\n')
        f.flush()
        os.fsync(f.fileno())


def input_info(cfg, path, extra):
    return dict(path=shown(cfg, path), sha256=B.sha256_file(path), content_sha256=B.npz_content_sha256(path),
                **extra)


def log_line(rid, meta, rec, extra=''):
    sc = rec.get('score') or {}
    t = rec.get('tool') or {}
    print(f'[{now()}] {rid}: rc={meta["returncode"]} {meta["seconds"]}s period={t.get("period")} '
          f'confirmed={t.get("confirmed")} agree={sc.get("agree")}/{sc.get("in_truth")} wrong={sc.get("wrong")}'
          f'{" FAILED twice (" + str(meta.get("failure_kind")) + ")" if meta.get("failed_reproducibly") else ""}'
          f'{extra}', flush=True)


# ----------------------------------------------------------------------------------------------- salvage

def salvage(cfg, cap, receipt, resume=False):
    """Step 3.  On a resume, salvage outputs whose array content equals the first start's are reused; otherwise
    salvage reruns and must give the same array content (npz files carry write times, so contents are compared)."""
    s = cap['short']
    out = Path(cfg['work'])/'salvage'/s
    du, pk = out/'data_units.npz', out/'packets.npz'
    if resume:
        want = receipt['salvage'][s]
        if (du.exists() and pk.exists() and B.npz_content_sha256(du) == want['data_units']['content_sha256']
                and B.npz_content_sha256(pk) == want['packets']['content_sha256']):
            return du, pk
        if out.exists():
            shutil.rmtree(out)
    argv = [sys.executable, str(path_of(cfg, B.SALVAGE))]
    argv += [str(path_of(cfg, p)) for p, _, _ in cap['dumps']] + ['--out', str(out)] + list(B.SALVAGE_FLAGS)
    r = subprocess.run(argv, cwd=cfg['root'], capture_output=True, text=True, timeout=B.TOOL_TIMEOUT_S,
                       env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1'))
    if r.returncode:
        sys.exit(f'salvage of {cap["id"]} failed:\n{r.stderr[-2000:]}')
    row = dict(data_units=dict(path=shown(cfg, du), sha256=B.sha256_file(du), content_sha256=B.npz_content_sha256(du)),
               packets=dict(path=shown(cfg, pk), sha256=B.sha256_file(pk), content_sha256=B.npz_content_sha256(pk)))
    if resume:
        want = receipt['salvage'][s]
        if (row['data_units']['content_sha256'], row['packets']['content_sha256']) != (
                want['data_units']['content_sha256'], want['packets']['content_sha256']):
            sys.exit(f'resume refused: salvage of {cap["id"]} gives other content than at the first start')
        want.setdefault('resalvaged', []).append(now())
        return du, pk
    report = json.loads((out/'report.json').read_text(encoding='utf-8'))
    receipt['salvage'][s] = dict(argv=[shown(cfg, a) if os.sep in a else a for a in argv[1:]],
                                 report={k: v for k, v in report.items()
                                         if k not in ('missing_baseline_groups', 'conflicting_data_units')},
                                 missing_baseline_groups=len(report.get('missing_baseline_groups', [])),
                                 conflicting_data_units=len(report.get('conflicting_data_units', [])), **row)
    return du, pk


# ----------------------------------------------------------------------------------------------- tool runs

def run_tool(cfg, R, run_id, data_units, corpus, hashseed, out_root=None, log_root=None, attempt=1):
    out = Path(out_root or Path(cfg['results'])/'runs')/run_id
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
    logs = Path(log_root or Path(cfg['results'])/'logs')
    logs.mkdir(parents=True, exist_ok=True)
    suffix = '' if attempt == 1 else f'.attempt{attempt}'
    (logs/f'{run_id}{suffix}.stdout.txt').write_text(so, encoding='utf-8')
    (logs/f'{run_id}{suffix}.stderr.txt').write_text(se, encoding='utf-8')
    report = None
    if rc == 0 and (out/'report.json').exists() and (out/'keys.npz').exists():
        report = json.loads((out/'report.json').read_text(encoding='utf-8'))
    meta = dict(argv=[shown(cfg, a) if os.sep in a else a for a in argv[1:]], hashseed=hashseed, returncode=rc,
                seconds=secs, out=shown(cfg, out), attempt=attempt, stderr_tail=se[-600:] if report is None else '')
    return meta, report, out


def failure_kind(rc, report):
    if rc == 'timeout':
        return 'timeout'
    if isinstance(rc, int) and rc < 0:
        return 'signal'
    if rc != 0:
        return 'exit'
    return 'no_report' if report is None else None


def run_tool_retry(cfg, R, run_id, data_units, corpus, hashseed, out_root=None, log_root=None):
    """A failed run is retried once at once (protocol section 3.4).  The failed attempt's folder is kept as
    <id>.failed-<n>.  Failing twice: failed_reproducibly, with the kind of the last failure."""
    attempts, kind = [], None
    for attempt in range(1, B.TOOL_ATTEMPTS + 1):
        meta, report, out = run_tool(cfg, R, run_id, data_units, corpus, hashseed, out_root, log_root, attempt)
        kind = failure_kind(meta['returncode'], report)
        attempts.append(dict(attempt=attempt, returncode=meta['returncode'], seconds=meta['seconds'], failure=kind,
                             stderr_tail=meta['stderr_tail']))
        if kind is None:
            break
        if out.exists():
            n = 1
            while (out.parent/f'{run_id}.failed-{n}').exists():
                n += 1
            shutil.move(str(out), str(out.parent/f'{run_id}.failed-{n}'))
    meta.update(attempts=attempts, failed_reproducibly=kind is not None, failure_kind=kind)
    return meta, (report if kind is None else None), out


class Runner:
    """Builds the input of a planned run, runs the tool and makes its record (protocol sections 3-4)."""

    def __init__(self, cfg, R, units, labels, reference, candidates, held, suspects, setups, nulls):
        self.cfg, self.R = cfg, R
        self.units, self.labels, self.reference, self.candidates = units, labels, reference, candidates
        self.held, self.suspects, self.setups, self.nulls = held, suspects, setups, nulls
        self.caps = {c['short']: c for c in cfg['captures']}
        self._cell = (None, None)

    def cell(self, s, op, k, f):
        key = (s, op, k, f)
        if self._cell[0] != key:
            setup = self.setups[s]
            E = setup['edit_points'][B.frac_tag(f)]
            P0 = setup['P0']
            lab = self.nulls[s]['lab']
            edited, mnull, eplain, counts = B.build_cell(self.units[s], lab, E, P0, op, k)
            if set(edited) != set(mnull):
                sys.exit('internal error: edited and matched null differ in present ticks')
            pred = setup['predictions'][cell_id('C', s, op, k, f)]
            if pred is not None and sorted(edited) != B.cell_ticks(self.units[s], set(lab), self.nulls[s]['plain'],
                                                                    E, P0, op, k):
                sys.exit('internal error: the cell differs from the ticks its prediction used')
            check = B.construction_check(eplain, E, P0, op, k)
            p_new = check['expected_post_period']
            common = dict(P0=P0, E=E, planted_period=p_new, construction=check, counts=counts,
                          post_passes=round((max(edited) - E + 1) / p_new, 3) if edited else None,
                          pre_passes=round((E - min(edited)) / P0, 3) if edited else None,
                          prediction=pred)
            self._cell = (key, (edited, mnull, common))
        return self._cell[1]

    def prepare(self, p, edits):
        """A job dict, or a not_built record."""
        s, arm, rid = p['short'], p['arm'], p['run_id']
        cap, lab = self.caps[s], self.nulls[s]['lab']
        if arm in ('R1', 'R1b', 'R2'):
            du = Path(self.cfg['work'])/'salvage'/s/'data_units.npz'
            return dict(path=du, winfo=dict(ticks=len(self.units[s])), write=None,
                        corpus=cap['corpus_i1'] if arm != 'R2' else cap['corpus_i2'], hashseed=p['hashseed'],
                        truth=self.labels[s], E=None, subset=self.held[s]['L'], reproduction=True,
                        common=dict(expected_overlap=self.cfg['expected_overlap'].get(s),
                                    expected_holdout_groups=self.cfg['expected_holdout'].get(s)))
        setup = self.setups[s]
        P0 = setup['P0']
        null_units = self.nulls[s]['units']
        if arm == 'null':
            return dict(path=edits/f'{rid}.npz', write=null_units, corpus=cap['corpus_i1'], hashseed=0,
                        truth={c: lab[c] for c in {t // 3 for t in null_units}}, E=None, common=dict(P0=P0))
        E = setup['edit_points'][B.frac_tag(p['f'])]
        if arm == 'split_pre':
            pre = B.split_at(null_units, E)[0] if E is not None else {}
            if P0 is None or not pre:
                return dict(not_built=dict(p, status='not_built', P0=P0, E=E, reason='no label-derived period'
                                           if P0 is None else 'no ticks before the edit point'))
            return dict(path=edits/f'{rid}.npz', write=pre, corpus=cap['corpus_i1'], hashseed=0,
                        truth={c: lab[c] for c in {t // 3 for t in pre}}, E=None, common=dict(P0=P0, E=E))
        op, k = p['op'], p['k']
        if P0 is None or E is None or (op == 'del' and P0 - k < B.MIN_PERIOD_DISTANCE):
            return dict(not_built=dict(p, status='not_built', P0=P0, E=E,
                                       reason='no label-derived period' if P0 is None else 'P0 too short'))
        edited, mnull, common = self.cell(s, op, k, p['f'])
        cells = edited if arm in ('edit', 'split_edit') else mnull
        if arm in ('edit', 'mnull'):
            return dict(path=edits/f'{rid}.npz', write=cells, corpus=cap['corpus_i1'], hashseed=0,
                        truth={c: lab[c] for c in {t // 3 for t in cells}}, E=E, common=common)
        post = B.split_at(cells, E)[1]
        return dict(path=edits/f'{rid}.npz', write=post, corpus=cap['corpus_i1'], hashseed=0,
                    truth={c: lab[c] for c in {t // 3 for t in post}}, E=None, common=common)

    def execute(self, p, job, out_root=None, log_root=None):
        """Run one prepared job; returns its record (not yet appended)."""
        if 'not_built' in job:
            return job['not_built']
        s, rid = p['short'], p['run_id']
        winfo = B.write_units(job['path'], job['write']) if job.get('write') is not None else job['winfo']
        meta, report, out = run_tool_retry(self.cfg, self.R, rid, job['path'], job['corpus'], job['hashseed'],
                                           out_root, log_root)
        rec = dict(p, corpus=list(job['corpus']), input=input_info(self.cfg, job['path'], winfo), run=meta,
                   tool=B.tool_summary(report) if report else None, **job['common'])
        if report:
            rec['score'] = B.score_keys(out/'keys.npz', job['truth'], E=job['E'], suspect=self.suspects,
                                        subset=job.get('subset'))
            if job.get('reproduction'):
                rec['outside'] = B.compare_outside(out/'keys.npz', job['truth'], self.reference[s])
                rec['score_candidates'] = B.score_keys(out/'keys.npz', self.candidates[s], suspect=self.suspects,
                                                       subset=self.held[s]['candidates'])
            if job['common'].get('planted_period') is not None:
                rec['planted_control'] = B.planted_control(rec['tool'], job['common']['planted_period'])
        return rec


# ----------------------------------------------------------------------------------------------- setup and resume

def edit_setups(cfg, units, labels, suspects):
    """Step 5: P0, edit points and the mechanical prediction of every cell, per capture (before any tool run)."""
    setups, nulls = {}, {}
    for cap in cfg['captures']:
        s = cap['short']
        lab = {c: k for c, k in labels[s].items() if c not in suspects}
        null_units, _, null_plain, counts = B.build_cell(units[s], lab, 0, 0, None, 0)
        P0, hist = B.period_from_plaintext(null_plain)
        ticks = sorted(null_units)
        eps = {B.frac_tag(f): (B.edit_point(ticks, f) if ticks else None) for f in cfg['fractions']}
        plain_ticks = set(null_plain)
        preds = {}
        for f in cfg['fractions']:
            E = eps[B.frac_tag(f)]
            for op in cfg['ops']:
                for k in cfg['ks']:
                    cid = cell_id('C', s, op, k, f)
                    if P0 is None or E is None or (op == 'del' and P0 - k < B.MIN_PERIOD_DISTANCE):
                        preds[cid] = None
                        continue
                    preds[cid] = B.predict_cell(B.cell_ticks(units[s], set(lab), plain_ticks, E, P0, op, k),
                                                E, P0, op, k)
        setups[s] = normal(dict(labels_used=len(lab), suspects_excluded=sorted(set(labels[s]) & set(suspects)),
                                null=dict(counts), P0=P0, P0_histogram_top=hist,
                                tick_min=ticks[0] if ticks else None, tick_max=ticks[-1] if ticks else None,
                                edit_points=eps, predictions=preds))
        nulls[s] = dict(lab=lab, units=null_units, plain=plain_ticks)
    return setups, nulls


def record_valid(cfg, rec):
    """A record kept on resume: not built, failed reproducibly, or a run whose keys.npz and report.json are present
    and carry the record's content hash."""
    if rec.get('status') == 'not_built':
        return True, None
    run = rec.get('run')
    if not run:
        return False, 'no run block'
    if run.get('failed_reproducibly'):
        return True, None
    if not rec.get('score'):
        return False, 'no score'
    out = Path(cfg['results'])/'runs'/rec['run_id']
    if not ((out/'keys.npz').exists() and (out/'report.json').exists()):
        return False, 'tool output missing'
    try:
        counters, ks, _, content = B.load_keys_npz(out/'keys.npz')
        report = json.loads((out/'report.json').read_text(encoding='utf-8'))
    except (OSError, ValueError, KeyError) as exc:
        return False, f'tool output unreadable ({type(exc).__name__})'
    if not (B.keys_content_sha256(counters, ks) == content == rec['score']['content_sha256']
            == (report.get('output') or {}).get('content_sha256')):
        return False, 'content hash differs'
    return True, None


def input_identity(p, rec):
    """What a run read (protocol section 3.4): its data-unit file (path and array content) and its cell or arm input.
    R1, R1b and R2 of a capture share the arm input (the capture's salvaged data units); N and S-pre are each their
    own; E, M, SE and SM share their cell's."""
    group = p.get('cell') or (f"R-{p['short']}" if p['arm'] in ('R1', 'R1b', 'R2') else p['run_id'])
    inp = rec.get('input') or {}
    return dict(run_id=p['run_id'], group=group, path=inp.get('path'), content_sha256=inp.get('content_sha256'))


def same_input(a, b):
    """Two runs share an input when they share the cell or arm input, the data-unit file or its array content."""
    return (a['group'] == b['group'] or (a['path'] is not None and a['path'] == b['path'])
            or (a['content_sha256'] is not None and a['content_sha256'] == b['content_sha256']))


def next_streak(streak, p, rec, halted):
    """The failure streak after one more record (protocol section 3.4).  streak lists the counted runs' input
    identities; halted lists the inputs named by earlier environment halts.  A completed run ends the streak; a
    not-built record neither counts nor ends it.  A run that failed reproducibly is counted only when its input is
    distinct from every counted run's and from every halted input; otherwise it is recorded and the streak stays as it
    was, so a deterministic failure on one input never halts and a resume cannot halt again on the same input."""
    if rec.get('status') == 'not_built':
        return streak
    if not (rec.get('run') or {}).get('failed_reproducibly'):
        return []
    ident = input_identity(p, rec)
    if any(same_input(ident, x) for x in list(streak) + list(halted)):
        return streak
    return streak + [ident]


def halted_inputs(receipt):
    """The inputs named by earlier failure-streak halts (they never count again)."""
    return [x for h in receipt.get('halts') or [] if h.get('kind') == 'environment'
            for x in h.get('streak_inputs') or []]


def verify_records(cfg, planned):
    """Resume: the longest prefix of the plan whose records are valid, minus trailing failed runs."""
    path = Path(cfg['results'])/'b0_records.jsonl'
    lines = path.read_text(encoding='utf-8').split('\n') if path.exists() else []
    kept, dropped, stop = [], [], None
    for i, line in enumerate(lines):
        if not line.strip():
            continue
        if stop is not None:
            dropped.append(dict(line=i + 1, reason=f'after line {stop}'))
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            dropped.append(dict(line=i + 1, reason='unparsable (partial write)'))
            stop = i + 1
            continue
        j = len(kept)
        if j >= len(planned) or rec.get('run_id') != planned[j]['run_id']:
            dropped.append(dict(line=i + 1, run_id=rec.get('run_id'), reason='out of plan order'))
            stop = i + 1
            continue
        ok, why = record_valid(cfg, rec)
        if not ok:
            dropped.append(dict(line=i + 1, run_id=rec['run_id'], reason=why))
            stop = i + 1
            continue
        kept.append(rec)
    while kept and (kept[-1].get('run') or {}).get('failed_reproducibly'):
        dropped.append(dict(run_id=kept[-1]['run_id'], reason='trailing failed run: rerun after the interruption'))
        kept.pop()
    return kept, dropped


def resume_records(cfg, planned, runner, receipt, n):
    """Resume steps after the inputs, labels and setups have been verified: keep the valid records, delete partial
    run folders, repeat the last completed run as a determinism check, rewrite the records file."""
    results = Path(cfg['results'])
    kept, dropped = verify_records(cfg, planned)
    kept_ids = {r['run_id'] for r in kept}
    removed = []
    for p in planned:
        d = results/'runs'/p['run_id']
        if p['run_id'] not in kept_ids and d.exists():
            shutil.rmtree(d)
            removed.append(p['run_id'])
    rdir = results/'resume'/str(n)
    rdir.mkdir(parents=True, exist_ok=False)
    info = dict(index=n, kept=len(kept), dropped=dropped, removed_partial_run_folders=removed, determinism=None)
    last = next((r for r in reversed(kept) if r.get('score')), None)
    if last is not None:
        p = next(q for q in planned if q['run_id'] == last['run_id'])
        job = runner.prepare(p, Path(cfg['work'])/f'resume-{n}'/'edits')
        again = runner.execute(p, job, out_root=rdir/'runs', log_root=rdir/'logs')
        same = bool(again.get('score') and again['score']['content_sha256'] == last['score']['content_sha256']
                    and again['input']['content_sha256'] == last['input']['content_sha256'])
        info['determinism'] = dict(run_id=last['run_id'], identical=same,
                                   first=dict(keys=last['score']['content_sha256'],
                                              input=last['input']['content_sha256']),
                                   repeat=dict(keys=(again.get('score') or {}).get('content_sha256'),
                                               input=again['input']['content_sha256']))
    receipt['starts'][-1]['resume'] = info
    write_json(results/'b0_run.json', receipt)
    if info['determinism'] is not None and not info['determinism']['identical']:
        sys.exit(f'resume refused: the determinism check on {last["run_id"]} differs; no verdict, the user decides '
                 '(protocol section 3.5)')
    path = results/'b0_records.jsonl'
    if path.exists():
        shutil.copy2(path, rdir/'b0_records.before.jsonl')
    tmp = path.with_name(path.name + '.tmp')
    tmp.write_text(''.join(json.dumps(r, ensure_ascii=False, default=to_json) + '\n' for r in kept), encoding='utf-8')
    os.replace(tmp, path)
    return kept


# ----------------------------------------------------------------------------------------------- execute

def execute(cfg, receipt, resume=False, e1=None):
    """Steps 2-6.  cfg is registered_config() (after registered_preflight) or a synthetic configuration whose
    files all lie outside the repository (code checks)."""
    if cfg['registered'] and not (receipt.get('frozen_code_ok') and receipt.get('preflight', {}).get('frozen')
                                  and not receipt['preflight'].get('mismatches')):
        sys.exit('execute: a registered configuration needs a passed preflight receipt')
    guard_paths(cfg)
    results, work = Path(cfg['results']), Path(cfg['work'])
    planned = plan(cfg)

    def save_receipt():
        write_json(results/'b0_run.json', receipt)

    start = dict(at=now(), mode='resume' if resume else 'fresh', pid=os.getpid(), python=platform.python_version(),
                 numpy=np.__version__, git_head=receipt.get('git_head'), preflight=receipt.get('preflight'),
                 frozen_code_ok=receipt.get('frozen_code_ok'),
                 e1=e1 or dict(checked=None, method=None, e1_pids=None, e1_receipt=None, e1_receipt_exists=None,
                               allow_beside_e1=False, ran_beside_e1=False))
    if not resume:
        for p in (results/'b0_records.jsonl', results/'b0_run.json', results/'b0_plan.json', results/'runs', work):
            if p.exists():
                sys.exit(f'{p} exists; resume with --resume, or move the earlier attempt away first '
                         '(a registered run never overwrites)')
        results.mkdir(parents=True, exist_ok=True)
        work.mkdir(parents=True)
        write_json(results/'b0_plan.json', dict(created=now(), runs=planned))
        receipt.update(started=now(), python=platform.python_version(), numpy=np.__version__,
                       platform=platform.platform(), salvage={}, labels={}, inputs={}, edit_setup={}, halts=[],
                       starts=[start])
        save_receipt()                  # every start is logged, even one that stops at an input check
    else:
        if not ((results/'b0_run.json').exists() and (results/'b0_plan.json').exists()):
            sys.exit('resume refused: no earlier start to resume (results/b0_run.json or b0_plan.json missing)')
        prior = json.loads((results/'b0_run.json').read_text(encoding='utf-8'))
        if any(h.get('kind') == 'sealed_window' for h in prior.get('halts', [])):
            sys.exit('resume refused: HALT_SEALED_WINDOW is final (protocol section 5.1)')
        if json.loads((results/'b0_plan.json').read_text(encoding='utf-8'))['runs'] != normal(planned):
            sys.exit('resume refused: the plan differs from the first start')
        if cfg['registered'] and (prior.get('preflight') or {}).get('manifest_sha256') != \
                (receipt.get('preflight') or {}).get('manifest_sha256'):
            sys.exit('resume refused: MANIFEST.sha256 differs from the first start')
        if len(prior.get('labels', {})) != len(cfg['captures']):
            sys.exit('resume refused: the first start stopped before its labels and edit setup were recorded; '
                     'move results/ and work/ aside and start afresh (nothing was run)')
        start['resume_index'] = len(prior['starts'])
        prior['starts'].append(start)
        prior.setdefault('halts', [])
        receipt = prior
        save_receipt()                  # the resume is logged before anything else is read
        work.mkdir(parents=True, exist_ok=True)
    R = tool_module(cfg['root'])
    t_start = time.time()

    # step 2: inputs ---------------------------------------------------------------------------------------
    entries = dev_entries(cfg)
    dropped = {}
    for cap in cfg['captures']:
        if cap['id'] not in entries:
            sys.exit(f'{cap["id"]} is not a DEV capture in split.json')
        rows, dropped[cap['short']] = check_capture_inputs(cfg, cap, entries[cap['id']])
        if not resume:
            receipt['inputs'][cap['short']] = dict(dumps=rows)
        elif normal(rows) != receipt['inputs'][cap['short']]['dumps']:
            sys.exit(f'resume refused: {cap["id"]} inputs differ from the first start')
    static = check_static_inputs(cfg, R)
    if not resume:
        receipt['inputs']['static'] = static
    suspects = B.suspects_from_receipt(path_of(cfg, cfg['suspect_receipt'][0]))
    receipt['suspects'] = sorted(suspects)

    # steps 3-4: salvage, benchmark groups, labels ----------------------------------------------------------
    units, labels, reference, candidates, held = {}, {}, {}, {}, {}
    for cap in cfg['captures']:
        s = cap['short']
        du, packets = salvage(cfg, cap, receipt, resume)
        try:
            _, u, conflicts = R.load_data_units([du])
        except PermissionError as exc:
            sys.exit(f'{cap["id"]}: {exc}')
        groups = B.benchmark_groups(packets)
        if len(groups) != cap['groups']:
            sys.exit(f'{cap["id"]}: salvage gives {len(groups)} benchmark groups, split.json registers '
                     f'{cap["groups"]}; labels not read')
        kp, ksha, kcontent = cap['keys']
        try:
            L, ref, info = B.load_labels(path_of(cfg, kp), ksha, kcontent, dropped[s], groups)
        except B.SealedWindowHalt as h:
            receipt.setdefault('halts', []).append(dict(kind='sealed_window', at=now(), capture=cap['id'],
                                                        key_file=kp, rows_in_window=h.rows, message=str(h)))
            save_receipt()
            sys.exit(f'HALT_SEALED_WINDOW: {h} B0 stops here with no verdict (protocol section 5.1).')
        info['path'] = kp
        if (info['candidates'], info['labels'], info['dropped_applied']) != (
                cap['candidates'], cap['labelled'], cap['candidates'] - cap['labelled']):
            sys.exit(f'{cap["id"]}: {info["candidates"]} candidates / {info["labels"]} labels / '
                     f'{info["dropped_applied"]} dropped differ from the registered {cap["candidates"]} / '
                     f'{cap["labelled"]} / {cap["candidates"] - cap["labelled"]}')
        du_groups = {t // 3 for t in u}
        cand = dict(L)
        cand.update({c: r['key'] for c, r in ref.items() if r['full']})
        held[s] = dict(L=B.holdout_half(L, du_groups), candidates=B.holdout_half(cand, du_groups))
        info.update(labels_sha256=B.labels_sha256(L), candidates_sha256=B.labels_sha256(cand),
                    held_out_half_L=len(held[s]['L']), held_out_half_candidates=len(held[s]['candidates']))
        if resume:
            if receipt['labels'][s].get('labels_sha256') != info['labels_sha256']:
                sys.exit(f'resume refused: {cap["id"]} labels differ from the first start')
        else:
            receipt['labels'][s] = info
            receipt['salvage'][s].update(
                ticks=len(u), du_groups=len(du_groups), benchmark_groups=len(groups), du_conflicts=len(conflicts),
                counter_min=min(du_groups), counter_max=max(du_groups),
                labels_with_du=len(set(L) & du_groups),
                labels_ge2_phases=sum(1 for c in L if sum((3 * c + p) in u for p in range(3)) >= 2))
        units[s], labels[s], reference[s], candidates[s] = u, L, ref, cand
    save_receipt()

    # step 5: edit setup and the registered predictions, before any tool run --------------------------------
    setups, nulls = edit_setups(cfg, units, labels, suspects)
    if resume and receipt.get('edit_setup'):
        if setups != receipt['edit_setup']:
            sys.exit('resume refused: P0, edit points or predictions differ from the first start')
    else:                       # a first start that stopped before this point ran no tool
        receipt['edit_setup'] = setups
        receipt['predictions_recorded'] = now()
    save_receipt()

    runner = Runner(cfg, R, units, labels, reference, candidates, held, suspects, setups, nulls)
    by_id = {p['run_id']: p for p in planned}
    halted = halted_inputs(receipt)     # inputs of earlier failure-streak halts never count again (section 3.4)
    streak = []                         # the counted runs of the current failure streak (pairwise distinct inputs)
    done = set()
    if resume:
        kept = resume_records(cfg, planned, runner, receipt, receipt['starts'][-1]['resume_index'])
        done = {r['run_id'] for r in kept}
        for r in kept:                  # the streak as it stood after the kept records
            streak = next_streak(streak, by_id[r['run_id']], r, halted)

    # step 6: the planned runs, in plan order --------------------------------------------------------------
    edits = work/'edits'
    for p in planned:
        rid = p['run_id']
        if rid in done:
            continue
        free = shutil.disk_usage(results).free
        if free < B.MIN_FREE_BYTES:
            receipt['halts'].append(dict(kind='environment', at=now(), reason=f'free disk {free} bytes', next=rid))
            save_receipt()
            sys.exit(f'environment halt before {rid}: only {free} bytes free; fix it and resume with --resume')
        job = runner.prepare(p, edits)
        rec = runner.execute(p, job)
        append(cfg, rec)
        if 'run' in rec:
            log_line(rid, rec['run'], rec, f" held-out half {len(held[p['short']]['L'])}"
                     if p['arm'] in ('R1', 'R1b', 'R2') else '')
        else:
            print(f'[{now()}] {rid}: not built ({rec.get("reason")})', flush=True)
        streak = next_streak(streak, p, rec, halted)
        if len(streak) >= B.MAX_FAILED_STREAK:
            ids = [x['run_id'] for x in streak]
            receipt['halts'].append(dict(kind='environment', at=now(),
                                         reason='failed reproducibly on distinct inputs in a row',
                                         failed_streak=ids, streak_inputs=streak, last=rid))
            save_receipt()
            sys.exit(f'environment halt: {len(streak)} runs in a row failed twice on distinct inputs ({ids}); look '
                     'for the cause, note it in addenda.md and resume with --resume (protocol sections 3.4-3.5). '
                     'A resume reruns them; if they fail again they stay failed reproducibly and cannot halt again.')
    receipt['starts'][-1]['seconds'] = round(time.time() - t_start, 1)
    receipt['finished'] = now()
    save_receipt()
    return receipt


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument('--registered', action='store_true',
                      help='the registered B0 run (refused while E1 runs, and unless protocol.md and MANIFEST.sha256 '
                           'are committed, unmodified and every pinned hash matches)')
    mode.add_argument('--plan', action='store_true',
                      help='print the planned runs and check the frozen scripts and split.json only; reads no '
                           'capture, key or corpus file')
    ap.add_argument('--resume', action='store_true',
                    help='with --registered: continue an interrupted registered run (protocol section 3.5)')
    ap.add_argument('--allow-beside-e1', action='store_true',
                    help='start although E1 has not finished (an e1_adapter.py process is running, or E1\'s '
                         'completion receipt is absent): a departure that needs the owner\'s explicit OK; recorded in '
                         'results/b0_run.json and listed by the summarizer')
    a = ap.parse_args(argv)
    if a.resume and not a.registered:
        sys.exit('--resume needs --registered')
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
                              first_runs=[r['run_id'] for r in runs[:8]],
                              tool_flags=list(B.TOOL_FLAGS), salvage_flags=list(B.SALVAGE_FLAGS),
                              corpus={c['short']: dict(I1=c['corpus_i1'], I2=c['corpus_i2'])
                                      for c in cfg['captures']}), indent=1))
        return 0
    e1 = check_e1(a.allow_beside_e1)
    receipt = registered_preflight(cfg)
    execute(cfg, receipt, resume=a.resume, e1=e1)
    print('done; now run: python3 examples/dec01/b0-carousel/scripts/summarize_b0.py')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
