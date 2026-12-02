"""Prepare a second disjoint mixed programme, freeze specialists, and unlock stock by hash."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from io import BytesIO
import json
from math import gcd
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen
from zipfile import ZipFile

import numpy as np
from scipy.signal import resample_poly
import soundfile as sf
from threadpoolctl import threadpool_limits


HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import controls_prepare as original

ROOT=original.ROOT
WORK=ROOT/'work/dec02-spectrum/programme-selection/source-trained/controls'
PROTOCOL='8b33492ca9f1f70b9d54d9392af481661b0521b0ceeaf4b6d96ac4655c842771'
SOURCE_REGISTRY='ddccca90871a1b2fb5451eb7e9f9b5f407871c65d9febcb9a11700581d0849c2'
EVALUATION='d840dc1c71373233f3a163a6294e79bce79ff36cc01e606f8fbbac8c94a458b0'
N=4680
# Native word units keep source sample cuts and programme boundaries exact.
CUTS=(('quartet',1200,620),('s15',7250,560),('djembe',100,440),('s35',8150,820),
      ('choir',3750,740),('s30',9050,380),('nocturne',1850,540),('s20',9950,580))
digest,raw,check,save=original.digest,original.raw,original.check,original.save


def read(path):
    return json.loads(path.read_bytes())


def registration():
    check(HERE/'controls-protocol.md',PROTOCOL)
    check(HERE/'evaluation-protocol.md',EVALUATION)
    return read(check(HERE/'controls-sources.json',SOURCE_REGISTRY))


def fetch(sources):
    sources.mkdir(parents=True,exist_ok=True)
    for entry in registration().values():
        p=sources/entry['file']
        if not p.is_file():
            req=Request(entry['source_url'],headers={'User-Agent':'KCBS-DRM-open-audio-research/1.0'})
            with urlopen(req,timeout=30) as response:
                data=response.read()
            if sha256(data).hexdigest()!=entry['sha256']:
                raise ValueError('Original recording changed')
            p.write_bytes(data)
        check(p,entry['sha256'])


def make_source(sources):
    music=registration()
    pins=read(check(original.PIN,'23de6b3fea6fdaa2c6e16633923664da9246f3c30f9f3ed28ea22fcdaae022c2'))
    rng=np.random.default_rng(20270117)
    music_order=rng.permutation(['quartet','nocturne','choir','djembe'])
    speech_order=rng.permutation(['s15','s20','s30','s35'])
    if list(np.column_stack((music_order,speech_order)).ravel())!=[r[0] for r in CUTS]:
        raise ValueError('Source-stratified draw did not reproduce the registration')
    waves=[];segments=[];offset=0
    fade=np.sin(np.linspace(0,np.pi/2,160))**2
    with ZipFile(check(original.ARCHIVE,pins['archive_sha256'])) as archive:
        for name,first,count in CUTS:
            if name in music:
                p=music[name]
                src=sf.SoundFile(check(sources/p['file'],p['sha256']))
                ident=dict(recording=p['title'],source_sha256=p['sha256'],source_url=p['description_page'])
                kind='music'
            else:
                p=pins['sources'][name]
                fname=p['recording']+'.flac'
                data=archive.read(fname)
                if sha256(data).hexdigest()!=p['flac_sha256']:
                    raise ValueError('Wrong Seoul recording')
                src=sf.SoundFile(BytesIO(data))
                ident=dict(recording=fname,source_sha256=p['flac_sha256'],source_url='https://www.openslr.org/113/')
                kind='speech'
            with src:
                sr=src.samplerate;channels=src.channels
                if first*sr%50 or count*sr%50:
                    raise ValueError('Nonintegral source cut')
                src.seek(first*sr//50)
                y=src.read(count*sr//50,dtype='float64',always_2d=True)
            if y.shape!=(count*sr//50,channels):
                raise ValueError('Incomplete new source cut')
            div=gcd(sr,32000)
            mono=resample_poly(y.mean(axis=1),32000//div,sr//div)
            if len(mono)!=640*count:
                raise ValueError('Unexpected output clock')
            gain=min(.10/np.sqrt(np.mean(mono**2)),10**(-1/20)/np.max(np.abs(mono)))
            mono*=gain;mono[:160]*=fade;mono[-160:]*=fade[::-1]
            waves.append(np.clip(np.rint(32768*mono),-32768,32767).astype('<i2'))
            segments.append(dict(source=name,kind=kind,start_word=offset,end_word=offset+count,
                          source_start_s=first/50,source_end_s=(first+count)/50,source_channels=channels,
                          source_hz=sr,linear_gain=float(gain),**ident))
            offset+=count
    if offset!=N:
        raise ValueError('Incorrect second programme length')
    return np.concatenate(waves),segments


def prepare(work,sources):
    encoder=check(ROOT/'work/evs_gcc_independent/EVS_cod',original.ENC_SHA)
    mod=check(original.MODULATOR,original.MOD_SHA)
    work.mkdir(parents=True,exist_ok=True)
    pcm,segments=make_source(sources)
    pcm.tofile(work/'input.pcm')
    stream=work/'programme.192'
    subprocess.run([encoder,'-q','-max_band','SWB','13200','32',work/'input.pcm',stream],
                   capture_output=True,check=True)
    rows=np.fromfile(stream,'<u2').reshape(N,266)
    if not (rows[:,:2]==[0x6b21,264]).all():
        raise ValueError('Unexpected stock encoder output')
    bits=rows[:,2:][:,np.repeat(original.DIRECT_COLUMNS,8)]
    if not np.isin(bits,[0x7f,0x81]).all():
        raise ValueError('Unexpected source bit values')
    visible=np.packbits(bits==0x81,axis=1)
    variants={}
    for i,name in enumerate(('a','b')):
        folder=work/name;folder.mkdir(exist_ok=True)
        seed=[20270117,819,i]
        packets,filler=original.pack(visible,seed)
        (folder/'rows.bin').write_bytes(packets)
        iq=folder/'challenge.wav'
        with (folder/'modulation.log').open('w') as log:
            subprocess.run([mod,folder/'rows.bin',iq],cwd=folder,stdout=log,stderr=subprocess.STDOUT,check=True)
        info=sf.info(iq)
        if (info.frames,info.samplerate,info.channels)!=((30+234+24)*19200,48000,2):
            raise ValueError('Unexpected native RF duration')
        variants[name]=dict(file=iq.name,sha256=digest(iq),filler_sha256=raw(filler),seed=seed,
                            iq_frames=info.frames,placeholder_octets=filler.size,rows_sha256=digest(folder/'rows.bin'))
    if variants['a']['sha256']==variants['b']['sha256'] or variants['a']['filler_sha256']==variants['b']['filler_sha256']:
        raise ValueError('Independent variant duplication')
    save(work/'generation.json',dict(protocol_sha256=PROTOCOL,original_source_registry_sha256=SOURCE_REGISTRY,
         words=N,continuous_stock_encoder_invocations=1,samples=len(pcm),input_pcm_s16le_sha256=raw(pcm),
         stream_sha256=digest(stream),visible_sha256=raw(visible),variants=variants,segments=segments,
         encoder_sha256=original.ENC_SHA,modulator_sha256=original.MOD_SHA))


def forecast(work):
    registration()
    from controls_receive import receive,SELECTOR
    if digest(HERE.parent/'selector.py')!=SELECTOR:
        raise ValueError('Unregistered original selector')
    names=('a','b')
    with ProcessPoolExecutor(max_workers=2) as pool:
        # The pure receiver is shared with the first trial. It knows no duration,
        # source identities, ground-truth cuts, stream bytes or other transmission.
        rows=dict(zip(names,pool.map(receive,[(work/n/'challenge.wav',work/n) for n in names]),strict=True))
    gen=read(work/'generation.json')
    for k,r in rows.items():
        if (r['source_packets']!=936 or r['native_words']!=N or r['native_range_half_open']!=[90000000,90000000+N]
                or r['iq_sha256']!=gen['variants'][k]['sha256'] or r['received_direct22_sha256']!=gen['visible_sha256']):
            raise ValueError('Native verification failed')
    if rows['a']['sha256']!=rows['b']['sha256'] or rows['a']['arrays_sha256']!=rows['b']['arrays_sha256']:
        raise ValueError('Specialist or original selector forecasts differ across filler replicas')
    save(work/'seal.json',dict(protocol_sha256=PROTOCOL,evaluation_protocol_sha256=EVALUATION,
         selector_sha256=SELECTOR,receiver_code_sha256=digest(HERE.parent/'controls_receive.py'),
         variants=rows,generation_sha256=digest(work/'generation.json'),filler_invariant=True,
         stock_pending_complete_source_trained_forecast_freeze=True))
    print('Specialist seal',digest(work/'seal.json'),flush=True)


def stock(work,combined,sha):
    registration()
    if not combined or not sha or len(sha)!=64:
        raise ValueError('Complete independently frozen source-trained forecast manifest and its digest are required')
    if combined.resolve()==(work/'seal.json').resolve():
        raise ValueError('Specialist-only receipt is insufficient for source-trained comparison')
    union=read(check(combined,sha))
    seal=read(work/'seal.json')
    names={'librosa-brahms','librosa-fishin','librosa-vibeace','librivox-ko-hyun-01',
           'librivox-en-spc160-duringmusic','librivox-en-spc160-withaflower','librivox-en-spc160-anticipation',
           'nov27-3205','nov27-6140','nov28','fresh-a','fresh-b'}
    if (set(union['sources'])!=names or union['protocol_sha256']!=EVALUATION
            or union['fresh_specialist_receipt_sha256']!=digest(work/'seal.json')):
        raise ValueError('All twelve source-trained forecasts must be linked to this second authored programme')
    for key,pin in union['sources'].items():
        check(combined.parent/pin['file'],pin['sha256'])
        if key in ('fresh-a','fresh-b'):
            if pin['n']!=N or pin['received_inputs_sha256']!=seal['variants'][key[-1]]['sha256']:
                raise ValueError('Source-trained forecasts used a different second mixed IQ')
    if union['sources']['fresh-a']['signed_selected_sha256']!=union['sources']['fresh-b']['signed_selected_sha256']:
        raise ValueError('Independent second-montage forecasts did not reproduce')
    if seal['protocol_sha256']!=PROTOCOL or seal['evaluation_protocol_sha256']!=EVALUATION:
        raise ValueError('Different specialist forecast registry')
    for r in seal['variants'].values():
        check(work/r['file'],r['sha256'])
    gen=read(check(work/'generation.json',seal['generation_sha256']))
    stream=check(work/'programme.192',gen['stream_sha256'])
    decoder=check(ROOT/'work/evs_gcc_independent/EVS_dec',
                  'e07384175dad995379fb738a79e949cd2d25b002f65ad0fa6bda6b8f7a1f0184')
    with TemporaryDirectory(dir=work) as tmp:
        pcm=Path(tmp)/'stock.pcm'
        subprocess.run([decoder,'-q','32',stream,pcm],check=True,capture_output=True)
        if pcm.stat().st_size!=N*640*2:
            raise ValueError('Incorrect second stock timeline')
        target=work/'stock.npy'
        fresh=Path(tmp)/'stock.npy'
        np.save(fresh,np.fromfile(pcm,'<i2').reshape(N,640),allow_pickle=False)
        if target.exists():
            check(target,digest(fresh))
        else:
            fresh.rename(target)
        save(work/'reference.json',dict(protocol_sha256=PROTOCOL,seal_sha256=digest(work/'seal.json'),
             combined_forecast_sha256=sha,stock_file='stock.npy',stock_sha256=digest(target),
             stock_pcm_sha256=digest(pcm),decoder_sha256=digest(decoder),source_stream_sha256=gen['stream_sha256'],
             decoded_samples=N*640,sample_rate=32000,segments=gen['segments']))
    print('Reference',digest(work/'reference.json'),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=('fetch','prepare','forecast','stock'))
    p.add_argument('--work',type=Path,default=WORK)
    p.add_argument('--sources',type=Path)
    p.add_argument('--combined-seal',type=Path)
    p.add_argument('--combined-sha256')
    a=p.parse_args()
    work=a.work.resolve()
    sources=(a.sources or work/'sources').resolve()
    with threadpool_limits(limits=1):
        if a.action=='fetch': fetch(sources)
        elif a.action=='prepare': prepare(work,sources)
        elif a.action=='forecast': forecast(work)
        else: stock(work,a.combined_seal,a.combined_sha256)
