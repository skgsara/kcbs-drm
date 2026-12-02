"""Reproduce the seven named public music donors before fitting any new estimator."""
import argparse
from math import gcd
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
from scipy.signal import resample_poly
import soundfile as sf

import common as c


def extra(name, pin):
    file = c.checked(c.SPECTRUM / 'programme-selection/controls/sources' / pin['original_file'], pin['original_sha256'])
    original, rate = sf.read(file, dtype='float64', always_2d=True)
    div = gcd(rate, 32000)
    x = resample_poly(original.mean(axis=1), 32000 // div, rate // div)
    gain = min(.1 / np.sqrt(np.mean(x ** 2)), 10 ** (-1 / 20) / np.max(np.abs(x)))
    q = np.clip(np.rint(gain * x * 32768), -32768, 32767).astype('<i2')
    q = np.pad(q, (0, -len(q) % 640))
    if c.raw(q) != pin['input_pcm_sha256']:
        raise ValueError(f'Original donor waveform differs for {name}')
    bin_dir = c.ROOT / 'work/evs_gcc_independent'
    enc = c.checked(bin_dir / 'EVS_cod', pin['encoder_sha256'])
    dec = c.checked(bin_dir / 'EVS_dec', 'e07384175dad995379fb738a79e949cd2d25b002f65ad0fa6bda6b8f7a1f0184')
    with TemporaryDirectory() as temporary:
        root = Path(temporary)
        pcm, stream, stock = (root / x for x in ('input.pcm', 'music.192', 'stock.pcm'))
        q.tofile(pcm)
        subprocess.run([enc, '-q', '-max_band', 'SWB', '13200', '32', pcm, stream], check=True, capture_output=True)
        c.checked(stream, pin['stream_sha256'])
        frame = np.fromfile(stream, '<u2').reshape(-1, 266)
        if not np.all(frame[:, :2] == [0x6b21, 264]):
            raise ValueError('Incorrect EVS header')
        bits = frame[:, 2:][:, np.repeat(c.VISIBLE, 8)]
        if not np.isin(bits, [0x7f, 0x81]).all():
            raise ValueError('Invalid direct EVS symbols')
        words = np.zeros((len(frame), 33), np.uint8)
        words[:, c.VISIBLE] = np.packbits(bits == 0x81, axis=1)
        subprocess.run([dec, '-q', '32', stream, stock], check=True, capture_output=True)
        target = np.fromfile(stock, '<i2').reshape(-1, 640)
    return words, target


def prepare(out):
    registry = c.registrations()['training_sources']
    previous = c.read(c.checked(c.PRIOR/'input/manifest.json', c.old.INPUT_SHA))
    donors = {}
    out.mkdir(exist_ok=True, parents=True)
    for name in c.ALL:
        pin = registry[name]
        if name in c.A1:
            record = next(row for row in previous['predictions'] if row['source'] == name and row['fold'] == str(c.A1.index(name)))
            pcm = next(row for row in previous['donor_pcm'] if row['source'] == name)
            with np.load(c.checked(c.PRIOR/'input'/record['file'], record['sha256']), allow_pickle=False) as z:
                words = z['words']
            target = np.load(c.checked(c.PRIOR/'input'/pcm['file'], pcm['sha256']), allow_pickle=False)
        else:
            words, target = extra(name, pin)
        if (words.shape != (pin['words'], 33) or words[:, ~c.VISIBLE].any() or c.raw(words) != pin['directly_received_words_sha256']
                or target.dtype != np.int16 or target.shape != (len(words), 640)):
            raise ValueError('Invalid donor ' + name)
        path = out/(name+'.npz')
        with path.open('xb') as handle:
            np.savez_compressed(handle, words=words, stock=target)
        donors[name] = dict(frames=len(words), file=path.name, sha256=c.digest(path), words_sha256=c.raw(words),
                            stock_pcm_sha256=c.raw(target), original_source_record=pin)
        print('Verified donor', name, len(words), flush=True)
    c.save(out/'manifest.json', dict(protocol_sha256=c.PROTOCOL, prepare_sha256=c.digest(Path(__file__)), sources=donors))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=c.WORK/'donors')
    prepare(parser.parse_args().out)
