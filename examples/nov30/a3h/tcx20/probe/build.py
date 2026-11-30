"""Build tcx_probe: the EVS float reference decoder with read-only TCX20 (dec_prm / arithmetic coder) hooks.

    python3 work/a3h/tcx20/probe/build.py [--jobs 2] [--clean]

Adapted from work/handoff-check/probe/build.py (same flags and layout).

Compiles (gcc, -O2 -std=gnu99 -fno-strict-aliasing -fwrapv -ffp-contract=off):
  * every lib_com/*.c and lib_dec/*.c of the UNMODIFIED reference tree
    work/ref/evs/src/c-code, except lib_dec/decoder.c (reference main()),
    lib_dec/dec_prm.c and lib_dec/ACcontextMapping_dec.c;
  * src/dec_prm.c and src/ACcontextMapping_dec.c: copies of those two files with the
    hooks of tcx_probe.diff (checked here: the copies must equal reference + diff);
  * src/tcx_probe.c: the harness (protocol in its header comment).
Reference objects are cached in obj/ keyed by source SHA-256.  Writes the binary
tcx_probe and build.json (compiler, flags, SHA-256 of every input and output).
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
REF = ROOT/'work/ref/evs/src/c-code'
SRC = HERE/'src'
OBJ = HERE/'obj'
BINARY = HERE/'tcx_probe'
FLAGS = ['-O2', '-std=gnu99', '-fno-strict-aliasing', '-fwrapv', '-ffp-contract=off']
PATCHED = ('dec_prm.c', 'ACcontextMapping_dec.c')


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def check_patch():
    """The patched copies must be exactly reference + tcx_probe.diff."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp/'lib_dec').mkdir()
        for name in PATCHED:
            shutil.copy(REF/'lib_dec'/name, tmp/'lib_dec'/name)
        r = subprocess.run(['patch', '-s', '-p1', '-d', str(tmp), '-i', str(HERE/'tcx_probe.diff')],
                           capture_output=True, text=True)
        if r.returncode:
            raise SystemExit('tcx_probe.diff does not apply: ' + r.stdout + r.stderr)
        for name in PATCHED:
            if (tmp/'lib_dec'/name).read_bytes() != (SRC/name).read_bytes():
                raise SystemExit('src/%s differs from reference + tcx_probe.diff' % name)


def sources():
    ref = sorted((REF/'lib_com').glob('*.c'))
    ref += [p for p in sorted((REF/'lib_dec').glob('*.c'))
            if p.name not in ('decoder.c',) + PATCHED]
    own = [SRC/n for n in PATCHED] + [SRC/'tcx_probe.c']
    return ref, own


def compile_one(src, obj, includes):
    cmd = ['gcc', *FLAGS, *includes, '-c', str(src), '-o', str(obj)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    return src, r.returncode, r.stderr


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--jobs', type=int, default=2)
    ap.add_argument('--clean', action='store_true')
    a = ap.parse_args()
    t0 = time.time()
    check_patch()
    if a.clean and OBJ.exists():
        shutil.rmtree(OBJ)
    OBJ.mkdir(exist_ok=True)
    includes = ['-I' + str(SRC)] + ['-I' + str(REF/s) for s in ('lib_com', 'lib_dec', 'lib_enc')]
    ref, own = sources()
    todo, objects = [], []
    hashes = {}
    for src in ref + own:
        h = sha256(src)
        rel = str(src.relative_to(REF)) if src.is_relative_to(REF) else 'probe/src/' + src.name
        hashes[rel] = h
        # own sources also depend on the hook header
        key = h if src in ref else hashlib.sha256((h + sha256(SRC/'tcx_probe_hooks.h')).encode()).hexdigest()
        obj = OBJ/('%s_%s_%s.o' % ('own' if src in own else src.parent.name, src.stem, key[:12]))
        objects.append(obj)
        if not obj.exists():
            todo.append((src, obj))
    log = []
    with ThreadPoolExecutor(a.jobs) as pool:
        results = list(pool.map(lambda t: compile_one(t[0], t[1], includes), todo))
    failed = [s for s, rc, _ in results if rc]
    for s, rc, err in results:
        if err.strip():
            log.append('== %s (rc %d)\n%s' % (s, rc, err))
    (HERE/'build.log').write_text('\n'.join(log))
    if failed:
        raise SystemExit('compile failed: %s (see build.log)' % failed[:3])
    keep = set(objects)
    for o in OBJ.glob('*.o'):
        if o not in keep:
            o.unlink()
    r = subprocess.run(['gcc', *FLAGS, *map(str, objects), '-lm', '-o', str(BINARY)],
                       capture_output=True, text=True)
    if r.returncode:
        raise SystemExit('link failed: ' + r.stderr[-3000:])
    gcc = subprocess.run(['gcc', '--version'], capture_output=True, text=True).stdout.splitlines()[0]
    receipt = dict(tool='work/a3h/tcx20/probe/build.py', binary=str(BINARY), sha256=sha256(BINARY),
                   flags=FLAGS, compiler=gcc, reference_root=str(REF),
                   excluded=['lib_dec/decoder.c (main)', 'lib_dec/dec_prm.c (patched copy used)',
                             'lib_dec/ACcontextMapping_dec.c (patched copy used)'],
                   patch=dict(path='tcx_probe.diff', sha256=sha256(HERE/'tcx_probe.diff')),
                   reference_originals={'lib_dec/' + n: sha256(REF/'lib_dec'/n) for n in PATCHED},
                   hooks_header_sha256=sha256(SRC/'tcx_probe_hooks.h'),
                   sources=hashes, compiled_now=len(todo), seconds=round(time.time() - t0, 1))
    (HERE/'build.json').write_text(json.dumps(receipt, indent=2))
    print(json.dumps({k: receipt[k] for k in ('binary', 'sha256', 'compiled_now', 'seconds')}, indent=2))


if __name__ == '__main__':
    main()
