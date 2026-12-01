"""Driver for the A3.S-fill study (mode-aware role-1 fill + A3.S Stage 1) in A1's steady-state harness.

Registered run (protocol.md section 5; refuses unless the study is frozen and committed):
    PYTHONDONTWRITEBYTECODE=1 python3 examples/dec01/a3s-fill/scripts/run_fill.py --registered \
        [--sources a,b,...] [--workers 1] [--tmp DIR]
  * protocol.md, MANIFEST.sha256 and every pinned tracked file must be committed in git and unmodified, and the
    strict hash preflight (scripts/preflight.py) must pass;
  * sources: the nine registered syn-dev eval streams only (default all), read by explicit path;
  * before any decoding, the construction checks (fill_lib.check_construction) and the leak-test positive control
    must pass on the source; otherwise nothing is decoded, results/registered/<source>.FAILED.json is written and
    the driver exits nonzero;
  * writes results/registered/<source>.json per source (atomically) and never overwrites one.  A crash or container
    restart loses at most the sources in progress: rerunning the same command decodes only the sources without a
    file (every source is deterministic).  Each invocation appends start and end lines to
    results/registered/run_log.jsonl.  summarize_fill.py requires all nine with the same manifest and protocol hashes.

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
from concurrent.futures import ProcessPoolExecutor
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
PROTOCOL = preflight.REL + '/protocol.md'
MANIFEST_REL = preflight.REL + '/MANIFEST.sha256'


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
    and the strict preflight passing.  Returns the registration receipt."""
    need = [MANIFEST_REL] + [e for e in preflight.FROZEN if e.startswith(preflight.TRACKED_PREFIXES)]
    assert PROTOCOL in need
    bad = [p for p in need if not committed_unmodified(p)]
    if bad:
        sys.exit('registered run refused: not committed in git or modified since HEAD: %s' % ', '.join(bad))
    pre = preflight.check(strict=True)
    return dict(protocol=PROTOCOL, protocol_sha256=preflight.sha256(fl.ROOT / PROTOCOL),
                manifest_sha256=pre['manifest_sha256'], git_head=git('rev-parse', 'HEAD').stdout.strip(),
                preflight=pre)


def one_source(args):
    name, reg, tmp_root = args
    out = RESULTS / 'registered' / ('%s.json' % name)
    failed = RESULTS / 'registered' / ('%s.FAILED.json' % name)
    if failed.exists():
        return name, 'failed earlier (%s)' % failed.name
    if out.exists():
        return name, 'exists'
    path = fl.STREAMS_EVAL / ('%s.npz' % name)
    sha = preflight.sha256(path)
    if sha != fl.SOURCE_SHA256[name]:
        return name, 'sha256 mismatch %s' % sha
    t0 = time.time()
    frames = np.load(path)['frames']
    strategies = fl.plan(name)
    ok, report = fl.check_construction(frames, name, strategies)
    pos = fl.leak_positive_control(frames, name)
    rec = dict(study='a3s-fill', mode='registered', source=name, stream=str(path.relative_to(fl.ROOT)),
               stream_sha256=sha, registration=reg, versions=versions(), construction_ok=ok,
               leak_positive_control_ok=pos, construction=report, started_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ',
                                                                                          time.gmtime()))
    if not (ok and pos):
        write_json(failed, rec)
        return name, 'construction checks failed; nothing decoded'
    rec['describe'] = fl.describe(frames)
    with tempfile.TemporaryDirectory(dir=tmp_root) as tmp:
        rows, info = fl.run_source(name, path, tmp, strategies)
    rec.update(rows=rows, info=info, seconds=round(time.time() - t0, 1),
               finished_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()))
    write_json(out, rec)
    return name, 'ok %.1fs' % rec['seconds']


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
    ap.add_argument('--codecheck', default='')
    ap.add_argument('--pool', default='')
    ap.add_argument('--source', default='')
    ap.add_argument('--groups', type=int, default=0)
    ap.add_argument('--a1-only', action='store_true')
    a = ap.parse_args()
    if a.registered == bool(a.codecheck):
        sys.exit('choose exactly one of --registered or --codecheck NAME')
    if a.codecheck:
        return codecheck(a)
    reg = registered_gate()
    names = [s for s in a.sources.split(',') if s] or list(fl.SOURCES)
    if not set(names) <= set(fl.SOURCES) or len(set(names)) != len(names):
        sys.exit('--sources must be distinct registered sources: %s' % ', '.join(fl.SOURCES))
    if not 1 <= a.workers <= 2:
        sys.exit('--workers 1 or 2')
    (RESULTS / 'registered').mkdir(parents=True, exist_ok=True)
    log_path = RESULTS / 'registered' / 'run_log.jsonl'      # append-only: one line per invocation start and end

    def log(event, **kw):
        with open(log_path, 'a') as fh:
            fh.write(json.dumps(dict(event=event, utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
                                     pid=os.getpid(), **kw)) + '\n')
    log('start', sources=names, workers=a.workers, git_head=reg['git_head'], manifest_sha256=reg['manifest_sha256'],
        protocol_sha256=reg['protocol_sha256'])
    jobs = [(n, reg, a.tmp) for n in names]
    status = {}
    with ProcessPoolExecutor(a.workers) as ex:
        for name, st in ex.map(one_source, jobs):
            status[name] = st
            print(name, st, flush=True)
    log('end', status=status)
    if any(not (st.startswith('ok') or st == 'exists') for st in status.values()):
        sys.exit('not every source completed: %s' % json.dumps(status))


if __name__ == '__main__':
    main()
