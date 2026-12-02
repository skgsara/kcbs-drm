"""Author two independently filled EF0201 IQ captures of four new open music selections."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import file_digest, sha256
import json
from math import gcd
from pathlib import Path
import subprocess
import sys
from urllib.request import Request,urlopen

import numpy as np
from scipy.signal import resample_poly
import soundfile as sf

HERE=Path(__file__).resolve().parent
AC=HERE.parents[1]
ROOT=AC.parents[2]
BASE=ROOT/'work/dec02-spectrum/music-donor-spectrum/calibration'
sys.path[:0]=[str(AC/'partial-speech-rf'),str(ROOT/'scripts')]
from transmit import MODULATOR, DIRECT_COLUMNS, FIRST_COUNTER, pack
from clear_service_audio import fixture_service

PROTOCOL='56dea755ea77b5519f2992af3aa00038c94c5882a27cfe3edb3f207bf8f3c2df'
LEVEL='c9b9c8fbb4629f85e88db5fb360c7ee6df2c9b006f3adb643b8ecd54787b3ca4'
END_MARKER=np.frombuffer(b'END OF AUTHORED MUSIC!',np.uint8)
ROSTER='9a9c5e675345bc1ff3e3abf91cc53a57f7c84ccac340686257cd7724484f6392'
NAMES=('harpsichord','saxophone','marimba','mandolin')


def sha(path):
    with path.open('rb') as handle:
        return file_digest(handle,'sha256').hexdigest()


def check(path,pin):
    if sha(path)!=pin:
        raise ValueError(f'Checksum differs at {path}')
    return path


def receive(task):
    name,folder,iq,wire_file,direct_sha=task
    native=folder/'native'
    rx=check(AC/'vowel-rf/receive.py','31fe63ef9f01f2f7c577c20b324d6674c8688578e4393298e287cf691fd29ffc')
    with (folder/'receive.log').open('w') as log:
        subprocess.run([sys.executable,'-B',rx,iq,native],check=True,stdout=log,stderr=subprocess.STDOUT)
    fixture_service(json.loads((native/'signalling.json').read_bytes()))
    with np.load(native/'direct-slots.npz',allow_pickle=False) as z:
        ticks=z['ticks']; guards=(ticks//3)>>16
        if not all(np.any(guards==v) for v in (0x0f80,0x0f81)):
            raise ValueError('Missing outer RF transport guard')
        good=~np.isin(guards,[0x0f80,0x0f81]); ticks=ticks[good]; mask=z['direct_octet_mask'][good]
        if not z['packet_ok'][good].all() or not np.array_equal(mask,np.broadcast_to(DIRECT_COLUMNS,mask.shape)):
            raise ValueError('Missing directly carried music symbols')
        words=np.where(mask,z['direct_octets'][good],np.uint8(0)).reshape(-1,33)
    np.testing.assert_array_equal(ticks,3*FIRST_COUNTER+np.arange(201))
    if not np.array_equal(words[-20:,DIRECT_COLUMNS],np.broadcast_to(END_MARKER,(20,22))):
        raise ValueError('Explicit framing marker was not received')
    words=words[:-20]
    programme_ticks=ticks[:-1]
    coords=(programme_ticks[:,None]*20+np.arange(20)).ravel().astype('<i8')
    if sha256(words[:,DIRECT_COLUMNS].tobytes()).hexdigest()!=direct_sha:
        raise ValueError('Music bits changed in reception')
    with np.load(native/'transport/packets.npz',allow_pickle=False) as z:
        i=np.searchsorted(z['ticks'],ticks);expected=np.fromfile(wire_file,np.uint8).reshape(201,4,182)
        np.testing.assert_array_equal(z['ticks'][i],ticks)
        if not z['packet_ok'][i].all() or not np.array_equal(z['packets'][i],expected[:,:,1:180]):
            raise ValueError('Radio wire payload or CRC differs')
    out=folder/'programme.npz'
    with out.open('xb') as handle: np.savez_compressed(handle,coordinates=coords,words=words)
    return name,dict(iq_sha256=sha(iq),native_sha256=sha(native/'direct-slots.npz'),projection_sha256=sha(out),
               words_sha256=sha256(words.tobytes()).hexdigest(),packets=800,end_marker_packets=4,frames=4000,native_origin=int(coords[0]),
               projected_visible_sha256=direct_sha)


def run(out,src,fetch):
    check(HERE/'protocol.md',PROTOCOL)
    check(HERE/'level-protocol.md',LEVEL)
    roster=json.loads(check(HERE/'fresh-sources.json',ROSTER).read_bytes())
    check(MODULATOR,'2bce8932cf906866341126d5d670c7ccabd3411af640cbc37899fea6775f12a3')
    out.mkdir(parents=True,exist_ok=True); src.mkdir(parents=True,exist_ok=True)
    waves=[]
    for name in NAMES:
        meta=roster[name]; path=src/meta['file']
        if not path.exists() and fetch:
            query=Request(meta['url'],headers={'User-Agent':'OpenMusicResearch/1.0 (licensed source replay)'})
            content=urlopen(query,timeout=60).read()
            if sha256(content).hexdigest()!=meta['sha256']:raise ValueError('Changed source download')
            with path.open('xb') as handle: handle.write(content)
        with sf.SoundFile(check(path,meta['sha256'])) as source:
            rate=source.samplerate; source.seek(12*rate); x=source.read(20*rate,dtype='float64',always_2d=True)
        if len(x)!=20*rate: raise ValueError('Incomplete music cut')
        g=gcd(rate,32000); x=resample_poly(x.mean(axis=1),32000//g,rate//g)
        gain=min(.1/np.sqrt(np.mean(x*x)),10**(-1/20)/np.max(np.abs(x)))
        waves.append(np.clip(np.rint(gain*x*32768),-32768,32767).astype('<i2'))
    pcm=out/'input.pcm'; stream=out/'programme.192'; np.concatenate(waves).tofile(pcm)
    enc=check(ROOT/'work/evs_gcc_independent/EVS_cod','3e266c30e60fb953a05e1ab66d814f725e750df136da65ce398ff55a0b4123f7')
    subprocess.run([enc,'-q','-max_band','SWB','13200','32',pcm,stream],check=True,capture_output=True)
    frame=np.fromfile(stream,'<u2').reshape(4000,266)
    if not np.all(frame[:,:2]==[0x6b21,264]): raise ValueError('Incorrect EVS framing')
    bits=frame[:,2:][:,np.repeat(DIRECT_COLUMNS,8)]
    if not np.isin(bits,[0x7f,0x81]).all(): raise ValueError('Unexpected EVS bit')
    visible=np.packbits(bits==0x81,axis=1); direct_sha=sha256(visible.tobytes()).hexdigest()
    jobs=[]
    for name,ordinal in [('fresh-a',501),('fresh-b',502)]:
        folder=out/name;folder.mkdir();wire=folder/'rows.bin';iq=folder/'challenge.wav'
        framed=np.vstack((visible,np.broadcast_to(END_MARKER,(20,22))))
        packets,_=pack(framed,[20261202,367,ordinal]);wire.write_bytes(packets)
        with (folder/'modulation.log').open('w') as log:
            subprocess.run([MODULATOR,wire,iq],cwd=folder,check=True,stdout=log,stderr=subprocess.STDOUT)
        jobs.append((name,folder,iq,wire,direct_sha))
    with ProcessPoolExecutor(max_workers=2) as pool: variants=dict(pool.map(receive,jobs))
    a,b=variants.values()
    if a['iq_sha256']==b['iq_sha256'] or a['projection_sha256']!=b['projection_sha256']:
        raise ValueError('Filler invariance failed')
    receipt=dict(protocol_sha256=PROTOCOL,level_protocol_sha256=LEVEL,sources_sha256=ROSTER,code_sha256=sha(Path(__file__)),stream_sha256=sha(stream),
                 input_sha256=sha(pcm),encoder_sha256=sha(enc),words=4000,visible_sha256=direct_sha,variants=variants)
    with (out/'transmitter.json').open('x') as handle: json.dump(receipt,handle,indent=2);handle.write('\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,default=BASE/'controls')
    parser.add_argument('--sources',type=Path,default=BASE/'sources')
    parser.add_argument('--fetch',action='store_true')
    args=parser.parse_args();run(args.out.resolve(),args.sources.resolve(),args.fetch)
