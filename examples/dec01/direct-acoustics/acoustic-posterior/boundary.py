"""Render isolated fitting prefixes before computing receiver inputs at internal splits."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

import network as net
from network import h
from donors import released


BOUNDARY='3179d4cdb98bacae5e8a9509b585098468558c17e9b9a9c5c1ff728088fc7370'


def process(job):
    speaker,part,size=job
    cutoff=3000 if size=='small' else 10500
    source=net.WORK/'donors'/speaker/part
    meta=h.read(source/'manifest.json')
    if meta['protocol_sha256']!=net.DONOR_PROTOCOL or meta['speaker']!=speaker:
        raise ValueError('Unregistered donor')
    def file(k):
        r=meta['files'][k]
        return h.check(source/r['name'],r['sha256'])
    words=np.load(file('words'),allow_pickle=False)[:cutoff].copy()
    stock=np.fromfile(file('stock'),'<i2',count=cutoff*h.WORD)
    if words.shape!=(cutoff,33) or len(stock)!=cutoff*h.WORD:
        raise ValueError('Missing fitting prefix')
    with threadpool_limits(limits=1):
        pcm,_=released.waveform(words)
        x,base=net.inputs(words,pcm)
        target=h.analyze(stock)
    out=net.WORK/'boundary'/speaker/size
    out.mkdir(parents=True,exist_ok=False)
    files={}
    for k,y in [('x',x),('base',base),('target',target)]:
        np.save(out/(k+'.npy'),y,allow_pickle=False)
        files[k]=h.digest(out/(k+'.npy'))
    wavfile.write(out/'released.wav',32000,pcm)
    h.write(out/'features.json',dict(protocol_sha256=net.PROTOCOL,boundary_protocol_sha256=BOUNDARY,
            donor_manifest_sha256=h.digest(source/'manifest.json'),donor_stock_sha256=meta['files']['stock']['sha256'],
            donor=speaker,part=part,fit_words=cutoff,word_prefix_sha256=sha256(words.tobytes()).hexdigest(),
            stock_prefix_sha256=sha256(stock.tobytes()).hexdigest(),signed_pcm_sha256=sha256(pcm.tobytes()).hexdigest(),
            released_wav_sha256=h.digest(out/'released.wav'),producer_sha256=h.digest(Path(__file__)),files=files))
    print('Isolated',speaker,size,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workers',type=int,default=2);a=p.parse_args()
    h.check(net.HERE/'fit-boundary.md',BOUNDARY)
    jobs=[(n,p,s) for p,s in [('part-0','small'),('part-1','large')] for n in net.NAMES]
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        list(pool.map(process,jobs))
