"""Pin the two public performance audio tracks and historical comparison-only excerpts."""
import argparse
from math import gcd
import os
from pathlib import Path
import shutil
import subprocess
from urllib.parse import quote
from urllib.request import urlopen

import numpy as np
from scipy.signal import resample_poly
import soundfile as sf

from study import ARCHIVE, HASHES, HERE, ROOT, WORK, PROTO, acoustic, checked, digest, read, save


def download():
    if not (WORK/'queries.json').is_file():
        raise ValueError('Seal IQ queries first')
    (WORK/'reference').mkdir(exist_ok=True)
    for name,(short,item,size,pin) in ARCHIVE.items():
        meta=WORK/(short+'-metadata.json')
        if not meta.exists():
            with urlopen('https://archive.org/metadata/'+item,timeout=40) as response, meta.open('xb') as f:
                shutil.copyfileobj(response,f)
        matches=[r for r in read(meta)['files'] if r.get('format')=='h.264' and r.get('sha1')==pin]
        if len(matches)!=1 or int(matches[0]['size'])!=size:
            raise ValueError('Different published performance')
        target=WORK/'reference'/(name+'.mp4')
        if not target.exists():
            url='https://archive.org/download/'+item+'/'+quote(matches[0]['name'])
            partial=target.with_suffix('.partial')
            with urlopen(url,timeout=60) as response, partial.open('wb') as f:
                shutil.copyfileobj(response,f)
            checked(partial,pin,'sha1')
            if partial.stat().st_size!=size:
                raise ValueError('Incomplete public reference')
            os.replace(partial,target)
        checked(target,pin,'sha1')


def data(path):
    if path.suffix=='.mp4':
        # Decode the initial audio stream into its original rate and channel layout.
        dest=WORK/'reference'/(path.stem+'-audio.wav')
        if not dest.exists():
            subprocess.run(['ffmpeg','-nostdin','-v','error','-i',path,'-map','0:a:0',
                            '-c:a','pcm_f32le',dest],check=True)
        wave,rate=sf.read(dest,always_2d=True)
    else:
        wave,rate=sf.read(path,always_2d=True)
    factor=gcd(rate,12800)
    return resample_poly(wave.mean(axis=1),12800//factor,rate//factor),rate,len(wave),wave.shape[1]


def extract():
    assert (WORK/'controls.json').is_file() and (WORK/'queries.json').is_file()
    mp3={'170940':'longing-is-my-happiness.mp3','173139':'mothers-voice.mp3'}
    rows={}
    folder=WORK/'reference'
    paths={name:checked(folder/(name+'.mp4'),v[3],'sha1') for name,v in ARCHIVE.items()}
    paths.update({'old-'+name:checked(ROOT/'examples/nov19'/fname,HASHES[name]) for name,fname in mp3.items()})
    paths['old-short']=checked(ROOT/'examples/nov19/mothers-voice-fully-supplied-8s4.wav',
                               'ebb86eab03fe3531306f81aa9e67aa173b6539b20f0597d55b9c7b574f8a1fa2')
    for key,path in paths.items():
        x,rate,samples,channels=data(path)
        hz,mask=acoustic.catalogue_periods(x)
        dest=folder/(key+'.npz')
        with dest.open('xb') as f:
            np.savez_compressed(f,hz=hz,mask=mask,rhythm=acoustic.rhythm(x))
        rows[key]=dict(source_sha256=digest(path),native_rate=rate,native_samples=samples,channels=channels,
                       words=len(hz),reliable_pitch_words=int(mask.sum()),file=dest.name,sha256=digest(dest))
    save(WORK/'references.json',dict(protocol_sha256=PROTO,queries_sha256=digest(WORK/'queries.json'),
         controls_sha256=digest(WORK/'controls.json'),extract_sha256=digest(Path(__file__)),sources=rows))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage',choices=('download','extract'))
    {'download':download,'extract':extract}[p.parse_args().stage]()
