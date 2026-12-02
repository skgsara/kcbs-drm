"""Test whether directly driven pitch and pulses improve a frozen speech-spectrum synthesis."""
import argparse
import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from scipy.signal import lfilter, resample_poly
from threadpoolctl import threadpool_limits

from predict import ACOUSTICS, ALIGN, CACHE, HERE, ROOT, alignment, band_hash, spectral

spec = importlib.util.spec_from_file_location('fusion_trajectory_waveform',HERE.parent/'waveform/score.py')
trajectory = importlib.util.module_from_spec(spec)
spec.loader.exec_module(trajectory)
causal = trajectory.parent
PROTOCOL = '559b36941e4c2d14e35207144df49bb623d68b7fd13b157276d591003d0e83ad'
HOP = spectral.HOP
BIN_HZ = np.fft.rfftfreq(spectral.WIDTH, 1 / spectral.RATE)
STUDIED = [np.flatnonzero((spectral.BAND_ID == b) & (BIN_HZ > 0)) for b in range(spectral.BANDS)
           if BIN_HZ[spectral.BAND_ID == b].max() <= 6000]
TRACES = ROOT/'work/dec01-iq/speech-endpoint-control'


def synthesize(bands, carrier, eligible, ordinal):
    """Set carrier phase or normalized complex shape inside each fully covered band."""
    frames = np.lib.stride_tricks.sliding_window_view(np.pad(carrier,(HOP//2,HOP//2)),2*HOP)[::HOP]
    if len(frames)!=len(bands) or eligible.shape!=(len(frames),):
        raise ValueError('carrier and spectral time grids differ')
    phase_rng = np.random.Generator(np.random.PCG64([20261202,ordinal]))
    merged = {name:np.zeros(len(carrier)+HOP) for name in ('noise','phase','normalized','reference_phase_all')}
    norm = np.zeros(len(carrier)+HOP)
    checked = 0
    substituted = 0
    worst_error = 0.
    for start in range(0,len(bands),128):
        stop = min(start+128,len(bands))
        spectral_magnitude = np.array([np.exp(np.interp(spectral.BIN_MEL,spectral.CENTERS,row))
                                       for row in bands[start:stop]])
        angles = phase_rng.uniform(-np.pi,np.pi,spectral_magnitude.shape)
        angles[:,[0,-1]] = np.where(angles[:,[0,-1]] >= 0,0,np.pi)
        noise = spectral_magnitude*np.exp(1j*angles)
        spectrum = np.fft.rfft(frames[start:stop]*spectral.WINDOW)
        amp = np.abs(spectrum)
        peak = amp.max(axis=1)
        phased,normalized = noise.copy(),noise.copy()
        for bins in STUDIED:
            signal = spectrum[:,bins]
            power = np.mean(amp[:,bins]**2,axis=1)
            target_power = np.mean(spectral_magnitude[:,bins]**2,axis=1)
            rows = np.flatnonzero(eligible[start:stop] & (power > (1e-8*peak)**2) & (power>0))
            if not len(rows):
                continue
            where = np.ix_(rows,bins)
            normalized[where] = signal[rows]*np.sqrt(target_power[rows]/power[rows])[:,None]
            phasor = np.exp(1j*np.angle(signal[rows]))
            phased[where] = np.where(amp[where]>0,spectral_magnitude[where]*phasor,noise[where])
            measured_power = np.mean(np.abs(normalized[where])**2,axis=1)
            worst_error = max(worst_error,float(np.max(abs(measured_power-target_power[rows])/target_power[rows])))
            substituted += len(rows)*len(bins)
            checked += len(rows)
        outputs = dict(noise=noise,phase=phased,normalized=normalized,reference_phase_all=spectral_magnitude*np.exp(1j*np.angle(spectrum)))
        for name,complex_frames in outputs.items():
            waveform_frames = np.fft.irfft(complex_frames,axis=1)*spectral.WINDOW
            merged[name][start*HOP:stop*HOP] += waveform_frames[:,:HOP].ravel()
            merged[name][(start+1)*HOP:(stop+1)*HOP] += waveform_frames[:,HOP:].ravel()
        for i in range(start,stop):
            norm[i*HOP:(i+2)*HOP] += spectral.WINDOW**2
    crop = slice(HOP//2,HOP//2+len(carrier))
    if worst_error > 1e-12:
        raise ValueError('band power changed during carrier normalization')
    return {k:v[crop]/norm[crop] for k,v in merged.items()}, dict(checked_band_rows=checked,
            substituted_fft_bins=substituted,maximum_relative_band_power_error=worst_error)


def run(out,band_folder):
    if causal.file_hash(HERE/'protocol.md')!=PROTOCOL:
        raise ValueError('different fusion protocol')
    refs=json.loads((ACOUSTICS/'speech-endpoint-control/receipt.json').read_bytes())['folds']
    previous=json.loads((ACOUSTICS/'pulse-lpc-waveform/voiced/result.json').read_bytes())['folds']
    known=json.loads((HERE.parent/'waveform/result.json').read_bytes())['folds']
    bands_ref=json.loads((ALIGN/'receipt.json').read_bytes())['folds']
    with TemporaryDirectory() as tmp:
        native_render=causal.native_render(Path(tmp))
        sources=[causal.prepare(f,i,CACHE,TRACES) for i,f in enumerate(refs)]
        results=[]
        for i,s in enumerate(sources):
            words=causal.direct_words(CACHE/s.name/'speech.192')
            preds=np.load(band_folder/(s.name+'.npy'),allow_pickle=False)
            if band_hash(preds)!=bands_ref[i]['predicted_spectra_sha256']:
                raise ValueError('band matrix differs from registered fit')
            eligible=np.zeros(len(words),bool)
            eligible[s.slots]=True
            filt=np.zeros((len(words),4,17))
            filt[...,0]=1.
            filt[s.slots]=causal.predict([d for d in sources if d is not s],s.features)
            exc,_=trajectory.drive(words,i,previous[i])
            carrier={k:resample_poly(lfilter([1.],[1.,-.68],native_render(x,filt)),5,2) for k,x in exc.items()}
            for k,c in carrier.items():
                if causal.wave_hash(c)!=known[i]['arms']['predicted'][k]['wave_sha256']:
                    raise ValueError('trajectory carrier mismatch: '+k)
            carrier['oracle']=s.pcm.astype(float)
            voiced=(s.mode & 0xfc)==0x58
            centers=np.flatnonzero(voiced[:-2] & voiced[1:-1] & voiced[2:])+1
            correlations,peaks,active=trajectory.voiced.autocorrelation(s.pcm,centers)
            strength=correlations[np.arange(len(centers)),peaks]
            scoreable=active & (strength>=.6)
            centers,peaks,strength=centers[scoreable],peaks[scoreable],strength[scoreable]
            if len(centers)!=known[i]['coverage']['periodic_reference_windows']:
                raise ValueError('periodicity control changed')
            controls=bands_ref[i]['phase_controls_estoi']
            arms,energy,carrier_hashes={},{},{}
            def metrics(wave):
                if wave.shape!=s.pcm.shape or not np.isfinite(wave).all():
                    raise ValueError('invalid synthesized waveform')
                np.random.seed(20261206+i)
                return dict(estoi=float(causal.stoi(s.pcm.astype(float),wave,32000,extended=True)),
                            wave_sha256=causal.wave_hash(wave),**trajectory.voiced.pitch_metrics(wave,centers,strength,peaks))
            for key,c in carrier.items():
                rendered,energy[key]=synthesize(preds,c,eligible,i)
                carrier_hashes[key]=causal.wave_hash(c)
                if key=='midpoint':
                    arms['noise']=metrics(rendered['noise'])
                    if (abs(arms['noise']['estoi']-controls['predicted_bands_noise_phase'])>1e-8 or
                        arms['noise']['wave_sha256']!=causal.wave_hash(spectral.synthesize(preds,i))):
                        raise ValueError('frozen noise-phase reference differs')
                if key=='oracle':
                    arms['oracle_all_phase']=metrics(rendered['reference_phase_all'])
                    if abs(arms['oracle_all_phase']['estoi']-controls['predicted_bands_reference_phase'])>1e-8:
                        raise ValueError('all-frame reference phase control changed')
                for method in ('phase','normalized'):
                    arms[key+'_'+method]=metrics(rendered[method])
            results.append(dict(source=s.name,**s.hashes,feature_frames=len(words),eligible_frames=len(s.slots),
                        predicted_band_sha256=band_hash(preds),carrier_sha256=carrier_hashes,band_energy=energy,arms=arms))
            print(s.name,{k:round(v['estoi'],5) for k,v in arms.items()},flush=True)
    scores={k:np.array([r['arms'][k]['estoi'] for r in results]) for k in results[0]['arms']}
    gains={k:scores['ordered_normalized']-scores[k] for k in ('noise','midpoint_normalized','shuffled_normalized')}
    meaningful=all(np.all(v>0) and np.median(v)>=.02 for v in gains.values())
    med={k:float(np.median(v)) for k,v in scores.items()}
    deps=[HERE/'predict.py',HERE/'score.py',HERE/'protocol.md',ALIGN/'receipt.json',ALIGN/'evaluate.py',
          HERE.parent/'waveform/result.json',HERE.parent/'waveform/score.py',ACOUSTICS/'speech-generalization/receipt.json',
          ACOUSTICS/'speech-generalization/compare.py',ACOUSTICS/'synthesis/score.py']
    record=dict(folds=results,highest_substituted_frequency_hz=float(BIN_HZ[STUDIED[-1][-1]]),
                median_estoi=med,median_paired_primary_estoi_gain={k:float(np.median(v)) for k,v in gains.items()},
                material=bool(meaningful),demonstration=bool(meaningful and med['ordered_normalized']>=.60 and scores['ordered_normalized'][0]>=.60),
                sha256={str(f.relative_to(ROOT)):causal.file_hash(f) for f in deps})
    with out.open('x') as f:
        json.dump(record,f,indent=2,allow_nan=False)
        f.write('\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    p.add_argument('bands',type=Path)
    a=p.parse_args()
    with threadpool_limits(limits=1):
        run(a.output,a.bands)
