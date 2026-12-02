"""Offline assessment of stock-defined spectral unit posteriors after the IQ forecasts seal."""
import argparse
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

import model as h


READINGS = {
    'kss': ('kss-readback-labelled', '288547af2ec4ce8b2689a83cca59fd742bd9a76676802c831bf95d9db313527d'),
    'fleurs': ('korean-readback/bandwidth-control', '4f22ca97c7f4c2ab8d85587b61bffd30acfe362aa8632feccdfe24b72afc3e59'),
}
NAMES = ('s05', 's10', 's15', 's20', 's25', 's30', 's35', 's40')


def stock_pcm(name, ledger, decoder, temp):
    if name in READINGS:
        directory, pin = READINGS[name]
        folder = h.FIELD/directory
        meta = h.read(h.check(folder/'frozen.json', pin))
        r = meta['files']['stock']
        rate, x = wavfile.read(h.check(folder/r['path'], r['sha256']))
        if rate != 32000 or len(x) != meta['samples']:
            raise ValueError(f'Different authored stock clock at {name}')
        return x
    row = next(r for r in ledger['sources'] if r['source'] == name)
    stream = h.check(h.FIELD/'speaker-diversity/holdouts'/name/'speech.192', row['reference_stream_sha256'])
    path = temp/(name+'.pcm')
    subprocess.run([decoder, '-q', '32', stream, path], check=True, capture_output=True)
    return np.fromfile(h.check(path, row['reference_pcm_s16le_sha256']), '<i2')


def evaluate():
    h.check(h.HERE/'protocol.md', h.PROTOCOL)
    delivery = h.WORK/'forecasts.json'
    seal = h.read(delivery)
    if seal['protocol_sha256'] != h.PROTOCOL or set(seal['sources']) != {'kss', 'fleurs', 'nov28', *NAMES}:
        raise ValueError('Missing full eleven-source forecast')
    for name, files in seal['sources'].items():
        if set(files) != {'source', 'prior', 'candidate', 'independent', 'waveform', 'shuffled', 'fixed'}:
            raise ValueError(f'Incomplete treatment set at {name}')
        for arm, row in files.items():
            h.check(h.ROOT/row['path'], row['sha256'])
        meta = seal['receiver'][name]
        h.check(h.ROOT/meta['posterior_path'], meta['posterior_sha256'])
    with np.load(h.check(h.WORK/'units.npz', seal['weights_sha256']), allow_pickle=False) as model:
        m = {k: model[k] for k in ('centers','target_mean','target_sd','occupancy')}
    known = h.read(h.check(h.AC/'waveform-speech-objective/level-calibration/fresh-eight.json',
                           'e68fc3087233acac3928ea90a538a969c98328057c833d4a3ea442c674a83249'))
    decoder = h.check(h.ROOT/'work/evs_gcc_independent/EVS_dec', known['decoder_sha256'])
    scores = {}
    with TemporaryDirectory() as temporary:
        for name in ('kss', 'fleurs', *NAMES):
            stock = stock_pcm(name, known, decoder, Path(temporary))
            meta = seal['receiver'][name]
            gold = h.gold_unit(h.analyze(stock), m)
            if len(gold) != meta['words']:
                raise ValueError('Different stock and received word clock')
            n_class = np.bincount(gold, minlength=h.K)
            seen = n_class > 0
            arms = {}
            with np.load(h.ROOT/meta['posterior_path'], allow_pickle=False) as post:
                if set(post.files) != {'candidate', 'independent', 'waveform'}:
                    raise ValueError('Different frozen posterior panel')
                for arm in ('marginal', *post.files):
                    p = np.broadcast_to(m['occupancy'], (len(gold),h.K)) if arm == 'marginal' else post[arm]
                    if p.shape != (len(gold),h.K) or np.any(p<0) or not np.allclose(p.sum(axis=1), 1, atol=2e-6):
                        raise ValueError('Invalid posterior probabilities')
                    hits = gold == p.argmax(axis=1)
                    matched = np.bincount(gold[hits], minlength=h.K)
                    arms[arm] = dict(correct=int(hits.sum()), accuracy=float(hits.mean()),
                            balanced_accuracy=float(np.mean(matched[seen]/n_class[seen])),
                            mean_nats=float(-np.log(np.maximum(1e-30, p[np.arange(len(p)),gold])).mean()))
            scores[name] = dict(words=len(gold), stock_units_observed=int(seen.sum()), arms=arms)
    return dict(protocol_sha256=h.PROTOCOL, scorer_sha256=h.digest(Path(__file__)), forecast_sha256=h.digest(delivery),
                sources=scores)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, default=h.HERE/'units.json')
    a = p.parse_args()
    with threadpool_limits(limits=1):
        h.write(a.output, evaluate())
