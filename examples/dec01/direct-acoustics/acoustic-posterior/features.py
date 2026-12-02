"""Produce signed acoustic-model inputs as enrolled training donor blocks are published."""
import argparse
from pathlib import Path
import time

import numpy as np
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

import network as net
from network import h


def prepare(speaker, part, dest):
    source = net.WORK/'donors'/speaker/part
    manifest = source/'manifest.json'
    d = h.read(manifest)
    if d['protocol_sha256'] != net.DONOR_PROTOCOL or d['speaker'] != speaker or d['words'] != 12000:
        raise ValueError('Unregistered donor source')
    def file(key):
        row=d['files'][key]
        return h.check(source/row['name'], row['sha256'])
    words=np.load(file('words'),allow_pickle=False)
    rate, pcm=wavfile.read(file('released'))
    stock=np.fromfile(file('stock'),'<i2')
    if rate!=32000 or words.shape!=(12000,33) or len(pcm)!=len(stock):
        raise ValueError('Unexpected donor blocks')
    x,base=net.inputs(words,pcm)
    target=h.analyze(stock)
    if x.shape!=(len(words),402) or target.shape!=base.shape or not np.isfinite(x).all():
        raise ValueError('Invalid feature grid')
    dest.mkdir(parents=True,exist_ok=False)
    np.save(dest/'x.npy',x,allow_pickle=False)
    np.save(dest/'base.npy',base,allow_pickle=False)
    np.save(dest/'target.npy',target,allow_pickle=False)
    h.write(dest/'features.json',dict(protocol_sha256=net.PROTOCOL, donor_manifest_sha256=h.digest(manifest),
            donor_stock_sha256=d['files']['stock']['sha256'], producer_sha256=h.digest(Path(__file__)),
            network_sha256=h.digest(Path(net.__file__)), unit_code_sha256=h.digest(Path(h.__file__)),
            files={p:h.digest(dest/(p+'.npy')) for p in ('x','base','target')}))


def prepare_all(wait):
    root=net.WORK/'features'
    pending={(n,p) for n in net.NAMES for p in ('part-0','part-1')}
    while pending:
        ready=sorted((n,p) for n,p in pending if (net.WORK/'donors'/n/p/'manifest.json').exists())
        for name,part in ready:
            dest=root/name/part
            if not (dest/'features.json').exists():
                prepare(name,part,dest)
                print('Prepared',name,part,flush=True)
            pending.remove((name,part))
        if pending:
            if not wait:
                return
            time.sleep(3)
    records={n:{p:h.digest(root/n/p/'features.json') for p in ('part-0','part-1')} for n in net.NAMES}
    h.write(root/'manifest.json',dict(protocol_sha256=net.PROTOCOL, sources=records))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--wait',action='store_true');args=p.parse_args()
    h.check(net.HERE/'protocol.md',net.PROTOCOL)
    h.check(Path(h.__file__),'dc5647c6663f915ff5f2f7d60430bc811614aa04c72f6203a4d71c2e18da70fa')
    with threadpool_limits(limits=1):
        prepare_all(args.wait)
