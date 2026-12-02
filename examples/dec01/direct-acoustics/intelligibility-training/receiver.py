"""Estimate speech from one file-only EF0201 IQ recording and a frozen donor model."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

from build_model import FORMAT, digest
from correction_features import feature_matrix
from model import Corrector
from score_seoul import ACOUSTICS, carrier_from_iq, fusion, read_test_projection, spectral
sys.path.insert(0,str(ACOUSTICS/'speech-generalization'))
from physical_features import DIRECT, physical_features

RATE = 32000


def waveform_spectrum(bands, modes, profile):
    """Apply the frozen 19-band correction with its original two-frame context."""
    idx = np.arange(len(bands))
    nearby = np.column_stack([bands[np.clip(idx+shift,0,len(bands)-1)] for shift in (-2,0,2)])
    x = np.zeros((len(bands),129),dtype=np.float32)
    x[:,:96] = np.clip((nearby-profile['adapter_mean'])/profile['adapter_scale'],-6,6)
    x[idx,96+(modes>>3)] = 1
    x[:,128] = 1
    output = bands.copy()
    output[:,:19] = np.clip(bands[:,:19] + np.tanh(x @ profile['adapter_waveform']),0,20)
    return output


def estimate(words, model, *, return_bands=False, spectrum_profile=None):
    known = np.broadcast_to(DIRECT,words.shape)
    with np.load(model,allow_pickle=False) as weights:
        metadata = json.loads(str(weights['metadata']))
        if metadata['format'] != FORMAT:
            raise ValueError('unexpected model archive format')
        gain = float(metadata['gain'] if spectrum_profile is None else spectrum_profile['gain'])
        if not np.isfinite(gain) or gain <= 0:
            raise ValueError('expected positive finite model gain')
        x = spectral.acoustic_features(words,known)[:,weights['band_keep']]
        ridge = np.clip(x @ weights['band_coef'].T + weights['band_intercept'],
                        weights['band_low'],weights['band_high'])
        x = feature_matrix(ridge,physical_features(words,known))
        x = np.clip((x-weights['mean'])/weights['scale'],-6,6)
        correction = Corrector(x.shape[1],seed=0)
        coefficients = weights if spectrum_profile is None else spectrum_profile
        correction.weights = [coefficients[f'intelligibility_{i}'] for i in range(4)]
        bands = correction.forward(x,ridge)[0]
        if spectrum_profile is not None:
            bands = waveform_spectrum(bands,words[:,0],spectrum_profile)
        carrier,eligible = carrier_from_iq(words,weights)
    samples = fusion.synthesize(bands,carrier,eligible,0)[0]['normalized']
    if samples.shape != (len(words)*640,) or not np.isfinite(samples).all():
        raise ValueError('invalid reconstructed waveform or sample count')
    audit = dict(gain=gain, prior_band_sha256=fusion.band_hash(ridge),
                         band_sha256=fusion.band_hash(bands), band_prefix_sha256=fusion.band_hash(bands[:-5]),
                         band_prefix_frames=max(len(bands)-5,0), carrier_sha256=fusion.causal.wave_hash(carrier),
                         eligible_carrier_frames=int(eligible.sum()))
    if return_bands:
        return samples, audit, bands
    return samples, audit


def save_audio(output, name, samples):
    path = output/(name+'.wav')
    with path.open('xb') as stream:
        wavfile.write(stream,RATE,samples)
    level = samples.astype(float)
    if samples.dtype == np.int16:
        level /= 32768.
    return dict(filename=path.name, sha256=digest(path), samples=len(samples),
                format=str(samples.dtype), rms_full_scale=float(np.sqrt(np.mean(level**2))),
                peak_full_scale=float(np.max(np.abs(level))),
                above_full_scale=int(np.count_nonzero(np.abs(level)>1.)))


def receive(iq, model, output, dream):
    iq = iq.resolve(strict=True)
    model = model.resolve(strict=True)
    output.mkdir(parents=True,exist_ok=False)
    native = output/'native'
    command = [sys.executable,'-B',ACOUSTICS/'vowel-rf/receive.py',iq,native]
    if dream is not None:
        command.extend(['--dream',dream.resolve(strict=True)])
    subprocess.run(command,check=True)
    ticks,words = read_test_projection(native)
    projection = native/'direct-slots.npz'
    with np.load(projection,allow_pickle=False) as slots:
        used = np.searchsorted(slots['ticks'],ticks)
        if not slots['packet_ok'][used].all():
            raise ValueError('one or more programme ticks has an unavailable radio packet')
    raw,audit = estimate(words,model)
    calibrated = raw*audit['gain']
    rounded = np.rint(calibrated)
    integer = np.clip(rounded,-32767,32767).astype('<i2')
    waves = dict(uncalibrated=save_audio(output,'uncalibrated',(raw/32768.).astype('<f4')),
                 calibrated=save_audio(output,'calibrated',(calibrated/32768.).astype('<f4')),
                 estimated=save_audio(output,'estimated',integer))
    result = dict(format=FORMAT, service_id='EF0201', input_iq_sha256=digest(iq),
                  model_sha256=digest(model), projection_sha256=digest(projection),
                  native_report_sha256=digest(native/'report.json'),
                  direct_octets_sha256=sha256(np.ascontiguousarray(words[:,DIRECT]).tobytes()).hexdigest(),
                  first_tick=int(ticks[0]), last_tick=int(ticks[-1]), native_ticks=len(ticks),
                  frame_count=len(words), received_octets=len(words)*22, audio_rate_hz=RATE, pcm_samples=len(raw),
                  timing='Samples [640*i, 640*(i+1)) correspond to word i = 20*(native_tick-first_tick)+slot.',
                  rounded_samples_saturated=int(np.sum(np.abs(rounded)>32767)),
                  integer_samples_at_rail=int(np.sum(np.abs(integer.astype(np.int32))==32767)),
                  waveforms=waves, **audit)
    with (output/'report.json').open('x') as target:
        json.dump(result,target,indent=2,allow_nan=False)
        target.write('\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('iq',type=Path)
    parser.add_argument('output',type=Path,help='fresh receiver directory')
    parser.add_argument('--model',type=Path,required=True,help='frozen NPZ produced by build_model.py')
    parser.add_argument('--dream',type=Path,help='finite-input Dream executable')
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        receive(args.iq,args.model,args.output,args.dream)
