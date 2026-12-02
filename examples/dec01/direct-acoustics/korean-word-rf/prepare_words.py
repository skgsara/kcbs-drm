"""Extract six public EVS observations per externally word-segmented Seoul Corpus token."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE.parent/'vowel-korean'))
import prepare as stock

CLASSES = ('네','많이','그','뭐','어')
PROTOCOL_HASH = '6562a53d07f930ca8a40202db447e370dfc08d52faa66c8624e3097df8e1fbe5'
FOLDS=stock.FOLDS
CORPUS=ROOT/'work/dec01-iq/seoul-speech'
digest=stock.base.digest


def tokens(grid):
    tiers = [t for t in re.split(r'item \[\d+\]:',grid.decode('utf-16'))
             if 'name = "pWord.ortho."' in t and re.search(r'text = "[가-힣]+"',t)]
    if len(tiers)!=1:
        raise ValueError('missing unique Hangul orthography tier')
    pattern=r'intervals \[\d+\]:\s*xmin = ([\d.]+)\s*xmax = ([\d.]+)\s*text = "([^"]*)"'
    intervals=re.findall(pattern,tiers[0])
    if len(intervals)!=int(re.search(r'intervals: size = (\d+)',tiers[0])[1]):
        raise ValueError('incomplete annotation tier')
    for low,high,word in intervals:
        lo,hi=float(low),float(high)
        start, stop=int(np.ceil(50*lo-1e-8)),int(np.floor(50*hi+1e-8))
        n=stop-start
        if word in CLASSES and 0<=lo<hi<=240 and n>=6:
            centers=start+np.floor((np.arange(6)+.5)*n/6).astype(int)
            yield centers,n,CLASSES.index(word)


def prepare(out):
    if digest(HERE/'protocol.md')!=PROTOCOL_HASH:
        raise ValueError('unregistered protocol')
    out.mkdir(parents=True,exist_ok=False)
    grids=stock.load_labels(CORPUS)
    expected=json.loads((HERE.parent/'vowel-korean/result.json').read_bytes())['provenance']
    counts=np.zeros(5,int)
    for stem,grid in sorted(grids.items()):
        person=stem[:3]
        folder=CORPUS/'prepared'/person
        source=json.loads((folder/'manifest.json').read_bytes())
        if source != expected[person] or sha256(grid).hexdigest()!=source['label_sha256']:
            raise ValueError('unexpected Seoul source')
        for k in ('input.pcm','speech.192'):
            if digest(folder/k)!=source['files'][k]:
                raise ValueError('unexpected EVS input or encoded stream')
        sel,n,y=(np.stack(z) for z in zip(*tokens(grid)))
        words=stock.base.direct_words(folder/'speech.192')[sel]
        pcm=np.fromfile(folder/'input.pcm','<i2').astype(np.float64)/32768.
        # Analyze 40 ms centered on the same 20 ms EVS slot as each direct input.
        from scipy.signal import resample_poly
        raw=resample_poly(pcm,1,2)
        offsets=(sel*320+160)[...,None]+np.arange(-320,320)
        if offsets.min()<0 or offsets.max()>=len(raw):
            raise ValueError('edge at clean reference')
        power=np.abs(np.fft.rfft(raw[offsets]*np.hanning(640),1024))**2
        logmel=np.log(np.maximum(power @ stock.base.mel_weights().T,1e-12))
        clean=(logmel-logmel.mean(axis=-1,keepdims=True)).astype(np.float32)
        counts+=np.bincount(y,minlength=5)
        np.savez_compressed(out/(person+'.npz'),words=words,clean=clean,frames=sel,duration=n,y=y)
    np.testing.assert_array_equal(counts, [112,75,68,68,63])


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    prepare(p.parse_args().output)
