"""Verify both complete forecast archives before decoding the independent authored reference."""
import argparse
from hashlib import file_digest, sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np


HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
WORK=ROOT/'work/dec02-spectrum/programme-selection/controls'
DECODER_SHA='e07384175dad995379fb738a79e949cd2d25b002f65ad0fa6bda6b8f7a1f0184'


def digest(path):
    with path.open('rb') as f:
        return file_digest(f,'sha256').hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def reference(work):
    seal=read(work/'seal.json')
    generation=read(work/'generation.json')
    if (digest(work/'generation.json')!=seal['generation_sha256'] or list(seal['variants'])!=['a','b']
            or seal['protocol_sha256']!=digest(HERE/'controls-protocol.md') or not seal['filler_invariant']):
        raise ValueError('Validated dual-IQ forecast seal required')
    for name,row in seal['variants'].items():
        path=work/row['file']
        if digest(path)!=row['sha256']:
            raise ValueError('Forecast archive changed after seal')
        with np.load(path,allow_pickle=False) as z:
            if set(z.files)!={'coords','words','speech','music','mix','center_weights'}:
                raise ValueError('Incomplete programme forecast')
            if any(sha256(np.ascontiguousarray(z[k]).tobytes()).hexdigest()!=v for k,v in row['arrays_sha256'].items()):
                raise ValueError('Forecast arrays changed')
    decoder=ROOT/'work/evs_gcc_independent/EVS_dec'
    stream=work/'programme.192'
    if digest(stream)!=generation['source_stream_sha256'] or digest(decoder)!=DECODER_SHA:
        raise ValueError('Authored source hash or stock decoder changed')
    with TemporaryDirectory(dir=work) as tmp:
        pcm=Path(tmp)/'stock.pcm'
        subprocess.run([decoder,'-q','32',stream,pcm],check=True,capture_output=True)
        if pcm.stat().st_size!=4440*640*2:
            raise ValueError('Unexpected reference timeline')
        waveform=np.fromfile(pcm,'<i2').reshape(-1,640)
        p=work/'stock.npy'
        archived=Path(tmp)/'stock.npy'
        np.save(archived,waveform,allow_pickle=False)
        if p.exists():
            if digest(p)!=digest(archived):
                raise ValueError('Authored stock replay changed')
        else:
            archived.rename(p)
        result=dict(protocol_sha256=seal['protocol_sha256'],seal_sha256=digest(work/'seal.json'),
                    stock_file=p.name,stock_sha256=digest(p),stock_pcm_sha256=digest(pcm),
                    source_stream_sha256=generation['source_stream_sha256'],decoder_sha256=DECODER_SHA,
                    decoded_samples=waveform.size,sample_rate=32000,segments=generation['segments'])
    path=work/'reference.json'
    text=json.dumps(result,indent=2,allow_nan=False)+'\n'
    if path.exists() and path.read_text()!=text:
        raise ValueError('Authored reference receipt changed')
    path.write_text(text)
    print(f"Reference metadata {digest(path)}",flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work',type=Path,default=WORK)
    reference(p.parse_args().work.resolve())
