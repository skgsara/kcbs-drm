"""Create disjoint donor features, fit matched EnCodec-state models, select a donor-only dose."""
import argparse
from hashlib import sha256
from pathlib import Path

import numpy as np
from pystoi import stoi
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

import latent as l

DOSES = (.25, .5, 1.)


def wave(path):
    sr, pcm = wavfile.read(path,mmap=True)
    if sr != 32000 or pcm.dtype != np.int16 or pcm.ndim != 1:
        raise ValueError(f'Invalid donor signed wave at {path}')
    return pcm


def donor(speaker, stage, reg):
    part = 'part-0' if stage == 'train' else 'part-1'
    start, end = (0,3000) if stage == 'train' else (224*50,234*50)
    record = reg['blocks'][speaker+'/'+part]
    entry = l.PRIOR/'donors'/speaker/part
    metadata = l.read(l.check(entry/'manifest.json',record['sha256']))
    def take(k):
        d = metadata['files'][k]
        return l.check(entry/d['name'],d['sha256'])
    stock = np.fromfile(take('stock'),'<i2',count=640*(end-start),offset=start*640*2)
    if stage == 'train':
        folder = l.PRIOR/'boundary'/speaker/'small'
        info = l.read(folder/'features.json')
        source = wave(l.check(folder/'released.wav',info['released_wav_sha256']))
        if sha256(stock.tobytes()).hexdigest() != info['stock_prefix_sha256'] or info['fit_words'] != end:
            raise ValueError('Wrong isolated fitting prefix')
    else:
        folder = l.PRIOR/'features'/speaker/part
        info = l.read(folder/'features.json')
        source = wave(take('released'))[start*640:end*640]
    x = np.load(l.check(folder/'x.npy',info['files']['x']),allow_pickle=False,mmap_mode='r')[start:end]
    if info['donor_manifest_sha256'] != record['sha256'] or x.shape != (end-start,402) or len(source) != len(stock):
        raise ValueError('Donor splits or signed clock differ')
    return np.asarray(source),stock,np.asarray(x)


def prepare(idx, groups):
    from codec import Codec
    reg = l.read(l.check(l.PRIOR/'donors/manifest.json',l.REGISTRY))
    codec = Codec()
    for speaker in l.NAMES[idx::groups]:
        for stage in ('train','calibrate'):
            directory = l.WORK/'features'/speaker/stage
            directory.mkdir(parents=True,exist_ok=True)
            source,stock,x = donor(speaker,stage,reg)
            z = codec.encode(source)
            truth = codec.encode(stock)
            if truth.shape != z.shape or z.shape != ((3*len(x)+1)//2,128):
                raise ValueError('Stock and released codec clocks differ')
            path = directory/'states.npz'
            with path.open('xb') as handle:
                np.savez_compressed(handle, source=z, stock=truth)
            l.save(directory/'receipt.json',dict(donor=speaker, split=stage, protocol_sha256=l.PROTOCOL,
                codec_sha256=l.digest(l.HERE/'codec.py'),sha256=l.digest(path),source_pcm_sha256=sha256(source.tobytes()).hexdigest(),
                stock_pcm_sha256=sha256(stock.tobytes()).hexdigest(),words=len(x),hops=len(z)))
            print('Prepared',speaker,stage,len(z),flush=True)


def load(speaker,stage,reg):
    folder=l.WORK/'features'/speaker/stage
    receipt=l.read(folder/'receipt.json')
    source, stock, x=donor(speaker,stage,reg)
    if (receipt['protocol_sha256'] != l.PROTOCOL or receipt['codec_sha256'] != l.digest(l.HERE/'codec.py') or
        sha256(source.tobytes()).hexdigest()!=receipt['source_pcm_sha256'] or
        sha256(stock.tobytes()).hexdigest()!=receipt['stock_pcm_sha256']):
        raise ValueError('Donor or codec changed')
    with np.load(l.check(folder/'states.npz',receipt['sha256']),allow_pickle=False) as z:
        return source,stock,z['source'],z['stock'],l.features(z['source'],x)


def score(stock, signal, i):
    np.random.seed(l.SEED+i)
    return float(stoi(stock.astype('f8'),signal.astype('f8'),32000,extended=True))


def train():
    from codec_fast import FastCodec as Codec
    codec=Codec()
    reg=l.read(l.check(l.PRIOR/'donors/manifest.json',l.REGISTRY))
    xs,targets=[],[]
    for speaker in l.NAMES:
        _,_,z,truth,x=load(speaker,'train',reg)
        xs.append(x)
        targets.append(truth-z)
    x=np.concatenate(xs)
    y=np.concatenate(targets)
    del xs,targets
    models,losses,pins = {},{},{}
    for name in ('direct','spectral'):
        models[name],losses[name] = l.fit(x,y,name=='spectral')
        path=l.WORK/(name+'.npz')
        with path.open('xb') as handle:
            np.savez_compressed(handle,**models[name])
        pins[name]=l.digest(path)
        print('Fitted',name,losses[name],flush=True)
    del x,y
    rows={}
    for i,speaker in enumerate(l.NAMES):
        source,stock,z,truth,x=load(speaker,'calibrate',reg)
        diff=l.residual(x,models['direct'])
        spectral=l.residual(x,models['spectral'],True)
        copy=codec.decode_pcm(truth,len(stock))
        roundtrip=codec.decode_float(z,len(source))
        row=dict(source=score(stock,source,i), stock_continuous_copy=score(stock,copy,i),
                 roundtrip=score(stock,l.pcm(roundtrip,source)[0],i),
                 latent_mse={'source':float(np.mean((truth-z)**2)), 'direct':float(np.mean((truth-z-diff)**2)),
                             'spectral':float(np.mean((truth-z-spectral)**2))},dose={})
        for dose in DOSES:
            synth=codec.decode_float(z+dose*diff,len(source))
            candidate,n=l.pcm(source.astype('f4')+(synth-roundtrip),source)
            row['dose'][str(dose)]={'estoi':score(stock,candidate,i),'clipped':n,
                'pure_estoi':score(stock,l.pcm(synth,source)[0],i)}
        rows[speaker]=row
        print('Donor calibration',speaker,flush=True)
    medians={str(d):float(np.median([r['dose'][str(d)]['estoi']-r['source'] for r in rows.values()])) for d in DOSES}
    dose=max(DOSES,key=lambda d:medians[str(d)])
    ceiling=float(np.median([r['stock_continuous_copy'] for r in rows.values()]))
    l.save(l.WORK/'fit.json',dict(protocol_sha256=l.PROTOCOL, registry_sha256=l.REGISTRY, model_sha256=l.digest(l.HERE/'latent.py'),
           codec_sha256=l.digest(l.HERE/'codec.py'), decoder_dispatch_sha256=l.digest(l.HERE/'codec_fast.py'), model_weights=pins, training_sha256=l.digest(Path(__file__)),
           training_minutes=16,training_hops=72000,calibration_hops=12000,losses=losses,
           selected_dose=dose,calibration_median_gains=medians,stock_copy_median=ceiling,
           score_external=bool(ceiling>.75),calibration=rows))
    print('FROZEN',dose,medians,'ceiling',ceiling,flush=True)


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    a=p.add_subparsers(dest='action',required=True)
    prep=a.add_parser('prepare')
    prep.add_argument('--group',type=int,default=0)
    prep.add_argument('--groups',type=int,default=1)
    a.add_parser('fit')
    args=p.parse_args()
    l.check(l.HERE/'protocol.md',l.PROTOCOL)
    with threadpool_limits(limits=1):
        if args.action=='prepare':
            prepare(args.group,args.groups)
        else:
            train()
