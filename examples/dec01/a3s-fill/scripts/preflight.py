"""Hash preflight for the A3.S-fill study: refuse a registered run unless every pinned entry matches MANIFEST.sha256.

    python3 examples/dec01/a3s-fill/scripts/preflight.py          # check and print (strict if the manifest exists)
    python3 examples/dec01/a3s-fill/scripts/preflight.py --write  # (freeze only) write MANIFEST.sha256; refuses
                                                                  # if it exists, unless --force is also given

MANIFEST lines are "<value>  <entry>":
  <sha256>   <repo-relative path>   a file
  <version>  env:<module>           python, numpy, scipy or pystoi version string
  <values>   kat:rng                known-answer test of A1's seeding: the first five erasure decisions (as 0/1) of
                                    numpy.random.default_rng([20261130, 0, sum(map(ord, 'nov27-programme')),
                                    sum(map(ord, 'erasure_25'))]).random(5) >= 0.25
"""
import hashlib
import json
import platform
import sys
from pathlib import Path

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
ROOT = STUDY.parents[2]
MANIFEST = STUDY / 'MANIFEST.sha256'
REL = 'examples/dec01/a3s-fill'

FROZEN = [
    REL + '/protocol.md',
    REL + '/scripts/fill_lib.py',
    REL + '/scripts/run_fill.py',
    REL + '/scripts/summarize_fill.py',
    REL + '/scripts/preflight.py',
    REL + '/scripts/codecheck.py',
    'examples/nov30/byte-sensitivity/steady.py',          # origin of the copied harness
    'examples/nov30/byte-sensitivity/steady.json',        # A1 receipt reproduced by control C1
    'scripts/evs_candidates.py',                          # write_g192, imported as by A1
    'work/evs_gcc_independent/EVS_dec',
    'work/phase1/streams/eval/librivox-en-spc160-anticipation.npz',
    'work/phase1/streams/eval/librivox-en-spc160-duringmusic.npz',
    'work/phase1/streams/eval/librivox-en-spc160-withaflower.npz',
    'work/phase1/streams/eval/librivox-ko-hyun-01.npz',
    'work/phase1/streams/eval/librosa-brahms.npz',
    'work/phase1/streams/eval/librosa-fishin.npz',
    'work/phase1/streams/eval/librosa-vibeace.npz',
    'work/phase1/streams/eval/nov27-programme.npz',
    'work/phase1/streams/eval/wangjaesan-02-seashore.npz',
    'env:python',
    'env:numpy',
    'env:scipy',
    'env:pystoi',
    'kat:rng',
]
TRACKED_PREFIXES = ('examples/', 'scripts/')            # FROZEN files that must also be committed and unmodified


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def kat_rng():
    import numpy as np
    r = np.random.default_rng([20261130, 0, sum(map(ord, 'nov27-programme')), sum(map(ord, 'erasure_25'))])
    return ','.join(str(int(v)) for v in (r.random(5) >= 0.25))


def env_version(module):
    if module == 'python':
        return platform.python_version()
    if module == 'pystoi':
        from importlib.metadata import version
        return version('pystoi')
    return __import__(module).__version__


def current(entry):
    if entry.startswith('env:'):
        return env_version(entry[4:])
    if entry == 'kat:rng':
        return kat_rng()
    return sha256(ROOT / entry)


def snapshot():
    out = {}
    for e in FROZEN:
        try:
            out[e] = current(e)
        except (FileNotFoundError, ImportError) as x:
            out[e] = 'missing (%s)' % type(x).__name__
    return out


def check(strict=True):
    """Receipt dict.  With strict, exits nonzero on a missing manifest, a missing entry or a mismatch.  Without
    strict (code checks before the freeze), it records the current value of every entry instead."""
    if not MANIFEST.exists():
        if strict:
            sys.exit('preflight: %s missing (the study is not frozen)' % MANIFEST)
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
    extra_entries = [e for e in want if e not in FROZEN]
    rec = dict(frozen=True, manifest_sha256=sha256(MANIFEST), entries=len(want), mismatches=bad,
               entries_not_in_manifest=missing_entries, manifest_entries_not_frozen=extra_entries)
    if strict and (bad or missing_entries or extra_entries):
        sys.exit('preflight FAILED: %s' % json.dumps(rec, indent=1))
    return rec


def write(force=False):
    """Write MANIFEST.sha256 (the operator, at the freeze).  Refuses if it already exists, unless force: an
    accidental re-freeze must not silently replace the committed manifest."""
    if MANIFEST.exists() and not force:
        sys.exit('preflight: %s exists; refusing to overwrite it (pass --force only for a deliberate re-freeze, '
                 'which is a new registration)' % MANIFEST)
    lines = ['%s  %s' % (current(e), e) for e in FROZEN]
    MANIFEST.write_text('\n'.join(lines) + '\n')
    print(MANIFEST.read_text())


if __name__ == '__main__':
    if '--write' in sys.argv:
        write(force='--force' in sys.argv)
        print(json.dumps(check(strict=True), indent=1))
    else:
        print(json.dumps(check(strict=MANIFEST.exists()), indent=1))
