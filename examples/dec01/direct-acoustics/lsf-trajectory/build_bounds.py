"""Summarize public EVS quantizer populations into conservative integer-Hz extrema."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from prepare import AR, tables


def outward(a, b):
    pair = np.stack([np.floor(a), np.ceil(b)])
    if np.any(np.abs(pair) >= 32767):
        raise ValueError('unexpected public LPC codebook range')
    return pair.astype('<i2')


def generate(output):
    with TemporaryDirectory() as folder:
        books = tables(Path(folder))
    data = {}
    for i, book in enumerate(books):
        # The most significant one or two bits of coarse stage 1 are in the
        # mandatory mode octet. Ignore every other regular-stage bit.
        count = 4 if i == 0 else 2
        families = np.split(book.regular[0], count)
        coarse = []
        for family in families:
            low = family.min(axis=0).astype(float)
            high = family.max(axis=0).astype(float)
            for stage in book.regular[1:]:
                low += stage.min(axis=0)
                high += stage.max(axis=0)
            coarse.append(outward(low,high))
        data[f'coarse_{i}'] = np.stack(coarse)
        starts = np.arange(0,len(book.first),64)
        a = np.minimum.reduceat(book.first,starts,axis=0)
        b = np.maximum.reduceat(book.first,starts,axis=0)
        data[f'low_{i}'] = outward(a,b)
        data[f'high_{i}'] = outward(book.second.min(axis=0),book.second.max(axis=0))
    data['mode_means'] = np.stack([b.fixed for b in books]).astype('<f4')
    data['ar'] = AR.astype('<f4')
    with output.open('xb') as f:
        np.savez_compressed(f,**data)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    generate(parser.parse_args().output)
