"""Measure playback and stock-frame-erasure curves on independently clocked performances."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from prepare_artists import TOOLS, WORK, digest, write
from artist_runtime import checked
from score_artists import history, read_mono

RATES=(0,5,10,25,50,75,90)
LOST=bytes.fromhex('206b0000')
PREVIOUS=HERE.parent/'temporal-spectrum/within-band/results.json'


def bits_from(pcm,folder):
    pcm.tofile(folder/'source.pcm')
    subprocess.run([TOOLS/'EVS_cod','-q','-max_band','SWB','13200','32',folder/'source.pcm',folder/'stock.192'],
                   capture_output=True,check=True)
    with (folder/'stock.192').open('rb') as f:
        frame=np.frombuffer(f.read(),'<u2').reshape(-1,266)
    if len(frame)!=len(pcm)//640 or not np.all(frame[:,:2]==[0x6b21,264]):
        raise ValueError('Unexpected stock rate or duration')
    return [row.tobytes() for row in frame]


def decode(stream,count):
    with os.fdopen(os.memfd_create('reference-stream'),'w+b') as packet, os.fdopen(os.memfd_create('reference-pcm'),'w+b') as result:
        packet.write(stream)
        packet.flush()
        subprocess.run([TOOLS/'EVS_dec','-q','32',f'/proc/self/fd/{packet.fileno()}',f'/proc/self/fd/{result.fileno()}'],
                       pass_fds=(packet.fileno(),result.fileno()),capture_output=True,check=True)
        result.seek(0)
        pcm=np.frombuffer(result.read(),'<i2')
    if len(pcm)!=count*640:
        raise ValueError('Reference decoder lost the sample clock')
    return pcm


def measurements(signal,truth):
    y=truth.astype('f4').reshape(-1,640)
    x=signal.astype('f4').reshape(y.shape)
    ok=np.mean(y**2,axis=1)>(32768*10**(-60/20))**2
    win=np.hanning(640).astype('f4')
    def db(s):
        return 20*np.log10(1+abs(np.fft.rfft(s[ok]*win,axis=1)[:,1:160]))
    error=db(x)-db(y)
    shape=error-error.mean(1,keepdims=True)
    return dict(active_words=int(ok.sum()),full_db=float(np.sqrt(np.mean(error**2,axis=1)).mean()),
                centered_db=float(np.sqrt(np.mean(shape**2,axis=1)).mean()),
                relative_level_db=float(10*np.log10(np.mean(x[ok]**2)/np.mean(y[ok]**2))) if x[ok].any() else None)


def originals(label):
    frozen=json.loads(PREVIOUS.read_bytes())
    if label=='duet':
        root=WORK.parent/'nov19-received-period/reference'
        checked(root/'170940.mp4','8a5a166df07f25659a314c49d4c696b558e895557642aeda616a2e6820f0fcc1')
        p=checked(root/'170940-audio.wav',frozen['duet_archive_wav_sha256'])
        data,rate=sf.read(p,frames=52*48000,always_2d=True)
        if rate!=48000 or data.shape[1]!=2:
            raise ValueError('Archive channel or sample rate changed')
        source=resample_poly(data.mean(1),2,3)*32768
        start=2198*640
        seal=HERE.parent/'temporal-spectrum/within-band/forecasts.json'
        entry=json.loads(seal.read_bytes())['forecasts']['duet']
        with np.load(checked(WORK/'temporal/within-band/duet.npz',entry['sha256']),allow_pickle=False) as z:
            estimate=z['baseline'].ravel()
        gain=frozen['duet']['43.96']['reference_gain']
        shifts=(-640,0,640)
    else:
        root=WORK.parent/'music-period-trajectory/performance'
        p=root/'track01.flac'
        source,_=read_mono(p)
        clock=json.loads((root/'results.json').read_bytes())['registration_clock']
        sec=5.2 if label=='primary' else 17.2
        start=2*clock['cd_minus_radio_samples']+round(sec*32000)
        lo=120 if label=='primary' else 720
        seal=HERE.parent/'bass/forecast.json'
        entry=json.loads(seal.read_bytes())['forecasts']['3205']
        with np.load(checked(WORK/'bass-forecast'/entry['file'],entry['sha256']),allow_pickle=False) as z:
            estimate=z['augmented_bass'][lo:lo+600].ravel()
        gain=frozen['radio'][label]['reference_gain']
        shifts=(0,)
    end=((start+max(shifts)+len(estimate)+639)//640+50)*640
    samples=np.rint(source[:end]*gain)
    if len(samples)!=end or np.max(abs(samples))>32767 or not np.isfinite(samples).all():
        raise ValueError('Master does not cover the full history within PCM16 range')
    return samples.astype('<i2'),estimate,start,shifts,dict(reference_sha256=digest(p),common_gain=gain,
                master_peak_lsb=int(np.max(abs(samples))),estimate_sha256=sha256(estimate.tobytes()).hexdigest(),forecast_sha256=digest(seal))


def run(label,out):
    pcm,estimate,start,shifts,report=originals(label)
    with TemporaryDirectory() as directory:
        frames=bits_from(pcm,Path(directory))
        report['stock_g192_sha256']=digest(Path(directory)/'stock.192')
    good=decode(b''.join(frames),len(frames))
    report.update(stock_history_words=len(frames),stock_decoded_sha256=sha256(good.tobytes()).hexdigest(),
                  first_reference_sample=start,comparison_samples=int(estimate.size),by_offset={})
    ordinal=('primary','second','duet').index(label)
    controls={d:{s:[] for s in shifts} for d in RATES}
    for d in RATES:
        for draw in range(1 if d==0 else 8):
            drop=np.random.default_rng([2026120301,ordinal,draw]).random(len(frames))<d/100
            drop[:10]=False
            impaired=decode(b''.join(LOST if bad else frame for bad,frame in zip(drop,frames,strict=True)),len(frames)) if d else good
            for shift in shifts:
                ix=slice(start+shift,start+shift+len(estimate))
                controls[d][shift].append(measurements(impaired[ix],good[ix])['full_db'])
    for shift in shifts:
        ix=slice(start+shift,start+shift+len(estimate))
        comparisons=dict(estimated_vs_stock=measurements(estimate,good[ix]),master_vs_stock=measurements(pcm[ix],good[ix]),
                         estimated_vs_master=measurements(estimate,pcm[ix]))
        if label=='primary':
            comparisons['historical_vs_independent_stock']=measurements(history(),good[ix])
        curve={d:dict(draws=controls[d][shift],mean=float(np.mean(controls[d][shift]))) for d in RATES}
        y=[v['mean'] for v in curve.values()]
        value=comparisons['estimated_vs_stock']['full_db']
        if np.min(np.diff(y))<=0:
            raise ValueError('Nonmonotone erasure calibration')
        eq=float(np.interp(value,y,RATES)) if y[0]<=value<=y[-1] else None
        report['by_offset'][str(shift)]=dict(**comparisons,curve=curve,equivalent_percent=eq,reaches_25_percent=value<=curve[25]['mean'])
    write(out,dict(study=label,protocol_sha256=digest(HERE/'protocol.md'),scorer_sha256=digest(Path(__file__)),
                   encoder_sha256=digest(TOOLS/'EVS_cod'),decoder_sha256=digest(TOOLS/'EVS_dec'),
                   gain_registration_sha256=digest(PREVIOUS),**report))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('label',choices=('primary','second','duet'))
    p.add_argument('receipt',type=Path)
    a=p.parse_args()
    run(a.label,a.receipt)
