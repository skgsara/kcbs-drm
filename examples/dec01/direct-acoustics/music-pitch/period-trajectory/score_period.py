"""Score sealed physical repeat-rate forecasts against held-out stock and historical audio."""
import argparse
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
from scipy.io import wavfile

from predict import HERE, ROOT, digest, fit, periods, raw, write_json
import measure as prior_score


def compare(audio,rate,pred):
    target,strength,rms=periods(audio,rate)
    if len(target)!=len(pred['sequence']):
        raise ValueError('reference and receiver clocks disagree')
    reliable=(strength>=.55) & (rms>rms.max()*10**(-50/20))
    measured=periods(pred['waveform'],32000)[0]
    arms={k:pred[k] for k in ('sequence','frame','uniform')}
    arms['shifted']=np.roll(pred['sequence'],100)
    arms['rendered']=measured
    rows={}
    for label,mask in [('all_reliable',reliable),('reliable_with_tcx',reliable&pred['support'])]:
        stats={}
        for arm,f in arms.items():
            err=1200*abs(np.log2(f[mask]/target[mask]))
            stats[arm]=dict(within_100_cents=float(np.mean(err<=100)),median_absolute_cents=float(np.median(err))) if len(err) else None
        gate=False
        if int(mask.sum())>=20:
            hit={k:stats[k]['within_100_cents'] for k in stats}
            gate=bool(hit['sequence']>=.4 and hit['sequence']>=max(hit['uniform'],hit['shifted'])+.1)
        rows[label]=dict(frames=int(mask.sum()),methods=stats,passes=gate)
    return dict(total_words=len(target),strongest_lag_range_hz=[12800/231,12800/29],**rows)


def run(forecasts,output):
    seal=json.loads((forecasts/'forecast.json').read_bytes())
    if seal['protocol_sha256']!=digest(HERE/'protocol.md'):
        raise ValueError('protocol changed')
    sounds={}
    for key,rec in seal['forecasts'].items():
        with np.load(fit.prior.verified(forecasts/rec['file'],rec['sha256'])) as z:
            sounds[key]={k:z[k].copy() for k in z.files}
    control=fit.load(fit.MONTAGE/'reference.json','e1047fd0f94733ae28711f88825ca1b640204f9818c3b1a867a66d5e00d68f8f')
    a=np.load(fit.prior.verified(fit.MONTAGE/control['stock_file'],control['stock_sha256'])).reshape(4680,640)
    tx=fit.load(fit.FRESH/'transmitter.json',fit.FRESH_PIN)
    stream=fit.prior.verified(fit.FRESH/'programme.192',tx['stream_sha256'])
    decoder=fit.prior.verified(ROOT/'work/evs_gcc_independent/EVS_dec','e07384175dad995379fb738a79e949cd2d25b002f65ad0fa6bda6b8f7a1f0184')
    with TemporaryDirectory() as d:
        path=Path(d)/'fresh.pcm'
        subprocess.run([decoder,'-q','32',stream,path],capture_output=True,check=True)
        b=np.fromfile(path,'<i2').reshape(4000,640)
    reg=fit.load(fit.HERE.parents[1]/'music-donor-spectrum/calibration/results.json','0dad69413741d1ca04b9d82ad5f957719d9aacf9012981b3a8de4a9f1f61eef8')
    if raw(a)!=control['stock_pcm_sha256'] or raw(b)!=reg['fresh_stock_sha256']:
        raise ValueError('stock PCM differs')
    cases={}
    for name,wavs,cuts in [('mixed-a',a,prior_score.MIXED_CUTS),('fresh-a',b,prior_score.FRESH_CUTS)]:
        data=sounds[name]
        for item,(lo,hi) in cuts.items():
            cut={k:(v[640*lo:640*hi] if k=='waveform' else v[lo:hi]) for k,v in data.items()}
            cases[item]=compare(wavs[lo:hi],32000,cut)
    wav=ROOT/'examples/nov27/fully-supplied-12s.wav'
    r=json.loads((HERE.parents[1]/'tcx-ltp-pitch/on-air/result.json').read_bytes())
    fit.prior.verified(wav,r['hashes']['examples/nov27/fully-supplied-12s.wav'])
    sr,audio=wavfile.read(wav)
    if sr!=16000 or len(audio)!=192000 or r['excerpt_start_frame']!=260:
        raise ValueError('unexpected historical waveform')
    rf=compare(audio,sr,sounds['3205'])
    wavout=output.parent/'3205-repeat-rate.wav'
    wavfile.write(wavout,32000,sounds['3205']['waveform'])
    for k in sounds['3205']:
        np.testing.assert_array_equal(sounds['3205'][k],sounds['6140'][k])
    write_json(output,dict(forecast_sha256=digest(forecasts/'forecast.json'),scorer_sha256=digest(Path(__file__)),
                  source_recordings=prior_score.recording_hashes(),held_out=cases,radio=rf,radio_wav_sha256=digest(wavout),
                  historical_comparison_wav_sha256=digest(wav),both_receiver_arrays_equal=True,
                  original_music_comparison='150 text-supported and 450 historically inferred frames'))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('forecasts',type=Path);p.add_argument('new_output',type=Path)
    a=p.parse_args()
    run(a.forecasts,a.new_output)
