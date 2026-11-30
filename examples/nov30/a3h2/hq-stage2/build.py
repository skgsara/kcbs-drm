"""Build hq_enum_probe: the review's HQ probe (+ termination hook) plus the HQ_ENUM checkpoint hooks.

    python3 work/a3h2/hq-stage2/build.py [--jobs 2]

Patched copies of three ETSI files live in src/ (never committed): lib_dec/hq_lr_dec.c and
lib_dec/tcq_core_dec.c (the probe_term copies + one probe_tcq_args() call before tcq_core_LR_dec),
lib_com/tcq_position_arith.c (one probe_ar_load() call at the top of bitstream_load_bit()).
Writes enum.diff (reference -> src for those three files), the binary and results/build.json.
Same compiler flags as work/handoff-check/synthetic/probe_term/build_term.py.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import difflib
import hashlib
import json
from pathlib import Path
import subprocess
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
REF = ROOT/'work/ref/evs/src/c-code'
SRC = HERE/'src'
OBJ = HERE/'obj'
BINARY = HERE/'hq_enum_probe'
# hq_enum_probe.c (own code) is also compiled with -U_FORTIFY_SOURCE -D_FORTIFY_SOURCE=0 (cross-stack _longjmp)
FLAGS = ['-O2', '-std=gnu99', '-fno-strict-aliasing', '-fwrapv', '-ffp-contract=off']
PATCHED = {'hq_lr_dec.c': 'lib_dec', 'tcq_core_dec.c': 'lib_dec', 'tcq_position_arith.c': 'lib_com'}


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--jobs', type=int, default=2)
    a = ap.parse_args()
    t0 = time.time()
    diff = []
    for n, d in PATCHED.items():
        diff += difflib.unified_diff((REF/d/n).read_text().splitlines(True), (SRC/n).read_text().splitlines(True),
                                     'a/%s/%s' % (d, n), 'b/%s/%s' % (d, n))
    (HERE/'enum.diff').write_text(''.join(diff))
    OBJ.mkdir(exist_ok=True)
    includes = ['-I' + str(SRC)] + ['-I' + str(REF/s) for s in ('lib_com', 'lib_dec', 'lib_enc')]
    ref = [p for p in sorted((REF/'lib_com').glob('*.c')) if p.name not in PATCHED]
    ref += [p for p in sorted((REF/'lib_dec').glob('*.c')) if p.name not in ('decoder.c',) + tuple(PATCHED)]
    own = [SRC/n for n in PATCHED] + [SRC/'hq_enum_probe.c']
    hh = sha256(SRC/'hq_probe_hooks.h')
    todo, objects = [], []
    for src in ref + own:
        key = sha256(src) if src in ref else hashlib.sha256((sha256(src) + hh).encode()).hexdigest()
        obj = OBJ/('%s_%s_%s.o' % ('own' if src in own else src.parent.name, src.stem, key[:12]))
        objects.append(obj)
        if not obj.exists():
            todo.append((src, obj))

    def cc(t):
        extra = ['-U_FORTIFY_SOURCE', '-D_FORTIFY_SOURCE=0'] if t[0].name == 'hq_enum_probe.c' else []
        r = subprocess.run(['gcc', *FLAGS, *extra, *includes, '-c', str(t[0]), '-o', str(t[1])], capture_output=True, text=True)
        return t[0], r.returncode, r.stderr

    with ThreadPoolExecutor(a.jobs) as pool:
        res = list(pool.map(cc, todo))
    bad = [(str(s), e[-3000:]) for s, rc, e in res if rc]
    if bad:
        raise SystemExit('compile failed: %s' % bad[:2])
    warn = [(str(s), e[-1500:]) for s, rc, e in res if e.strip() and s in own]
    r = subprocess.run(['gcc', *FLAGS, *map(str, objects), '-lm', '-o', str(BINARY)], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit('link failed: ' + r.stderr[-3000:])
    receipt = dict(binary=str(BINARY.relative_to(ROOT)), sha256=sha256(BINARY), flags=FLAGS,
                   compiler=subprocess.run(['gcc', '--version'], capture_output=True, text=True).stdout.splitlines()[0],
                   enum_diff_sha256=sha256(HERE/'enum.diff'),
                   sources={('src/' + p.name) if p.parent == SRC else str(p.relative_to(REF)): sha256(p)
                            for p in own + [SRC/'hq_probe_hooks.h']},
                   reference_sources_hashed=len(ref), compiled_now=len(todo), own_warnings=warn,
                   seconds=round(time.time() - t0, 1))
    (HERE/'results').mkdir(exist_ok=True)
    (HERE/'results/build.json').write_text(json.dumps(receipt, indent=1))
    print(json.dumps({k: receipt[k] for k in ('binary', 'sha256', 'compiled_now', 'seconds', 'own_warnings')}))


if __name__ == '__main__':
    main()
