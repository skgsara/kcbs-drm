"""Run the frozen A3.1-T v2 rule on labelled (synthetic) role-1 cases; write one JSON record per case.

    PYTHONDONTWRITEBYTECODE=1 python3 examples/dec01/a3t-v2/scripts/run_v2.py --set NAME --sources a,b,c \
        [--stream-root work/phase1/streams --pool eval] [--cases cases.jsonl] [--salt 0] [--workers 2]

* The hash preflight (preflight.py) must pass.  The one exception is --dev-smoke, which is allowed only on the
  ten spent round-2 syn-dev sources and labels its output as a smoke run.
* Sources are EVS frame streams <stream-root>/<pool>/<name>.npz (key 'frames', N x 33 uint8), as written by
  examples/nov30/common/prepare_streams.py.  Without --stream-root, the round-2 syn-dev locations are used.
* Cases: every role-1 case of the sources (default), or the (src, g) pairs listed in --cases.  Each case draws its
  simulated mask from crc32('<src>/<g>/<salt>') as in round 2 (salt 0 reproduces round 2's masks).
* Every case is recorded, eligible or not.  Ineligible cases are not run.  The truth is used only by score() and
  by the all-true positive control (truth_gate_pass), never by the rule.
Writes results/<set>_records.jsonl and results/<set>_run.json.
"""
import argparse
import json
import platform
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
        return float(o)
    return str(o)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--set', required=True, help='output name (results/<set>_records.jsonl)')
    ap.add_argument('--sources', required=True)
    ap.add_argument('--stream-root', default='')
    ap.add_argument('--pool', default='')
    ap.add_argument('--cases', default='')
    ap.add_argument('--salt', type=int, default=0)
    ap.add_argument('--workers', type=int, default=2)
    ap.add_argument('--dev-smoke', action='store_true')
    a = ap.parse_args()
    names = [s for s in a.sources.split(',') if s]
    if a.dev_smoke:
        if a.stream_root or not set(names) <= SPENT_DEV:
            sys.exit('--dev-smoke is allowed only on the spent round-2 syn-dev sources')
        pre = preflight.check(strict=False)
        pre['dev_smoke'] = True
    else:
        pre = preflight.check(strict=True)

    import pipelib
    if a.stream_root:
        if not a.pool:
            sys.exit('--stream-root needs --pool')
        pipelib.STREAMS = (pipelib.ROOT/a.stream_root).resolve()
        for n in names:
            pipelib.POOLS[n] = a.pool
    from pipelib import TcxPool, build_cases, sha256, PROBE_DIR
    from v2rule import CaseRun, eligible, run, score, n_gate, VERSION

    want = None
    if a.cases:
        want = set((json.loads(line)['src'], int(json.loads(line)['g'])) for line in open(a.cases) if line.strip())
    out_dir = HERE.parent/'results'
    out_dir.mkdir(exist_ok=True)
    rec_path = out_dir/('%s_records.jsonl' % a.set)
    if rec_path.exists():
        sys.exit('%s exists; refusing to overwrite' % rec_path)
    t0 = time.time()
    counts = dict(cases=0, eligible=0)
    with TcxPool(a.workers) as tp:
        cases, inputs = build_cases(tp, names)
        with open(rec_path, 'w') as f:
            for c in cases:
                if want is not None and (c['src'], c['g']) not in want:
                    continue
                counts['cases'] += 1
                t1 = time.time()
                cr = CaseRun(tp, c, case_seed(c['src'], c['g'], a.salt))
                rec = dict(src=c['src'], g=c['g'], n_tcx=c['n_tcx'], n_sc=c['n_sc'], n_self=c['n_self'],
                           n_hm=cr.n_hm, n_gate=n_gate(cr), mixed=c['mixed'], eligible=eligible(c, cr))
                if rec['eligible']:
                    counts['eligible'] += 1
                    out = run(cr)
                    truth = cr.truth
                    tg_ok, tg_fail = cr.truth_gate()
                    rec.update(out)
                    rec.update(truth=list(truth), m10=int(cr.m[10]), truth_gate_pass=tg_ok,
                               truth_gate_fail_frames=tg_fail, outcome=score(out, truth))
                rec['seconds'] = round(time.time() - t1, 2)
                f.write(json.dumps(rec, default=enc) + '\n')
                f.flush()
                if rec['eligible']:
                    print(c['src'], c['g'], 'n_gate', rec['n_gate'], rec['decision'], rec['reason'],
                          'widened' if rec['widened'] else '', rec['outcome'], rec['seconds'], flush=True)
    run_info = dict(version=VERSION, set=a.set, sources=names, stream_root=a.stream_root or 'work/phase1/streams',
                    salt=a.salt, cases_file=a.cases or None, counts=counts, inputs_sha256=inputs,
                    probe_sha256=sha256(PROBE_DIR/'tcx_probe'), preflight=pre, numpy=np.__version__,
                    python=platform.python_version(), seconds=round(time.time() - t0, 1))
    (out_dir/('%s_run.json' % a.set)).write_text(json.dumps(run_info, indent=1, default=enc))
    print(json.dumps(counts))


if __name__ == '__main__':
    main()
