"""Hash preflight for the B0 driver: refuse to run unless every frozen entry matches MANIFEST.sha256.

    python3 examples/dec01/b0-carousel/scripts/preflight.py          # check and print (non-strict before freeze)
    python3 examples/dec01/b0-carousel/scripts/preflight.py --write  # freeze only: write MANIFEST.sha256

MANIFEST lines are "<value>  <entry>":
  <sha256>   <repo-relative path>   a file
  <version>  env:<module>           python or numpy version string
The DEV dumps and key files are not listed: the driver checks them against split.json (pinned here) and b0lib,
and hashes them only during the registered run.  The two DEV phrase-corpus files are not listed either: b0lib pins
them by git blob id and the driver checks those (and records their sha256) during the registered run.
"""
import hashlib
import json
import platform
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
ROOT = STUDY.parents[2]
MANIFEST = STUDY/'MANIFEST.sha256'

FROZEN = [
    'examples/dec01/b0-carousel/protocol.md',
    'examples/dec01/b0-carousel/scripts/b0lib.py',
    'examples/dec01/b0-carousel/scripts/run_b0.py',
    'examples/dec01/b0-carousel/scripts/summarize_b0.py',
    'examples/dec01/b0-carousel/scripts/preflight.py',
    'examples/dec01/b0-carousel/tests/test_b0.py',
    'examples/dec01/b0-carousel/tests/probe_predict.py',
    'scripts/recover_carousel_keys.py',
    'scripts/parse_text_records.py',
    'scripts/tail_fill_audit.py',
    'scripts/salvage_msc_packets.py',
    'scripts/test_recover_carousel_keys.py',
    'scripts/test_text_records.py',
    'examples/nov28/blind-mask-benchmark/split.json',
    'examples/nov30/a3h/tcx20/results/wrong_key_check.json',
    'env:python',
    'env:numpy',
]


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def current(entry):
    if entry == 'env:python':
        return platform.python_version()
    if entry.startswith('env:'):
        return __import__(entry[4:]).__version__
    return sha256(ROOT/entry)


def snapshot():
    out = {}
    for e in FROZEN:
        try:
            out[e] = current(e)
        except (FileNotFoundError, ImportError) as x:
            out[e] = 'missing (%s)' % type(x).__name__
    return out


def check(strict=True):
    """Receipt dict.  With strict, exits nonzero on a missing manifest, a missing entry or a mismatch."""
    if not MANIFEST.exists():
        if strict:
            sys.exit('preflight: %s missing (B0 is not frozen yet)' % MANIFEST)
        return dict(frozen=False, current=snapshot())
    want = {}
    for line in MANIFEST.read_text().splitlines():
        if line.strip():
            h, e = line.split('  ', 1)
            want[e] = h
    bad = {}
    for e, h in want.items():
        try:
            got = current(e)
        except (FileNotFoundError, ImportError):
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
    else:
        print(json.dumps(check(strict=MANIFEST.exists()), indent=1))
