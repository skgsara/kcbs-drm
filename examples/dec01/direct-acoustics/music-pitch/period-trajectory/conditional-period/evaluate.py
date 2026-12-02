"""Measure sealed period trajectories on eight held-out pieces and two real-IQ passages."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
from scipy.io import wavfile

from conditional_predict import HERE, WORK, digest, fit, periods, sonify, write_json

sys.path.insert(0, str(HERE.parent/'harmonic'))
from score_harmonic import read_stock, previous
from compare_cd import read_mono


def compare(target, data):
    hz, strength, amp = periods(target, 32000)
    reliable = (strength >= .55) & (amp > amp.max() * 10**(-50/20))
    if len(hz) != len(data['pattern']):
        raise ValueError('different clocks')
    output = {}
    for name, mask in [('all', reliable), ('both', reliable & (data['pattern'] == 3)),
                       ('one', reliable & np.isin(data['pattern'], [1, 2]))]:
        row = dict(frames=int(mask.sum()))
        for arm in ('ordered', 'baseline', 'shifted'):
            f = data[arm]
            observed = periods(sonify(f), 32000)[0]
            for label, estimate in [(arm, f), (arm + '_oscillator', observed)]:
                err = 1200 * np.abs(np.log2(estimate[mask] / hz[mask]))
                row[label] = dict(hits=int(np.count_nonzero(err <= 100)), median_cents=float(np.median(err))) if len(err) else None
        output[name] = row
    return output


def run(forecasts, output):
    seal = json.loads((forecasts/'forecast.json').read_bytes())
    if seal['protocol_sha256'] != digest(HERE/'protocol.md'):
        raise ValueError('unexpected protocol')
    def load(name):
        r = seal['forecasts'][name]
        with np.load(fit.prior.verified(forecasts/r['file'], r['sha256'])) as z:
            return {k:z[k] for k in z.files}
    mixed, fresh = read_stock()
    held = {}
    for key, stock, cuts in [('mixed-a', mixed, previous.MIXED_CUTS), ('fresh-a', fresh, previous.FRESH_CUTS)]:
        full = load(key)
        for name, (lo, hi) in cuts.items():
            held[name] = compare(stock[lo:hi], {k:v[lo:hi] for k,v in full.items()})
    record = WORK/'performance/track01.flac'
    cd, _ = read_mono(record)
    clock = json.loads((WORK/'performance/results.json').read_bytes())['registration_clock']['cd_minus_radio_samples']
    radio = {}
    for name, sec in [('3205', 5.2), ('3205-next', 17.2)]:
        first = 2*clock + round(sec*32000)
        data = load(name)
        radio[name] = compare(cd[first:first+len(data['pattern'])*640],data)
        wavfile.write(str(output.parent / (name+'-conditional.wav')), 32000, sonify(data['ordered']))
    def delta(r):
        return (r['all']['ordered']['hits']-r['all']['baseline']['hits']) / r['all']['frames']
    med=float(np.median([delta(r) for r in held.values()]))
    difference=[delta(r) for r in radio.values()]
    pooled={arm:sum(r['one'][arm]['hits'] for r in radio.values()) for arm in ('ordered','baseline','shifted')}
    gate = med > 0 and min(difference) >= 0 and max(difference) > 0 and pooled['ordered'] > max(pooled['baseline'],pooled['shifted'])
    write_json(output,dict(protocol_sha256=digest(HERE/'protocol.md'),code_sha256=digest(Path(__file__)),
                           forecast_sha256=digest(forecasts/'forecast.json'),cd_sha256=digest(record),
                           corpus=held, radio=radio, median_heldout_paired_fraction=med,
                           radio_paired_fraction=difference, radio_pooled_one_active_hits=pooled, passes=gate))


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('forecasts',type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    run(a.forecasts,a.output)
