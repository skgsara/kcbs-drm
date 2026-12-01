"""Driver for the A3.S-fill study (mode-aware role-1 fill + A3.S Stage 1) in A1's steady-state harness.

Registered run (protocol.md section 5; refuses unless the study is frozen and committed, and while E1 runs):
    PYTHONDONTWRITEBYTECODE=1 python3 examples/dec01/a3s-fill/scripts/run_fill.py --registered \
        [--sources a,b,...] [--workers 1] [--tmp DIR] [--allow-beside-e1]
  * protocol.md, MANIFEST.sha256 and every pinned tracked file must be committed in git and unmodified, and the
    strict hash preflight (scripts/preflight.py) must pass;
  * E1 gate: refuses while any process whose command line contains 'e1_adapter' is running (pgrep -f e1_adapter;
    this process and its ancestors excluded).  Registered runs are scheduled after E1 finishes, so the memo's cap
    of 3 concurrent workers holds.  --allow-beside-e1 overrides the gate (then only --workers 1); it is recorded in
    run_log.jsonl and in every record written by that invocation, and it is a departure that needs the owner's
    explicit OK (protocol section 10);
  * sources: the nine registered syn-dev eval streams only (default all), read by explicit path;
  * before any decoding, the construction checks (fill_lib.check_construction) and the leak-test positive control
    must pass on the source; otherwise nothing is decoded and results/registered/<source>.FAILED.json is written;
  * writes results/registered/<source>.json per source (atomically) and never overwrites one.  A crash or container
    restart loses at most the sources in progress: rerunning the same command decodes only the sources without a
    file (every source is deterministic);
  * incomplete-run rule (protocol section 5): every start of a source is logged as an 'attempt' line in
    results/registered/run_log.jsonl.  A source whose stream hash does not match gets a FAILED record at once.  A
    source that raises an error has the traceback logged; a source that has not completed after MAX_ATTEMPTS (3)
    attempts (errors, or kills by container restarts) gets a FAILED record (reason and tracebacks).  Any FAILED
    record makes both outcomes INVALID in the summary.
  Each invocation appends start and end lines to results/registered/run_log.jsonl.

Code checks (before the freeze; never a registered measurement):
    run_fill.py --codecheck NAME --pool prior --source librivox-ko-hyun-02 --groups 10 [--tmp DIR]
        every strategy of the plan on the first 10 groups of a PRIOR-pool stream (not registered data)
    run_fill.py --codecheck NAME --pool eval --source nov27-programme --a1-only [--tmp DIR]
        only A1's published strategies (conceal, r1_donor, r1_exact) and A1's calibration grid, on a whole eval
        stream, to reproduce A1's steady.json rows (control C1).  New strategies can never run on eval streams here.
  Writes results/codecheck_NAME.json (never overwritten).
"""
import argparse
import json
import os
import platform
import subprocess
import sys
import tempfile
import time
import traceback
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from pathlib import Path

sys.dont_write_bytecode = True
for _v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[_v] = '1'      # one CPU per process (budget and determinism); set before numpy loads
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402
import fill_lib as fl  # noqa: E402
import preflight  # noqa: E402

RESULTS = fl.STUDY / 'results'
REG_DIR = RESULTS / 'registered'
PROTOCOL = preflight.REL + '/protocol.md'
MANIFEST_REL = preflight.REL + '/MANIFEST.sha256'
MAX_ATTEMPTS = 3                  # a source not completed after 3 attempts gets a FAILED record (protocol section 5)
E1_PATTERN = 'e1_adapter'         # the registered E1 run (examples/dec01/a3t-v2-e1/scripts/e1_adapter.py)


def utc():
    return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())


def git(*args):
    return subprocess.run(['git', '-C', str(fl.ROOT)] + list(args), capture_output=True, text=True)


def committed_unmodified(rel):
    """True if rel is tracked, present in HEAD and identical to HEAD in the working tree (a3t-v2 pattern)."""
    return (git('ls-files', '--error-unmatch', rel).returncode == 0 and
            git('cat-file', '-e', 'HEAD:' + rel).returncode == 0 and
            git('diff', '--quiet', 'HEAD', '--', rel).returncode == 0)


def enc(o):
    if hasattr(o, 'tolist'):
        return o.tolist()
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    return str(o)


def write_json(path, obj):
    tmp = path.with_suffix(path.suffix + '.partial')
    tmp.write_text(json.dumps(obj, indent=1, default=enc))
    os.replace(tmp, path)


def versions():
    import scipy
    from importlib.metadata import version
    return dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
                pystoi=version('pystoi'), evs_dec_sha256=preflight.sha256(fl.EVS_DEC))


def registered_gate():
    """Refuse unless the study is frozen: protocol, manifest and pinned tracked files committed and unmodified,
    and the strict preflight passing.  Returns the registration receipt.  Used by the driver and by the registered
    summarizer."""
    need = [MANIFEST_REL] + [e for e in preflight.FROZEN if e.startswith(preflight.TRACKED_PREFIXES)]
    assert PROTOCOL in need
    bad = [p for p in need if not committed_unmodified(p)]
    if bad:
        sys.exit('registered run refused: not committed in git or modified since HEAD: %s' % ', '.join(bad))
    pre = preflight.check(strict=True)
    return dict(protocol=PROTOCOL, protocol_sha256=preflight.sha256(fl.ROOT / PROTOCOL),
                manifest_sha256=pre['manifest_sha256'], git_head=git('rev-parse', 'HEAD').stdout.strip(),
                committed_unmodified_checked=need, preflight=pre)


# ------------------------------------------------------------------------------------------------- E1 gate
def _ancestors():
    """PIDs of this process and its ancestors (they are never counted as an E1 process)."""
    out, pid = set(), os.getpid()
    while pid > 1 and pid not in out:
        out.add(pid)
        try:
            pid = int(Path('/proc/%d/stat' % pid).read_text().rsplit(')', 1)[1].split()[1])
        except (OSError, ValueError, IndexError):
            break
    return out


def e1_processes():
    """Processes matching `pgrep -f e1_adapter` other than this process and its ancestors, as
    [{pid, cmdline}], or None if the check cannot be made (pgrep missing or failing)."""
    try:
        p = subprocess.run(['pgrep', '-f', E1_PATTERN], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    if p.returncode not in (0, 1):                     # 1: no process matched
        return None
    skip = _ancestors()
    out = []
    for tok in p.stdout.split():
        pid = int(tok)
        if pid in skip:
            continue
        try:
            cmd = Path('/proc/%d/cmdline' % pid).read_bytes().replace(b'\0', b' ').decode(errors='replace').strip()
        except OSError:
            continue                                   # exited meanwhile
        out.append(dict(pid=pid, cmdline=cmd[:300]))
    return out


def e1_gate(allow, workers, procs):
    """Registered runs are scheduled after E1 finishes (protocol section 5).  Refuse while E1 runs unless allow
    (--allow-beside-e1, a departure needing the owner's explicit OK), and then only with 1 worker.  procs is the
    output of e1_processes() (None = the check could not be made, which also refuses without allow)."""
    rec = dict(checked_utc=utc(), pattern='pgrep -f ' + E1_PATTERN, e1_processes=procs, allow_beside_e1=bool(allow),
               departure=bool(allow))
    if allow:
        rec['departure_text'] = ('--allow-beside-e1 was given: this run may overlap E1, beyond the memo\'s cap of 3 '
                                 'concurrent workers. A departure that needs the owner\'s explicit OK.')
    if procs is None and not allow:
        sys.exit('registered run refused: cannot check for a running E1 (pgrep -f %s failed). Registered runs are '
                 'scheduled after E1 finishes (protocol section 5).' % E1_PATTERN)
    if procs and not allow:
        sys.exit('registered run refused: E1 is running (%s). Registered runs are scheduled after E1 finishes '
                 '(protocol section 5); --allow-beside-e1 overrides this and is a departure that needs the owner\'s '
                 'explicit OK.' % ', '.join('pid %d' % p['pid'] for p in procs))
    if allow and workers != 1:
        sys.exit('registered run refused: --allow-beside-e1 permits --workers 1 only')
    return rec


# ------------------------------------------------------------------------------------------------- run log
def log_event(reg_dir, event, **kw):
    """Append one JSON line to run_log.jsonl (one write call per line)."""
    line = json.dumps(dict(event=event, utc=utc(), pid=os.getpid(), **kw), default=enc) + '\n'
    with open(Path(reg_dir) / 'run_log.jsonl', 'a') as fh:
        fh.write(line)


def read_log(reg_dir):
    p = Path(reg_dir) / 'run_log.jsonl'
    if not p.exists():
        return []
    out = []
    for line in p.read_text().splitlines():
        try:
            out.append(json.loads(line))
        except ValueError:
            out.append(dict(event='unreadable_line', text=line[:200]))   # a line cut by a kill; kept, counted
    return out


def attempts_of(reg_dir, name):
    """(attempt count, logged tracebacks) of source `name` so far."""
    lines = read_log(reg_dir)
    n = sum(1 for e in lines if e.get('event') == 'attempt' and e.get('source') == name)
    errs = [e.get('traceback') for e in lines if e.get('event') == 'attempt_error' and e.get('source') == name]
    return n, errs


def write_failed(reg_dir, name, reg, reason, detail, attempt, errors=(), **extra):
    rec = dict(study='a3s-fill', mode='registered', source=name, failure_reason=reason, detail=detail,
               attempt=attempt, errors=list(errors), registration=reg, versions=versions(), written_utc=utc())
    rec.update(extra)
    write_json(Path(reg_dir) / ('%s.FAILED.json' % name), rec)
    return name, 'FAILED (%s): %s' % (reason, detail)


def one_source(args):
    name, reg, tmp_root, reg_dir = args
    reg_dir = Path(reg_dir)
    out = reg_dir / ('%s.json' % name)
    failed = reg_dir / ('%s.FAILED.json' % name)
    if failed.exists():
        return name, 'failed earlier (%s)' % failed.name
    if out.exists():
        return name, 'exists'
    prior, errs = attempts_of(reg_dir, name)
    if prior >= MAX_ATTEMPTS:
        return write_failed(reg_dir, name, reg, 'incomplete', 'not completed after %d attempts' % prior, prior, errs)
    attempt = prior + 1
    log_event(reg_dir, 'attempt', source=name, attempt=attempt)
    try:
        path = fl.STREAMS_EVAL / ('%s.npz' % name)
        sha = preflight.sha256(path)
        if sha != fl.SOURCE_SHA256[name]:
            return write_failed(reg_dir, name, reg, 'sha256_mismatch', 'stream sha256 %s != registered %s'
                                % (sha, fl.SOURCE_SHA256[name]), attempt, errs, stream_sha256=sha)
        t0 = time.time()
        frames = np.load(path)['frames']
        strategies = fl.plan(name)
        ok, report = fl.check_construction(frames, name, strategies)
        pos = fl.leak_positive_control(frames, name)
        rec = dict(study='a3s-fill', mode='registered', source=name, stream=str(path.relative_to(fl.ROOT)),
                   stream_sha256=sha, registration=reg, versions=versions(), construction_ok=ok,
                   leak_positive_control_ok=pos, construction=report, attempt=attempt, started_utc=utc())
        if not (ok and pos):
            rec.update(failure_reason='construction', detail='pre-decode checks failed; nothing decoded',
                       errors=errs, written_utc=utc())
            write_json(failed, rec)
            return name, 'FAILED (construction): pre-decode checks failed; nothing decoded'
        rec['describe'] = fl.describe(frames)
        with tempfile.TemporaryDirectory(dir=tmp_root) as tmp:
            rows, info = fl.run_source(name, path, tmp, strategies)
        rec.update(rows=rows, info=info, seconds=round(time.time() - t0, 1), finished_utc=utc())
        write_json(out, rec)
        return name, 'ok %.1fs (attempt %d)' % (rec['seconds'], attempt)
    except Exception:
        tb = traceback.format_exc()
        log_event(reg_dir, 'attempt_error', source=name, attempt=attempt, traceback=tb[-4000:])
        if attempt >= MAX_ATTEMPTS:
            return write_failed(reg_dir, name, reg, 'error', 'error on attempt %d of %d' % (attempt, MAX_ATTEMPTS),
                                attempt, errs + [tb[-4000:]])
        return name, 'error on attempt %d of %d (rerun the same command): %s' % (
            attempt, MAX_ATTEMPTS, tb.strip().splitlines()[-1][:200])


def codecheck(a):
    out = RESULTS / ('codecheck_%s.json' % a.codecheck)
    if out.exists():
        sys.exit('%s exists; refusing to overwrite' % out)
    if a.pool == 'prior':
        if a.source not in fl.CODECHECK_PRIOR_SHA256 or a.a1_only or not a.groups:
            sys.exit('--pool prior: one of %s, with --groups K and without --a1-only' % sorted(fl.CODECHECK_PRIOR_SHA256))
        path, want = fl.STREAMS_PRIOR / ('%s.npz' % a.source), fl.CODECHECK_PRIOR_SHA256[a.source]
        strategies = fl.plan(a.source)
    elif a.pool == 'eval':
        if a.source not in fl.SOURCES or not a.a1_only or a.groups:
            sys.exit('--pool eval: a registered source, whole stream, with --a1-only (A1 strategies only)')
        path, want = fl.STREAMS_EVAL / ('%s.npz' % a.source), fl.SOURCE_SHA256[a.source]
        strategies = [(s, 0) for s in fl.A1_STRATEGIES] + [(f'erasure_{q}', d) for q in fl.ERASURE for d in (0, 1, 2)]
    else:
        sys.exit('--pool prior|eval')
    sha = preflight.sha256(path)
    if sha != want:
        sys.exit('%s: sha256 %s != %s' % (path, sha, want))
    t0 = time.time()
    frames = np.load(path)['frames']
    if a.groups:
        frames = frames[:a.groups * 60]
    ok, report = fl.check_construction(frames, a.source, strategies)
    pos = fl.leak_positive_control(frames, a.source)
    rec = dict(study='a3s-fill', mode='codecheck', name=a.codecheck, pool=a.pool, source=a.source,
               groups=a.groups, stream=str(path.relative_to(fl.ROOT)), stream_sha256=sha,
               preflight=preflight.check(strict=False), git_head=git('rev-parse', 'HEAD').stdout.strip(),
               versions=versions(), construction_ok=ok, leak_positive_control_ok=pos, construction=report)
    if not (ok and pos):
        write_json(out, rec)
        sys.exit('construction checks failed; nothing decoded (%s)' % out)
    rec['describe'] = fl.describe(frames)
    with tempfile.TemporaryDirectory(dir=a.tmp) as tmp:
        rows, info = fl.run_source(a.source, path, tmp, strategies, groups=a.groups or None,
                                   log=lambda s: print(s, flush=True))
    rec.update(rows=rows, info=info, seconds=round(time.time() - t0, 1))
    write_json(out, rec)
    print('wrote %s (%d rows, %.1fs)' % (out.relative_to(fl.ROOT), len(rows), rec['seconds']))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--registered', action='store_true')
    ap.add_argument('--sources', default='')
    ap.add_argument('--workers', type=int, default=1)
    ap.add_argument('--tmp', default=None, help='parent directory for temporary decoder files (default: system)')
    ap.add_argument('--allow-beside-e1', action='store_true',
                    help='run although E1 is running (1 worker only); a departure needing the owner\'s explicit OK')
    ap.add_argument('--codecheck', default='')
    ap.add_argument('--pool', default='')
    ap.add_argument('--source', default='')
    ap.add_argument('--groups', type=int, default=0)
    ap.add_argument('--a1-only', action='store_true')
    a = ap.parse_args()
    if a.registered == bool(a.codecheck):
        sys.exit('choose exactly one of --registered or --codecheck NAME')
    if a.codecheck:
        if a.allow_beside_e1:
            sys.exit('--allow-beside-e1 applies to --registered only')
        return codecheck(a)
    if not 1 <= a.workers <= 2:
        sys.exit('--workers 1 or 2 (2 only after E1 has finished)')
    reg = registered_gate()
    reg['e1_gate'] = e1_gate(a.allow_beside_e1, a.workers, e1_processes())
    names = [s for s in a.sources.split(',') if s] or list(fl.SOURCES)
    if not set(names) <= set(fl.SOURCES) or len(set(names)) != len(names):
        sys.exit('--sources must be distinct registered sources: %s' % ', '.join(fl.SOURCES))
    REG_DIR.mkdir(parents=True, exist_ok=True)
    log_event(REG_DIR, 'start', sources=names, workers=a.workers, git_head=reg['git_head'],
              manifest_sha256=reg['manifest_sha256'], protocol_sha256=reg['protocol_sha256'],
              allow_beside_e1=bool(a.allow_beside_e1), e1_gate=reg['e1_gate'])
    jobs = [(n, reg, a.tmp, str(REG_DIR)) for n in names]
    status = {}
    try:
        with ProcessPoolExecutor(a.workers) as ex:
            for name, st in ex.map(one_source, jobs):
                status[name] = st
                print(name, st, flush=True)
    except BrokenProcessPool as e:          # a worker was killed (e.g. out of memory); its attempt is logged
        log_event(REG_DIR, 'end', status=status, error='worker pool broken: %s' % e)
        sys.exit('a worker process died; rerun the same command (attempts are counted, protocol section 5): %s'
                 % json.dumps(status))
    log_event(REG_DIR, 'end', status=status)
    if any(not (st.startswith('ok') or st == 'exists') for st in status.values()):
        sys.exit('not every source completed: %s' % json.dumps(status))


if __name__ == '__main__':
    main()
