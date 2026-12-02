"""Render an experimental bass-enriched music estimate from a single raw IQ input."""
import argparse
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory, TemporaryFile
import wave

import numpy as np
from threadpoolctl import threadpool_limits

import bass_runtime as bass
from direct_kcbs_text import kcbs_identity
from estimate_kcbs_music import MusicFiles
from estimate_kcbs_repeat_rate import MODEL as PERIOD, MODEL_SHA256 as PERIOD_SHA
from estimate_kcbs_speech import digest, observed
import kcbs_music_repeat_rate as period
from kcbs_music_refinement import MODEL_SHA256 as COARSE_SHA

MODEL = bass.HERE/'bass-model.npz'
MODEL_SHA = 'afe9c8e711f14c0a7d887b5a572b6c11f9ced48e8ff00dde29fd4e440a50065b'


def duration(text):
    try:
        words = Decimal(text)*50
    except InvalidOperation as ex:
        raise argparse.ArgumentTypeError('Expected seconds in multiples of 0.02') from ex
    if not words.is_finite() or words<=0 or words!=words.to_integral_value():
        raise argparse.ArgumentTypeError('Expected positive seconds in multiples of 0.02')
    return int(words)


def read_base(native,report,coords,out):
    """Read only received native samples, crossing file splits without shortening their context."""
    source = native / report['estimated_music']['report_file']
    meta = json.loads(source.read_bytes())
    if meta['refinement_sha256'] != COARSE_SHA:
        raise ValueError('Expected the seven-donor spectral estimate')
    count = 0
    for item in meta['files']:
        path = source.parent/item['file']
        if digest(path)!=item['sha256']:
            raise ValueError('The input broadband waveform changed')
        origin = 20*item['first_native_tick']+item['first_slot']
        with wave.open(str(path)) as stream:
            if (stream.getsampwidth(),stream.getnchannels(),stream.getframerate(),stream.getnframes())!=(
                    2,1,bass.RATE,item['timeline_slots']*bass.HOP):
                raise ValueError('Broadband format and native timeline differ')
            for first,length in item['received_ranges']:
                low, high = np.searchsorted(coords,[origin+first,origin+first+length])
                if low==high:
                    continue
                if low!=count or coords[high-1]-coords[low]!=high-low-1:
                    raise ValueError('Broadband and direct reception ranges disagree')
                stream.setpos(int(coords[low]-origin)*bass.HOP)
                for i in range(low,high,bass.BATCH):
                    stop=min(i+bass.BATCH,high)
                    out[i:stop]=np.frombuffer(stream.readframes((stop-i)*bass.HOP),'<i2').reshape(-1,bass.HOP)
                count=high
    if count!=len(coords):
        raise ValueError('Requested coordinates are absent in the broadband product')
    return meta


def playback(native,output,first=None,length=None):
    if digest(MODEL)!=MODEL_SHA:
        raise ValueError('Bass model checksum mismatch')
    r=json.loads((native/'report.json').read_bytes())
    projection=r.get('diversity',{}).get('direct_slots') or r.get('direct_slots')
    summary=dict(requested_native_start=first,requested_duration_words=length,bass_model_sha256=MODEL_SHA,
                 rate_hz=bass.RATE)
    output.mkdir(parents=True,exist_ok=False)
    if not projection or not kcbs_identity(r['services']):
        return dict(**summary,status='no_kcbs_projection',received_words=0,files=[])
    source=native/projection['file']
    coords,words=observed(source)
    start=first if first is not None else int(coords[0]) if len(coords) else 0
    take=coords>=start
    if length is not None:
        take&=coords<start+length
    coords,words=coords[take],words[take]
    summary.update(projection_sha256=digest(source),received_words=len(coords),estimated_samples=len(coords)*bass.HOP)
    if not len(coords):
        return dict(**summary,status='no_complete_words_in_range',files=[],silence_samples=0,contiguous_runs=0)
    observed_period=r['estimated_repeat_rate']
    path=native/observed_period['track_file']
    if observed_period['model_sha256']!=PERIOD_SHA or digest(path)!=observed_period['track_sha256']:
        raise ValueError('Repeat-rate track or model checksum mismatch')
    cropped=first is not None or length is not None
    if cropped:
        if digest(PERIOD)!=PERIOD_SHA:
            raise ValueError('Registered repeat model differs')
        repeat_model=period.load_model(PERIOD)
    else:
        with np.load(path,allow_pickle=False) as z:
            if not np.array_equal(coords,z['native_word']):
                raise ValueError('Full-track repeat-rate and projection clocks differ')
            frequencies=z['repeat_hz']
    model=bass.load(MODEL)
    writer=MusicFiles(output,int(coords[0]))
    bounds=np.r_[0,np.flatnonzero(np.diff(coords)!=1)+1,len(coords)]
    clipped=0
    try:
        with TemporaryFile() as temp:
            base=np.memmap(temp,mode='w+',dtype='<i2',shape=(len(coords),bass.HOP))
            broad=read_base(native,r,coords,base)
            if broad['projection_sha256']!=summary['projection_sha256']:
                raise ValueError('The projection used by the broadband waveform differs')
            for a,b in zip(bounds,bounds[1:]):
                direct=words[a:b]
                f=period.HZ[period.infer(direct,repeat_model)[0]] if cropped else frequencies[a:b]
                targets=bass.predict(direct,model)
                for off,chunk,nclip in bass.chunks(base[a:b].reshape(-1),f,targets):
                    writer.append(int(coords[a])+off,chunk)
                    clipped+=nclip
            del base
    finally:
        writer.finish()
    return dict(**summary,status='estimated_bass_music',contiguous_runs=len(bounds)-1,
                repeat_context='selected complete runs' if cropped else 'full received runs',
                period_model_sha256=PERIOD_SHA,full_period_track_sha256=digest(path),refinement_sha256=COARSE_SHA,
                silence_samples=sum(v['silence_samples'] for v in writer.files),
                samples_clipped_before_quantization=clipped,files=writer.files)


def receive(a):
    iq=a.iq.resolve(strict=True)
    out=a.output.resolve()
    if out.exists():
        raise FileExistsError(out)
    if a.start_native is not None and a.start_native<0:
        raise ValueError('Negative native start')
    out.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(prefix='.bass-receive-',dir=out.parent) as temp:
        target=Path(temp)/'delivery'
        target.mkdir()
        native=target/'radio'
        cmd=[sys.executable,'-B',str(bass.ROOT/'scripts/receive_drm_iq.py'),str(iq),str(native),
             '--refine-music','--music-repeat-rate']
        for key,value in [('--dream',a.dream.resolve() if a.dream else None),('--sample-rate',a.sample_rate),
                          ('--offset-hz',a.offset_hz)]:
            if value is not None:
                cmd.extend([key,str(value)])
        if a.diversity:cmd.append('--diversity')
        if a.reacquire:cmd.append('--reacquire')
        with (target/'demod.log').open('w') as log:
            status=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
        if status.returncode:
            raise RuntimeError((target/'demod.log').read_text()[-3000:])
        summary=playback(native,target/'bass-music',a.start_native,a.seconds)
        summary.update(iq_sha256=digest(iq),native_report='radio/report.json',
                       native_report_sha256=digest(native/'report.json'),waveform_directory='bass-music')
        (target/'report.json').write_text(json.dumps(summary,indent=2,allow_nan=False)+'\n')
        target.rename(out)
    print(json.dumps(summary,indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('iq',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--start-native',type=int,help='inclusive absolute 20 ms word, 20*tick + slot')
    p.add_argument('--seconds',type=duration,help='selected duration in 0.02 s increments')
    p.add_argument('--dream',type=Path)
    p.add_argument('--diversity',action='store_true')
    p.add_argument('--reacquire',action='store_true')
    p.add_argument('--sample-rate',type=int,help='raw complex samples per second')
    p.add_argument('--offset-hz',type=float)
    with threadpool_limits(1): receive(p.parse_args())
