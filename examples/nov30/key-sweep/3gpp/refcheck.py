"""Cross-check gpp.c's SNOW 3G / UEA2 f8 against the official SAGE reference C listings, extracted verbatim.

    python refcheck.py LIBGPP REFS_DIR WORKDIR OUT.json

The SAGE UEA2 Document 3 (test data) was not retrievable, so besides the two independent transcriptions used by
kat.py, the SNOW 3G core is compared with the simulation program listing of the official SNOW 3G specification
(ETSI/SAGE UEA2&UIA2 Document 2 v1.1, Annex 4) and the f8 listing of Document 1 v2.1 (Annex 4), compiled from the
PDF text with only page headers removed, on random keys, IVs, COUNT, BEARER and DIRECTION.
"""
import ctypes
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

PAGE = re.compile(r'3GPP Confidentiality and Integrity|SNOW 3G Algorithm Specification Version|UEA2 and UIA2 Specification Version|page \d+ of')


def listing(text, start, end):
    lines = text.replace('\x0c', '').split('\n')
    i = next(k for k, ln in enumerate(lines) if start in ln)
    j = next(k for k in range(i, len(lines)) if end in lines[k])
    return '\n'.join(ln for ln in lines[i:j + 1] if not PAGE.search(ln))


def main(libpath, refs, work, out):
    refs, work = Path(refs), Path(work)
    work.mkdir(parents=True, exist_ok=True)
    snow = (refs / 'snow3gspec.txt').read_text(errors='replace')
    d1 = (refs / 'uea2uia2d1v21.txt').read_text(errors='replace')
    hdr = listing(snow, 'typedef unsigned char u8;', 'void GenerateKeystream(u32 n, u32 *z);')
    core = listing(snow, '#include "SNOW_3G.h"', 'ks[t] = F ^ LFSR_S0;')
    core += '\n          ClockLFSRKeyStreamMode();\n      }\n}\n'
    f8 = listing(d1, 'void f8( u8 *key, u32 count, u32 bearer, u32 dir, u8 *data, u32 length )\n'.strip(), '/* End of f8.c */')
    f8 = f8[f8.index('void f8( u8 *key, u32 count, u32 bearer, u32 dir, u8 *data, u32 length )\n       {'):] \
        if 'length )\n       {' in f8 else f8
    (work / 'SNOW_3G.h').write_text(hdr + '\n')
    (work / 'snow3g_ref.c').write_text(core)
    (work / 'f8_ref.c').write_text('#include <stdlib.h>\n#include "SNOW_3G.h"\n' + f8 + '\n')
    harness = r'''
#include <stdio.h>
#include <stdlib.h>
#include "SNOW_3G.h"
void f8(u8 *key, u32 count, u32 bearer, u32 dir, u8 *data, u32 length);
int main(int argc, char **argv) {
    /* stdin: lines "raw K0 K1 K2 K3 IV0 IV1 IV2 IV3" or "f8 keyhex count bearer dir" ; prints 16 keystream words / 64 bytes */
    char kind[8];
    while (scanf("%7s", kind) == 1) {
        if (kind[0] == 'r') {
            u32 k[4], iv[4], z[16];
            for (int i = 0; i < 4; i++) scanf("%x", &k[i]);
            for (int i = 0; i < 4; i++) scanf("%x", &iv[i]);
            Initialize(k, iv); GenerateKeystream(16, z);
            for (int i = 0; i < 16; i++) printf("%08x", z[i]);
            printf("\n");
        } else {
            char kh[33]; u32 count, bearer, dir; u8 key[16], data[64] = {0};
            scanf("%32s %x %u %u", kh, &count, &bearer, &dir);
            for (int i = 0; i < 16; i++) { unsigned v; sscanf(kh + 2 * i, "%2x", &v); key[i] = v; }
            f8(key, count, bearer, dir, data, 512);
            for (int i = 0; i < 64; i++) printf("%02x", data[i]);
            printf("\n");
        }
    }
    return 0;
}
'''
    (work / 'harness.c').write_text(harness)
    exe = work / 'snow3g_ref'
    cc = subprocess.run(['gcc', '-O2', '-w', '-o', str(exe), str(work / 'harness.c'), str(work / 'snow3g_ref.c'), str(work / 'f8_ref.c')],
                        capture_output=True, text=True)
    if cc.returncode:
        print(cc.stderr[:3000])
        sys.exit(1)
    rng = np.random.default_rng(7)
    L = ctypes.CDLL(str(libpath))
    L.snow3g_keystream.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_void_p, ctypes.c_int]
    L.eea1_keystream.argtypes = [ctypes.c_char_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_int]
    cases, mine = [], []
    for _ in range(500):
        k, iv = rng.integers(0, 256, 16, dtype=np.uint8).tobytes(), rng.integers(0, 256, 16, dtype=np.uint8).tobytes()
        cases.append('raw ' + ' '.join(k[4 * i:4 * i + 4].hex() for i in range(4)) + ' ' + ' '.join(iv[4 * i:4 * i + 4].hex() for i in range(4)))
        buf = (ctypes.c_uint32 * 16)()
        L.snow3g_keystream(k, iv, buf, 16)
        mine.append(''.join('%08x' % w for w in buf))
        key, cnt, br, d = rng.integers(0, 256, 16, dtype=np.uint8).tobytes(), int(rng.integers(2**32)), int(rng.integers(32)), int(rng.integers(2))
        cases.append(f'f8 {key.hex()} {cnt:08x} {br} {d}')
        b = ctypes.create_string_buffer(64)
        L.eea1_keystream(key, cnt, br, d, b, 64)
        mine.append(b.raw.hex())
    ref = subprocess.run([str(exe)], input='\n'.join(cases) + '\n', capture_output=True, text=True, check=True).stdout.split()
    mism = sum(a != b for a, b in zip(ref, mine)) + abs(len(ref) - len(mine))
    rep = dict(primitive='SNOW 3G core + UEA2 f8 vs official SAGE reference listings',
               source='ETSI/SAGE UEA2&UIA2 Doc 2 v1.1 Annex 4 (snow3gspec.pdf) and Doc 1 v2.1 Annex 4 (uea2uia2d1v21.pdf), compiled from the PDF text',
               random_cases=len(cases), mismatches=int(mism), passed=mism == 0)
    Path(out).write_text(json.dumps(rep, indent=1))
    print(rep)
    sys.exit(0 if mism == 0 else 1)


if __name__ == '__main__':
    main(*sys.argv[1:5])
