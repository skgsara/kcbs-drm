"""Build two public EVS encoders, reproduce the stock stream, and receive two forced-SWB IQs."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import file_digest,sha256
from io import BytesIO
import json
from pathlib import Path,PurePosixPath
import re
import shutil
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.request import Request,urlopen
from zipfile import ZipFile

import numpy as np
import soundfile as sf


HERE=Path(__file__).resolve().parent
ACOUSTICS=HERE.parents[1]
ROOT=ACOUSTICS.parents[2]
SOURCE=ROOT/'work/dec02-spectrum/korean-readback'
WORK=SOURCE/'bandwidth-control'
CANONICAL_SOURCE=ROOT/'work/ref/evs/src/c-code'
sys.path.insert(0,str(ACOUSTICS/'partial-speech-rf'))
from transmit import DIRECT_COLUMNS,FIRST_COUNTER,MODULATOR,pack
from render import read_test_projection
from salvage_msc_packets import crc

ARCHIVE='ts_126443v190000p0.zip'
URL='https://www.etsi.org/deliver/etsi_ts/126400_126499/126443/19.00.00_60/'+ARCHIVE
ARCHIVE_SHA='f3e0928f917fe67a620a37578757b0db00e0ca216481a96a99ea8ff5e3b8271b'
INNER='26443-i00-ANSI-C_source_code.zip'
INNER_SHA='1f7faaf22e77320d65bd295cd508e83bcf1056b86b5f7b7b685c46661e960c2d'
PROTO='062605c0c63db33846a28c621e4a19bd3afbf1d5f98159a8014eb553af1a11db'
PATCH='2a9ed3fe32b7c303fbf8f992c25bddf2a4ff3631066631c204471e1f14fcfc14'
BW='lib_enc/bw_detect.c'
BW_SHA='074ee4109b19670aa610c2f7da54e1d64051881f915edeca73a8a8f43eb93306'
SENDER_SHA='c8f400d9ba5b1ae77367ba2ee6827079ea3743094d52fe31b35a0e57cd32ad52'
PCM='57851e91ecfe14c35f0c5ab0fb9eebb422081c5f4b250e7976499850985a198f'
ORIGINAL='fbbfb0d50023385f8ee10aaac417166a9a33ec668a6bf4fcf08729369fd66b53'
N=15660
PATCH_LINE=b'    st->input_bwidth = SWB;\n'
RX=ACOUSTICS/'vowel-rf/receive.py'


def digest(path):
    with path.open('rb') as f:
        return file_digest(f,'sha256').hexdigest()


def raw(x):
    return sha256(np.ascontiguousarray(x).tobytes()).hexdigest()


def check(path,expected):
    if digest(path)!=expected:
        raise ValueError(f'Checksum differs: {path}')
    return path


def write(path,data):
    content=json.dumps(data,indent=2,allow_nan=False)+'\n'
    if path.exists():
        if path.read_text()!=content:
            raise ValueError(f'Immutable receipt differs: {path}')
    else:
        with path.open('x') as f:
            f.write(content)


def source_manifest(files):
    return sha256(''.join(f'{name} {hash_value}\n' for name,hash_value in sorted(files.items())).encode()).hexdigest()


def archive_files(outer):
    with ZipFile(check(outer,ARCHIVE_SHA)) as z:
        if z.namelist()!=[INNER]:
            raise ValueError('Unexpected ETSI distribution')
        nested=z.read(INNER)
    if sha256(nested).hexdigest()!=INNER_SHA:
        raise ValueError('Changed nested ANSI C source archive')
    with ZipFile(BytesIO(nested)) as z:
        data={}
        for name in z.namelist():
            parts=PurePosixPath(name).parts
            if (len(parts)==3 and parts[0]=='c-code' and parts[1] in ('lib_com','lib_enc','lib_dec')
                    and re.fullmatch(r'[\w.-]+\.[ch]',parts[2])):
                dest='/'.join(parts[1:])
                data[dest]=z.read(name)
                check(CANONICAL_SOURCE/dest,sha256(data[dest]).hexdigest())
    if sha256(data[BW]).hexdigest()!=BW_SHA or len(data)<400:
        raise ValueError('Incomplete source comparison with the original reference tree')
    return data


def make_encoder(out,data,forced):
    out.mkdir(parents=True,exist_ok=True)
    src=out/'c-code'
    for name,b in data.items():
        p=src/name
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_bytes(b)
    before={n:sha256(b).hexdigest() for n,b in data.items()}
    if forced:
        patch_path=check(HERE/'encoder_patch.diff',PATCH)
        subprocess.run(['patch','-p1','--fuzz=0','--input',str(patch_path)],cwd=src,check=True,capture_output=True)
        anchor=b'    /* verify that maximum encoded bandwidth (specified on the command line) is not exceeded */'
        if data[BW].count(anchor)!=1 or (src/BW).read_bytes()!=data[BW].replace(anchor,PATCH_LINE+anchor):
            raise ValueError('Patch does not change just the input-bandwidth decision')
    after={n:digest(src/n) for n in data}
    changed=[n for n in sorted(data) if before[n]!=after[n]]
    if changed!=([BW] if forced else []):
        raise ValueError('Changes extend outside the registered one-line treatment')
    files=sorted((src/'lib_com').glob('*.c'))+sorted((src/'lib_enc').glob('*.c'))
    if len(files)!=257:
        raise ValueError('Wrong 3GPP encoder source list')
    binary=out/'EVS_cod'
    # Preserve the reference-build path in __FILE__ assertion strings in both binaries.
    canonical='/workspace/dprk-drm/work/ref/evs/src/c-code'
    args=['-O0','-std=gnu99','-fno-strict-aliasing',f'-ffile-prefix-map={src}={canonical}']
    args.extend('-I'+str(src/d) for d in ('lib_com','lib_dec','lib_enc'))
    command=['gcc',*args,*map(str,files),'-lm','-o',str(binary)]
    run=subprocess.run(command,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    (out/'build.log').write_bytes(run.stdout)
    run.check_returncode()
    return dict(encoder_sha256=digest(binary),compiled_translation_units=len(files),total_c_and_header_files=len(after),
             source_tree_sha256=source_manifest(after),pristine_source_tree_sha256=source_manifest(before),
             bw_detect_sha256=after[BW],changed_source_paths=changed,
             compiler_version=subprocess.check_output(['gcc','--version'],text=True).splitlines()[0],
             gcc_sha256=digest(Path(shutil.which('gcc')).resolve()),
             flags=['-O0','-std=gnu99','-fno-strict-aliasing','-ffile-prefix-map=<private-build>='+canonical],
             source_order='lexical lib_com/*.c then lexical lib_enc/*.c',include_order=['lib_com','lib_dec','lib_enc'])


def encode(out,items,build):
    stream=out/'speech.192'
    check(SOURCE/'input.pcm',PCM)
    subprocess.run([out/'EVS_cod','-q','-max_band','SWB','13200','32',SOURCE/'input.pcm',stream],
                   stdout=subprocess.PIPE,stderr=subprocess.STDOUT,check=True)
    rows=np.fromfile(stream,'<u2').reshape(N,266)
    if not (rows[:,:2]==[0x6b21,264]).all():
        raise ValueError('Wrong complete stock EVS timeline')
    bits=rows[:,2:][:,np.repeat(DIRECT_COLUMNS,8)]
    if not np.isin(bits,[0x7f,0x81]).all():
        raise ValueError('Invalid G.192 symbols')
    known=np.packbits(bits==0x81,axis=1)
    first=known[:,0]
    census={f'{int(m):02X}':int((first==m).sum()) for m in np.unique(first)}
    if len(items)!=24 or rows.nbytes!=N*266*2:
        raise ValueError('Incorrect 24-prompt timeline')
    return known,dict(**build,stream_file=str(stream.name),stream_sha256=digest(stream),source_words=N,
              input_pcm_sha256=PCM,source_visible22_sha256=raw(known),first_octets_sha256=raw(first),
              first_octet_hex_counts=census,
              full_source_seconds=N/50,encoder_cli=['-q','-max_band','SWB','13200','32'],
              continuous_encoder_invocations=1)


def receive(task):
    folder,iq_sha,packet_sha,visible_sha=task
    iq=check(folder/'challenge.wav',iq_sha)
    raw_packets=check(folder/'rows.bin',packet_sha).read_bytes()
    ticks_n=N//20
    if len(raw_packets)!=ticks_n*728:
        raise ValueError('Invalid transmitter row layout')
    native=folder/'native'
    with TemporaryDirectory(dir=folder) as tmp:
        stage=Path(tmp)/'rx'
        with (folder/'receive.log').open('w') as f:
            subprocess.run([sys.executable,'-B',RX,iq,stage],stdout=f,stderr=subprocess.STDOUT,check=True)
        if native.exists():
            for filename in ('direct-slots.npz','transport/packets.npz','signalling.json','rf/msc.bin'):
                check(native/filename,digest(stage/filename))
        else:
            stage.rename(native)
    ticks,words=read_test_projection(native)
    np.testing.assert_array_equal(ticks,FIRST_COUNTER*3+np.arange(ticks_n))
    if words.shape!=(N,33) or words[:,~DIRECT_COLUMNS].any() or raw(words[:,DIRECT_COLUMNS])!=visible_sha:
        raise ValueError('Source and RF-projected clear octets differ')
    with np.load(native/'transport/packets.npz',allow_pickle=False) as z:
        pos=np.searchsorted(z['ticks'],ticks)
        np.testing.assert_array_equal(z['ticks'][pos],ticks)
        transmitted=np.frombuffer(raw_packets,np.uint8).reshape(ticks_n,4,182)
        if not z['packet_ok'][pos].all() or not np.array_equal(z['packets'][pos],transmitted[:,:,1:180]):
            raise ValueError('CRC-accepted packet payload differs')
    for packet in transmitted.reshape(-1,182):
        if crc(packet[:-2].tobytes())!=int.from_bytes(packet[-2:],'big'):
            raise ValueError('Invalid original packet CRC')
    data=[]
    with (native/'rf/msc.bin').open('rb') as f:
        while size:=f.read(4):
            n,=struct.unpack('<I',size)
            row=f.read(n)
            if n!=728 or len(row)!=n:
                raise ValueError('Invalid raw Dream MSC row')
            data.append(row)
    on_air=b''.join(data)
    if on_air.count(raw_packets)!=1 or on_air.index(raw_packets)%728:
        raise ValueError('Original transmitted wire sequence failed the independent full-row RF comparison')
    with np.load(native/'direct-slots.npz',allow_pickle=False) as z:
        pos=np.searchsorted(z['ticks'],ticks)
        if not z['packet_ok'][pos].all():
            raise ValueError('Unchecked packet reception')
        projection=folder/'programme-slots.npz'
        with TemporaryDirectory(dir=folder) as tmp:
            p=Path(tmp)/'projection.npz'
            np.savez_compressed(p,ticks=ticks,direct_octets=z['direct_octets'][pos],direct_octet_mask=z['direct_octet_mask'][pos])
            if projection.exists(): check(projection,digest(p))
            else: p.rename(projection)
    return dict(iq_sha256=iq_sha,projection_sha256=digest(projection),native_direct_sha256=digest(native/'direct-slots.npz'),
            source_words=N,visible_sha256=visible_sha,received_first_octets_sha256=raw(words[:,0]),
            complete_packets=ticks_n*4,confirmed_direct_octets=N*22,iq_pairs=sf.info(iq).frames,
            packets_sha256=packet_sha,native_packets_sha256=digest(native/'transport/packets.npz'),
            signalling_sha256=digest(native/'signalling.json'),full_dream_msc_sha256=digest(native/'rf/msc.bin'),
            first_programme_row_in_msc=on_air.index(raw_packets)//728,native_tick_half_open=[int(ticks[0]),int(ticks[-1]+1)])


def run(outer,out):
    out.mkdir(parents=True,exist_ok=True)
    check(HERE/'protocol.md',PROTO)
    check(HERE/'encoder_patch.diff',PATCH)
    check(MODULATOR,'2bce8932cf906866341126d5d670c7ccabd3411af640cbc37899fea6775f12a3')
    check(RX,'31fe63ef9f01f2f7c577c20b324d6674c8688578e4393298e287cf691fd29ffc')
    sender=json.loads(check(SOURCE/'sender.json',SENDER_SHA).read_bytes())
    data=archive_files(outer)
    stock_dir=out/'stock'
    stock_build=make_encoder(stock_dir,data,False)
    known,stock=encode(stock_dir,sender['utterances'],stock_build)
    check(SOURCE/'speech.192',ORIGINAL)
    if stock['stream_sha256']!=ORIGINAL or raw(known)!=sender['visible_sha256']:
        raise ValueError('Unmodified rebuilt encoder did not reproduce the complete original source')
    if (stock_dir/'speech.192').read_bytes()!=(SOURCE/'speech.192').read_bytes():
        raise ValueError('Original stock byte equality failed')
    stock['original_stream_byte_identical']=True
    stock['original_binary_sha256']=digest(ROOT/'work/evs_gcc_independent/EVS_cod')
    stock['original_binary_byte_identical']=stock['encoder_sha256']==stock['original_binary_sha256']
    write(stock_dir/'build-and-stream.json',stock)
    print('Rebuilt pristine encoder reproduced all original 24-item stream bytes',flush=True)
    forced_dir=out/'forced'
    forced_build=make_encoder(forced_dir,data,True)
    visible,forced=encode(forced_dir,sender['utterances'],forced_build)
    if forced['stream_sha256']==ORIGINAL:
        raise ValueError('Controlled bandwidth change had no effect on this programme')
    write(forced_dir/'build-and-stream.json',forced)
    print('Forced complete stream',forced['stream_sha256'],flush=True)
    identifiers=('a','b'); tasks=[]; sender_meta={}
    for n,name in enumerate(identifiers):
        folder=out/name;folder.mkdir(exist_ok=True)
        seed=[20270118,147,n]
        packets,filler=pack(visible,seed)
        wire=folder/'rows.bin';wire.write_bytes(packets)
        iq=folder/'challenge.wav'
        with (folder/'modulator.log').open('w') as f:
            subprocess.run([MODULATOR,wire,iq],cwd=folder,stdout=f,stderr=subprocess.STDOUT,check=True)
        info=sf.info(iq)
        if (info.frames,info.channels,info.samplerate)!=((N//20+54)*19200,2,48000):
            raise ValueError('Unexpected guarded IQ format')
        tasks.append((folder,digest(iq),digest(wire),raw(visible)))
        sender_meta[name]=dict(independent_filler_seed=seed,filler_sha256=raw(filler),placeholder_octets=filler.size)
    if sender_meta['a']['filler_sha256']==sender_meta['b']['filler_sha256']:
        raise ValueError('The two filler streams unexpectedly matched')
    with ProcessPoolExecutor(max_workers=2) as pool:
        variants={k:{**r,**sender_meta[k]} for k,r in zip(identifiers,pool.map(receive,tasks),strict=True)}
    if (variants['a']['projection_sha256']!=variants['b']['projection_sha256']
            or variants['a']['iq_sha256']==variants['b']['iq_sha256']):
        raise ValueError('Independent filler changed projected input or yielded duplicate IQ')
    report=dict(protocol_sha256=PROTO,transmitter_code_sha256=digest(Path(__file__)),source_url=URL,
           source_etsi_zip_sha256=ARCHIVE_SHA,inner_zip=INNER,inner_zip_sha256=INNER_SHA,
           applied_patch_sha256=PATCH,cached_original_source_root_matches_official_archive=True,
           original_readback_sender_sha256=SENDER_SHA,unchanged_programme_pcm_sha256=PCM,
           source_utterances=24,input_source_rate_hz=16000,input_encoder_rate_hz=32000,
           source_utterance_spans=[dict(filename=p['filename'],start_sample=p['start_sample'],end_sample=p['end_sample']) for p in sender['utterances']],
           native_receiver_sha256=digest(RX),modulator_sha256=digest(MODULATOR),stock=stock,forced=forced,variants=variants)
    write(out/'transmitter.json',report)
    print('Transmitter and two independent RFs',digest(out/'transmitter.json'),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work',type=Path,default=WORK)
    p.add_argument('--archive',type=Path)
    p.add_argument('--fetch-archive',action='store_true',
                   help='download the pinned ETSI distribution if it is absent')
    a=p.parse_args()
    dest=a.work.resolve(); source=(a.archive or dest/ARCHIVE).resolve()
    if a.fetch_archive and not source.exists():
        source.parent.mkdir(exist_ok=True,parents=True)
        req=Request(URL,headers={'User-Agent':'KCBS-DRM-known-speech-control/1.0'})
        with urlopen(req,timeout=60) as response:
            data=response.read()
        if sha256(data).hexdigest()!=ARCHIVE_SHA: raise ValueError('Incorrect official archive')
        with source.open('xb') as f: f.write(data)
    run(source,dest)
