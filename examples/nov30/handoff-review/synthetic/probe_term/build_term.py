"""Build hq_pulse_probe_term: the handoff-check probe plus ONE extra read-only hook.

    python3 work/handoff-check/synthetic/probe_term/build_term.py [--jobs 2]

Same compiler/flags/source set as work/handoff-check/probe/build.py.  src/ holds copies of the
probe's patched files; the only addition is probe_tcq_term(), called in tcq_core_LR_dec() right
before ar_decoder_done(), which copies the arithmetic decoder register into the record:
    rec['pad0']  = value (16-bit register, as int16 bit pattern)
    rec['flags'] |= 64 (captured) | 128 (low >= AR_FIRST, i.e. the encoder's termination bit b)
Writes term.diff (reference -> src for the two patched library files), the binary and build.json.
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
ROOT = HERE.parents[3]
REF = ROOT/'work/ref/evs/src/c-code'
SRC = HERE/'src'
OBJ = HERE/'obj'
BINARY = HERE/'hq_pulse_probe_term'
FLAGS = ['-O2', '-std=gnu99', '-fno-strict-aliasing', '-fwrapv', '-ffp-contract=off']
PATCHED = ('hq_lr_dec.c', 'tcq_core_dec.c')


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--jobs', type=int, default=2)
    a = ap.parse_args()
    t0 = time.time()
    diff = []
    for n in PATCHED:
        diff += difflib.unified_diff((REF/'lib_dec'/n).read_text().splitlines(True),
                                     (SRC/n).read_text().splitlines(True),
                                     'a/lib_dec/' + n, 'b/lib_dec/' + n)
    (HERE/'term.diff').write_text(''.join(diff))
    OBJ.mkdir(exist_ok=True)
    includes = ['-I' + str(SRC)] + ['-I' + str(REF/s) for s in ('lib_com', 'lib_dec', 'lib_enc')]
    ref = sorted((REF/'lib_com').glob('*.c'))
    ref += [p for p in sorted((REF/'lib_dec').glob('*.c')) if p.name not in ('decoder.c',) + PATCHED]
    own = [SRC/n for n in PATCHED] + [SRC/'hq_pulse_probe.c']
    hh = sha256(SRC/'hq_probe_hooks.h')
    todo, objects = [], []
    for src in ref + own:
        key = sha256(src) if src in ref else hashlib.sha256((sha256(src) + hh).encode()).hexdigest()
        obj = OBJ/('%s_%s_%s.o' % ('own' if src in own else src.parent.name, src.stem, key[:12]))
        objects.append(obj)
        if not obj.exists():
            todo.append((src, obj))

    def cc(t):
        r = subprocess.run(['gcc', *FLAGS, *includes, '-c', str(t[0]), '-o', str(t[1])], capture_output=True, text=True)
        return t[0], r.returncode, r.stderr

    with ThreadPoolExecutor(a.jobs) as pool:
        res = list(pool.map(cc, todo))
    bad = [(str(s), e[-2000:]) for s, rc, e in res if rc]
    if bad:
        raise SystemExit('compile failed: %s' % bad[:2])
    r = subprocess.run(['gcc', *FLAGS, *map(str, objects), '-lm', '-o', str(BINARY)], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit('link failed: ' + r.stderr[-3000:])
    receipt = dict(binary=str(BINARY), sha256=sha256(BINARY), flags=FLAGS,
                   compiler=subprocess.run(['gcc', '--version'], capture_output=True, text=True).stdout.splitlines()[0],
                   term_diff_sha256=sha256(HERE/'term.diff'),
                   sources={('probe_term/src/' + p.name) if p.parent == SRC else str(p.relative_to(REF)): sha256(p)
                            for p in ref + own + [SRC/'hq_probe_hooks.h']},
                   compiled_now=len(todo), seconds=round(time.time() - t0, 1))
    (HERE/'build.json').write_text(json.dumps(receipt, indent=1))
    print(json.dumps({k: receipt[k] for k in ('binary', 'sha256', 'compiled_now', 'seconds')}))


if __name__ == '__main__':
    main()
