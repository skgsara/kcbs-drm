#!/usr/bin/env python3
"""Driver for the one sealed TEST (T1) run under protocol amendment 1.

Governing text: examples/nov28/blind-mask-benchmark/amendment-1.md (its machine-read
``sealed-run-constants`` block must equal DEFAULT_CONSTANTS below except evaluator.sha256).

Modes
  --dry-run                 print the real-run plan and every hash check; sealed files are never
                            opened, listed or stat-ed (their checks are listed as deferred)
  --self-test               the whole pipeline end to end on a small live.T1 slice (default 10
                            labelled groups, rule-prior + ModePrior), with sandbox stand-ins for the
                            protected paths; no sealed or label path is touched
  --run                     the sealed run; needs --amendment-sha256 H and --confirm-sealed-run
  --resume RUN_DIR          continue a killed run under the same plan hash
  --restore-permissions RUN_DIR   undo protected-path modes from a run's journal
  --calibrate-audit-dev     the audited-label carousel-repeat check on the two DEV captures
  --threshold-bound         item-4 thresholds refitted on DEV with and without the audited DEV label
  --internal-modeprior      (started by the driver) ModePrior predictions from the inputs alone

Phases of a run (each logged to RUN_DIR/ledger.jsonl and work/sealed-test/runs.jsonl)
  1. preflight hash checks (amendment committed blob, driver, registration item 1, freezes,
     thresholds, patched evaluator + method-facing identity with the registered evaluator,
     TEST inputs/truth against split.json)
  2. acoustic subsample drawn from the inputs, run plan written and hashed before any method run
  3. protected paths made unreadable (journal first), canary check, method jobs run as children
     without CAP_DAC_OVERRIDE / CAP_DAC_READ_SEARCH, permissions restored in ``finally``
  4. acoustic chunks merged, ModePrior / uniform / derangement files written, every prediction
     file hashed
  5. truth opened once (bytes read, hashed, parsed); patched evaluator per prediction file with the
     registered item-4 thresholds; per-item recomputation asserted equal to the frozen blocks;
     rows, bootstrap, audited-label readout, decision lines; report.json
"""
import argparse
import builtins
import ctypes
import datetime as dt
import hashlib
import importlib.util
import inspect
import io
import json
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
from collections import Counter, defaultdict
from contextlib import contextmanager, redirect_stdout
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
DRIVER_REL = 'scripts/run_sealed_test.py'
AMENDMENT_REL = 'examples/nov28/blind-mask-benchmark/amendment-1.md'
PANEL_REL = 'examples/nov28/blind-mask-benchmark/method-panel'
FREEZE_FILES = {m: f'{PANEL_REL}/{m}.freeze.json' for m in ('rule-prior', 'params', 'learned-disc', 'acoustic')}
LIVE = {'inputs': ('work/catchup/next/C/live.T1.inputs.npz',
                   '7310a3fde315c2a33990278b2253d34283311d7464a51b03280c56d7f33c035c'),
        'truth': ('work/catchup/next/C/live.T1.truth.npz',
                  '3f7351e4cf2a5307b5f9b61760e5f32b10bee250222ae47bd474ac0e757cb40b')}
RUNS_INDEX_REL = 'work/sealed-test/runs.jsonl'
FORMAT = 'kcbs-sealed-run/1'
TARGETS = ('0.98', '0.995')
UNITS = ('bytes', 'bits')
CONSTANTS_RE = re.compile(r'```json sealed-run-constants\n(.*?)\n```', re.S)
PLACEHOLDER_RE = re.compile(r'\b[A-Z][A-Z0-9_]*_TBD\b')
HEX64 = re.compile(r'^[0-9a-f]{64}$')
SEALED_TASK_RE = re.compile(r'(^|/)work/benchmark/tasks/(test|syn-test|transfer)\.')
PR_CAPBSET_DROP = 24
CAP_DAC_OVERRIDE, CAP_DAC_READ_SEARCH = 1, 2
API_FUNCS = ('ModePrior', 'default_prior_files', 'normalise_logp', 'load_npz', 'file_record', 'sha256_file')
API_CONSTS = ('PREDICTION_FORMAT', 'KEYED', 'BITS', 'PRIOR_ALPHA', 'MASK_BYTES')
POLL_SECONDS = 2.0

DEFAULT_CONSTANTS = {
    'format': 'kcbs-sealed-run-constants/1',
    'amendment': 1,
    'split': 'test',
    'task': 'T1',
    'inputs': 'work/benchmark/tasks/test.T1.inputs.npz',
    'truth': 'work/benchmark/tasks/test.T1.truth.npz',
    'evaluator': {'path': 'scripts/eval_mask_predictions.py', 'sha256': 'EVALUATOR_SHA256_TBD',
                  'registered_sha256': '2ed97232f2a8e3cadb7ff0c32de380a24ea732c039ce20a5bfb0bc0e2af955cb'},
    'registration': {'path': f'{PANEL_REL}/registration/registration.json',
                     'sha256': 'a17a823a4f8baf507e832090c64767d1a1e1819828844ac4dd2b96b141c7cb13'},
    'split_json': {'path': 'examples/nov28/blind-mask-benchmark/split.json',
                   'sha256': 'b9708ca4c58bce9f4dddad8ce7d3311bfde53731808b186f25e68d7634bfebeb'},
    'thresholds': {'path': 'work/catchup/next/B/thresholds.json',
                   'sha256': '2a19cf5800dddc730c4bfaa17e38b76c2692e49c6cd36d2eecefbc862347cdaf',
                   'block': 'primary', 'inf_code': 2.0},
    'methods': ['rule-prior', 'params', 'learned-disc', 'acoustic'],
    'byte_claim_methods': ['params', 'learned-disc'],
    'acoustic_subsample': {'seed': 20261130, 'per_capture': 100, 'chunk_size': 25, 'wrong_key_chunks': 4},
    'bootstrap': {'seed': 20261128, 'resamples': 2000},
    'derangement_seed': 20261128,
    'deadline_hours': 30,
    'workers': 2,
    'decoder_jobs': 2,
    'decision': {'params_top1_holds': 0.45, 'params_top1_retracted_below': 0.40, 'bits_precision': 0.99,
                 'bytes_precision': 0.97, 'bytes_min_calls': 30, 'leakage_top1': 0.05, 'precision_target': '0.995'},
    'mode_stratum': {'high_nibble': 5, 'min_share': 0.5, 'role': 1},
    'audit': {'periods': {'nov25-2242-3205-hl5ntr': 700, 'nov26-0500-3205-hl5ntr': 700,
                          'nov26-0642-merged': 700, 'nov26-1008-merged': 878},
              'dev_periods': {'nov25-0448+0457-3205-hik': 969, 'nov25-1246-6140-merged': 700},
              'min_separation': 20, 'min_differing_units': 2, 'lags': [1, 2, 3]},
    'protected': {'dirs_000': ['contrib/kcbsdrm/keys', 'contrib/kcbsdrm/reference', 'work/benchmark/salvage',
                               'work/benchmark/diagnostics', 'dumps', 'work/acquire/label-M'],
                  'optional_dirs_000': ['work/quarantine', 'work/acquire/quarantine', 'work/catchup/quarantine',
                                        'work/carousel-port/quarantine'],
                  'dirs_search_only': ['work/benchmark/tasks', 'work/benchmark/real']},
}

# Stage S runner.sh / run_plan.json command lines, recorded in the plan next to the freeze text.
STAGE_S_COMMANDS = {
    'rule-prior': 'python3 scripts/mask_method_rule_prior.py --inputs LIVE --out S/rule-prior/live.T1.pred.npz',
    'params': 'python3 scripts/mask_method_params.py --inputs LIVE --jobs 2 --out S/params/live.T1.pred.npz '
              '--features S/params/live.T1.feat.npz',
    'learned-disc': 'python3 scripts/mask_method_learned_disc.py --inputs LIVE --jobs 2 --model '
                    'work/methods/learned-disc/model.npz --features S/learned-disc/live.T1.feat.npz '
                    '--out S/learned-disc/live.T1.pred.npz',
    'acoustic': 'python3 scripts/mask_method_acoustic.py --inputs LIVE --jobs 2 --exclude '
                'S/chunks/chunkNN.exclude.txt --out S/acoustic/live.T1.chunkNN.pred.npz',
}


class Refused(SystemExit):
    """The driver refuses to continue (exit status 3)."""

    def __init__(self, reasons):
        self.reasons = list(reasons) if isinstance(reasons, (list, tuple)) else [reasons]
        super().__init__(3)


# --------------------------------------------------------------------------- small helpers

def now():
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def write_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.tmp')
    tmp.write_text(json.dumps(obj, indent=1, default=_json_default) + '\n', encoding='utf-8')
    os.replace(tmp, path)
    return path


def _json_default(x):
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating,)):
        return float(x)
    if isinstance(x, np.ndarray):
        return x.tolist()
    if isinstance(x, Path):
        return str(x)
    raise TypeError(type(x))


def rel_or_abs(path, root):
    """Path relative to root when inside it, else absolute. Never resolves symlinks (no stat of the path)."""
    a = os.path.abspath(os.fspath(path))
    r = os.path.relpath(a, os.path.abspath(os.fspath(root)))
    return a if r == '..' or r.startswith('..' + os.sep) else r


def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod          # inspect.getsource of a class looks its module up here
    spec.loader.exec_module(mod)
    return mod


def git(repo, *args, binary=False):
    r = subprocess.run(['git', '-C', str(repo), *args], capture_output=True)
    if r.returncode:
        return None
    return r.stdout if binary else r.stdout.decode('utf-8', 'replace').strip()


class Logger:
    """Append-only ledger (JSON lines) plus a human log, both inside the run directory."""

    def __init__(self, run_dir, echo=True):
        self.run_dir = Path(run_dir)
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.ledger = self.run_dir/'ledger.jsonl'
        self.text = self.run_dir/'driver.log'
        self.echo = echo

    def event(self, event, **fields):
        rec = dict(t=now(), event=event, **fields)
        with open(self.ledger, 'a', encoding='utf-8') as f:
            f.write(json.dumps(rec, default=_json_default) + '\n')
        self.say(f'{event} ' + ' '.join(f'{k}={v}' for k, v in fields.items() if k in
                                         ('job', 'rc', 'status', 'path', 'seconds', 'mode', 'sha256', 'reason')))
        return rec

    def say(self, msg):
        line = f'{now()} {msg}'
        with open(self.text, 'a', encoding='utf-8') as f:
            f.write(line + '\n')
        if self.echo:
            print(line, flush=True)

    def records(self):
        if not self.ledger.exists():
            return []
        return [json.loads(x) for x in self.ledger.read_text(encoding='utf-8').splitlines() if x.strip()]


def log_run_index(root, rec):
    path = Path(root)/RUNS_INDEX_REL
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'a', encoding='utf-8') as f:
        f.write(json.dumps(dict(t=now(), **rec), default=_json_default) + '\n')


# --------------------------------------------------------------------------- sealed-path guard

def sealed_patterns(split):
    """Repository-relative paths and prefixes a dry run or self-test must never touch: every sealed task
    file and every TEST/transfer label source named in split.json."""
    exact, prefixes = set(), set()
    for name, rec in split.get('task_files', {}).items():
        if name.split('.')[0] in ('test', 'syn-test', 'transfer'):
            for part in ('inputs', 'truth'):
                exact.add(rec[part]['path'])
    for s in ('test', 'transfer'):
        for cap in split['splits'][s]['captures']:
            exact.add(cap['output']['path'])
            if cap.get('keys'):
                exact.add(cap['keys']['path'])
            for src in cap.get('inputs', []):
                exact.add(src['path'])
            prefixes.add(f"work/benchmark/salvage/{cap['id']}")
    exact.add(split['receipts']['real']['path'])
    return exact, prefixes


@contextmanager
def sealed_guard(root, split, extra_allowed=()):
    """Raise on any in-process open/stat/list/chmod of a sealed path (dry run and self-test only)."""
    exact, prefixes = sealed_patterns(split)
    root = Path(root).resolve()
    allowed = {str(Path(p).resolve()) for p in extra_allowed}

    def check(p):
        if isinstance(p, int) or p is None:
            return
        try:
            s = os.fspath(p)
        except TypeError:
            return
        if isinstance(s, bytes):
            s = s.decode('utf-8', 'replace')
        a = os.path.abspath(s)
        if a in allowed:
            return
        try:
            r = os.path.relpath(a, root)
        except ValueError:
            return
        r = r.replace(os.sep, '/')
        if r in exact or SEALED_TASK_RE.search(r) or any(r == q or r.startswith(q + '/') for q in prefixes):
            raise PermissionError(f'sealed-guard: refusing to touch sealed path {r}')

    saved = dict(open=builtins.open, io_open=io.open, os_open=os.open, stat=os.stat, lstat=os.lstat,
                 chmod=os.chmod, listdir=os.listdir, scandir=os.scandir)

    def wrap(fn):
        def inner(p, *a, **k):
            check(p)
            return fn(p, *a, **k)
        return inner

    builtins.open = wrap(saved['open'])
    io.open = wrap(saved['io_open'])
    os.open = wrap(saved['os_open'])
    os.stat = wrap(saved['stat'])
    os.lstat = wrap(saved['lstat'])
    os.chmod = wrap(saved['chmod'])
    os.listdir = wrap(saved['listdir'])
    os.scandir = wrap(saved['scandir'])
    try:
        yield
    finally:
        builtins.open, io.open, os.open = saved['open'], saved['io_open'], saved['os_open']
        os.stat, os.lstat, os.chmod = saved['stat'], saved['lstat'], saved['chmod']
        os.listdir, os.scandir = saved['listdir'], saved['scandir']


# --------------------------------------------------------------------------- constants and amendment

def parse_constants(text):
    m = CONSTANTS_RE.search(text)
    if not m:
        raise ValueError('no ```json sealed-run-constants block in the amendment')
    return json.loads(m.group(1))


def constants_differences(found, expected=DEFAULT_CONSTANTS, allowed=(('evaluator', 'sha256'),)):
    """Paths where `found` differs from `expected`, other than the allowed ones."""
    out = []

    def walk(a, b, path):
        if isinstance(a, dict) and isinstance(b, dict):
            for k in sorted(set(a) | set(b)):
                walk(a.get(k, '<missing>'), b.get(k, '<missing>'), path + (k,))
        elif a != b and path not in allowed:
            out.append(('.'.join(path), a, b))
    walk(found, expected, ())
    return out


def amendment_status(repo, expected_sha=None, rel=AMENDMENT_REL):
    path = Path(repo)/rel
    st = dict(path=rel, exists=path.exists())
    problems = []
    if not st['exists']:
        return dict(st, ok=False, problems=['amendment file missing'])
    working = path.read_bytes()
    committed = git(repo, 'show', f'HEAD:{rel}', binary=True)
    st.update(working_sha256=sha256_bytes(working), committed_sha256=None if committed is None else sha256_bytes(committed),
              commit=git(repo, 'log', '-1', '--format=%H', '--', rel) or None,
              placeholders=sorted(set(PLACEHOLDER_RE.findall(working.decode('utf-8', 'replace')))))
    if committed is None:
        problems.append('amendment is not committed')
    elif committed != working:
        problems.append('amendment working copy differs from the committed blob')
    if st['placeholders']:
        problems.append(f"amendment still contains placeholders {st['placeholders']}")
    if expected_sha is None:
        problems.append('--amendment-sha256 not given')
    elif st['committed_sha256'] != expected_sha:
        problems.append(f"--amendment-sha256 {expected_sha} != committed blob {st['committed_sha256']}")
    st.update(ok=not problems, problems=problems, text=working.decode('utf-8'))
    return st


def driver_status(repo):
    path = Path(repo)/DRIVER_REL
    working = path.read_bytes()
    committed = git(repo, 'show', f'HEAD:{DRIVER_REL}', binary=True)
    problems = []
    if committed is None:
        problems.append('driver is not committed')
    elif committed != working:
        problems.append('driver working copy differs from the committed blob')
    return dict(path=DRIVER_REL, working_sha256=sha256_bytes(working),
                committed_sha256=None if committed is None else sha256_bytes(committed),
                ok=not problems, problems=problems)


def find_blob(repo, rel, sha):
    """Bytes of the historical version of `rel` whose SHA-256 is `sha` (searched through git history)."""
    revs = git(repo, 'rev-list', '--all', '--', rel)
    for rev in (revs or '').split():
        data = git(repo, 'show', f'{rev}:{rel}', binary=True)
        if data is not None and sha256_bytes(data) == sha:
            return data, rev
    return None, None


def evaluator_api_identity(frozen_path, patched_path):
    """Compare the method-facing part of two evaluator modules (amendment section 12)."""
    a = load_module(frozen_path, '_frozen_eval_mask_predictions')
    b = load_module(patched_path, '_patched_eval_mask_predictions')
    diffs = []
    for name in API_FUNCS:
        sa = inspect.getsource(getattr(a, name)) if hasattr(a, name) else None
        sb = inspect.getsource(getattr(b, name)) if hasattr(b, name) else None
        if sa != sb:
            diffs.append(name)
    for name in API_CONSTS:
        va, vb = getattr(a, name, None), getattr(b, name, None)
        same = (np.array_equal(va, vb) if isinstance(va, np.ndarray) or isinstance(vb, np.ndarray) else va == vb)
        if not same:
            diffs.append(name)
    ra = Path(a.SPLIT_JSON).relative_to(Path(a.ROOT)) if hasattr(a, 'SPLIT_JSON') else None
    rb = Path(b.SPLIT_JSON).relative_to(Path(b.ROOT)) if hasattr(b, 'SPLIT_JSON') else None
    if ra != rb:
        diffs.append('SPLIT_JSON')
    return dict(identical=not diffs, differences=diffs, compared=list(API_FUNCS) + list(API_CONSTS) + ['SPLIT_JSON'])


# --------------------------------------------------------------------------- hash manifest

def load_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def freeze_script(freeze):
    s = freeze['script']
    return (s['path'], s['sha256']) if isinstance(s, dict) else (s, freeze['script_sha256'])


def build_manifest(root, constants, registration, split, freezes):
    """Every file whose SHA-256 must match before a method starts (amendment section 12)."""
    rows = []

    def add(path, sha, source, sealed=False, required=True):
        rows.append(dict(path=path, sha256=sha, source=source, sealed=sealed, required=required))

    c = constants
    add(c['registration']['path'], c['registration']['sha256'], 'amendment: stage-0 registration')
    add(c['split_json']['path'], c['split_json']['sha256'], 'amendment: split.json')
    add(c['thresholds']['path'], c['thresholds']['sha256'], 'amendment: item-4 thresholds')
    h = registration['item1_input_hashes']
    for r in h['registrations']:
        name = Path(r['path']).name
        if name in ('split.json', 'protocol.md') or name.endswith('.freeze.json'):
            add(r['path'], r['sha256'], 'registration.registrations')
    for group in ('method_scripts', 'evaluator_decoders_and_imports'):
        for r in h[group]:
            if r['path'] == c['evaluator']['path']:
                add(r['path'], c['evaluator']['sha256'], 'amendment: patched evaluator (replaces registered)')
            else:
                add(r['path'], r['sha256'], f'registration.{group}')
    for m, lst in h['method_models_and_runs'].items():
        for r in lst:
            add(r['path'], r['sha256'], f'registration.method_models_and_runs.{m}')
    for r in h['dev_task_files']:
        if not SEALED_TASK_RE.search(r['path']):
            add(r['path'], r['sha256'], 'registration.dev_task_files')
    for r in h['dev_label_files']:
        add(r['path'], r['sha256'], 'registration.dev_label_files')
    for m, fz in freezes.items():
        p, s = freeze_script(fz)
        add(p, s, f'{m}.freeze.json script')
    t1 = split['task_files'][f"{c['split']}.{c['task']}"]
    add(t1['inputs']['path'], t1['inputs']['sha256'], 'split.json task_files (TEST inputs)', sealed=True)
    add(t1['truth']['path'], t1['truth']['sha256'], 'split.json task_files (TEST truth)', sealed=True)
    # consistency: one expected hash per path
    seen, conflicts = {}, []
    for r in rows:
        if r['path'] in seen and seen[r['path']] != r['sha256']:
            conflicts.append(r['path'])
        seen.setdefault(r['path'], r['sha256'])
    return rows, conflicts


def verify_manifest(root, rows, open_sealed):
    out = []
    cache = {}
    for r in rows:
        rec = dict(r)
        p = Path(root)/r['path']
        if r['sealed'] and not open_sealed:
            rec['status'] = 'deferred to the real run'
        elif not HEX64.match(str(r['sha256'])):
            rec['status'] = 'placeholder'
        elif not p.exists():
            rec['status'] = 'missing'
        else:
            if r['path'] not in cache:
                cache[r['path']] = sha256_file(p)
            rec['actual'] = cache[r['path']]
            rec['status'] = 'ok' if rec['actual'] == r['sha256'] else 'mismatch'
        out.append(rec)
    return out


# --------------------------------------------------------------------------- jobs and plan

def method_flags(script_path):
    text = Path(script_path).read_text(encoding='utf-8')
    return set(re.findall(r"add_argument\(\s*'(--[a-z0-9-]+)'", text))


def target_groups(inputs):
    """Group ids with at least one target cell, in file order."""
    rows = np.flatnonzero(inputs['target'].any(axis=1))
    return [str(g) for g in inputs['group_id'][rows]]


def draw_acoustic_subsample(group_id, capture, target, seed, per_capture, chunk_size):
    """Amendment section 6: one default_rng(seed); captures sorted; per capture choose per_capture target rows
    (file order, sorted); then a permutation of the chosen groups fixes the chunk order."""
    group_id, capture = np.asarray(group_id).astype(str), np.asarray(capture).astype(str)
    lab = np.asarray(target).any(axis=1)
    rng = np.random.default_rng(seed)
    chosen, per = [], {}
    for cap in sorted(set(capture[lab].tolist())):
        rows = np.flatnonzero(lab & (capture == cap))
        k = min(per_capture, len(rows))
        pick = np.sort(rng.choice(len(rows), size=k, replace=False))
        chosen += [str(group_id[r]) for r in rows[pick]]
        per[cap] = dict(target_groups=int(len(rows)), drawn=int(k))
    order = rng.permutation(len(chosen))
    ordered = [chosen[i] for i in order]
    chunks = [ordered[i:i + chunk_size] for i in range(0, len(ordered), chunk_size)]
    return dict(seed=seed, per_capture=per, groups=chosen, chunk_order=ordered, chunks=chunks)


def build_jobs(c, root, inputs_arg, run_dir, sub, methods, driver_path, evaluator_arg, all_targets):
    """The method jobs in start order (amendment section 6), each with a fixed argv."""
    run_dir = Path(run_dir)

    def p(*parts):
        return rel_or_abs(run_dir.joinpath(*parts), root)
    dj = str(c['decoder_jobs'])
    jobs = []

    def job(name, method, kind, argv, out, expect, chunk=None, internal=False):
        jobs.append(dict(name=name, method=method, kind=kind, argv=argv, out=out, expect=expect, chunk=chunk,
                         internal=internal, dir=str(Path(out).parent)))
    ld_model = 'work/methods/learned-disc/model.npz'
    if 'rule-prior' in methods:
        job('rule-prior:main', 'rule-prior', 'main',
            ['python3', 'scripts/mask_method_rule_prior.py', '--inputs', inputs_arg, '--out',
             p('jobs', 'rule-prior-main', 'pred.npz')], 'jobs/rule-prior-main/pred.npz', 'all')
        job('rule-prior:wrong-group', 'rule-prior', 'control',
            ['python3', 'scripts/mask_method_rule_prior.py', '--inputs', inputs_arg, '--control', 'wrong-group',
             '--out', p('jobs', 'rule-prior-wrong-group', 'pred.npz')], 'jobs/rule-prior-wrong-group/pred.npz', 'all')
    job('modeprior', 'ModePrior', 'baseline',
        ['python3', str(driver_path), '--internal-modeprior', '--inputs', inputs_arg, '--evaluator', evaluator_arg,
         '--out', p('jobs', 'modeprior', 'pred.npz')], 'jobs/modeprior/pred.npz', 'all', internal=True)
    if 'params' in methods:
        job('params:main', 'params', 'main',
            ['python3', 'scripts/mask_method_params.py', '--inputs', inputs_arg, '--jobs', dj, '--out',
             p('jobs', 'params-main', 'pred.npz'), '--features', p('jobs', 'params-main', 'feat.npz')],
            'jobs/params-main/pred.npz', 'all')
    if 'learned-disc' in methods:
        job('learned-disc:main', 'learned-disc', 'main',
            ['python3', 'scripts/mask_method_learned_disc.py', '--inputs', inputs_arg, '--jobs', dj, '--model', ld_model,
             '--features', p('jobs', 'learned-disc-main', 'feat.npz'), '--out', p('jobs', 'learned-disc-main', 'pred.npz')],
            'jobs/learned-disc-main/pred.npz', 'all')
    if 'acoustic' in methods:
        for i, chunk in enumerate(sub['chunks'], start=1):
            d = f'acoustic-main-{i:02d}'
            job(f'acoustic:main:{i:02d}', 'acoustic', 'main',
                ['python3', 'scripts/mask_method_acoustic.py', '--inputs', inputs_arg, '--jobs', dj, '--exclude',
                 p('chunks', f'chunk{i:02d}.exclude.txt'), '--out', p('jobs', d, 'pred.npz')],
                f'jobs/{d}/pred.npz', chunk, chunk=i)
    if 'params' in methods:
        job('params:wrong-group', 'params', 'control',
            ['python3', 'scripts/mask_method_params.py', '--inputs', inputs_arg, '--jobs', dj, '--control', 'wrong-group',
             '--out', p('jobs', 'params-wrong-group', 'pred.npz')], 'jobs/params-wrong-group/pred.npz', 'all')
    if 'learned-disc' in methods:
        job('learned-disc:wrong-group', 'learned-disc', 'control',
            ['python3', 'scripts/mask_method_learned_disc.py', '--inputs', inputs_arg, '--jobs', dj, '--model', ld_model,
             '--control', 'wrong-group', '--features', p('jobs', 'learned-disc-wrong-group', 'feat.npz'), '--out',
             p('jobs', 'learned-disc-wrong-group', 'pred.npz')], 'jobs/learned-disc-wrong-group/pred.npz', 'all')
    if 'acoustic' in methods:
        for i, chunk in enumerate(sub['chunks'][:c['acoustic_subsample']['wrong_key_chunks']], start=1):
            d = f'acoustic-wrong-key-{i:02d}'
            job(f'acoustic:wrong-key:{i:02d}', 'acoustic', 'control',
                ['python3', 'scripts/mask_method_acoustic.py', '--inputs', inputs_arg, '--jobs', dj, '--control',
                 'wrong-key', '--exclude', p('chunks', f'chunk{i:02d}.exclude.txt'), '--out', p('jobs', d, 'pred.npz')],
                f'jobs/{d}/pred.npz', chunk, chunk=i)
    return jobs


def check_job_flags(root, jobs):
    """Every flag of every method argv exists in that frozen script's CLI."""
    problems = []
    cache = {}
    for j in jobs:
        if j['internal']:
            continue
        script = Path(root)/j['argv'][1]
        if script not in cache:
            cache[script] = method_flags(script) if script.exists() else set()
        for a in j['argv'][2:]:
            if a.startswith('--') and a not in cache[script]:
                problems.append(f"{j['name']}: flag {a} not in {j['argv'][1]}")
    return problems


def write_chunk_files(run_dir, sub, all_targets):
    out = {}
    d = Path(run_dir)/'chunks'
    d.mkdir(parents=True, exist_ok=True)
    for i, chunk in enumerate(sub['chunks'], start=1):
        keep = set(chunk)
        g = d/f'chunk{i:02d}.groups.txt'
        e = d/f'chunk{i:02d}.exclude.txt'
        g.write_text('\n'.join(chunk) + '\n', encoding='utf-8')
        e.write_text('\n'.join(x for x in all_targets if x not in keep) + '\n', encoding='utf-8')
        out[g.name], out[e.name] = sha256_file(g), sha256_file(e)
    return out


# --------------------------------------------------------------------------- protection

def protected_entries(root, constants, split):
    """(path, mode, kind, required) for the real run (amendment section 5)."""
    c, root = constants, Path(root)
    ents = [(root/c['truth'], 0o000, 'truth file', True)]
    for name, rec in split['task_files'].items():
        if name.split('.')[0] in ('test', 'syn-test', 'transfer'):
            for part in ('inputs', 'truth'):
                if rec[part]['path'] != c['inputs'] and rec[part]['path'] != c['truth']:
                    ents.append((root/rec[part]['path'], 0o000, 'sealed task file', True))
    for s in ('test', 'transfer'):
        for cap in split['splits'][s]['captures']:
            ents.append((root/cap['output']['path'], 0o000, f'{s} label file', True))
    ents.append((root/split['receipts']['real']['path'], 0o000, 'label build receipt', True))
    for d in c['protected']['dirs_000']:
        ents.append((root/d, 0o000, 'label source directory', True))
    for d in c['protected']['optional_dirs_000']:
        ents.append((root/d, 0o000, 'quarantine (optional)', False))
    for d in c['protected']['dirs_search_only']:
        ents.append((root/d, 0o111, 'directory: no listing', True))
    return ents


def canary_targets(root, constants, split, entries):
    """must_fail: (path, 'file'|'dir'); must_read: files a method needs."""
    root = Path(root)
    must_fail = []
    for p, mode, kind, _ in entries:
        must_fail.append((str(p), 'dir' if ('director' in kind or 'quarantine' in kind) else 'file'))
    for s in ('test', 'transfer'):
        for cap in split['splits'][s]['captures']:
            if cap.get('keys'):
                must_fail.append((str(root/cap['keys']['path']), 'file'))
            for src in cap.get('inputs', []):
                must_fail.append((str(root/src['path']), 'file'))
    must_read = [str(root/constants['inputs'])]
    for cap in split['splits']['dev']['captures']:
        must_read.append(str(root/cap['output']['path']))
    for name, rec in split['task_files'].items():
        if name.split('.')[0] in ('dev', 'syn-dev', 'nov27-dev'):
            must_read += [str(root/rec['inputs']['path']), str(root/rec['truth']['path'])]
    must_read.append(str(root/'work/methods/learned-disc/model.npz'))
    return must_fail, must_read


def protect(entries, journal_path, log):
    """Journal the original modes first, then chmod. Returns the journal. An earlier journal that was never
    restored (a hard kill) would record mode 000 as the original, so it must be restored first."""
    journal_path = Path(journal_path)
    if journal_path.exists():
        prev = load_json(journal_path)
        if not prev.get('restored'):
            raise Refused(f'{journal_path} was never restored; run --restore-permissions on this run directory first')
        k = 1 + sum(1 for _ in journal_path.parent.glob(journal_path.stem + '.prev-*.json'))
        dest = journal_path.with_name(f'{journal_path.stem}.prev-{k}.json')
        os.replace(journal_path, dest)
        log.event('protect-journal-archived', path=str(dest))
    journal = []
    for p, mode, kind, required in entries:
        p = Path(p)
        if not os.path.lexists(p):
            journal.append(dict(path=str(p), kind=kind, present=False, required=required))
            continue
        st = os.stat(p)
        journal.append(dict(path=str(p), kind=kind, present=True, old_mode=stat.S_IMODE(st.st_mode), new_mode=mode,
                            is_dir=stat.S_ISDIR(st.st_mode)))
    write_json(journal_path, dict(format='kcbs-sealed-run-protect-journal/1', created=now(), entries=journal,
                                  restored=False))
    for e in journal:
        if e['present']:
            os.chmod(e['path'], e['new_mode'])
            log.event('protect', path=e['path'], mode=oct(e['new_mode']), old_mode=oct(e['old_mode']), kind=e['kind'])
        else:
            log.event('protect-absent', path=e['path'], kind=e['kind'], required=e['required'])
    return journal


def restore(journal_path, log):
    doc = load_json(journal_path)
    bad = []
    for e in reversed(doc['entries']):
        if not e['present']:
            continue
        try:
            os.chmod(e['path'], e['old_mode'])
            now_mode = stat.S_IMODE(os.stat(e['path']).st_mode)
            ok = now_mode == e['old_mode']
            log.event('restore', path=e['path'], mode=oct(now_mode), ok=ok)
            if not ok:
                bad.append(e['path'])
        except OSError as ex:
            log.event('restore-failed', path=e['path'], reason=str(ex))
            bad.append(e['path'])
    doc['restored'] = not bad
    doc['restored_at'] = now()
    write_json(journal_path, doc)
    return bad


def drop_dac_caps():
    """preexec_fn: remove the DAC-override capabilities from the bounding set (so they are gone after exec)."""
    libc = ctypes.CDLL(None, use_errno=True)
    for cap in (CAP_DAC_OVERRIDE, CAP_DAC_READ_SEARCH):
        if libc.prctl(PR_CAPBSET_DROP, cap, 0, 0, 0) != 0:
            err = ctypes.get_errno()
            if os.geteuid() == 0:
                raise OSError(err, 'prctl(PR_CAPBSET_DROP) failed; cannot sandbox a root child')


def make_preexec(nice):
    def pre():
        os.setsid()
        drop_dac_caps()
        if nice:
            os.nice(nice)
    return pre


CANARY = r'''
import json, os, sys
spec = json.loads(sys.argv[1])
res = dict(must_fail=[], must_read=[])
for p, kind in spec['must_fail']:
    try:
        if kind == 'dir':
            os.listdir(p)
        else:
            open(p, 'rb').close()
        r = 'OPENED'
    except PermissionError:
        r = 'denied'
    except FileNotFoundError:
        r = 'absent'
    except OSError as e:
        r = 'error %d' % e.errno
    res['must_fail'].append([p, kind, r])
for p in spec['must_read']:
    try:
        open(p, 'rb').close()
        r = 'ok'
    except OSError as e:
        r = 'error %s' % e.__class__.__name__
    res['must_read'].append([p, r])
with open(os.path.join(os.getcwd(), 'jobs', 'canary.write-test'), 'w') as f:
    f.write('ok')
print(json.dumps(res))
'''


def run_canary(run_dir, must_fail, must_read, log):
    (Path(run_dir)/'jobs').mkdir(parents=True, exist_ok=True)
    r = subprocess.run([sys.executable, '-c', CANARY, json.dumps(dict(must_fail=must_fail, must_read=must_read))],
                       cwd=str(run_dir), capture_output=True, text=True, preexec_fn=make_preexec(0))
    if r.returncode:
        log.event('canary', status='error', reason=r.stderr[-2000:])
        raise Refused(f'canary child failed: {r.stderr[-500:]}')
    res = json.loads(r.stdout)
    bad = [x for x in res['must_fail'] if x[2] not in ('denied', 'absent')]
    bad += [x for x in res['must_read'] if x[1] != 'ok']
    log.event('canary', status='pass' if not bad else 'FAIL', failures=bad,
              denied=sum(x[2] == 'denied' for x in res['must_fail']),
              absent=sum(x[2] == 'absent' for x in res['must_fail']), readable=len(res['must_read']))
    if bad:
        raise Refused(f'canary: protected paths readable or method inputs unreadable: {bad[:5]}')
    return res


# --------------------------------------------------------------------------- job execution

def expected_items(inputs, groups):
    """{group id: set of target mask indices} for the given group ids."""
    index = {str(g): i for i, g in enumerate(inputs['group_id'])}
    return {g: set(np.flatnonzero(inputs['target'][index[g]]).tolist()) for g in groups}


def validate_output(emp, path, expect, split, task):
    """Per-group completeness: every group present has exactly its target items with a valid 256-way
    distribution; no group outside `expect`. Missing whole groups are allowed and counted."""
    try:
        table, meta = emp.read_predictions(path)
    except Exception as ex:   # noqa: BLE001 - any parse failure makes the output invalid
        return dict(complete=False, problems=[f'unreadable predictions: {ex}'])
    problems = []
    for key in ('split', 'task'):
        want = split if key == 'split' else task
        if key in meta and str(meta[key]) != want:
            problems.append(f'predictions {key} {meta[key]!r} != {want!r}')
    by = defaultdict(set)
    for g, r, j in table:
        by[g].add(11*int(r) + int(j))
    for g, idx in by.items():
        if g not in expect:
            problems.append(f'unexpected group {g}')
        elif idx != expect[g]:
            problems.append(f'group {g}: items {sorted(idx)} != targets {sorted(expect[g])}')
    covered = sum(1 for g in expect if g in by)
    return dict(complete=not problems, problems=problems[:20], n_problems=len(problems), groups_expected=len(expect),
                groups_covered=covered, groups_missing=len(expect) - covered, items=len(table))


class JobRunner:
    def __init__(self, ctx, plan, log):
        self.ctx, self.plan, self.log = ctx, plan, log
        self.run_dir = Path(ctx['run_dir'])
        self.running = {}

    def job_done(self, job, records):
        out = self.run_dir/job['out']
        ends = [r for r in records if r.get('job') == job['name'] and r['event'] == 'job-end']
        if ends and ends[-1].get('status') == 'complete' and out.exists():
            return sha256_file(out) == ends[-1].get('output_sha256')
        return False

    def prepare(self, job, records):
        """Before (re)starting: a leftover output that is per-group complete is recovered, anything else is moved
        aside as a failed attempt (logged)."""
        d = self.run_dir/job['dir']
        out = self.run_dir/job['out']
        if out.exists():
            v = validate_output(self.ctx['emp'], out, self.ctx['expect'][job['name']], self.ctx['split_name'], self.ctx['task'])
            if v['complete']:
                self.log.event('job-end', job=job['name'], status='complete', rc=None, recovered=True,
                               output_sha256=sha256_file(out), validation=v)
                return False
        if d.exists() and any(d.iterdir()):
            k = 1 + sum(1 for x in d.parent.glob(d.name + '.failed-attempt-*'))
            dest = d.parent/f'{d.name}.failed-attempt-{k}'
            shutil.move(str(d), str(dest))
            self.log.event('job-attempt-moved-aside', job=job['name'], path=rel_or_abs(dest, self.run_dir))
        d.mkdir(parents=True, exist_ok=True)
        return True

    def start(self, job):
        d = self.run_dir/job['dir']
        logf = open(d/'job.log', 'ab')
        p = subprocess.Popen(job['argv'], cwd=str(self.ctx['root']), stdin=subprocess.DEVNULL, stdout=logf,
                             stderr=subprocess.STDOUT, preexec_fn=make_preexec(self.ctx['nice']))
        self.running[job['name']] = (job, p, time.time(), logf)
        self.log.event('job-start', job=job['name'], pid=p.pid, argv=job['argv'])

    def finish(self, name, rc):
        job, p, t0, logf = self.running.pop(name)
        logf.close()
        out = self.run_dir/job['out']
        rec = dict(job=name, rc=rc, seconds=round(time.time() - t0, 1))
        if rc == 0 and out.exists():
            v = validate_output(self.ctx['emp'], out, self.ctx['expect'][name], self.ctx['split_name'], self.ctx['task'])
            rec.update(validation=v, status='complete' if v['complete'] else 'invalid-output',
                       output_sha256=sha256_file(out))
        else:
            rec.update(status='failed')
        self.log.event('job-end', **rec)

    def kill_all(self, reason):
        for name, (job, p, t0, logf) in list(self.running.items()):
            try:
                os.killpg(p.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        deadline = time.time() + 30
        for name, (job, p, t0, logf) in list(self.running.items()):
            try:
                p.wait(timeout=max(0.1, deadline - time.time()))
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(p.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                p.wait()
            logf.close()
            self.log.event('job-end', job=name, status='killed', rc=p.returncode, reason=reason,
                           seconds=round(time.time() - t0, 1))
            self.running.pop(name, None)

    def run(self):
        records = self.log.records()
        pending = []
        for job in self.plan['jobs']:
            if self.job_done(job, records):
                self.log.event('job-skip-complete', job=job['name'])
            else:
                pending.append(job)
        deadline = self.plan['deadline_epoch']
        workers = self.plan['workers']
        while pending or self.running:
            while pending and len(self.running) < workers:
                if time.time() > deadline:
                    for job in pending:
                        self.log.event('job-skip-deadline', job=job['name'])
                    pending = []
                    break
                job = pending.pop(0)
                if self.prepare(job, records):
                    self.start(job)
            for name, (job, p, t0, logf) in list(self.running.items()):
                rc = p.poll()
                if rc is not None:
                    self.finish(name, rc)
            if self.running:
                time.sleep(self.ctx.get('poll', POLL_SECONDS))


# --------------------------------------------------------------------------- ModePrior (internal job)

def internal_modeprior(inputs_path, evaluator_path, out_path):
    """ModePrior on the inputs' target items with the evaluator's own class (no truth is read)."""
    emp = load_module(evaluator_path, 'eval_mask_predictions_for_modeprior')
    inputs = emp.load_npz(inputs_path)
    g, m = np.nonzero(inputs['target'])
    items = dict(group=g, index=m, role=m // 11, j=m % 11, value=np.zeros(len(g), np.int64),
                 group_id=inputs['group_id'][g], capture=inputs['capture'][g], strict=np.zeros(len(g), bool))
    prior = emp.ModePrior.fit(emp.default_prior_files())
    P, held = prior.predict(inputs, items)
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out_path, format=emp.PREDICTION_FORMAT, method='mode_prior', split=str(inputs['split']),
                        task=str(inputs['task']), group=items['group_id'].astype(str), role=items['role'].astype(np.int8),
                        j=items['j'].astype(np.int8), logp=np.log(np.maximum(P, 1e-300)))
    print(json.dumps(dict(items=int(len(g)), held_out=held, out=str(out_path))))


# --------------------------------------------------------------------------- prediction files

def load_pred_arrays(path):
    with np.load(path, allow_pickle=False) as d:
        dd = {k: d[k] for k in d.files}
    lp = dd['logp'] if 'logp' in dd else np.log(np.maximum(dd['probs'], 1e-300))
    return dict(group=dd['group'].astype(str), role=dd['role'].astype(np.int64), j=dd['j'].astype(np.int64), logp=lp,
                split=str(dd.get('split', '')), task=str(dd.get('task', '')))


def save_pred(path, method, split, task, group, role, j, logp, **extra):
    np.savez_compressed(path, format='kcbs-mask-predictions/1', method=method, split=split, task=task,
                        group=np.asarray(group).astype(str), role=np.asarray(role).astype(np.int8),
                        j=np.asarray(j).astype(np.int8), logp=np.asarray(logp, np.float64), **extra)
    return path


def merge_chunks(paths, out_path, method, split, task):
    parts = [load_pred_arrays(p) for p in paths]
    g = np.concatenate([p['group'] for p in parts])
    r = np.concatenate([p['role'] for p in parts])
    j = np.concatenate([p['j'] for p in parts])
    if len(set(zip(g.tolist(), r.tolist(), j.tolist()))) != len(g):
        raise ValueError('duplicate items across chunks')
    return save_pred(out_path, method, split, task, g, r, j, np.concatenate([p['logp'] for p in parts]),
                     chunks=np.array([Path(p).parent.name for p in paths]))


def derangement_donors(group_id, capture, target, seed):
    """Stage S derange(): single-cycle derangement of target groups within each capture, captures sorted,
    one default_rng(seed); captures with one target group are skipped."""
    group_id, capture = np.asarray(group_id).astype(str), np.asarray(capture).astype(str)
    lab = np.asarray(target).any(axis=1)
    gids, caps = group_id[lab], capture[lab]
    rng = np.random.default_rng(seed)
    donor, skipped = {}, []
    for cap in sorted(set(caps.tolist())):
        L = gids[caps == cap]
        perm = rng.permutation(len(L))
        if len(L) < 2:
            skipped += L.tolist()
            continue
        for i in range(len(L)):
            donor[L[perm[i]]] = L[perm[i - 1]]
    return donor, skipped


def derange_file(pred_path, out_path, donor, split, task):
    d = load_pred_arrays(pred_path)
    by = defaultdict(list)
    for i, a in enumerate(d['group']):
        by[a].append(i)
    rows, newg = [], []
    for tgt, src in donor.items():
        for i in by.get(src, []):
            rows.append(i)
            newg.append(tgt)
    rows = np.array(rows, np.int64)
    save_pred(out_path, f'derange({Path(pred_path).name})', split, task, newg, d['role'][rows], d['j'][rows],
              d['logp'][rows])
    return out_path


def uniform_file(inputs, out_path, split, task):
    g, m = np.nonzero(inputs['target'])
    return save_pred(out_path, 'uniform', split, task, inputs['group_id'][g], m // 11, m % 11, np.zeros((len(g), 256)))


# --------------------------------------------------------------------------- audited-label check

def text_units(b):
    b = bytes(b)
    return tuple(b[2*m] | b[2*m + 1] << 8 for m in range(len(b) // 2))


def informative(g):
    return len(set(g)) >= 3 and sum(0xAC00 <= u <= 0xD7A3 for u in g) >= 2


def carousel_repeat_check(dus, labels, period, min_sep=20, min_diff=2, lags=(1, 2, 3)):
    """Amendment section 10 (stage R attack_text.py, units 4-7 = key bytes 8-15).

    dus: {(counter, phase): 716-byte data unit}; labels: {counter: 16-byte key}.
    Returns ({counter: status}, {counter: witnesses}) with status confirmed / contradicted /
    unconfirmed_no_witness / no_informative_block."""
    blocks = {}
    for (c, p), du in dus.items():
        if c in labels:
            tail = np.frombuffer(bytes(du[698:714]), np.uint8) ^ np.asarray(labels[c], np.uint8)
            blocks[(c, p)] = text_units(tail)
    order = sorted(blocks, key=lambda x: 3*x[0] + x[1])
    streams, cur = [], []
    for kq in order:
        g = 3*kq[0] + kq[1]
        if cur and g == cur[-1][0] + 1:
            cur.append((g, kq))
        else:
            if cur:
                streams.append(cur)
            cur = [(g, kq)]
    if cur:
        streams.append(cur)
    index = defaultdict(set)
    for s in streams:
        seq = [u for _, kq in s for u in blocks[kq]]
        own = [kq[0] for _, kq in s for _ in range(8)]
        for i in range(len(seq) - 3):
            index[tuple(seq[i:i + 4])] |= set(own[i:i + 4])
    conf = {}
    for (c, p), u in blocks.items():
        g4 = u[4:8]
        if informative(g4):
            conf[(c, p)] = any(abs(c2 - c) >= min_sep for c2 in index[g4])
    status, detail = {}, {}
    for c in labels:
        mine = [(c, p) for p in range(3) if (c, p) in conf]
        if not mine:
            status[c] = 'no_informative_block'
            continue
        if any(conf[b] for b in mine):
            status[c] = 'confirmed'
            continue
        wit = []
        for (cc, p) in mine:
            b = 3*cc + p
            for k in lags:
                for sgn in (1, -1):
                    oc, op = divmod(b + sgn*k*period, 3)
                    if not conf.get((oc, op)) or oc == c:
                        continue
                    g4 = blocks[(oc, op)][4:8]
                    by_other = any(abs(c2 - oc) >= min_sep and c2 != c for c2 in index[g4])
                    ndiff = sum(x != y for x, y in zip(g4, blocks[(cc, p)][4:8]))
                    if by_other and ndiff >= min_diff:
                        wit.append(dict(block=[cc, p], witness=[oc, op], lag=sgn*k, differing_units=ndiff))
        if wit:
            status[c], detail[c] = 'contradicted', wit[:6]
        else:
            status[c] = 'unconfirmed_no_witness'
    return status, detail


def estimate_period(dus, labels, lo=200, hi=1500):
    """Lag (in blocks) with most identical fully labelled blocks (builder carousel_period, on these labels)."""
    if not labels:
        return None
    cs = sorted(labels)
    first, span = cs[0], cs[-1] - cs[0] + 1
    plain = np.zeros((3*span, 16), np.uint8)
    known = np.zeros(3*span, bool)
    for (c, p), du in dus.items():
        if c in labels:
            b = 3*(c - first) + p
            plain[b] = np.frombuffer(bytes(du[698:714]), np.uint8) ^ np.asarray(labels[c], np.uint8)
            known[b] = True
    best = None
    for lag in range(lo, min(hi, len(plain) - 1)):
        same = int((known[:-lag] & known[lag:] & (plain[:-lag] == plain[lag:]).all(axis=1)).sum())
        if best is None or same > best[0]:
            best = (same, lag)
    return None if best is None else dict(period=best[1], matches=best[0])


def salvage_dus(root, sources, out_dir):
    """Re-salvage a capture's superframe files (transport only) and return {(counter, phase): du}."""
    sys.path.insert(0, str(Path(root)/'scripts'))
    from salvage_msc_packets import salvage   # noqa: E402
    buf = io.StringIO()
    with redirect_stdout(buf):
        salvage([str(Path(root)/s) for s in sources], Path(out_dir), transport_only=True)
    with np.load(Path(out_dir)/'data_units.npz') as d:
        return {(int(c), int(p)): bytes(du) for c, p, du in zip(d['counters'], d['phases'], d['du'])}


def audit_capture(root, cap_rec, period, labels, out_dir, constants):
    srcs = cap_rec.get('inputs', [])
    bad = [s['path'] for s in srcs if sha256_file(Path(root)/s['path']) != s['sha256']]
    if bad:
        return dict(status='source hash mismatch', mismatches=bad), {}
    dus = salvage_dus(root, [s['path'] for s in srcs], out_dir)
    a = constants['audit']
    st, det = carousel_repeat_check(dus, labels, period, a['min_separation'], a['min_differing_units'], a['lags'])
    est = estimate_period(dus, labels)
    return dict(status='checked', period_declared=period, period_estimated=est, data_units=len(dus),
                labelled=len(labels), counts=dict(Counter(st.values())),
                contradicted=sorted(c for c, s in st.items() if s == 'contradicted'), witnesses=det), st


def calibrate_audit_dev(root, constants, split, out_dir, log=print):
    """The audited-label check on the DEV captures (labels = dev.T1 inputs known[0..10] + dev.T1 truth[11..15])."""
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    tf = split['task_files']['dev.T1']
    paths = {k: Path(root)/tf[k]['path'] for k in ('inputs', 'truth')}
    for k, p in paths.items():
        if sha256_file(p) != tf[k]['sha256']:
            raise Refused(f'dev.T1 {k} hash mismatch')
    with np.load(paths['inputs']) as d:
        inp = {k: d[k] for k in d.files}
    with np.load(paths['truth']) as d:
        tr = {k: d[k] for k in d.files}
    res = {}
    for cap in split['splits']['dev']['captures']:
        period = constants['audit']['dev_periods'][cap['id']]
        labels, _ = labels_for_capture(inp, tr, cap['id'])
        with tempfile.TemporaryDirectory(dir=out_dir) as td:
            r, _ = audit_capture(root, cap, period, labels, Path(td)/'salvage', constants)
        r.pop('witnesses', None)
        res[cap['id']] = r
        log(f"[audit-dev] {cap['id']}: {r.get('counts')} contradicted {r.get('contradicted')}")
    return res


AUDITED_DEV_GROUP = 'nov25-0448+0457-3205-hik:43679847'
COMMON_SUBSET_REL = f'{PANEL_REL}/registration/common_subset.json'
COMMON_SUBSET_SHA = '1e88bd0a8c612ba8aeb94b76d5f616fc77bf37811b9e01ca055889189e227620'


def threshold_bound(root, constants, split, emp, drop=(AUDITED_DEV_GROUP,)):
    """Amendment section 10: the registered item-4 rule refitted on DEV with and without the audited groups,
    from the stage-B prediction files (hash-checked). DEV files only."""
    root = Path(root)
    thr = load_json(root/constants['thresholds']['path'])
    if sha256_file(root/constants['thresholds']['path']) != constants['thresholds']['sha256']:
        raise Refused('thresholds.json hash mismatch')
    if sha256_file(root/COMMON_SUBSET_REL) != COMMON_SUBSET_SHA:
        raise Refused('common_subset.json hash mismatch')
    common = set(load_json(root/COMMON_SUBSET_REL)['group_ids'])
    tf = split['task_files']['dev.T1']['truth']
    if sha256_file(root/tf['path']) != tf['sha256'] or thr['truth_sha256'] != tf['sha256']:
        raise Refused('dev.T1 truth hash mismatch')
    truth = emp.load_npz(root/tf['path'])
    items = emp.truth_items(truth)
    caps_all = sorted(thr['methods'][next(iter(thr['methods']))]['primary']['per_capture'])
    floors = thr['floors']
    out = dict(dropped=list(drop), methods={})
    for name, rec in thr['methods'].items():
        src = root/rec['source']
        if sha256_file(src) != rec['source_sha256']:
            raise Refused(f'{rec["source"]} hash mismatch')
        it = per_item(emp, src, items)
        gids, caps = items['group_id'].astype(str), items['capture'].astype(str)
        base = ~np.isin(gids, sorted(common)) & it['provided']
        bad = np.isin(gids, list(drop))
        res = dict(audited_items_in_fit=int((base & bad).sum()))
        for label, sel0 in (('refit', base), ('refit_without_audited', base & ~bad)):
            T = {u: {} for u in UNITS}
            for u in UNITS:
                for t in TARGETS:
                    ts = []
                    for cap in caps_all:
                        sel = sel0 & (caps == cap)
                        conf, ok = ((it['bconf'][sel], it['top1'][sel]) if u == 'bytes'
                                    else (it['bitconf'][sel], it['bitcorrect'][sel]))
                        r = emp.at_precision(conf, ok, float(t))
                        ts.append(np.inf if (r['threshold'] is None or not sel.any()) else r['threshold'])
                    v = max(ts + [floors[u]])
                    T[u][t] = float(v) if np.isfinite(v) else None
            res[label] = T
        reg = rec['primary']['T']
        res['reproduces_registered'] = all(res['refit'][u][t] == reg[u][t] or
                                           (None not in (res['refit'][u][t], reg[u][t]) and
                                            abs(res['refit'][u][t] - reg[u][t]) < 1e-12)
                                           for u in UNITS for t in TARGETS)
        res['difference'] = {f'{u}@{t}': (None if None in (res['refit'][u][t], res['refit_without_audited'][u][t])
                                          else res['refit_without_audited'][u][t] - res['refit'][u][t])
                             for u in UNITS for t in TARGETS}
        out['methods'][name] = res
    return out


def labels_for_capture(inputs, truth, capture):
    """({counter: 16-byte key}, {counter: group id}) for the target groups of one capture:
    key[0..10] = visible role-0 bytes of the inputs, key[11..15] = truth."""
    lab = truth['target'].any(axis=1) & (inputs['capture'].astype(str) == capture)
    out, gid = {}, {}
    for i in np.flatnonzero(lab):
        key = np.concatenate([inputs['known'][i, :11], truth['truth'][i, 11:16]])
        if (key >= 0).all() and (key <= 255).all():
            out[int(inputs['counters'][i])] = key.astype(np.uint8)
            gid[int(inputs['counters'][i])] = str(inputs['group_id'][i])
    return out, gid


# --------------------------------------------------------------------------- scoring

def clopper_pearson(k, n, alpha=0.05):
    from scipy.stats import beta
    if n == 0:
        return None, None, None
    lo = 0.0 if k <= 0 else float(beta.ppf(alpha/2, k, n - k + 1))
    hi = 1.0 if k >= n else float(beta.ppf(1 - alpha/2, k + 1, n - k))
    lo1 = 0.0 if k <= 0 else float(beta.ppf(alpha, k, n - k + 1))
    return lo, hi, lo1


def thresholds_for(thr_doc, key, block):
    if key == 'floors':
        return {'bytes': {t: 0.6 for t in TARGETS}, 'bits': {t: 0.9 for t in TARGETS}}
    T = thr_doc['methods'][key][block]['T']
    return {u: {t: (np.inf if T[u][t] is None else float(T[u][t])) for t in TARGETS} for u in UNITS}


def encode(t, inf_code):
    return inf_code if (t is None or not np.isfinite(t)) else float(t)


def write_eval_thresholds(path, thr, inf_code):
    doc = {'format': 'kcbs-sealed-run-thresholds/1', 'note': f'+inf encoded as {inf_code}',
           'metrics': {'method': {u: {'at_precision': {t: {'threshold': encode(thr[u][t], inf_code)} for t in TARGETS}}
                                  for u in UNITS}}}
    write_json(path, doc)
    return path


def per_item(emp, pred_path, items):
    table, meta = emp.read_predictions(pred_path)
    P, provided, unused = emp.align(table, items)
    s = emp.byte_scores(P, items['value'])
    _, bitconf, bitcorrect = emp.bit_scores(P, items['value'])
    return dict(provided=provided, unused=unused, top1=s['topk'][1], log2=s['log2_loss'], bconf=s['confidence'],
                bitconf=bitconf, bitcorrect=bitcorrect, meta=meta)


def evaluator_call(eval_path, truth, inputs, pred, thr_path, out):
    cmd = [sys.executable, str(eval_path), '--truth', str(truth), '--inputs', str(inputs), '--predictions', str(pred),
           '--no-baselines', '--frozen-thresholds', str(thr_path), '--frozen-key', 'method', '--out', str(out)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f'evaluator failed on {pred}: {r.stderr[-2000:]}')
    return load_json(out)


def frozen_readout(rep, it, thr, inf_code, n_groups, name):
    """Read the evaluator's frozen blocks and assert they equal the per-item recomputation."""
    try:
        m = rep['metrics']['method']
        fz = dict(bytes=m['bytes']['frozen'], bits=m['bits']['frozen'])
    except KeyError as ex:
        raise RuntimeError(f'{name}: evaluator JSON lacks the frozen blocks ({ex}); update the scorer') from ex
    assert rep['predictions']['provided'] == int(it['provided'].sum()), name
    assert abs(m['bytes']['top1_accuracy'] - round(float(it['top1'].mean()), 6)) < 1e-9, name
    assert abs(m['bytes']['mean_log2_loss'] - round(float(it['log2'].mean()), 4)) < 1e-9, name
    out = {}
    miss = ~it['provided']
    for t in TARGETS:
        cb = it['bconf'] >= encode(thr['bytes'][t], inf_code)
        cbit = it['bitconf'] >= encode(thr['bits'][t], inf_code)
        assert fz['bytes'][t]['called'] == int(cb.sum()), (name, t)
        assert fz['bits'][t]['called'] == int(cbit.sum()), (name, t)
        assert abs(fz['bytes'][t]['correct'] - round(float(it['top1'][cb].sum()), 3)) < 1e-6, (name, t)
        assert abs(fz['bits'][t]['correct'] - round(float(it['bitcorrect'][cbit].sum()), 3)) < 1e-6, (name, t)
        assert abs(fz['bits'][t]['bits_per_group'] - round(int(cbit.sum())/n_groups, 4)) < 1e-9, (name, t)
        assert int(cb[miss].sum()) == 0 and int(cbit[miss].sum()) == 0, f'{name}: a missing item was called'
        out[t] = dict(bytes=fz['bytes'][t], bits=fz['bits'][t])
    return dict(top1=m['bytes']['top1_accuracy'], mean_log2_loss=m['bytes']['mean_log2_loss'],
                provided=rep['predictions']['provided'], missing=rep['predictions']['missing'],
                unused_entries=rep['predictions']['unused_entries'], frozen=out)


def row_metrics(it, thr, sel, inf_code, items):
    G = len(np.unique(items['group'][sel]))
    row = dict(groups=int(G), items=int(sel.sum()), provided=int(it['provided'][sel].sum()),
               missing=int((~it['provided'][sel]).sum()))
    if not sel.any():
        return row
    row.update(top1=round(float(it['top1'][sel].mean()), 6), mean_log2_loss=round(float(it['log2'][sel].mean()), 4))
    prov = sel & it['provided']
    row['top1_on_provided'] = round(float(it['top1'][prov].mean()), 6) if prov.any() else None
    for t in TARGETS:
        cb = (it['bconf'] >= encode(thr['bytes'][t], inf_code)) & sel
        cbit = (it['bitconf'] >= encode(thr['bits'][t], inf_code)) & sel[:, None]
        nb, kb = int(cb.sum()), float(it['top1'][cb].sum())
        nt, kt = int(cbit.sum()), float(it['bitcorrect'][cbit].sum())
        assert int((cb & ~it['provided']).sum()) == 0
        lob, hib, lob1 = clopper_pearson(kb, nb)
        lot, hit, lot1 = clopper_pearson(kt, nt)
        row[t] = dict(
            bytes=dict(threshold=thr['bytes'][t] if np.isfinite(thr['bytes'][t]) else None, called=nb,
                       correct=round(kb, 3), precision=round(kb/nb, 6) if nb else None,
                       cp95_two_sided=[lob, hib], cp95_lower=lob, cp95_lower_one_sided=lob1),
            bits=dict(threshold=thr['bits'][t] if np.isfinite(thr['bits'][t]) else None, called=nt,
                      correct=round(kt, 3), precision=round(kt/nt, 6) if nt else None,
                      cp95_two_sided=[lot, hit], cp95_lower=lot, cp95_lower_one_sided=lot1,
                      bits_per_group=round(nt/G, 4) if G else None))
    return row


def group_sums(it, thr, sel, inf_code, items):
    g = items['group'][sel]
    ug, inv = np.unique(g, return_inverse=True)
    G = len(ug)

    def gs(x):
        return np.bincount(inv, weights=np.asarray(x, np.float64), minlength=G)
    out = dict(n=gs(np.ones(int(sel.sum()))), top1=gs(it['top1'][sel]), log2=gs(it['log2'][sel]))
    for t in TARGETS:
        cb = it['bconf'][sel] >= encode(thr['bytes'][t], inf_code)
        cbit = it['bitconf'][sel] >= encode(thr['bits'][t], inf_code)
        out[f'bc{t}'] = gs(cb)
        out[f'bk{t}'] = gs(it['top1'][sel]*cb)
        out[f'tc{t}'] = gs(cbit.sum(1))
        out[f'tk{t}'] = gs((it['bitcorrect'][sel]*cbit).sum(1))
    return ug, out


def boot_ci(ga, idx):
    S = {k: v[idx].sum(axis=1) for k, v in ga.items()}
    G = idx.shape[1]
    res = dict(top1=S['top1']/S['n'], log2=S['log2']/S['n'])
    for t in TARGETS:
        with np.errstate(invalid='ignore', divide='ignore'):
            res[f'bytes_precision@{t}'] = np.where(S[f'bc{t}'] > 0, S[f'bk{t}']/np.maximum(S[f'bc{t}'], 1), np.nan)
            res[f'bits_precision@{t}'] = np.where(S[f'tc{t}'] > 0, S[f'tk{t}']/np.maximum(S[f'tc{t}'], 1), np.nan)
        res[f'bits_per_group@{t}'] = S[f'tc{t}']/G

    def ci(x):
        x = np.asarray(x, np.float64)
        ok = np.isfinite(x)
        if not ok.any():
            return None
        lo, hi = np.percentile(x[ok], [2.5, 97.5])
        return [round(float(lo), 6), round(float(hi), 6), int(ok.sum())]
    return {k: ci(v) for k, v in res.items()}


def mode_share(inputs, rows, high_nibble, role):
    fr = inputs['frames'][rows][:, role::4, 0]
    pr = inputs['present'][rows][:, role::4]
    return np.array([((f >> 4) == high_nibble)[p].mean() if p.any() else np.nan for f, p in zip(fr, pr)])


def build_rows(items, truth, inputs, constants, split, sub_groups, audit_status, done_groups=()):
    """Row masks over the truth items (amendment section 3.7)."""
    n = len(items['value'])
    caps = items['capture'].astype(str)
    gids = items['group_id'].astype(str)
    rows = {'pooled': np.ones(n, bool)}
    for cap in sorted(set(caps.tolist())):
        rows[f'capture:{cap}'] = caps == cap
    for m in sorted(set(items['index'].tolist())):
        rows[f'role_j:r{m // 11}j{m % 11}'] = items['index'] == m
    if 'strict' in truth:
        rows['strict'] = items['strict'].astype(bool)
    contradicted = set()
    for s in ('test', 'transfer', 'dev'):
        for cap in split['splits'].get(s, {}).get('captures', []):
            for c in cap.get('label_check', {}).get('copy_contradicted_counters', []):
                contradicted.add(f"{cap['id']}:{c}")
    rows['copy_contradicted_excluded'] = ~np.isin(gids, sorted(contradicted))
    bad = {g for g, st in audit_status.items() if st == 'contradicted'}
    rows['audited_label'] = ~np.isin(gids, sorted(bad))
    ms = constants['mode_stratum']
    share = mode_share(inputs, items['group'], ms['high_nibble'], ms['role'])
    hi = share >= ms['min_share']
    rows['stratum:0x5x'] = hi
    rows['stratum:other'] = ~hi
    rows['acoustic_subsample'] = np.isin(gids, sorted(sub_groups))
    rows['acoustic_completed'] = np.isin(gids, sorted(done_groups))     # = subsample unless the deadline cut chunks
    return rows


def decisions(results, constants):
    d = constants['decision']
    t = d['precision_target']
    out = dict(precision_target=t, methods={}, leakage={})
    pm = results.get('params', {}).get('rows', {}).get('pooled')
    if pm and 'top1' in pm:
        v = pm['top1']
        out['params_top1'] = dict(value=v, verdict='holds' if v >= d['params_top1_holds'] else
                                  ('retracted' if v < d['params_top1_retracted_below'] else 'weakened'))
    else:
        out['params_top1'] = dict(value=None, verdict='not evaluable (no params predictions)')
    for m in constants['methods']:
        res = results.get(m)
        row_name = 'acoustic_completed' if m == 'acoustic' else 'pooled'
        if not res or 'rows' not in res or t not in res['rows'].get(row_name, {}):
            out['methods'][m] = dict(verdict='not evaluable (no predictions)')
            continue
        row = res['rows'][row_name][t]
        b = row['bits']
        if b['called'] == 0:
            bits = 'not evaluable (0 bits called)'
        elif b['cp95_lower'] >= d['bits_precision']:
            bits = 'holds'
        elif b['precision'] < d['bits_precision']:
            bits = 'retracted'
        else:
            bits = 'inconclusive'
        y = row['bytes']
        if m in constants['byte_claim_methods']:
            if y['called'] < d['bytes_min_calls']:
                byt = f"not evaluable (< {d['bytes_min_calls']} bytes called)"
                if y['called'] and y['cp95_lower'] >= d['bytes_precision']:
                    byt = 'holds'
            elif y['cp95_lower'] >= d['bytes_precision']:
                byt = 'holds'
            elif y['precision'] < d['bytes_precision']:
                byt = 'retracted'
            else:
                byt = 'inconclusive'
        else:
            byt = 'not a claim (K6 retraction)' if m == 'rule-prior' else 'not a claim'
        out['methods'][m] = dict(row=row_name, bits=dict(verdict=bits, called=b['called'], correct=b['correct'],
                                                         precision=b['precision'], cp95_lower=b['cp95_lower']),
                                 bytes=dict(verdict=byt, called=y['called'], correct=y['correct'],
                                            precision=y['precision'], cp95_lower=y['cp95_lower']))
    for m in constants['methods'] + ['ModePrior']:
        ctl = {'acoustic': 'wk:acoustic'}.get(m, f'wg:{m}')
        flags = {}
        for name in (ctl, f'derange:{m}'):
            r = results.get(name, {}).get('rows', {}).get('pooled')
            if r and r.get('top1_on_provided') is not None:
                flags[name] = dict(top1_on_provided=r['top1_on_provided'],
                                   suspect=bool(r['top1_on_provided'] > d['leakage_top1']))
        out['leakage'][m] = dict(controls=flags, leakage_suspect=any(v['suspect'] for v in flags.values()))
    return out


def score_all(ctx, plan, preds, log):
    """Truth is opened here, once, after every prediction file has been hashed."""
    c, emp, run_dir = ctx['constants'], ctx['emp'], Path(ctx['run_dir'])
    score_dir = run_dir/'score'
    score_dir.mkdir(parents=True, exist_ok=True)
    truth_path = Path(ctx['truth'])
    with open(truth_path, 'rb') as f:
        truth_bytes = f.read()
    actual = sha256_bytes(truth_bytes)
    log.event('truth-open', path=rel_or_abs(truth_path, ctx['root']), sha256=actual, expected=ctx['truth_sha256'],
              bytes=len(truth_bytes))
    if actual != ctx['truth_sha256']:
        raise Refused(f'truth hash {actual} != expected {ctx["truth_sha256"]}')
    snap = score_dir/'truth.snapshot.npz'
    snap.write_bytes(truth_bytes)
    os.chmod(snap, 0o400)
    try:
        with np.load(io.BytesIO(truth_bytes), allow_pickle=False) as d:
            truth = {k: d[k] for k in d.files}
        items = emp.truth_items(truth)
        inputs = emp.load_npz(ctx['inputs'])
        assert np.array_equal(inputs['group_id'], truth['group_id']), 'inputs and truth list different groups'
        target_equal = bool(np.array_equal(inputs['target'], truth['target']))
        thr_doc = load_json(ctx['thresholds_path'])
        inf_code = c['thresholds']['inf_code']
        # audited-label check (secondary readout)
        audit, audit_status = {}, {}
        for s in (c['split'],):
            for cap in ctx['split']['splits'].get(s, {}).get('captures', []):
                if cap['id'] not in set(items['capture'].astype(str).tolist()):
                    continue
                period = c['audit']['periods'].get(cap['id'])
                labels, gid = labels_for_capture(inputs, truth, cap['id'])
                if period is None:
                    audit[cap['id']] = dict(status='no declared period')
                    continue
                r, st = audit_capture(ctx['root'], cap, period, labels, score_dir/'salvage'/cap['id'], c)
                r['contradicted_group_ids'] = [gid[x] for x in r.get('contradicted', [])]
                audit[cap['id']] = r
                for cnt, v in st.items():
                    audit_status[gid[cnt]] = v
        for cap in sorted(set(items['capture'].astype(str).tolist())):
            if cap not in audit:
                audit[cap] = dict(status='not applicable (capture has no split.json superframe source)')
        log.event('audit', captures={k: v.get('status') for k, v in audit.items()},
                  contradicted=sorted(g for g, v in audit_status.items() if v == 'contradicted'))
        done_groups = []
        for d in preds.get('acoustic', {}).get('chunks_used') or []:
            done_groups += plan['acoustic_subsample']['chunks'][int(d.rsplit('-', 1)[1]) - 1]
        rows = build_rows(items, truth, inputs, c, ctx['split'], plan['acoustic_subsample']['groups'], audit_status,
                          done_groups)
        bidx = {}
        for k, sel in rows.items():
            G = len(np.unique(items['group'][sel]))
            bidx[k] = np.random.default_rng(c['bootstrap']['seed']).integers(0, max(G, 1), size=(c['bootstrap']['resamples'], G))
        n_groups = len(np.unique(items['group']))
        results, gsum = {}, {}
        for name, rec in preds.items():
            if rec.get('path') is None:
                results[name] = dict(status=rec.get('status', 'no predictions'), kind=rec['kind'])
                continue
            pred = run_dir/rec['path']
            thr = thresholds_for(thr_doc, rec['thr'], c['thresholds']['block'])
            tpath = write_eval_thresholds(score_dir/f'{name.replace(":", "_")}.thresholds.json', thr, inf_code)
            mpath = score_dir/f'{name.replace(":", "_")}.metrics.json'
            rep = evaluator_call(ctx['evaluator'], snap, ctx['inputs'], pred, tpath, mpath)
            it = per_item(emp, pred, items)
            s = frozen_readout(rep, it, thr, inf_code, n_groups, name)
            s.update(kind=rec['kind'], threshold_key=rec['thr'], predictions=rec['path'], predictions_sha256=rec['sha256'],
                     metrics_json=rel_or_abs(mpath, run_dir), rows={})
            for k, sel in rows.items():
                r = row_metrics(it, thr, sel, inf_code, items)
                if sel.any():
                    _, ga = group_sums(it, thr, sel, inf_code, items)
                    gsum[(name, k)] = ga
                    r['bootstrap95'] = boot_ci(ga, bidx[k])
                s['rows'][k] = r
            P = s['rows']['pooled']
            for t in TARGETS:
                assert P[t]['bytes']['called'] == s['frozen'][t]['bytes']['called']
                assert P[t]['bits']['called'] == s['frozen'][t]['bits']['called']
            results[name] = s
            log.event('scored', job=name, top1=s['top1'], provided=s['provided'])
        for name, s in results.items():
            if 'rows' not in s or name == 'ModePrior' or 'ModePrior' not in results or 'rows' not in results['ModePrior']:
                continue
            s['vs_modeprior'] = {}
            for k in rows:
                a, ref = gsum.get((name, k)), gsum.get(('ModePrior', k))
                if a is None or ref is None:
                    continue
                idx = bidx[k]
                diff = a['log2'][idx].sum(1)/a['n'][idx].sum(1) - ref['log2'][idx].sum(1)/ref['n'][idx].sum(1)
                d0 = float(a['log2'].sum()/a['n'].sum() - ref['log2'].sum()/ref['n'].sum())
                lo, hi = np.percentile(diff, [2.5, 97.5])
                s['vs_modeprior'][k] = dict(diff_log2=round(d0, 4), diff_ci95=[round(float(lo), 4), round(float(hi), 4)],
                                            beats=bool(d0 < 0))
        # ModePrior equivalence with the evaluator's own baseline
        eq = dict(checked=False)
        if preds.get('ModePrior', {}).get('path'):
            bdir = score_dir/'evaluator-baselines'
            cmd = [sys.executable, str(ctx['evaluator']), '--truth', str(snap), '--inputs', str(ctx['inputs']),
                   '--write-baseline-predictions', str(bdir), '--out', str(score_dir/'evaluator-baselines.json')]
            r = subprocess.run(cmd, capture_output=True, text=True)
            if r.returncode == 0:
                ref = list(bdir.glob('*.mode_prior.npz'))
                if ref:
                    a = load_pred_arrays(run_dir/preds['ModePrior']['path'])
                    b = load_pred_arrays(ref[0])
                    same_keys = (a['group'].tolist() == b['group'].tolist() and a['j'].tolist() == b['j'].tolist())
                    eq = dict(checked=True, same_items=same_keys,
                              max_abs_logp_diff=float(np.max(np.abs(a['logp'] - b['logp']))) if same_keys else None)
            else:
                eq = dict(checked=False, error=r.stderr[-500:])
        report = dict(format=FORMAT, mode=ctx['mode'], created=now(), plan_sha256=plan['plan_sha256'],
                      truth=dict(path=rel_or_abs(truth_path, ctx['root']), sha256=actual),
                      evaluator=dict(path=rel_or_abs(ctx['evaluator'], ctx['root']), sha256=sha256_file(ctx['evaluator'])),
                      inputs_target_equals_truth_target=target_equal,
                      items=int(len(items['value'])), groups=int(n_groups),
                      rows={k: dict(items=int(v.sum()), groups=int(len(np.unique(items['group'][v])))) for k, v in rows.items()},
                      audit=audit, modeprior_equivalence=eq, results=results,
                      decisions=decisions(results, c))
        if ctx['mode'] != 'run':
            report['note'] = 'SELF-TEST on a live-set slice: not a TEST result.'
        write_json(run_dir/'report.json', report)
        log.event('report', path='report.json', sha256=sha256_file(run_dir/'report.json'))
        return report
    finally:
        try:
            os.chmod(snap, 0o600)
            snap.unlink()
            log.event('truth-snapshot-deleted', path=rel_or_abs(snap, run_dir))
        except FileNotFoundError:
            pass


# --------------------------------------------------------------------------- run phases

def build_predictions(ctx, plan, log):
    """Merge chunks, write uniform / derangement files and hash every prediction file."""
    run_dir, c = Path(ctx['run_dir']), ctx['constants']
    pdir = run_dir/'predictions'
    pdir.mkdir(parents=True, exist_ok=True)
    records = log.records()
    done = {}
    for r in records:
        if r['event'] == 'job-end':
            done[r['job']] = r.get('status') == 'complete'
    jobs = {j['name']: j for j in plan['jobs']}
    split, task = ctx['split_name'], ctx['task']
    preds = {}

    def add(name, path, kind, thr, **extra):
        preds[name] = dict(path=None if path is None else rel_or_abs(path, run_dir), kind=kind, thr=thr, **extra)

    inputs = ctx['inputs_arrays']
    add('uniform', uniform_file(inputs, pdir/'uniform.npz', split, task), 'baseline', 'floors')
    single = {'ModePrior': ('modeprior', 'baseline', 'ModePrior'), 'rule-prior': ('rule-prior:main', 'method', 'rule-prior'),
              'params': ('params:main', 'method', 'params'), 'learned-disc': ('learned-disc:main', 'method', 'learned-disc'),
              'wg:rule-prior': ('rule-prior:wrong-group', 'control-builtin', 'rule-prior'),
              'wg:params': ('params:wrong-group', 'control-builtin', 'params'),
              'wg:learned-disc': ('learned-disc:wrong-group', 'control-builtin', 'learned-disc')}
    for name, (jn, kind, thr) in single.items():
        if jn not in jobs:
            continue
        if done.get(jn):
            dst = pdir/f'{name.replace(":", "_")}.npz'
            shutil.copyfile(run_dir/jobs[jn]['out'], dst)
            add(name, dst, kind, thr, job=jn)
        else:
            add(name, None, kind, thr, job=jn, status='job did not complete: all items missing')
    for prefix, name, kind in (('acoustic:main:', 'acoustic', 'method'), ('acoustic:wrong-key:', 'wk:acoustic', 'control-builtin')):
        chunk_jobs = [j for j in plan['jobs'] if j['name'].startswith(prefix)]
        if not chunk_jobs:
            continue
        have = [run_dir/j['out'] for j in chunk_jobs if done.get(j['name'])]
        if have:
            add(name, merge_chunks(have, pdir/f'{name.replace(":", "_")}.npz', name, split, task), kind, 'acoustic',
                chunks_used=[Path(h).parent.name for h in have], chunks_planned=len(chunk_jobs))
        else:
            add(name, None, kind, 'acoustic', status='no chunk completed: all items missing', chunks_planned=len(chunk_jobs))
    donor, skipped = derangement_donors(inputs['group_id'], inputs['capture'], inputs['target'], c['derangement_seed'])
    for base in ('ModePrior', 'rule-prior', 'params', 'learned-disc', 'acoustic'):
        if preds.get(base, {}).get('path'):
            dst = pdir/f'derange_{base}.npz'
            derange_file(run_dir/preds[base]['path'], dst, donor, split, task)
            add(f'derange:{base}', dst, 'control-derange', preds[base]['thr'], skipped_groups=skipped)
    for name, rec in preds.items():
        rec['sha256'] = sha256_file(run_dir/rec['path']) if rec['path'] else None
    manifest = dict(format='kcbs-sealed-run-predictions/1', created=now(), plan_sha256=plan['plan_sha256'],
                    predictions=preds)
    write_json(run_dir/'predictions.json', manifest)
    msha = sha256_file(run_dir/'predictions.json')
    (run_dir/'predictions.sha256').write_text(f'{msha}  predictions.json\n')
    log.event('predictions-hashed', sha256=msha, files=sum(1 for r in preds.values() if r['path']))
    return preds


def preflight(ctx, open_sealed, log=None):
    """All hash checks; returns (checks, blockers)."""
    root, repo, c = Path(ctx['root']), Path(ctx['repo']), ctx['constants']
    checks, blockers = {}, []
    reg = load_json(root/c['registration']['path'])
    freezes = {m: load_json(root/p) for m, p in FREEZE_FILES.items()}
    rows, conflicts = build_manifest(root, c, reg, ctx['split'], freezes)
    if conflicts:
        blockers.append(f'conflicting expected hashes for {conflicts}')
    ver = verify_manifest(root, rows, open_sealed)
    if ctx['mode'] == 'self-test':
        for r in ver:   # self-test: the evaluator in use is recorded, not pinned
            if r['path'] == c['evaluator']['path']:
                r['sha256'] = r.get('actual') or sha256_file(root/r['path'])
                r['status'] = 'self-test (not pinned)'
    checks['manifest'] = ver
    for r in ver:
        if r['required'] and r['status'] not in ('ok', 'deferred to the real run', 'self-test (not pinned)'):
            blockers.append(f"{r['path']}: {r['status']} ({r['source']})")
    # evaluator method-facing identity with the registered blob
    blob, rev = find_blob(repo, c['evaluator']['path'], c['evaluator']['registered_sha256'])
    if blob is None:
        checks['evaluator_api'] = dict(identical=False, error='registered evaluator blob not found in git history')
        blockers.append('registered evaluator blob not found in git history')
    else:
        with tempfile.TemporaryDirectory() as td:
            fp = Path(td)/'scripts'/'eval_mask_predictions.py'
            fp.parent.mkdir()
            fp.write_bytes(blob)
            api = evaluator_api_identity(fp, root/c['evaluator']['path'])
        api['registered_blob_commit'] = rev
        checks['evaluator_api'] = api
        if not api['identical']:
            blockers.append(f"patched evaluator changes the method-facing API: {api['differences']}")
    if ctx['mode'] == 'run' or ctx['mode'] == 'dry-run':
        am = amendment_status(repo, ctx.get('amendment_sha256'))
        checks['amendment'] = {k: v for k, v in am.items() if k != 'text'}
        if ctx['mode'] == 'run':
            blockers += [f'amendment: {p}' for p in am['problems']]
        else:
            blockers += [f'amendment: {p}' for p in am['problems'] if p != '--amendment-sha256 not given']
        dv = driver_status(repo)
        checks['driver'] = dv
        blockers += [f'driver: {p}' for p in dv['problems']]
        if repo.resolve() != root.resolve():
            blockers.append(f'the driver checkout {repo} is not the data root {root}: the sealed run must use '
                            'the committed scripts of the data root')
        if not HEX64.match(str(c['evaluator']['sha256'])):
            blockers.append(f"evaluator sha256 is a placeholder ({c['evaluator']['sha256']})")
    else:
        am = amendment_status(repo, None)
        checks['amendment'] = {k: v for k, v in am.items() if k not in ('text',)}
    return checks, blockers


def read_constants(repo):
    text = (Path(repo)/AMENDMENT_REL).read_text(encoding='utf-8')
    found = parse_constants(text)
    diffs = constants_differences(found)
    return found, diffs


def make_plan(ctx, sub, jobs, chunk_hashes, deadline_epoch, extra):
    c = ctx['constants']
    freezes = {m: load_json(Path(ctx['root'])/p) for m, p in FREEZE_FILES.items()}
    freeze_cmds = {'rule-prior': freezes['rule-prior'].get('command'),
                   'learned-disc': freezes['learned-disc'].get('commands', {}).get('predict'),
                   'acoustic': freezes['acoustic'].get('evaluation_runs', {}).get('dev.T1', {}).get('cmd'),
                   'params': None}
    plan = dict(format='kcbs-sealed-run-plan/1', mode=ctx['mode'], created=now(),
                written_before='any method run and any opening of truth',
                root=str(Path(ctx['root']).resolve()), repo=str(Path(ctx['repo']).resolve()),
                git_head=git(ctx['repo'], 'rev-parse', 'HEAD'),
                amendment=dict(path=AMENDMENT_REL, sha256=ctx.get('amendment_sha256'),
                               commit=git(ctx['repo'], 'log', '-1', '--format=%H', '--', AMENDMENT_REL)),
                constants=c, inputs=dict(path=rel_or_abs(ctx['inputs'], ctx['root']), sha256=ctx['inputs_sha256']),
                truth=dict(path=rel_or_abs(ctx['truth'], ctx['root']), sha256=ctx['truth_sha256'],
                           use='opened once by the scorer after every prediction file is hashed'),
                thresholds=dict(path=c['thresholds']['path'], sha256=c['thresholds']['sha256']),
                evaluator=dict(path=rel_or_abs(ctx['evaluator'], ctx['root']), sha256=sha256_file(ctx['evaluator'])),
                acoustic_subsample=sub, chunk_files_sha256=chunk_hashes,
                jobs=jobs, workers=c['workers'], deadline_epoch=deadline_epoch,
                deadline_utc=dt.datetime.fromtimestamp(deadline_epoch, dt.timezone.utc).isoformat(),
                freeze_commands=freeze_cmds, stage_s_commands=STAGE_S_COMMANDS,
                protected=[dict(path=rel_or_abs(p, ctx['root']), mode=format(m, '#05o'), kind=k, required=r)
                           for p, m, k, r in ctx['protected']],
                nice=ctx['nice'], **extra)
    return plan


def write_plan(run_dir, plan):
    path = Path(run_dir)/'plan.json'
    if path.exists():
        raise Refused(f'{path} exists; use --resume')
    write_json(path, plan)
    sha = sha256_file(path)
    (Path(run_dir)/'plan.sha256').write_text(f'{sha}  plan.json\n')
    return sha


def method_phase(ctx, plan, log):
    """Protect, canary, run jobs, always restore."""
    run_dir = Path(ctx['run_dir'])
    journal = run_dir/'protect.journal.json'
    runner = JobRunner(ctx, plan, log)
    interrupted = []

    def on_signal(signum, frame):
        interrupted.append(signum)
        raise KeyboardInterrupt(f'signal {signum}')
    old = {s: signal.signal(s, on_signal) for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP)}
    try:
        protect(ctx['protected'], journal, log)
        run_canary(run_dir, ctx['canary_fail'], ctx['canary_read'], log)
        runner.run()
    except BaseException as ex:
        runner.kill_all(f'driver interrupted: {ex!r}')
        log.event('method-phase-aborted', reason=repr(ex))
        raise
    finally:
        bad = restore(journal, log) if journal.exists() else []
        for s, h in old.items():
            signal.signal(s, h)
        if bad:
            log.event('restore-incomplete', paths=bad)
    if interrupted:
        raise KeyboardInterrupt


# --------------------------------------------------------------------------- self-test

def make_selftest_slice(root, out_dir, n_groups, seed):
    """A live.T1 slice: all rows kept, targets/labels cleared outside n_groups drawn target groups."""
    paths = {k: Path(root)/LIVE[k][0] for k in LIVE}
    for k, p in paths.items():
        if sha256_file(p) != LIVE[k][1]:
            raise Refused(f'live.T1 {k} hash mismatch (seal {LIVE[k][1]})')
    with np.load(paths['inputs']) as d:
        inp = {k: d[k] for k in d.files}
    with np.load(paths['truth']) as d:
        tr = {k: d[k] for k in d.files}
    lab = np.flatnonzero(inp['target'].any(axis=1))
    keep = np.sort(np.random.default_rng(seed).choice(lab, size=min(n_groups, len(lab)), replace=False))
    mask = np.zeros(len(inp['group_id']), bool)
    mask[keep] = True
    inp['target'] = inp['target'] & mask[:, None]
    inp['labelled'] = inp['labelled'] & mask
    tr['target'] = tr['target'] & mask[:, None]
    tr['truth'] = np.where(tr['target'], tr['truth'], -1).astype(tr['truth'].dtype)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    ip, tp = out_dir/'selftest.T1.inputs.npz', out_dir/'selftest.T1.truth.npz'
    np.savez_compressed(ip, **inp)
    np.savez_compressed(tp, **tr)
    return ip, tp, [str(inp['group_id'][i]) for i in keep]


def selftest_sandbox(run_dir, truth_path):
    """Stand-ins for every class of protected path, plus files that must stay readable."""
    sb = Path(run_dir)/'sandbox'
    ents, must_fail, must_read = [(Path(truth_path), 0o000, 'truth file', True)], [], []
    for d in ('keys', 'reference', 'salvage', 'dumps', 'label-M'):
        (sb/d).mkdir(parents=True, exist_ok=True)
        (sb/d/'stand-in.bin').write_bytes(b'stand-in label source\n')
        ents.append((sb/d, 0o000, 'label source directory', True))
        must_fail.append((str(sb/d/'stand-in.bin'), 'file'))
    ents.append((sb/'quarantine', 0o000, 'quarantine (optional)', False))
    for d in ('tasks', 'real'):
        (sb/d).mkdir(parents=True, exist_ok=True)
    (sb/'tasks'/'stand-in-sealed.T0.inputs.npz').write_bytes(b'sealed stand-in\n')
    (sb/'real'/'stand-in-test-label.npz').write_bytes(b'test label stand-in\n')
    (sb/'real'/'stand-in-dev-label.npz').write_bytes(b'dev label stand-in\n')
    ents.insert(1, (sb/'tasks'/'stand-in-sealed.T0.inputs.npz', 0o000, 'sealed task file', True))
    ents.insert(2, (sb/'real'/'stand-in-test-label.npz', 0o000, 'test label file', True))
    ents += [(sb/'tasks', 0o111, 'directory: no listing', True), (sb/'real', 0o111, 'directory: no listing', True)]
    must_read.append(str(sb/'real'/'stand-in-dev-label.npz'))
    for p, mode, kind, _ in ents:
        must_fail.append((str(p), 'dir' if ('director' in kind or 'quarantine' in kind) else 'file'))
    return ents, must_fail, must_read


# --------------------------------------------------------------------------- top-level modes

def base_ctx(args, mode):
    repo = REPO
    root = Path(args.root).resolve() if args.root else repo
    constants, diffs = read_constants(repo)
    split = load_json(root/constants['split_json']['path'])
    ctx = dict(mode=mode, repo=repo, root=root, constants=constants, constants_diffs=diffs, split=split,
               nice=args.nice, amendment_sha256=getattr(args, 'amendment_sha256', None), poll=POLL_SECONDS)
    ctx['evaluator'] = root/constants['evaluator']['path']
    ctx['thresholds_path'] = root/constants['thresholds']['path']
    return ctx


def print_json(obj):
    print(json.dumps(obj, indent=1, default=_json_default))


def cmd_dry_run(args):
    ctx = base_ctx(args, 'dry-run')
    c = ctx['constants']
    with sealed_guard(ctx['root'], ctx['split']):
        checks, blockers = preflight(ctx, open_sealed=False)
        if ctx['constants_diffs']:
            blockers.append(f"amendment constants differ from the driver: {ctx['constants_diffs']}")
        run_dir = Path(args.run_dir) if args.run_dir else ctx['root']/'work/sealed-test'/'run-<UTC>'
        sub = dict(status='deferred: drawn from the TEST inputs at run time', seed=c['acoustic_subsample']['seed'],
                   per_capture=c['acoustic_subsample']['per_capture'], chunk_size=c['acoustic_subsample']['chunk_size'],
                   expected_groups=sum(min(c['acoustic_subsample']['per_capture'], cap['labelled'])
                                       for cap in ctx['split']['splits'][c['split']]['captures']))
        n_chunks = -(-sub['expected_groups']//c['acoustic_subsample']['chunk_size'])
        fake = dict(chunks=[[f'<chunk {i + 1} groups>'] for i in range(n_chunks)])
        inputs_arg = c['inputs']
        jobs = build_jobs(c, ctx['root'], inputs_arg, run_dir, fake, c['methods'], DRIVER_REL, c['evaluator']['path'], None)
        flag_problems = check_job_flags(ctx['root'], jobs)
        blockers += flag_problems
        prot = protected_entries(ctx['root'], c, ctx['split'])
        tf = ctx['split']['task_files'][f"{c['split']}.{c['task']}"]
        out = dict(mode='dry-run', created=now(), root=str(ctx['root']), repo=str(ctx['repo']),
                   git_head=git(ctx['repo'], 'rev-parse', 'HEAD'),
                   sealed_files=dict(inputs=tf['inputs'], truth=tf['truth'], note='named only; never opened in a dry run'),
                   test_counts=dict(groups=tf['groups'], target_groups=tf['target_groups'], items=tf['items'],
                                    strict_items=tf['strict_items']),
                   acoustic_subsample=sub, deadline_hours=c['deadline_hours'], workers=c['workers'],
                   jobs=[dict(name=j['name'], argv=j['argv']) for j in jobs],
                   protected=[dict(path=rel_or_abs(p, ctx['root']), mode=format(m, '#05o'), kind=k, required=r) for p, m, k, r in prot],
                   checks=checks, blockers=blockers, ready=not blockers)
    if args.out:
        write_json(args.out, out)
    summary = dict(ready=not blockers, blockers=blockers,
                   manifest_status=dict(Counter(r['status'] for r in checks['manifest'])),
                   evaluator_api=checks.get('evaluator_api', {}).get('identical'), jobs=len(jobs))
    if args.verbose:
        print_json(out)
    else:
        for j in jobs:
            print('JOB', j['name'], ' '.join(j['argv']))
        for p in out['protected']:
            print('PROTECT', p['mode'], p['path'], f"({p['kind']})")
        for r in checks['manifest']:
            if r['status'] != 'ok':
                print('CHECK', r['status'], r['path'])
        print_json(summary)
    return 0 if not blockers else 3


def selected_methods(args):
    if args.self_test_methods == 'all':
        return list(DEFAULT_CONSTANTS['methods'])
    return [m for m in args.self_test_methods.split(',') if m]


def cmd_self_test(args):
    ctx = base_ctx(args, 'self-test')
    c = dict(ctx['constants'])
    stamp = dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    run_dir = Path(args.run_dir) if args.run_dir else ctx['root']/'work/sealed-test'/f'selftest-{stamp}'
    if run_dir.exists() and any(run_dir.iterdir()):
        raise Refused(f'{run_dir} is not empty')
    log = Logger(run_dir)
    ctx['run_dir'] = run_dir
    log.event('self-test-start', root=str(ctx['root']), repo=str(ctx['repo']))
    with sealed_guard(ctx['root'], ctx['split']):
        checks, blockers = preflight(ctx, open_sealed=False)
        if ctx['constants_diffs']:
            blockers.append(f"amendment constants differ from the driver: {ctx['constants_diffs']}")
        log.event('preflight', blockers=blockers, manifest=dict(Counter(r['status'] for r in checks['manifest'])),
                  evaluator_api=checks['evaluator_api'].get('identical'))
        write_json(run_dir/'preflight.json', dict(checks=checks, blockers=blockers))
        if blockers:
            raise Refused(blockers)
        ip, tp, groups = make_selftest_slice(ctx['root'], run_dir/'slice', args.self_test_groups, args.self_test_seed)
        ctx.update(inputs=ip, truth=tp, inputs_sha256=sha256_file(ip), truth_sha256=sha256_file(tp),
                   split_name='live', task='T1')
        emp = load_module(ctx['evaluator'], 'eval_mask_predictions_driver')
        ctx['emp'] = emp
        inputs = emp.load_npz(ip)
        ctx['inputs_arrays'] = inputs
        all_t = target_groups(inputs)
        a = c['acoustic_subsample']
        sub = draw_acoustic_subsample(inputs['group_id'], inputs['capture'], inputs['target'], a['seed'],
                                      args.self_test_per_capture or a['per_capture'],
                                      args.self_test_chunk_size or a['chunk_size'])
        chunk_hashes = write_chunk_files(run_dir, sub, all_t)
        methods = selected_methods(args)
        jobs = build_jobs(c, ctx['root'], str(ip), run_dir, sub, methods, Path(__file__).resolve(), str(ctx['evaluator']), all_t)
        problems = check_job_flags(ctx['root'], jobs)
        if problems:
            raise Refused(problems)
        ctx['expect'] = {j['name']: expected_items(inputs, all_t if j['expect'] == 'all' else j['expect']) for j in jobs}
        ents, must_fail, must_read = selftest_sandbox(run_dir, tp)
        must_read = [str(ip)] + must_read + [str(ctx['root']/cap['output']['path'])
                                              for cap in ctx['split']['splits']['dev']['captures']]
        ctx.update(protected=ents, canary_fail=must_fail, canary_read=must_read)
        deadline = time.time() + 3600*min(c['deadline_hours'], args.self_test_deadline_hours)
        plan = make_plan(ctx, sub, jobs, chunk_hashes, deadline,
                         dict(self_test=dict(groups=groups, methods=methods, source={k: v[0] for k, v in LIVE.items()})))
        if args.self_test_workers:
            plan['workers'] = args.self_test_workers
        plan_sha = write_plan(run_dir, plan)
        plan['plan_sha256'] = plan_sha
        log.event('plan-written', sha256=plan_sha, jobs=len(jobs))
        method_phase(ctx, plan, log)
        preds = build_predictions(ctx, plan, log)
        post = verify_manifest(ctx['root'], [r for r in checks['manifest'] if not r['sealed']], False)
        log.event('post-run-hash-check', mismatches=[r['path'] for r in post if r['status'] not in ('ok', 'placeholder')
                                                      and r['required'] and r['path'] != c['evaluator']['path']])
        report = score_all(ctx, plan, preds, log)
        cal = calibrate_audit_dev(ctx['root'], c, ctx['split'], run_dir/'audit-dev', log=log.say)
        write_json(run_dir/'audit-dev.json', cal)
        report['audit_dev_calibration'] = cal
        write_json(run_dir/'report.json', report)
    log.event('self-test-end', status='ok')
    print_summary(report)
    return 0


def print_summary(report):
    print(f"== {report['mode']} report: {report['items']} items, {report['groups']} groups")
    for name, s in report['results'].items():
        if 'rows' not in s:
            print(f'{name:22s} {s.get("status")}')
            continue
        P = s['rows']['pooled']
        c = P.get('0.995', {})
        print(f"{name:22s} provided {P['provided']:5d}/{P['items']:5d} top1 {P.get('top1')} log2 {P.get('mean_log2_loss')} "
              f"bytes@995 {c.get('bytes', {}).get('called')}/{c.get('bytes', {}).get('correct')} "
              f"bits@995 {c.get('bits', {}).get('called')} ({c.get('bits', {}).get('precision')})")
    print(json.dumps(report['decisions'], indent=1, default=_json_default))


def cmd_run(args, resume_dir=None):
    ctx = base_ctx(args, 'run')
    c = ctx['constants']
    if ctx['constants_diffs']:
        raise Refused(f"amendment constants differ from the driver: {ctx['constants_diffs']}")
    if not args.confirm_sealed_run:
        raise Refused('the sealed run needs --confirm-sealed-run')
    root = ctx['root']
    if resume_dir:
        run_dir = Path(resume_dir)
        plan = load_json(run_dir/'plan.json')
        sha = (run_dir/'plan.sha256').read_text().split()[0]
        if sha256_file(run_dir/'plan.json') != sha:
            raise Refused('plan.json does not match plan.sha256')
        if (run_dir/'report.json').exists() or any(r['event'] == 'truth-open' for r in Logger(run_dir, False).records()):
            raise Refused('this run has already opened truth; it cannot be resumed')
        plan['plan_sha256'] = sha
        ctx['amendment_sha256'] = plan['amendment']['sha256']
    else:
        stamp = dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        run_dir = Path(args.run_dir) if args.run_dir else root/'work/sealed-test'/f'run-{stamp}'
        if run_dir.exists() and any(run_dir.iterdir()):
            raise Refused(f'{run_dir} is not empty')
    log = Logger(run_dir)
    ctx['run_dir'] = run_dir
    log_run_index(root, dict(event='start', run_dir=str(run_dir), resume=bool(resume_dir), amendment_sha256=ctx['amendment_sha256']))
    status = 'refused'
    try:
        checks, blockers = preflight(ctx, open_sealed=True, log=log)
        write_json(run_dir/('preflight.resume.json' if resume_dir else 'preflight.json'), dict(checks=checks, blockers=blockers))
        log.event('preflight', blockers=blockers, manifest=dict(Counter(r['status'] for r in checks['manifest'])))
        if blockers:
            raise Refused(blockers)
        tf = ctx['split']['task_files'][f"{c['split']}.{c['task']}"]
        ctx.update(inputs=root/c['inputs'], truth=root/c['truth'], inputs_sha256=tf['inputs']['sha256'],
                   truth_sha256=tf['truth']['sha256'], split_name=c['split'], task=c['task'])
        emp = load_module(ctx['evaluator'], 'eval_mask_predictions_driver')
        ctx['emp'] = emp
        inputs = emp.load_npz(ctx['inputs'])
        ctx['inputs_arrays'] = inputs
        all_t = target_groups(inputs)
        prot = protected_entries(root, c, ctx['split'])
        fail, read = canary_targets(root, c, ctx['split'], prot)
        ctx.update(protected=prot, canary_fail=fail, canary_read=read)
        if not resume_dir:
            a = c['acoustic_subsample']
            sub = draw_acoustic_subsample(inputs['group_id'], inputs['capture'], inputs['target'], a['seed'],
                                          a['per_capture'], a['chunk_size'])
            chunk_hashes = write_chunk_files(run_dir, sub, all_t)
            jobs = build_jobs(c, root, c['inputs'], run_dir, sub, c['methods'], DRIVER_REL, c['evaluator']['path'], all_t)
            problems = check_job_flags(root, jobs)
            if problems:
                raise Refused(problems)
            deadline = time.time() + 3600*c['deadline_hours']
            plan = make_plan(ctx, sub, jobs, chunk_hashes, deadline, {})
            plan['plan_sha256'] = write_plan(run_dir, plan)
            log.event('plan-written', sha256=plan['plan_sha256'], jobs=len(jobs))
        ctx['expect'] = {j['name']: expected_items(inputs, all_t if j['expect'] == 'all' else j['expect'])
                         for j in plan['jobs']}
        status = 'methods'
        method_phase(ctx, plan, log)
        preds = build_predictions(ctx, plan, log)
        post = verify_manifest(root, [r for r in checks['manifest'] if r['path'] != c['truth']], True)
        bad = [r['path'] for r in post if r['status'] != 'ok' and r['required']]
        log.event('post-run-hash-check', mismatches=bad)
        if bad:
            raise Refused(f'inputs changed during the run: {bad}')
        status = 'scoring'
        report = score_all(ctx, plan, preds, log)
        status = 'complete'
        print_summary(report)
        return 0
    except BaseException as ex:
        status = f'{status} phase failed: {ex!r}'[:500]
        raise
    finally:
        log_run_index(root, dict(event='end', run_dir=str(run_dir), status=status))


def cmd_restore(args):
    run_dir = Path(args.restore_permissions)
    log = Logger(run_dir)
    bad = restore(run_dir/'protect.journal.json', log)
    print_json(dict(restored=not bad, failed=bad))
    return 0 if not bad else 1


def cmd_calibrate(args):
    ctx = base_ctx(args, 'calibrate')
    out = Path(args.out or (ctx['root']/'work/sealed-test'/'audit-dev'))
    out.mkdir(parents=True, exist_ok=True)
    with sealed_guard(ctx['root'], ctx['split']):
        res = calibrate_audit_dev(ctx['root'], ctx['constants'], ctx['split'], out)
    write_json(out/'audit-dev.json', res)
    print_json({k: dict(counts=v.get('counts'), contradicted=v.get('contradicted'), period=v.get('period_estimated'))
                for k, v in res.items()})
    return 0


def cmd_threshold_bound(args):
    ctx = base_ctx(args, 'threshold-bound')
    with sealed_guard(ctx['root'], ctx['split']):
        emp = load_module(ctx['evaluator'], 'eval_mask_predictions_driver')
        res = threshold_bound(ctx['root'], ctx['constants'], ctx['split'], emp)
    if args.out:
        write_json(args.out, res)
    for m, r in res['methods'].items():
        print(f"{m:18s} reproduces={r['reproduces_registered']} audited items in fit={r['audited_items_in_fit']} "
              f"difference={r['difference']}")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument('--dry-run', action='store_true')
    mode.add_argument('--self-test', action='store_true')
    mode.add_argument('--run', action='store_true')
    mode.add_argument('--resume', type=Path, metavar='RUN_DIR')
    mode.add_argument('--restore-permissions', type=Path, metavar='RUN_DIR')
    mode.add_argument('--calibrate-audit-dev', action='store_true')
    mode.add_argument('--threshold-bound', action='store_true')
    mode.add_argument('--internal-modeprior', action='store_true', help=argparse.SUPPRESS)
    ap.add_argument('--root', type=Path, help='data root holding work/ (default: this checkout; must equal it for --run)')
    ap.add_argument('--run-dir', type=Path)
    ap.add_argument('--amendment-sha256')
    ap.add_argument('--confirm-sealed-run', action='store_true')
    ap.add_argument('--nice', type=int, default=10)
    ap.add_argument('--out', type=Path)
    ap.add_argument('--verbose', action='store_true')
    ap.add_argument('--self-test-groups', type=int, default=10)
    ap.add_argument('--self-test-seed', type=int, default=20261130)
    ap.add_argument('--self-test-methods', default='rule-prior', help="comma list or 'all' (ModePrior always runs)")
    ap.add_argument('--self-test-per-capture', type=int)
    ap.add_argument('--self-test-chunk-size', type=int)
    ap.add_argument('--self-test-deadline-hours', type=float, default=2.0)
    ap.add_argument('--self-test-workers', type=int, help='self-test only: concurrent method processes')
    ap.add_argument('--inputs', type=Path, help=argparse.SUPPRESS)
    ap.add_argument('--evaluator', type=Path, help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    try:
        if a.internal_modeprior:
            internal_modeprior(a.inputs, a.evaluator, a.out)
            return 0
        if a.dry_run:
            return cmd_dry_run(a)
        if a.self_test:
            return cmd_self_test(a)
        if a.run:
            return cmd_run(a)
        if a.resume:
            return cmd_run(a, resume_dir=a.resume)
        if a.restore_permissions:
            return cmd_restore(a)
        if a.calibrate_audit_dev:
            return cmd_calibrate(a)
        if a.threshold_bound:
            return cmd_threshold_bound(a)
    except Refused as ex:
        print('REFUSED:', file=sys.stderr)
        for r in ex.reasons:
            print('  -', r, file=sys.stderr)
        return 3
    return 2


if __name__ == '__main__':
    sys.exit(main())
