"""Freeze the offline performance stems and blinded test-mixture separator outputs."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import zipfile

import numpy as np
import torch
import torchaudio

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
FIELD = ROOT/'work/dec02-spectrum'
OUT = FIELD/'music-period-trajectory/performance-stems'
MODEL_HASH = '85ce4420e0852344b816487b4c4bb821bd406376b93bf684b2b76aa56404c46a'
PROTO = '81b15c74a7560bc32cb1e6a03ae3732bf7d1f820b767d8ddcc65a1198254b2a0'
SOURCES = {
    'duet': (FIELD/'nov19-received-period/reference/170940-audio.wav',
             '5e328208aba100fa72ccf8a752cd02c034fb6154b651ffd168e596212fca6e18', 0, 54),
    'instrumental': (FIELD/'music-period-trajectory/performance/track01.flac',
             '3f59b95b49f38e9b4232eacee16739f38addff5310d4ab4ae8f93f28ba03a7f8', 122, 34)
}


def digest(path, kind='sha256'):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, kind).hexdigest()


def checked(path, expected):
    if digest(path) != expected:
        raise ValueError(f'Hash mismatch: {path}')
    return Path(path)


def save(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False)+'\n')


def ffread(path, stream=0, start=0, duration=None):
    args=['ffmpeg','-nostdin','-loglevel','error','-i',str(path),'-map',f'0:a:{stream}','-ss',str(start)]
    if duration is not None:
        args.extend(['-t',str(duration)])
    data=subprocess.check_output([*args,'-ac','2','-ar','44100','-f','f32le','-'])
    return np.frombuffer(data,'<f4').reshape(-1,2).copy()


def separate(model, mixed):
    rate=44100
    norm=mixed.mean(axis=1)
    mu, sd = norm.mean(),norm.std()
    x = torch.from_numpy(np.ascontiguousarray(((mixed-mu)/sd).T))
    n=x.shape[1]
    stride, context=8*rate,rate
    pieces=[]
    for i in range(0,n,stride):
        width=min(stride,n-i)
        lo,hi=max(0,i-context),min(n,i+width+context)
        block=torch.nn.functional.pad(x[:,lo:hi],(max(0,context-i),max(0,i+width+context-n)))
        with torch.inference_mode():
            y=model(block[None])[0,[3,1],:,context:context+width].mean(1)
        pieces.append((y*sd+mu).numpy())
    return np.concatenate(pieces,axis=1)


def sample_controls():
    path=OUT/'controls.zip'
    if digest(path,'md5')!='dc2bdfac5b46ce742bd60009866758a5':
        raise ValueError('Official archive MD5 mismatch')
    with zipfile.ZipFile(path) as z:
        names=sorted(n for n in z.namelist() if 'test' in Path(n).parts and n.endswith('.stem.mp4'))
        if len(names)<8:
            raise ValueError('Test excerpts absent')
        controls={}
        for name in names[:8]:
            opaque=hashlib.sha256(('mixture '+name).encode()).hexdigest()[:16]
            mix=OUT/(opaque+'.mp4')
            mix.write_bytes(z.read(name))
            controls[opaque]=dict(member=name,file=mix.name,sha256=digest(mix))
    save(OUT/'control-key.json',controls)
    return {k:(OUT/v['file'],v['sha256'],0,7) for k,v in controls.items()}


def main(which):
    checked(HERE/'protocol.md',PROTO)
    path=checked(OUT/'demucs.pt',MODEL_HASH)
    torch.set_num_threads(2)
    model=torchaudio.models.hdemucs_high(sources=['drums','bass','other','vocals'])
    model.load_state_dict(torch.load(path,map_location='cpu',weights_only=True))
    model.eval()
    sources=SOURCES if which=='performance' else sample_controls()
    rows={}
    for name,(src,pin,start,nsec) in sources.items():
        mixed=ffread(checked(src,pin),start=start,duration=nsec)
        y=separate(model,mixed)
        assert y.shape==(2,len(mixed)) and np.isfinite(y).all()
        dest=OUT/(name+'-separated.npz')
        np.savez(dest,voice=y[0],bass=y[1],mix=mixed.mean(1))
        rows[name]=dict(source_sha256=pin,source_crop=[start,nsec],samples=len(mixed),
                        file=dest.name,sha256=digest(dest))
        print('frozen',name,len(mixed),flush=True)
    save(OUT/(which+'-seal.json'),dict(protocol_sha256=PROTO,model_sha256=MODEL_HASH,
         source_code_sha256=digest(Path(__file__)),sources=rows))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('which',choices=['controls','performance'])
    main(p.parse_args().which)
