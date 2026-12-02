"""Prepare the two registry-pinned, independently reset Seoul blocks per donor."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys

import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly
import soundfile as sf
from threadpoolctl import threadpool_limits

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
FIELD=ROOT/'work/dec02-spectrum'
ORIGINAL=FIELD/'speaker-diversity/donors'
DEFAULT=FIELD/'acoustic-posterior/donors'
BIN=ROOT/'work/evs_gcc_independent'
REG='288e742a8673a174ce1e2db246faeff359104555c1f8b4d05c7f3aa6f96b75b2'
PROTOCOL='5576a96d17cee0e4fd83649c7d583e45be45d0387f2adcbf05240f632ad441a5'
WAVEFORM='31b84cea9ae583270cb036197ce6771aa180cea2cd546a6d823046e34f014f52'
TRAJ=FIELD/'spectrum-trajectory/donors/manifest.json'
PARTICIPANTS=('s01','s06','s12','s16','s21','s26','s31','s37','s03','s08','s13','s18','s23','s28','s33','s38')
SOURCE_SAMPLES=240*22050
WORDS=12000
sys.path.insert(0,str(HERE.parent/'broadband-korean'))
import study as released


def digest(p):
    with p.open('rb') as f:return file_digest(f,'sha256').hexdigest()


def check(p,pin):
    if digest(p)!=pin:raise ValueError(f'checksum differs: {p}')
    return p


def read(p):return json.loads(p.read_bytes())


def save(p,j):
    with p.open('x') as f:
        json.dump(j,f,indent=2,allow_nan=False);f.write('\n')


def verify_published(dest,meta):
    if meta['protocol_sha256']!=PROTOCOL or meta['producer_sha256']!=digest(Path(__file__)):
        raise ValueError(f'existing donor differs at {dest}')
    for key in ('stock','words','released'):
        i=meta['files'][key];check(dest/i['name'],i['sha256'])


def prepare(job):
    root,name,part,reg,coded,decoded,trajectory=job
    source=ORIGINAL/name;meta=read(check(source/'manifest.json',reg))
    if meta['speaker']!=name or meta['recording_number']!=2 or meta['source_seconds']!=[240,480]:
        raise ValueError('unexpected second donor source')
    parent=root/name;parent.mkdir(exist_ok=True,parents=True)
    dest=parent/f'part-{part}'
    if dest.exists():
        result=read(dest/'manifest.json');verify_published(dest,result)
        return name,part,result
    flac=check(source/(meta['recording']+'.flac'),meta['source_sha256'])
    with TemporaryDirectory(dir=parent) as scratch:
        work=Path(scratch);stage=work/'stage';stage.mkdir()
        with sf.SoundFile(flac) as f:
            if (f.channels,f.samplerate,f.subtype)!=(1,22050,'PCM_16') or len(f)<2*SOURCE_SAMPLES:
                raise ValueError('original FLAC extent/format changed')
            f.seek(part*SOURCE_SAMPLES)
            raw=resample_poly(f.read(SOURCE_SAMPLES,dtype='float64'),640,441)
        if len(raw)!=7680000:raise ValueError('partial resampling')
        if part==0:
            factor=min(.1/np.sqrt(np.mean(raw**2)),10**(-1/20)/np.max(np.abs(raw)))
            if not np.isclose(factor,meta['frozen_gain'],rtol=1e-13,atol=0):
                raise ValueError('gain differs from archived provenance')
        y=np.rint(raw*meta['frozen_gain']*32768)
        clipped=int(((y< -32768)|(y>32767)).sum())
        pcm=np.clip(y,-32768,32767).astype('<i2')
        expected=meta['files']['input.pcm'] if part else meta['first_crop_pcm_sha256']
        if sha256(pcm.tobytes()).hexdigest()!=expected or clipped!=(meta['input_clipped_samples'] if part else 0):
            raise ValueError('donor input differs from the previously verified crop')
        stock=stage/'stock.pcm'
        if not part:
            original=work/'input.pcm';pcm.tofile(original)
            stream=work/'speech.192'
            subprocess.run([coded,'-q','-max_band','SWB','13200','32',original,stream],capture_output=True,check=True)
            subprocess.run([decoded,'-q','32',stream,stock],capture_output=True,check=True)
        else:
            stream=check(source/'speech.192',meta['files']['speech.192'])
            original_stock=check(source/'stock.pcm',meta['files']['stock.pcm'])
            os.link(original_stock,stock)
        del raw,pcm,y
        rows=np.memmap(stream,dtype='<u2',mode='r').reshape(WORDS,266)
        if not np.all(rows[:,:2]==[0x6b21,264]) or not np.isin(rows[:,2:],[0x7f,0x81]).all():
            raise ValueError('unexpected G.192 word syntax')
        words=released.direct_words(stream)
        if words.shape!=(WORDS,33) or stock.stat().st_size!=WORDS*640*2 or np.any(words[:,~released.DIRECT]):
            raise ValueError('projection, word count or stock alignment mismatch')
        observed=sha256(words[:,released.DIRECT].tobytes()).hexdigest()
        if part:
            if observed!=meta['direct_octets_sha256']:raise ValueError('prior visible octets changed')
            with np.load(check(source/'features.npz',meta['files']['features.npz']),allow_pickle=False) as a:
                np.testing.assert_array_equal(words,a['words'])
            for tkey,truth in [('words',words[:6000]),('stock',np.memmap(stock,dtype='<i2',mode='r')[:6000*640])]:
                pin=trajectory[tkey];prior=check(ROOT/pin['path'],pin['sha256'])
                back=np.load(prior,allow_pickle=False) if tkey=='words' else np.memmap(prior,dtype='<i2',mode='r')
                np.testing.assert_array_equal(truth,back)
        np.save(stage/'words.npy',words,allow_pickle=False)
        wav,rails=released.waveform(words)
        if len(wav)!=WORDS*640:raise ValueError('released output clock differs')
        if part:
            prev=trajectory['waveform'];r,old_audio=wavfile.read(check(ROOT/prev['path'],prev['sha256']),mmap=True)
            if r!=32000:raise ValueError('previous receiver clock mismatch')
            np.testing.assert_array_equal(wav[:len(old_audio)],old_audio)
        wavfile.write(stage/'released.wav',32000,wav)
        result=dict(speaker=name,part=part,recording=meta['recording'],source_sha256=meta['source_sha256'],
                    upstream_manifest_sha256=reg,protocol_sha256=PROTOCOL,producer_sha256=digest(Path(__file__)),
                    original_sample_range=[part*SOURCE_SAMPLES,(part+1)*SOURCE_SAMPLES],original_rate=22050,
                    source_seconds=[240*part,240*(part+1)],gain_source_seconds=[0,240],gain=meta['frozen_gain'],
                    samples=12000*640,rate_hz=32000,words=WORDS,codec_reset_seconds=240*part,
                    local_training_words=[0,10500 if part else 12000],local_calibration_words=[10500,12000] if part else None,
                    encoder_input_sha256=expected,encoded_g192_sha256=digest(stream),input_clipped_samples=clipped,
                    output_saturated_samples=rails,observed_sha256=observed,visible_columns=np.flatnonzero(released.DIRECT).tolist(),
                    bandwidth=dict(Counter(released.BANDS[words[:,0]>>3])),previous_full_word_check=bool(part),
                    previous_shipped_and_stock_prefix=6000 if part else 0,
                    files={k:dict(name=file,sha256=digest(stage/file)) for k,file in
                           [('stock','stock.pcm'),('words','words.npy'),('released','released.wav')]})
        save(stage/'manifest.json',result);stage.rename(dest)
    print(f'{name}/part-{part} ready',flush=True)
    return name,part,result


def main(out,workers):
    check(HERE/'donor-protocol.md',PROTOCOL);check(Path(released.__file__),WAVEFORM)
    registry=read(check(ORIGINAL/'manifest.json',REG))
    if tuple(registry['familiar']+registry['fresh'])!=PARTICIPANTS:raise ValueError('incorrect roster')
    coded=check(BIN/'EVS_cod',registry['encoder_sha256']);decoder=check(BIN/'EVS_dec',registry['decoder_sha256'])
    trajectory=read(TRAJ)['sources']
    out.mkdir(parents=True,exist_ok=True);rows={}
    tasks=[(out,n,i,registry['source_manifests'][n],coded,decoder,trajectory[n]) for i in (0,1) for n in PARTICIPANTS]
    with threadpool_limits(limits=1),ProcessPoolExecutor(max_workers=workers) as pool:
        for f in as_completed([pool.submit(prepare,job) for job in tasks]):
            n,i,r=f.result();block=f'{n}/part-{i}';rows[block]=dict(speaker=n,part=i,
                manifest=block+'/manifest.json',sha256=digest(out/block/'manifest.json'),**r['files'])
    save(out/'manifest.json',dict(protocol_sha256=PROTOCOL,producer_sha256=digest(Path(__file__)),
        archive_url=registry['url'],source_archive_sha256=registry['zip_sha256'],source_registry_sha256=REG,
        trajectory_prefix_manifest_sha256=digest(TRAJ),encoder_sha256=digest(coded),decoder_sha256=digest(decoder),
        waveform_writer_sha256=digest(Path(released.__file__)),speakers=list(PARTICIPANTS),
        blocks=dict(sorted(rows.items())),training_minutes=120,calibration_minutes=8,total_minutes=128,
        training_words=360000,calibration_words=24000))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,default=DEFAULT)
    p.add_argument('--workers',type=int,choices=(1,2,3,4),default=2)
    a=p.parse_args();main(a.out,a.workers)
