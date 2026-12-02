"""Measure segment-local eSTOI and delivered level on sealed read-speech estimates."""
import argparse
import json
from pathlib import Path

import numpy as np
from pystoi import stoi
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

from transmission import HERE, PROTOCOL, WORK, check, digest, save


def score(work):
    seal = json.loads((work/'frozen.json').read_bytes())
    check(HERE/'protocol.md',PROTOCOL)
    if seal['protocol_sha256']!=PROTOCOL or len(seal['utterances'])!=24:
        raise ValueError('unexpected test cohort')
    waves = {}
    for arm,row in seal['files'].items():
        rate,signal = wavfile.read(check(work/row['path'],row['sha256']))
        if rate!=32000 or signal.shape!=(seal['samples'],) or signal.dtype!=np.int16:
            raise ValueError('different rendered PCM timeline')
        waves[arm] = signal.astype(float)
    rows = []
    for i,item in enumerate(seal['utterances']):
        a,b = item['start_sample'],item['end_sample']
        reference = waves['stock'][a:b]
        rms = np.sqrt(np.mean(reference**2))
        arms = {}
        for name in ('baseline','waveform','clean'):
            chunk = waves[name][a:b]
            np.random.seed(20261202+i)
            value = float(stoi(reference,chunk,32000,extended=True))
            arms[name] = dict(estoi=value,rms_db_vs_stock=float(20*np.log10(np.sqrt(np.mean(chunk**2))/rms)),
                              rail_samples=int(np.sum(np.abs(chunk)>=32767)))
        rows.append(dict(filename=item['filename'],original_duration_seconds=(b-a)/32000,
                         stock_rms_dbfs=float(20*np.log10(rms/32768)),arms=arms))
    diffs = np.array([r['arms']['waveform']['estoi']-r['arms']['baseline']['estoi'] for r in rows])
    return dict(protocol_sha256=PROTOCOL,seal_sha256=digest(work/'frozen.json'),source_iq_sha256=seal['iq_sha256'],
                seconds=seal['samples']/32000,reference_seconds=sum(r['original_duration_seconds'] for r in rows),
                median_estoi={name:float(np.median([r['arms'][name]['estoi'] for r in rows])) for name in rows[0]['arms']},
                paired_waveform_gain=float(np.median(diffs)),improved_count=int(np.sum(diffs>0)),
                above_060=sum(r['arms']['waveform']['estoi']>=.60 for r in rows),utterances=rows)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work',type=Path,default=WORK)
    p.add_argument('--output',type=Path,default=HERE/'acoustics.json')
    a = p.parse_args()
    with threadpool_limits(limits=1):
        save(a.output,score(a.work))
