"""Demodulate and forecast each authored IQ independently. Seal both before opening stock."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from hashlib import file_digest, sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import wave

import numpy as np
from threadpoolctl import threadpool_limits

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
WORK=ROOT/'work/dec02-spectrum/programme-selection/controls'
sys.path[:0]=[str(ROOT/'scripts'),str(HERE.parent/'intelligibility-training')]
import estimate_kcbs_speech as speech
from kcbs_music_waveform import estimate_run,load_model,MODEL_SHA256
from receiver import estimate
from render import read_test_projection
from selector import mix

PROTOCOL='9a0d0ff1370cc0a235d8aab5d863f9b7db100f63989e3c9d712bb0514d5423d1'
SELECTOR='6fe542a2b1c7b1da09da1173ec89fd6a0ea23b642165cfa591a5562dc893b7ea'
RX=HERE.parent/'vowel-rf/receive.py'


def digest(path):
    with path.open('rb') as f:
        return file_digest(f,'sha256').hexdigest()


def raw(x):
    return sha256(np.ascontiguousarray(x).tobytes()).hexdigest()


def save(path,report):
    encoded=json.dumps(report,indent=2,allow_nan=False)+'\n'
    if path.exists():
        if path.read_text()!=encoded:
            raise ValueError(f'Previous immutable receipt differs: {path}')
    else:
        with path.open('x') as f:
            f.write(encoded)


def receive(task):
    iq,directory=task
    native=directory/'rx'
    with TemporaryDirectory(dir=directory) as tmp:
        stage=Path(tmp)/'native'
        with (directory/'receive.log').open('w') as log:
            subprocess.run([sys.executable,'-B',RX,iq,stage],stdout=log,stderr=subprocess.STDOUT,check=True)
        if not native.exists():
            stage.rename(native)
        elif any(digest(stage/f)!=digest(native/f) for f in ('direct-slots.npz','transport/packets.npz','signalling.json')):
            raise ValueError('Independent native replay changed')
    ticks,words=read_test_projection(native)
    if len(words)!=20*len(ticks):
        raise ValueError('Word and native row counts differ')
    coords=(20*ticks[:,None]+np.arange(20)).astype('<i8').ravel()
    with np.load(native/'transport/packets.npz',allow_pickle=False) as z:
        selected=np.isin(z['ticks'],ticks)
        np.testing.assert_array_equal(z['ticks'][selected],ticks)
        if not z['packet_ok'][selected].all():
            raise ValueError('Incomplete programme packet')
    profile,profile_sha=speech.load_waveform_profile()
    predict=partial(estimate,spectrum_profile=profile)
    with TemporaryDirectory(dir=directory) as tmp:
        speech_wav=Path(tmp)/'speech.wav'
        with wave.open(str(speech_wav),'wb') as writer:
            writer.setparams((1,2,32000,0,'NONE','not compressed'))
            clipped=speech.write_run(writer,words,predict)
        with wave.open(str(speech_wav)) as r:
            s=np.frombuffer(r.readframes(r.getnframes()),dtype='<i2').reshape(-1,640)
    m=estimate_run(words,coords,load_model())
    mixed,weights=mix(words[:,0],s,m)
    arrays=dict(coords=coords,words=words,speech=s,music=m,mix=mixed,center_weights=weights)
    if mixed.shape!=(len(words),640) or s.shape!=mixed.shape or weights.shape!=(len(words),):
        raise ValueError('Incorrect specialist or selector time grid')
    path=directory/'predictions.npz'
    with TemporaryDirectory(dir=directory) as tmp:
        candidate=Path(tmp)/'arrays.npz'
        np.savez_compressed(candidate,**arrays)
        if path.exists():
            if digest(path)!=digest(candidate):
                raise ValueError('Immutable forecast changed')
        else:
            candidate.rename(path)
    return dict(file=str(path.relative_to(directory.parent)),sha256=digest(path),
                arrays_sha256={k:raw(v) for k,v in arrays.items()},iq_sha256=digest(iq),
                native_direct_sha256=digest(native/'direct-slots.npz'),native_packets_sha256=digest(native/'transport/packets.npz'),
                native_signalling_sha256=digest(native/'signalling.json'),native_words=len(coords),
                native_range_half_open=[int(coords[0]),int(coords[-1])+1],source_packets=len(ticks)*4,
                received_direct22_sha256=raw(words[:,np.arange(33)%3!=1]),
                speech_base_model_sha256=speech.digest(speech.MODEL),speech_profile_sha256=profile_sha,
                speech_saturated_samples=clipped,music_model_sha256=MODEL_SHA256)


def run(work):
    if digest(HERE/'controls-protocol.md')!=PROTOCOL or digest(HERE/'selector.py')!=SELECTOR:
        raise ValueError('Unregistered control protocol or content selector')
    names=('a','b')
    tasks=[(work/n/'challenge.wav',work/n) for n in names]
    with ProcessPoolExecutor(max_workers=2) as pool:
        rows=dict(zip(names,pool.map(receive,tasks),strict=True))
    if (rows['a']['arrays_sha256']!=rows['b']['arrays_sha256'] or rows['a']['sha256']!=rows['b']['sha256']
            or rows['a']['iq_sha256']==rows['b']['iq_sha256']):
        raise ValueError('Fully independent filler predictions differ, or duplicated input IQ')
    # Only the hashes and RF clock from generation are checked here. Neither runtime reads
    # the source PCM, the stock stream, transmitter packets, segment labels or other IQ.
    generated=json.loads((work/'generation.json').read_bytes())
    for name,row in rows.items():
        if (row['iq_sha256']!=generated['variants'][name]['sha256']
                or row['received_direct22_sha256']!=generated['source_direct22_sha256']
                or row['native_range_half_open']!=[90000000,90004440] or row['source_packets']!=888
                or row['native_words']!=4440):
            raise ValueError('Authored input or complete received programme verification failed')
    seal=dict(protocol_sha256=PROTOCOL,selector_sha256=SELECTOR,receiver_script_sha256=digest(Path(__file__)),
              native_receiver_sha256=digest(RX),generation_sha256=digest(work/'generation.json'),variants=rows,
              all_artifacts_sealed_before_stock_decoding=True,filler_invariant=True)
    save(work/'seal.json',seal)
    print(f"Forecast seal {digest(work/'seal.json')}",flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work',type=Path,default=WORK)
    with threadpool_limits(limits=1):
        run(p.parse_args().work.resolve())
