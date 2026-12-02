"""Make fold-isolated sparse-ridge inputs for the short-time envelope study."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
from itertools import combinations
import json
import os
from pathlib import Path
import sys

import numpy as np
from scipy import sparse
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
ACOUSTICS = HERE.parent
sys.path.insert(0, str(ACOUSTICS/'voiced-pitch/trajectory/band-fusion'))
import predict as baseline
sys.path.insert(0, str(ACOUSTICS/'partial-speech-rf'))
# The legacy renderer pins itself to one CPU on import. Keep the received
# projection validation while allowing the independent fits to run in parallel.
original_affinity = os.sched_getaffinity(0) if hasattr(os, 'sched_getaffinity') else None
from render import read_test_projection
if original_affinity is not None:
    os.sched_setaffinity(0, original_affinity)

ROOT = baseline.ROOT
HELD_SEOUL = ('s02', 's11', 's27', 's36')
SEOUL_PINS = ACOUSTICS/'seoul-temporal/receipt.json'
SOURCE_DIR = ROOT/'work/dec01-iq/seoul-speech/prepared'
IQ_DIR = ROOT/'work/dec02-spectrum/korean-word-wave'
sha = baseline.alignment.augmentation.file_digest


def direct_hash(words):
    return hashlib.sha256(np.ascontiguousarray(words[:, np.arange(33)%3 != 1]).tobytes()).hexdigest()


def seoul_inputs(source_dir, iq_dir):
    manifest = json.loads(SEOUL_PINS.read_bytes())['training_sources']
    features, records = {}, {}
    for pin in manifest:
        name = pin['speaker']
        held = name in HELD_SEOUL
        stream = source_dir/name/'speech.192'
        if held:
            native = iq_dir/name/'rx/native'
            _, words = read_test_projection(native)
            input_record = dict(source='received_iq', projection_sha256=sha(native/'direct-slots.npz'),
                                signalling_sha256=sha(native/'signalling.json'))
        else:
            if sha(stream) != pin['stream_sha256']:
                raise ValueError('Seoul donor stream differs from published receipt: '+name)
            words = baseline.alignment.direct_words(stream)
            input_record = dict(source='stock_stream')

        if words.shape != (12000,33) or np.any(words[:,1::3]):
            raise ValueError('Seoul requires 12,000 fully projected words: '+name)
        limit = 3000 if held else 2400
        mask = np.broadcast_to(np.arange(33)%3 != 1, words.shape)
        features[name] = baseline.spectral.acoustic_features(words, mask)[:limit]
        input_record.update(complete_stream_frames=len(words), retained_frames=limit,
                            direct_octets_sha256=direct_hash(words), stream_sha256=pin['stream_sha256'])
        records[name] = input_record
    if len(features) != 16 or not set(HELD_SEOUL) <= features.keys():
        raise ValueError('incorrect external speaker cohort')
    return features, records


def save_bands(directory, name, bands):
    if bands.ndim != 2 or bands.shape[1] != 32 or bands.dtype != np.float32 or not np.isfinite(bands).all():
        raise ValueError('invalid initial spectrum: '+name)
    path = directory/(name+'.npy')
    with path.open('xb') as target:
        np.save(target, bands, allow_pickle=False)
    return dict(file=str(path.relative_to(directory.parent)), shape=list(bands.shape),
                sha256=sha(path), spectra_sha256=baseline.band_hash(bands))


def prepare(output, workers, source_dir, iq_dir):
    output.mkdir(parents=True, exist_ok=False)
    rows, data = baseline.sources()
    if len(data) != 4:
        raise ValueError('expected four labelled A1 sources')
    seo, seo_meta = seoul_inputs(source_dir, iq_dir)
    aug = baseline.alignment.augmentation
    extra = aug.read_extra(aug.DEFAULT_MANIFEST)
    expected = json.loads((baseline.ALIGN/'receipt.json').read_bytes())['training_manifest_sha256']
    if extra[2]['manifest_sha256'] != expected or extra[2]['retained_frames'] != 24000:
        raise ValueError('incorrect RAVDESS augmentation')
    for fold in range(len(data)):
        (output/f'fold-{fold}').mkdir()

    def run(held):
        # For a single exclusion the other three A1 sources train the original
        # receiver. A pair of exclusions yields two nested donor predictions
        # for reciprocal folds; neither source enters that fit.
        train = [s for i,s in enumerate(data) if i not in held]
        chunks = [(i, data[i].name, data[i].inputs) for i in held]
        if len(held) == 1:
            fold = held[0]
            chunks.extend((fold, name, matrix) for name,matrix in seo.items()
                          if fold == 0 or name not in HELD_SEOUL)
        else:
            i, j = held
            chunks = [(j, data[i].name, data[i].inputs), (i, data[j].name, data[j].inputs)]
        design = sparse.vstack([x for _,_,x in chunks], format='csr')
        bands = baseline.alignment.predictions(train, design, extra)
        offset = 0
        written = []
        for fold, name, x in chunks:
            piece = bands[offset:offset+x.shape[0]]
            offset += x.shape[0]
            if len(held) == 1 and name == data[fold].name:
                if baseline.band_hash(piece) != rows[fold]['predicted_spectra_sha256']:
                    raise ValueError('A1 ridge hash differs from the registered predictor: '+name)
            written.append(save_bands(output/f'fold-{fold}', name, piece))
        if offset != len(bands):
            raise ValueError('unexpected test matrix partition')
        print(f'Prepared exclusions {held}', flush=True)
        return dict(excluded_A1=[data[i].name for i in held], training_A1=[s.name for s in train], outputs=written)

    excluded = [*combinations(range(4),1), *combinations(range(4),2)]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        fits = list(pool.map(run, excluded))

    # Score provenance only after all receiver predictions have been written.
    for name in HELD_SEOUL:
        path = source_dir/name/'speech.192'
        if sha(path) != seo_meta[name]['stream_sha256']:
            raise ValueError('Seoul comparison source differs from the published receipt: '+name)
        if direct_hash(baseline.alignment.direct_words(path)) != seo_meta[name]['direct_octets_sha256']:
            raise ValueError('authored words differ from native IQ observations: '+name)

    receipt = dict(method='Three-source outer and two-source inner ridge with 24,000 RAVDESS centers',
                   A1=[dict(name=s.name, stream_sha256=r['stock']['encoded_sha256'],
                            pcm_sha256=r['stock']['normal_sha256']) for s,r in zip(data,rows,strict=True)],
                   held_out_Seoul=HELD_SEOUL, Seoul=seo_meta, RAVDESS=extra[2], fits=fits,
                   hashes={str(p.relative_to(ROOT)):sha(p) for p in
                           [Path(__file__), Path(baseline.__file__), Path(baseline.alignment.__file__),
                            SEOUL_PINS, baseline.ALIGN/'receipt.json']})
    with (output/'manifest.json').open('x') as manifest:
        json.dump(receipt,manifest,indent=2,allow_nan=False)
        manifest.write('\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    parser.add_argument('--seoul', type=Path, default=SOURCE_DIR)
    parser.add_argument('--iq', type=Path, default=IQ_DIR)
    parser.add_argument('--workers', type=int, default=2)
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        prepare(args.output,args.workers,args.seoul,args.iq)
