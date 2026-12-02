"""Rebuild the frozen RAVDESS-augmented spectral predictions on the four open A1 folds."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
ACOUSTICS = HERE.parents[2]
ROOT = ACOUSTICS.parents[2]
ALIGN = ACOUSTICS / 'speech-alignment'
spec = importlib.util.spec_from_file_location('speech_fusion_alignment', ALIGN/'evaluate.py')
alignment = importlib.util.module_from_spec(spec)
spec.loader.exec_module(alignment)
spectral = alignment.prior
CACHE = ROOT / 'work/dec01-iq/issue4-acelp/run1'


def band_hash(bands):
    return hashlib.sha256(np.ascontiguousarray(bands, dtype='<f4').tobytes()).hexdigest()


def sources():
    rows = json.loads((ALIGN/'receipt.json').read_bytes())['folds']
    result = []
    for fold in rows:
        path = CACHE / fold['source']
        stream, clear = path/'speech.192', path/'clean.pcm'
        if (spectral.envelope.sha256(stream) != fold['stock']['encoded_sha256'] or
                spectral.envelope.sha256(clear) != fold['stock']['normal_sha256']):
            raise ValueError('A1 source differs from timing study')
        words = alignment.direct_words(stream)
        visible = np.broadcast_to(np.arange(33)%3 != 1, words.shape)
        if np.any(words[~visible]):
            raise ValueError('nonzero erased placeholder')
        pcm = np.fromfile(clear,'<i2')
        result.append(spectral.Source(fold['source'],spectral.acoustic_features(words,visible),
                                      spectral.spectral_labels(pcm),pcm,fold['stock']))
    return rows,result


def run(folder):
    folder.mkdir()
    rows,data = sources()
    extra = alignment.augmentation.read_extra(alignment.augmentation.DEFAULT_MANIFEST)
    manifest = json.loads((ALIGN/'receipt.json').read_bytes())['training_manifest_sha256']
    if extra[2]['manifest_sha256'] != manifest:
        raise ValueError('frozen training set mismatch')
    for i,s in enumerate(data):
        bands = alignment.predictions([x for x in data if x is not s],s.inputs,extra)
        if band_hash(bands) != rows[i]['predicted_spectra_sha256']:
            raise ValueError('spectral model mismatch: '+s.name)
        with (folder/(s.name+'.npy')).open('xb') as store:
            np.save(store,bands,allow_pickle=False)
        print(s.name,band_hash(bands),flush=True)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path,help='new directory')
    with threadpool_limits(limits=1):
        run(p.parse_args().folder)
