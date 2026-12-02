"""Verify registered Seoul files, crop origins and sample clocks for acoustic ABX."""
import argparse
from hashlib import file_digest, sha256
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
AC = HERE.parent
ROOT = AC.parents[2]
W = ROOT/'work/dec02-spectrum'
HOLD = W/'speaker-diversity/holdouts'
TRAIN = W/'acoustic-posterior/donors'
WORK = W/'korean-contrast-abx'
DONORS = 'e24dc5ea2fbfe14e04f633c686f216b4d5ccbe62462180376d06ac2da4b0c852'
TEST = 'e5cf9265badd31ead450bf26d54213f6a37080fd7332a9c08feed2b2dc177976'
HEADROOM = 'a825153cb5379948d0887ba88c341f99746576cf8c002a8896f4c3bfe6d634ce'
STOCK = 'e68fc3087233acac3928ea90a538a969c98328057c833d4a3ea442c674a83249'
TRAIN_IDS = (1,3,6,8,12,13,16,18,21,23,26,28,31,33,37,38)
TEST_IDS = (5,10,15,20,25,30,35,40)
COLUMNS = np.array([0,2,3,5,6,8,9,11,12,14,15,17,18,20,21,23,24,26,27,29,30,32])
MASK = np.isin(np.arange(33), COLUMNS)

def digest(path):
    with path.open('rb') as handle:
        return file_digest(handle,'sha256').hexdigest()

def checked(path, pin):
    if digest(path) != pin:
        raise ValueError(f'Unexpected input {path}')
    return path

def read(path, pin):
    return json.loads(checked(path,pin).read_bytes())

def record(path, pin):
    return dict(path=str(checked(path,pin).relative_to(ROOT)),sha256=pin)

def wave(path, pin, frames):
    item=record(path,pin)
    info=sf.info(path)
    if (info.samplerate,info.channels,info.frames,info.subtype)!=(32000,1,640*frames,'PCM_16'):
        raise ValueError(f'Unexpected signed sample clock on {path}')
    return item

def identity(speaker, recording, number):
    formation = re.fullmatch(r'(s\d\d)([fm])(\d\d)([fm])([12])',recording)
    if not formation or formation[1]!=speaker or int(formation[5])!=number:
        raise ValueError('Changed identity or recording number')
    return dict(speaker=speaker,recording=recording,recording_number=number,
                interviewee_sex=formation[2],interviewee_age=int(formation[3]),interviewer_sex=formation[4])

def donors():
    base=read(TRAIN/'manifest.json',DONORS)
    result={}
    roster={f's{i:02}' for i in TRAIN_IDS}
    if set(base['speakers'])!=roster:
        raise ValueError('Changed exemplar panel')
    for speaker in sorted(roster):
        entry=base['blocks'][speaker+'/part-0']
        folder=TRAIN/speaker/'part-0'
        src=read(TRAIN/entry['manifest'],entry['sha256'])
        if src['source_seconds']!=[0,240] or src['original_rate']!=22050 or src['samples']!=240*32000:
            raise ValueError('Changed recording-2 registration')
        x=identity(speaker,src['recording'],2)
        for key in ('stock','words','released'):
            obj=src['files'][key]
            fn=folder/obj['name']
            x[key]=wave(fn,obj['sha256'],12000) if key=='released' else record(fn,obj['sha256'])
        direct=np.load(folder/src['files']['words']['name'],allow_pickle=False,mmap_mode='r')
        if (direct.shape!=(12000,33) or direct.dtype!=np.uint8 or np.any(direct[:,~MASK]) or
            (folder/src['files']['stock']['name']).stat().st_size!=2*240*32000):
            raise ValueError('Wrong donor extent or unobserved octets')
        result[speaker]={**x,'original_flac_sha256':src['source_sha256'],'source_seconds':[0,240],
            'exemplar_seconds':[0,120],'source_samples_22050':[0,5292000],'source_sample_rate':22050,
            'stock_format':'s16le-mono-32000','release_format':'wav-pcm16-mono-32000','native_word_samples':640}
    return result

def heldout(out):
    have=read(HOLD/'manifest.json',TEST)
    reg=read(HOLD/'registration.json',have['registration_sha256'])
    sources=read(HOLD/'sources.json',have['sources_manifest_sha256'])['sources']
    old=read(AC/'waveform-speech-objective/level-calibration/fresh-eight.json',STOCK)
    protected=read(W/'contextual-speech/waveform-objective/headroom/forecasts.json',HEADROOM)
    references={q['source']:q for q in old['sources']}
    roster={f's{i:02}' for i in TEST_IDS}
    if set(have['speakers'])!=roster or set(references)!=roster or reg['source_seconds_half_open']!=[0,60]:
        raise ValueError('Changed test panel or source origin')
    dec=checked(ROOT/'work/evs_gcc_independent/EVS_dec',old['decoder_sha256'])
    result={}
    for name in sorted(roster):
        row=references[name]
        data=protected['sources'][name]
        folder=HOLD/name
        meta=read(folder/'manifest.json',have['receipts'][name])
        files=meta['files']
        direct=record(folder/'rx/native/direct-slots.npz',row['receiver']['direct_projection_sha256'])
        projection=record(folder/'projected.npz',files['projected.npz'])
        low,high=meta['native_tick_half_open']
        with np.load(ROOT/direct['path'],allow_pickle=False) as n, np.load(ROOT/projection['path'],allow_pickle=False) as p:
            select=(n['ticks']>=low)&(n['ticks']<high)
            np.testing.assert_array_equal(n['ticks'][select],np.arange(low,high))
            np.testing.assert_array_equal(n['direct_octet_mask'][select],np.broadcast_to(MASK,(150,20,33)))
            if not n['packet_ok'][select].all():
                raise ValueError('Missing packet')
            words=np.where(MASK,n['direct_octets'][select].reshape(3000,33),0)
            np.testing.assert_array_equal(p['words'],words)
            np.testing.assert_array_equal(p['coords'],np.arange(3000))
            np.testing.assert_array_equal(p['observed'],np.broadcast_to(MASK,(3000,33)))
            if sha256(np.ascontiguousarray(words[:,MASK]).tobytes()).hexdigest()!=meta['source_and_received_direct_sha256']:
                raise ValueError('Unexpected received octets')
        source=checked(folder/'speech.192',row['reference_stream_sha256'])
        stock=out/(name+'.pcm')
        if not stock.exists():
            with TemporaryDirectory(dir=out) as temp:
                dest=Path(temp)/stock.name
                subprocess.run([dec,'-q','32',source,dest],check=True,capture_output=True)
                checked(dest,row['reference_pcm_s16le_sha256']).replace(stock)
        if stock.stat().st_size!=2*60*32000:
            raise ValueError('Incorrect stock PCM clock')
        result[name]={**identity(name,meta['recording'],1),'source_seconds':[0,60],'source_samples_22050':[0,1323000],
            'source_sample_rate':22050,'native_word_samples':640,'native_tick_half_open':[low,high],
            'original_flac_sha256':sources[name]['flac_sha256'],'rf_input_sha256':files['challenge.wav'],
            'stock_format':'s16le-mono-32000','release_format':'wav-pcm16-mono-32000','received_words':3000,'received_packets':600,
            'native':direct,'projection':projection,'stock':record(stock,row['reference_pcm_s16le_sha256']),
            'released':wave(ROOT/data['source']['path'],data['source']['sha256'],3000),
            'protected':wave(ROOT/data['candidate']['path'],data['candidate']['sha256'],3000)}
    return result

def run(out):
    out=out.resolve()
    out.mkdir(exist_ok=True,parents=True)
    train=donors()
    test=heldout(out)
    if set(train)&set(test):
        raise ValueError('Speaker leakage')
    return dict(donor_registry_sha256=DONORS,heldout_registry_sha256=TEST,protected_sha256=HEADROOM,stock_registry_sha256=STOCK,
                source_code_sha256=digest(Path(__file__)),coordinates='half-open, original Seoul audio clock, no word-offset adjustment',
                sample_rate=32000,visible_octets=COLUMNS.tolist(),training=train,held_out=test)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stock-directory',type=Path,default=WORK/'stock')
    p.add_argument('--output',type=Path,default=HERE/'sources.json')
    a=p.parse_args()
    data=run(a.stock_directory)
    with a.output.open('x') as f:
        json.dump(data,f,indent=2)
        f.write('\n')
