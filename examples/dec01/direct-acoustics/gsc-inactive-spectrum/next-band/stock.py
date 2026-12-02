"""Build the public second-band codebooks and replay the passive authored observations."""
from pathlib import Path
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from receive import WORK, ROOT, digest
from check import KNOWN, MASK, file_map

OUT = WORK / 'next-band'
OUT.mkdir(parents=True, exist_ok=True)
SRC = ROOT / 'work/ref/evs/src/c-code'


def build():
    units = ['gs_bitallocation', 'pvq_com', 'index_pvq_opt', 'tools', 'rom_com',
             'basop_util', 'basop32', 'basop_mpy', 'range_com', 'enh1632']
    paths = [SRC/'lib_com'/(u+'.c') for u in units]
    includes = ['-I'+str(SRC/d) for d in ('lib_com', 'lib_dec', 'lib_enc')]
    subprocess.run(['gcc', '-std=gnu99', '-O0', '-ffunction-sections', '-fdata-sections',
                    *includes, HERE/'layout.c', *(p for p in paths if p.exists()),
                    '-Wl,--gc-sections', '-lm', '-o', OUT/'layout'], check=True)
    subprocess.run([OUT/'layout', OUT/'stock.i8'], check=True)
    raw = np.fromfile(OUT/'stock.i8', np.int8)
    tables = {2: raw[:8192].reshape(2,256,16), 3: raw[8192:].reshape(2,2736,16)}
    for k, table in tables.items():
        assert (np.abs(table).sum(axis=-1) == k).all()
        assert len(np.unique(table.reshape(-1,16), axis=0)) == table.size // 16
    return tables


def authored_words(name):
    stream, baseline, options = file_map(name)
    symbols = np.fromfile(stream,'<u2').reshape(-1,266)
    assert np.all(symbols[:,:2] == [0x6b21,264])
    direct = np.zeros((len(symbols),33), np.uint8)
    direct[:,MASK] = np.packbits(symbols[:,2:][:,np.repeat(MASK,8)] == 0x81, axis=1)
    pcm, trace = WORK/(name+'.pcm'), WORK/(name+'.trace')
    if not trace.exists() or not pcm.exists():
        binary = WORK/'build/observe'
        if not binary.exists():
            import observe
            observe.main()
        with trace.open('w') as log:
            subprocess.run([binary, '-q', *options, stream, pcm],
                            stdout=subprocess.DEVNULL, stderr=log, check=True)
    assert digest(pcm) == digest(baseline)
    return direct, np.broadcast_to(MASK,direct.shape), trace


def trace_vectors(path):
    physical = {}
    for line in path.open():
        if line.startswith('B '):
            numbers = np.array(line.split()[1:],int)
            frame = numbers[0]
            allocation = numbers[5:].reshape(-1,2)
            physical[frame] = allocation[:,0]
        elif line.startswith('V '):
            fields = line.split()
            if fields[2] == '6':
                frame, group, k, dim, size, rank, sign = map(int,fields[1:8])
                assert physical[frame][group] == 6 and dim == 16
                assert list(map(int,fields[8:10])) == ([232,231] if k==2 else [232,227])
                assert int(fields[12]) == 268435455
                yield frame, k, rank, sign, np.asarray(fields[13:],int)


if __name__ == '__main__':
    build()
