"""Run the frozen A3.1-T v2 rule on labelled (synthetic) role-1 cases; write one JSON record per case.

Registered evaluation run (needs the frozen manifest and a committed set protocol):
    PYTHONDONTWRITEBYTECODE=1 python3 examples/dec01/a3t-v2/scripts/run_v2.py --set NAME \
        --set-protocol examples/<set>/protocol.md --stream-root work/<dir> --pool <pool> --sources a,b,c \
        [--cases cases.jsonl] [--salt N] [--workers 2]
Code check on spent round-2 development roles only:
    PYTHONDONTWRITEBYTECODE=1 python3 examples/dec01/a3t-v2/scripts/run_v2.py --dev-smoke --set smoke-NAME \
        --sources nov27-programme [--cases cases.jsonl]

Rules enforced here (protocol section 5):
* A registered run needs the strict hash preflight, a --set-protocol file that is committed in git and unmodified,
  and a --stream-root.  It refuses the ten spent round-2 sources and any stream under work/phase1/streams.
  The stream root must lie inside the repository (pipelib records input paths relative to it); sealed streams
  belong under a gitignored folder of work/ that no tool walks.
* --dev-smoke is allowed only on the spent round-2 sources, with a set name starting 'smoke-'.  After the freeze it
  needs the strict preflight too; before the freeze it records the current hash of every frozen entry.
* Sources are EVS frame streams <stream-root>/<pool>/<name>.npz (key 'frames', N x 33 uint8), as written by
  examples/nov30/common/prepare_streams.py.
* Cases: every role-1 case of the sources, or exactly the (src, g) pairs in --cases (all must exist, or nothing
  runs).  Each case's simulated mask is numpy.random.default_rng(zlib.crc32('<src>/<g>/<salt>')).integers(0, 256, 11),
  elements 5..10, as in round 2.
* Every case is recorded, eligible or not; ineligible cases are not run.  The truth is used only by score() and by
  the all-true positive control (truth_gate_pass), never by the rule.
Writes results/<set>_records.jsonl and results/<set>_run.json (neither is overwritten).
"""
import argparse
import json
import platform
import subprocess
import sys
import time
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True

import numpy as np  # noqa: E402
import preflight  # noqa: E402

SPENT_DEV = {'nov27-programme', 'wangjaesan-02-seashore', 'librosa-vibeace', 'librosa-brahms', 'librosa-fishin',
             'wjs-01-happy-country', 'wjs-04-merry-laughter', 'wjs-07-wellside', 'wjs-10-return-voyage',
             'wjs-13-cuckoos'}


def case_seed(src, g, salt):
    return zlib.crc32(('%s/%d/%d' % (src, g, salt)).encode())


def enc(o):
    if hasattr(o, 'tolist'):
        return o.tolist()
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return None if not np.isfinite(o) else float(o)
    return str(o)


def git(*args):
    return subprocess.run(['git', '-C', str(preflight.ROOT)] + list(args), capture_output=True, text=True)


def committed_unmodified(rel):
    """True if rel is tracked, present in HEAD and identical to HEAD in the working tree."""
    return (git('ls-files', '--error-unmatch', rel).returncode == 0 and
            git('cat-file', '-e', 'HEAD:' + rel).returncode == 0 and
            git('diff', '--quiet', 'HEAD', '--', rel).returncode == 0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--set', required=True, help='output name (results/<set>_records.jsonl)')
    ap.add_argument('--sources', required=True)
    ap.add_argument('--set-protocol', default='')
    ap.add_argument('--stream-root', default='')
    ap.add_argument('--pool', default='')
    ap.add_argument('--cases', default='')
    ap.add_argument('--salt', type=int, default=0)
    ap.add_argument('--workers', type=int, default=2)
    ap.add_argument('--dev-smoke', action='store_true')
    a = ap.parse_args()
    names = [s for s in a.sources.split(',') if s]
    reg = {}
    if a.dev_smoke:
        if a.stream_root or a.set_protocol or not set(names) <= SPENT_DEV:
            sys.exit('--dev-smoke: spent round-2 sources only, no --stream-root or --set-protocol')
        if not a.set.startswith('smoke-'):
            sys.exit('--dev-smoke: the set name must start with "smoke-"')
        pre = preflight.check(strict=preflight.MANIFEST.exists())
    else:
        pre = preflight.check(strict=True)
        if not (a.set_protocol and a.stream_root and a.pool):
            sys.exit('a registered run needs --set-protocol, --stream-root and --pool')
        if set(names) & SPENT_DEV:
            sys.exit('spent round-2 sources may be run only with --dev-smoke')
        root = (preflight.ROOT/a.stream_root).resolve()
        if root == (preflight.ROOT/'work/phase1/streams').resolve() or \
                (preflight.ROOT/'work/phase1/streams').resolve() in root.parents:
            sys.exit('work/phase1/streams holds syn-dev and prior streams; they cannot be a registered set')
        if not committed_unmodified(a.set_protocol):
            sys.exit('--set-protocol must be committed in git and unmodified: %s' % a.set_protocol)
        reg = dict(set_protocol=a.set_protocol, set_protocol_sha256=preflight.sha256(preflight.ROOT/a.set_protocol),
                   git_head=git('rev-parse', 'HEAD').stdout.strip())

    import pipelib
    if a.stream_root:
        pipelib.STREAMS = (pipelib.ROOT/a.stream_root).resolve()
        for n in names:
            pipelib.POOLS[n] = a.pool
    from pipelib import TcxPool, build_cases, sha256, PROBE_DIR
    import tcxprobe
    import v2rule
    from v2rule import CaseRun, eligible, run, score, n_gate, VERSION
    loaded = dict(pipelib=pipelib.__file__, v2rule=v2rule.__file__, tcxprobe=tcxprobe.__file__)
    expect = dict(pipelib=HERE/'pipelib.py', v2rule=HERE/'v2rule.py', tcxprobe=PROBE_DIR/'tcxprobe.py')
    for k, p in expect.items():
        if Path(loaded[k]).resolve() != p.resolve():
            sys.exit('module %s loaded from %s, expected %s' % (k, loaded[k], p))

    want, cases_info = None, None
    if a.cases:
        lines = [json.loads(line) for line in open(a.cases) if line.strip()]
        want = [(d['src'], int(d['g'])) for d in lines]
        cases_info = dict(path=a.cases, sha256=preflight.sha256(a.cases), n=len(want), pairs=want)
        if len(set(want)) != len(want):
            sys.exit('--cases lists a pair twice')
        if not set(s for s, _ in want) <= set(names):
            sys.exit('--cases lists a source not in --sources')
    out_dir = HERE.parent/'results'
    out_dir.mkdir(exist_ok=True)
    rec_path = out_dir/('%s_records.jsonl' % a.set)
    run_path = out_dir/('%s_run.json' % a.set)
    if rec_path.exists() or run_path.exists():
        sys.exit('%s or its _run.json exists; refusing to overwrite' % rec_path)
    t0 = time.time()
    counts = dict(cases=0, eligible=0)
    with TcxPool(a.workers) as tp:
        cases, inputs = build_cases(tp, names)
        if want is not None:
            have = set((c['src'], c['g']) for c in cases)
            missing = [p for p in want if p not in have]
            if missing:
                sys.exit('--cases pairs not found in the sources: %s' % missing)
            wset = set(want)
            cases = [c for c in cases if (c['src'], c['g']) in wset]
        with open(rec_path, 'w') as f:
            for c in cases:
                counts['cases'] += 1
                t1 = time.time()
                rec = dict(src=c['src'], g=c['g'], smoke=bool(a.dev_smoke), n_tcx=c['n_tcx'], n_sc=c['n_sc'],
                           n_self=c['n_self'], mixed=c['mixed'], in_base=bool(pipelib.in_base(c)),
                           n_hm=None, n_gate=None, eligible=False)
                if rec['in_base']:
                    cr = CaseRun(tp, c, case_seed(c['src'], c['g'], a.salt))
                    rec.update(n_hm=cr.n_hm, n_gate=n_gate(cr), eligible=eligible(c, cr))
                if rec['eligible']:
                    counts['eligible'] += 1
                    truth = cr.truth
                    tg_ok, tg_fail = cr.truth_gate()
                    rec.update(truth=list(truth), m10=int(cr.m[10]), truth_gate_pass=tg_ok,
                               truth_gate_fail_frames=tg_fail)
                    out = run(cr)
                    rec.update(out)
                    rec['outcome'] = score(out, truth)
                rec['seconds'] = round(time.time() - t1, 2)
                f.write(json.dumps(rec, default=enc, allow_nan=False) + '\n')
                f.flush()
                if rec['eligible']:
                    print(c['src'], c['g'], 'n_gate', rec['n_gate'], rec['decision'], rec['reason'],
                          'widened' if rec['widened'] else '', rec['outcome'], rec['seconds'], flush=True)
    run_info = dict(version=VERSION, set=a.set, smoke=bool(a.dev_smoke), registration=reg, sources=names,
                    stream_root=a.stream_root or 'work/phase1/streams', pool=a.pool or 'pipelib.POOLS',
                    salt=a.salt, cases=cases_info, counts=counts, inputs_sha256=inputs,
                    probe_sha256=sha256(PROBE_DIR/'tcx_probe'), loaded_modules=loaded, preflight=pre,
                    numpy=np.__version__, python=platform.python_version(),
                    seconds=round(time.time() - t0, 1))
    run_path.write_text(json.dumps(run_info, indent=1, default=enc))
    print(json.dumps(counts))


if __name__ == '__main__':
    main()
