#!/usr/bin/env python3
"""Build the envelope-beam library and a private copy of the reference envelope decoder.

    python3 examples/dec04/hq-beam/heavy.py --label build-lib -- python3 examples/dec04/hq-beam/build_lib.py

- work/hq-beam/libenvbeam.so from examples/dec04/hq-beam/envbeam.c (gcc -O2 -std=gnu99 -fPIC -shared -lm)
- work/hq-beam/libenvdec.so from examples/nov30/handoff-review/role0-labelled/envdec.c (read-only source; the
  validated exact HQ_NORMAL envelope decoder used by Stage 0), the P0 reference
Writes work/hq-beam/build-lib.json with SHA-256 of sources and libraries.
"""
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
WORK = ROOT/'work/hq-beam'
CFLAGS = ['-O2', '-std=gnu99', '-fPIC', '-shared', '-Wall']
TARGETS = [(HERE/'envbeam.c', WORK/'libenvbeam.so'),
           (ROOT/'examples/nov30/handoff-review/role0-labelled/envdec.c', WORK/'libenvdec.so')]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    info = dict(cflags=CFLAGS, gcc=subprocess.run(['gcc', '--version'], capture_output=True, text=True).stdout.splitlines()[0],
                libs={})
    for src, out in TARGETS:
        r = subprocess.run(['gcc', *CFLAGS, '-o', str(out), str(src), '-lm'], capture_output=True, text=True)
        if r.returncode:
            raise SystemExit(r.stderr)
        info['libs'][out.name] = dict(source=str(src.relative_to(ROOT)), source_sha256=sha(src),
                                      lib=str(out.relative_to(ROOT)), lib_sha256=sha(out), warnings=r.stderr)
    (WORK/'build-lib.json').write_text(json.dumps(info, indent=1) + '\n')
    print(json.dumps(info, indent=1))


if __name__ == '__main__':
    main()
