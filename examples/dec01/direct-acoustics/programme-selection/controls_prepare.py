"""Author two EF0201 IQ files from one continuous 88.8-second open mixed programme."""
import argparse
from hashlib import file_digest, sha256
from io import BytesIO
import json
from math import gcd
from pathlib import Path
import subprocess
import sys
from urllib.request import Request, urlopen
from zipfile import ZipFile

import numpy as np
from scipy.signal import resample_poly
import soundfile as sf


HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
WORK=ROOT/'work/dec02-spectrum/programme-selection/controls'
ARCHIVE=ROOT/'work/dec01-iq/seoul-speech/sound-flac.zip'
PIN=ROOT/'work/dec02-spectrum/speaker-diversity/holdouts/sources.json'
sys.path.insert(0,str(HERE.parent/'partial-speech-rf'))
from transmit import DIRECT_COLUMNS,FIRST_COUNTER,MODULATOR,pack

PROTOCOL='9a0d0ff1370cc0a235d8aab5d863f9b7db100f63989e3c9d712bb0514d5423d1'
ENC_SHA='3e266c30e60fb953a05e1ab66d814f725e750df136da65ce398ff55a0b4123f7'
MOD_SHA='2bce8932cf906866341126d5d670c7ccabd3411af640cbc37899fea6775f12a3'
LIBROSA='https://librosa.org/data/audio/'
MUSIC={
 'choice':('admiralbob77_-_Choice_-_Drum-bass.hq.ogg','57b4d95473b92a8441c1d3ab20f836a3e0cbf501bf3afe1ce7a5d0d98d7d4576',LIBROSA),
 'trumpet':('sorohanro_-_solo-trumpet-06.hq.ogg','beb954ae2c9c16919b5ca6973d6d5196cdcb196b46a3c2a201dd8861e7e324de',LIBROSA),
 'drese':('drese-midi.hq.ogg','65eef9fa6eee0e3d5e3a0e78ab41e52e4ff312ed89505ed6b99b1ec7dd87b90b',LIBROSA),
 'choir':('Ave_Verum_Corpus_-_Morriston_Orpheus_Male_Voice_Choir.ogg',
         '6a9974b74a11afaed7e13fc4a049271b0ebafce567e2ed8ad288dca32cdb1788','https://upload.wikimedia.org/wikipedia/commons/7/7e/'),
}
# Starts and durations in 20 ms units to keep the source and programme timeline exact.
SEGMENTS=(('s05',3650,480),('choice',200,540),('s10',4550,720),('choir',200,660),
          ('s25',5450,600),('trumpet',8,240),('s40',6350,600),('drese',200,600))
N=4440
RATE=32000


def digest(path):
    with path.open('rb') as f:
        return file_digest(f,'sha256').hexdigest()


def raw(a):
    return sha256(np.ascontiguousarray(a).tobytes()).hexdigest()


def check(path,expected):
    if digest(path)!=expected:
        raise ValueError(f'Unexpected file hash: {path}')
    return path


def save(path,data):
    content=json.dumps(data,indent=2,allow_nan=False)+'\n'
    if path.exists():
        if path.read_text()!=content:
            raise ValueError(f'Different existing receipt: {path}')
    else:
        with path.open('x') as f:
            f.write(content)


def fetch(root):
    root.mkdir(parents=True,exist_ok=True)
    for filename,expected,url in MUSIC.values():
        path=root/filename
        if not path.is_file():
            req=Request(url+filename,headers={'User-Agent':'KCBS-DRM-acoustic-research/1.0'})
            with urlopen(req,timeout=30) as response:
                content=response.read()
            if sha256(content).hexdigest()!=expected:
                raise ValueError('Published open music hash mismatch')
            with path.open('xb') as f:
                f.write(content)
        check(path,expected)


def assemble(sources):
    pins=json.loads(check(PIN,'23de6b3fea6fdaa2c6e16633923664da9246f3c30f9f3ed28ea22fcdaae022c2').read_bytes())
    result=[]; records=[]; position=0
    taper=np.sin(np.linspace(0,np.pi/2,160))**2
    with ZipFile(check(ARCHIVE,pins['archive_sha256'])) as z:
        for name,first,n in SEGMENTS:
            if name in MUSIC:
                filename,checksum,url=MUSIC[name]
                path=check(sources/filename,checksum)
                src=sf.SoundFile(path)
                provenance=dict(recording=filename,source_sha256=checksum,source_url=url+filename)
                kind='music'
            else:
                pin=pins['sources'][name]
                filename=pin['recording']+'.flac'
                original=z.read(filename)
                if sha256(original).hexdigest()!=pin['flac_sha256']:
                    raise ValueError('Wrong registered Seoul recording')
                src=sf.SoundFile(BytesIO(original))
                provenance=dict(recording=filename,source_sha256=pin['flac_sha256'],source_url='https://www.openslr.org/113/')
                kind='speech'
            with src:
                sr=src.samplerate
                if ((first*sr)%50 or (n*sr)%50):
                    raise ValueError('Nonintegral source cut')
                src.seek(first*sr//50)
                count=n*sr//50
                data=src.read(count,always_2d=True,dtype='float64')
                if data.shape!=(count,src.channels):
                    raise ValueError('Source cut is incomplete')
                channels=src.channels
            div=gcd(RATE,sr)
            x=resample_poly(np.mean(data,axis=1),RATE//div,sr//div)
            if x.shape!=(n*640,):
                raise ValueError('Invalid source-local resampling length')
            level=float(np.sqrt(np.mean(x*x)))
            gain=min(.1/level,10**(-1/20)/float(np.max(np.abs(x))))
            x*=gain; x[:160]*=taper; x[-160:]*=taper[::-1]
            result.append(np.clip(np.rint(x*32768),-32768,32767).astype('<i2'))
            records.append(dict(source=name,kind=kind,start_word=position,end_word=position+n,
                           source_start_s=first/50,source_end_s=(first+n)/50,source_hz=sr,
                           source_channels=channels,linear_gain=gain,**provenance))
            position+=n
    if position!=N:
        raise ValueError('Invalid programme length')
    return np.concatenate(result),records


def prepare(work,sources):
    check(HERE/'controls-protocol.md',PROTOCOL)
    encoder=check(ROOT/'work/evs_gcc_independent/EVS_cod',ENC_SHA)
    check(MODULATOR,MOD_SHA)
    work.mkdir(parents=True,exist_ok=True)
    pcm,segments=assemble(sources)
    np.asarray(pcm,'<i2').tofile(work/'input.pcm')
    stream=work/'programme.192'
    subprocess.run([encoder,'-q','-max_band','SWB','13200','32',work/'input.pcm',stream],capture_output=True,check=True)
    rows=np.fromfile(stream,'<u2').reshape(N,266)
    if not (rows[:,:2]==[0x6b21,264]).all():
        raise ValueError('Continuous stock EVS source is incomplete')
    bits=rows[:,2:][:,np.repeat(DIRECT_COLUMNS,8)]
    if not np.isin(bits,[0x7f,0x81]).all():
        raise ValueError('Unexpected G.192 symbol')
    visible=np.packbits(bits==0x81,axis=1)
    variants={}
    for i,name in enumerate(('a','b')):
        folder=work/name; folder.mkdir(exist_ok=True)
        seed=[20270116,731,i]
        packets,filler=pack(visible,seed)
        (folder/'rows.bin').write_bytes(packets)
        iq=folder/'challenge.wav'
        with (folder/'modulation.log').open('w') as log:
            subprocess.run([MODULATOR,folder/'rows.bin',iq],cwd=folder,stdout=log,stderr=subprocess.STDOUT,check=True)
        info=sf.info(iq)
        if (info.frames,info.samplerate,info.channels)!=((30+222+24)*19200,48000,2):
            raise ValueError('Invalid RF duration or format')
        variants[name]=dict(iq=iq.name,sha256=digest(iq),iq_frames=info.frames,filler_seed=seed,
                            placeholder_octets=filler.size,placeholder_sha256=raw(filler),packet_rows_sha256=digest(folder/'rows.bin'))
    if variants['a']['placeholder_sha256']==variants['b']['placeholder_sha256']:
        raise ValueError('Control did not change the independent placeholders')
    save(work/'generation.json',dict(protocol_sha256=PROTOCOL,code_sha256=digest(Path(__file__)),
         programme_samples=len(pcm),source_words=N,continuous_stock_encoder_invocations=1,
         original_input_s16le_sha256=raw(pcm),stock_encoder_sha256=ENC_SHA,
         source_stream_sha256=digest(stream),first_native_tick=FIRST_COUNTER*3,
         source_direct22_sha256=raw(visible),segments=segments,modulator_sha256=MOD_SHA,variants=variants))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=('fetch','prepare'))
    p.add_argument('--work',type=Path,default=WORK)
    p.add_argument('--sources',type=Path)
    args=p.parse_args()
    directory=args.work.resolve()
    sources=args.sources or directory/'sources'
    if args.action=='fetch':
        fetch(sources)
    else:
        prepare(directory,sources.resolve())
