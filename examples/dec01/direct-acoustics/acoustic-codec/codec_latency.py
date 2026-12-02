"""Fixed ±100 ms signed correlation of training stock with its own continuous copy."""
import json
from pathlib import Path

import numpy as np
from scipy.signal import correlate
from pystoi import stoi

from codec import DEPS, HERE, ROOT, digest
from codec_bench import REGISTRY, rms, sha_array
from codec_fast import FastCodec


def run():
    source = ROOT / 'work/dec02-spectrum/acoustic-posterior/donors'
    assert digest(source/'manifest.json') == REGISTRY
    c = FastCodec()
    result = {}
    rate = 32000
    n = 30 * rate
    lag_limit = rate // 10
    for name in ('s01','s03'):
        donor = source / name / 'part-0'
        path = donor / 'stock.pcm'
        pin = json.loads((donor/'manifest.json').read_bytes())['files']['stock']['sha256']
        assert digest(path) == pin
        x = np.fromfile(path,dtype='<i2',count=n)
        y = c.decode_float(c.encode(x),n)
        xx = x.astype(np.float64)
        yy = y.astype(np.float64)
        corr = correlate(yy-yy.mean(), xx-xx.mean(), mode='full', method='fft')
        offset = n-1
        lag = int(np.argmax(corr[offset-lag_limit:offset+lag_limit+1])-lag_limit)
        # Consistent overlap width for the paired score, irrespective of sign.
        start, end = lag_limit, n-lag_limit
        raw = float(stoi(xx,yy,rate,extended=True))
        zero = float(stoi(xx[start:end],yy[start:end],rate,extended=True))
        adjusted = float(stoi(xx[start:end],yy[start+lag:end+lag],rate,extended=True))
        row = dict(stock_sha256=pin,input_sha256=sha_array(x),float_copy_sha256=sha_array(y),
                   stock_rms=rms(xx),copy_rms=rms(yy),argmax_lag_samples=lag,
                   argmax_lag_ms=lag/32,estoi_full_at_zero=raw,estoi_trimmed_at_zero=zero,
                   estoi_trimmed_at_best_lag=adjusted,search_limit_samples=lag_limit)
        print(name,json.dumps(row),flush=True)
        result[name]=row
    receipt = dict(source_registry_sha256=REGISTRY,interval_seconds=[0,30],rate=rate,
                   lag_convention='positive means the copy trails stock',
                   runtime_sha256=digest(HERE/'codec.py'),dispatch_sha256=digest(HERE/'codec_fast.py'),
                   script_sha256=digest(Path(__file__)),speakers=result)
    dest=DEPS.parent/'benchmark/latency.json'
    dest.write_text(json.dumps(receipt,indent=2,allow_nan=False)+'\n')


if __name__ == '__main__':
    run()
