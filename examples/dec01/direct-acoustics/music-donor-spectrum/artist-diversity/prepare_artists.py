"""Create artist-disjoint, authored stock EVS targets and directly carried inputs."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import file_digest
import json
from math import gcd
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy.signal import resample_poly
import soundfile as sf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
sys.path.insert(0, str(ROOT/'scripts'))
from project_evs_group import DIRECT_COLUMNS

WORK = ROOT/'work/dec02-spectrum/music-artist-diversity'
TOOLS = ROOT/'work/evs_gcc_independent'


def digest(path):
    with Path(path).open('rb') as fh:
        return file_digest(fh,'sha256').hexdigest()


def write(path, value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')


def encode(row, mp3_sha, directory):
    name=f"{row['track_id']:06d}"
    source=WORK/'audio'/(name+'.mp3')
    if digest(source)!=mp3_sha:
        raise ValueError('different source MP3')
    audio, rate=sf.read(source,always_2d=True)
    ratio=gcd(rate,32000)
    mono=resample_poly(audio.mean(1),32000//ratio,rate//ratio)
    if len(mono)<29*32000 or len(mono)>31*32000 or np.max(abs(mono))<=0:
        raise ValueError(f'unexpected duration or empty music {name}')
    gain=min(.1/np.sqrt(np.mean(mono**2)),10**(-1/20)/np.max(abs(mono)))
    q=np.clip(np.rint(gain*mono*32768),-32768,32767).astype('<i2')
    q=np.pad(q,(0,-len(q)%640))
    with TemporaryDirectory(dir=directory) as tmp:
        tmp=Path(tmp)
        original,stream,stock=tmp/'input.pcm',tmp/'primary.192',tmp/'stock.pcm'
        q.tofile(original)
        subprocess.run([TOOLS/'EVS_cod','-q','-max_band','SWB','13200','32',original,stream],capture_output=True,check=True)
        subprocess.run([TOOLS/'EVS_dec','-q','32',stream,stock],capture_output=True,check=True)
        frame=np.fromfile(stream,'<u2').reshape(-1,266)
        if not np.all(frame[:,:2]==[0x6b21,264]):
            raise ValueError('wrong public encoder output')
        bits=frame[:,2:][:,np.repeat(DIRECT_COLUMNS,8)]
        if not np.isin(bits,[0x7f,0x81]).all():
            raise ValueError('invalid observed symbols')
        words=np.zeros((len(frame),33),np.uint8)
        words[:,DIRECT_COLUMNS]=np.packbits(bits==0x81,axis=1)
        pcm=np.fromfile(stock,'<i2').reshape(-1,640)
        if len(pcm)!=len(words):
            raise ValueError('stock clock differs')
        dest=directory/(name+'.npz')
        np.savez_compressed(dest,words=words,stock=pcm)
        return dict(track_id=row['track_id'],artist_id=row['artist_id'],role=row['role'],genre=row['genre'],
                    source_sha256=mp3_sha,sample_rate=rate,input_gain=float(gain),native_words=len(words),
                    track_sha256=digest(dest),stream_sha256=digest(stream),stock_sha256=digest(stock))


def main(directory):
    rows=json.loads((WORK/'registry.json').read_bytes())['registry']
    hashes={r['track_id']:r['sha256'] for r in json.loads((WORK/'audio/hashes.json').read_bytes())}
    if len(rows)!=len({r['artist_id'] for r in rows}) or set(hashes)!={r['track_id'] for r in rows}:
        raise ValueError('overlapping artists or incomplete source set')
    directory.mkdir(parents=True,exist_ok=False)
    with ThreadPoolExecutor(max_workers=2) as pool:
        entries=list(pool.map(encode,rows,[hashes[r['track_id']] for r in rows],[directory]*len(rows)))
    write(directory/'stock.json',dict(protocol_sha256=digest(HERE/'protocol.md'),source_code_sha256=digest(Path(__file__)),
                                    registry_sha256=digest(WORK/'registry.json'),encoder_sha256=digest(TOOLS/'EVS_cod'),
                                    decoder_sha256=digest(TOOLS/'EVS_dec'),sources=entries))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('fresh_dir',type=Path)
    main(p.parse_args().fresh_dir)
