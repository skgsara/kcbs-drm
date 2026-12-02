"""Check native ConvTranspose1d CPU dispatch against the default on an open donor."""
import json
from pathlib import Path
from time import perf_counter

import numpy as np
from codec import Codec, DEPS, HERE, ROOT, digest
from codec_fast import FastCodec
from codec_bench import difference, pcm16, scores, sha_array


def main():
    path = ROOT / 'work/dec02-spectrum/acoustic-posterior/donors/s01/part-0/stock.pcm'
    pin = '170c5f0953cd186567099272413d40b14adcfb3426c6646429932e3c6d424cbb'
    if digest(path) != pin:
        raise ValueError('Open training donor s01/part-0 differs')
    stock = np.fromfile(path, dtype='<i2', count=30*32000)
    timed = {}
    def call(key, func):
        start = perf_counter()
        val = func()
        timed[key] = round(perf_counter()-start, 6)
        print(key, timed[key], flush=True)
        return val
    native, fast = Codec(), FastCodec()
    rows = []
    for seconds in (3,30):
        x = stock[:seconds*32000]
        z = call(f'{seconds}_encode', lambda: native.encode(x))
        a = call(f'{seconds}_aten', lambda: fast.decode_float(z,len(x)))
        b = call(f'{seconds}_default', lambda: native.decode_float(z,len(x)))
        row = {'seconds': seconds, 'fp32_difference': difference(b,a),
               'signed_max_abs_difference': int(np.max(np.abs(pcm16(b).astype('i4')-pcm16(a)))),
               'signed_sha256': {'default': sha_array(pcm16(b)), 'aten': sha_array(pcm16(a))},
               'copy': {'default': scores(x.astype('f4'),b), 'aten': scores(x.astype('f4'),a)}}
        assert row['signed_max_abs_difference'] <= 1 and row['fp32_difference']['maximum'] < .25
        rows.append(row)
        print(row, flush=True)
    receipt = {'stock_sha256': pin, 'runtime_sha256': digest(HERE/'codec.py'),
               'fast_runtime_sha256': digest(HERE/'codec_fast.py'),
               'benchmark_sha256': digest(Path(__file__)), 'timings_wall_seconds': timed, 'comparisons': rows}
    out = DEPS.parent/'benchmark/dispatch.json'
    out.write_text(json.dumps(receipt,indent=2,allow_nan=False)+'\n')
    print('receipt',digest(out))


if __name__ == '__main__':
    main()
