"""Hash preflight for A3.1-T v2 drivers: refuse to run unless every frozen file matches MANIFEST.sha256.

    python3 examples/dec01/a3t-v2/scripts/preflight.py          # check and print
    python3 examples/dec01/a3t-v2/scripts/preflight.py --write  # (freeze only) write MANIFEST.sha256

MANIFEST lines: "<sha256>  <repo-relative path>" for files, "<sha256>  tree:<dir>" for a directory tree hash
(sha256 of the sorted "<file sha256>  <relative path>" lines of every regular file under <dir>).
"""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
ROOT = STUDY.parents[2]
MANIFEST = STUDY/'MANIFEST.sha256'

FROZEN = [
    'examples/dec01/a3t-v2/protocol.md',
    'examples/dec01/a3t-v2/scripts/pipelib.py',
    'examples/dec01/a3t-v2/scripts/evalib.py',
    'examples/dec01/a3t-v2/scripts/v2rule.py',
    'examples/dec01/a3t-v2/scripts/run_v2.py',
    'examples/dec01/a3t-v2/scripts/preflight.py',
    'examples/dec01/a3t-v2/scripts/check_v1_records.py',
    'examples/nov30/a3h/tcx20/probe/tcxprobe.py',
    'examples/nov30/a3h/tcx20/probe/build.py',
    'examples/nov30/a3h/tcx20/probe/tcx_probe.diff',
    'examples/nov30/a3h/tcx20/probe/src/tcx_probe.c',
    'examples/nov30/a3h/tcx20/probe/src/tcx_probe_hooks.h',
    'examples/nov30/a3h/tcx20/probe/tools/apply_hooks.py',
    'work/a3h/tcx20/probe/tcxprobe.py',
    'work/a3h/tcx20/probe/tcx_probe',
    'tree:work/ref/evs/src/c-code',
]


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def tree_hash(d):
    d = ROOT/d
    lines = sorted('%s  %s' % (sha256(p), p.relative_to(d).as_posix()) for p in d.rglob('*') if p.is_file())
    return hashlib.sha256('\n'.join(lines).encode()).hexdigest()


def current(entry):
    if entry.startswith('tree:'):
        return tree_hash(entry[5:])
    return sha256(ROOT/entry)


def check(strict=True):
    """Returns a receipt dict; with strict, exits nonzero on any missing file or mismatch."""
    if not MANIFEST.exists():
        if strict:
            sys.exit('preflight: %s missing (v2 is not frozen yet)' % MANIFEST)
        return dict(frozen=False)
    want = {}
    for line in MANIFEST.read_text().splitlines():
        if line.strip():
            h, e = line.split('  ', 1)
            want[e] = h
    bad = {}
    for e, h in want.items():
        try:
            got = current(e)
        except FileNotFoundError:
            got = 'missing'
        if got != h:
            bad[e] = dict(want=h, got=got)
    missing_entries = [e for e in FROZEN if e not in want]
    rec = dict(frozen=True, manifest_sha256=sha256(MANIFEST), entries=len(want), mismatches=bad,
               entries_not_in_manifest=missing_entries)
    if strict and (bad or missing_entries):
        sys.exit('preflight FAILED: %s' % json.dumps(rec, indent=1))
    return rec


def write():
    lines = ['%s  %s' % (current(e), e) for e in FROZEN]
    MANIFEST.write_text('\n'.join(lines) + '\n')
    print(MANIFEST.read_text())


if __name__ == '__main__':
    if '--write' in sys.argv:
        write()
    print(json.dumps(check(strict=True), indent=1))
