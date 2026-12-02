"""Measure acoustic phase consistency while fixing the receiver's supported carrier cells."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys

import numpy as np
from pystoi import stoi
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parent/'waveform-multispeaker'
sys.path.insert(0,str(PREVIOUS))
spec = spec_from_file_location('speech_phase_sources', PREVIOUS/'evaluate.py')
prior = module_from_spec(spec)
spec.loader.exec_module(prior)
data, original = prior.data, prior.original
fusion = data.published.fusion
WINDOW, HOP = fusion.spectral.WINDOW, fusion.HOP
PROTOCOL = 'dba8d773879db147d59061bf9c377c54304543e7b80bb86340762e58599fc917'
WORK = data.SPECTRUM/'pulse-anchored-phase'
ARMS = ('prior','free','anchored')


def frames(signal):
    padded = np.pad(signal, HOP//2)
    return np.lib.stride_tricks.sliding_window_view(padded, 2*HOP)[::HOP]


def initial(bands, carrier, eligible):
    rng = np.random.default_rng([20261202,0])
    result = np.empty((len(bands),HOP+1),complex)
    anchors = np.zeros(result.shape,bool)
    carrier_frames = frames(carrier)
    for start in range(0,len(bands),128):
        span = slice(start,min(start+128,len(bands)))
        magnitude = np.array([np.exp(np.interp(fusion.spectral.BIN_MEL,fusion.spectral.CENTERS,b))
                              for b in bands[span]])
        angles = rng.uniform(-np.pi,np.pi,magnitude.shape)
        angles[:,[0,-1]] = np.where(angles[:,[0,-1]] >= 0,0,np.pi)
        spectrum = magnitude*np.exp(1j*angles)
        received = np.fft.rfft(carrier_frames[span]*WINDOW)
        amp = np.abs(received)
        peak = amp.max(axis=1)
        for bins in fusion.STUDIED:
            power = np.mean(amp[:,bins]**2,axis=1)
            goal = np.mean(magnitude[:,bins]**2,axis=1)
            rows = np.flatnonzero(eligible[span] & (power>(1e-8*peak)**2) & (power>0))
            where = np.ix_(rows,bins)
            spectrum[where] = received[where]*np.sqrt(goal[rows]/power[rows])[:,None]
            anchors[span][where] = True
        result[span] = spectrum
    return result, anchors


def overlap(spectra, norm):
    n = len(spectra)
    out = np.zeros_like(norm)
    for start in range(0,n,128):
        end = min(start+128,n)
        time = np.fft.irfft(spectra[start:end])*WINDOW
        out[start*HOP:end*HOP] += time[:,:HOP].ravel()
        out[(start+1)*HOP:(end+1)*HOP] += time[:,HOP:].ravel()
    crop = slice(HOP//2,(n*HOP)+HOP//2)
    return out[crop]/norm[crop]


def refine(first, anchor, fixed, baseline, norm):
    magnitude = np.abs(first)
    current = baseline
    for _ in range(12):
        windowed = frames(current)
        coefficients = np.empty_like(first)
        for start in range(0,len(first),128):
            block = slice(start,start+128)
            f = np.fft.rfft(windowed[block]*WINDOW)
            amp = np.abs(f)
            phase = np.divide(f,amp,out=np.ones_like(f),where=amp>0)
            coefficients[block] = magnitude[block]*phase
        if fixed:
            coefficients[anchor] = first[anchor]
        current = overlap(coefficients,norm)
    return current


def seal(name):
    modes, base, carrier, eligible, source, check = prior.inputs(name,0)
    model, calibration = prior.frozen(0)
    x = original.design(data.context(base),modes,model['mean'],model['scale'],np.float32)
    bands = original.corrected(x,base,model['waveform'])[0]
    if data.raw(bands) != check['bands']:
        raise ValueError('starting spectra differ')
    first, anchor = initial(bands,carrier,eligible)
    norm = np.zeros((len(bands)+1)*HOP)
    for i in range(len(bands)):
        norm[i*HOP:(i+2)*HOP] += WINDOW**2
    baseline = overlap(first,norm)
    if data.raw(prior.to_pcm(baseline,calibration['gain'])) != check['pcm']:
        raise ValueError('starting receiver PCM differs')
    out = WORK/name
    out.mkdir(parents=True,exist_ok=True)
    arms = {}
    for arm in ARMS:
        wave = baseline if arm=='prior' else refine(first,anchor,arm=='anchored',baseline,norm)
        level = wave*calibration['gain']
        path = out/(arm+'.wav')
        with path.open('xb') as f:
            wavfile.write(f,32000,prior.to_pcm(wave,calibration['gain']))
        arms[arm] = dict(wav_sha256=data.digest(path),samples=len(wave),preclip_fraction=float(np.mean(abs(level)>32767)))
    print('sealed',name,flush=True)
    return name,dict(input=source,carrier_cells=int(anchor.sum()),total_cells=anchor.size,arms=arms)


def score(name):
    row = data.read(WORK/'sealed.json')['sources'][name]
    reference, seed, previous = prior.reference(name)
    ref = reference.astype(float)
    rms = np.sqrt(np.mean(ref**2))
    half = len(ref)//2
    arms = {}
    for arm, metadata in row['arms'].items():
        path = data.check(WORK/name/(arm+'.wav'),metadata['wav_sha256'])
        rate, pcm = wavfile.read(path)
        if rate!=32000 or pcm.shape!=ref.shape:
            raise ValueError('integer PCM sample clock differs')
        wave = pcm.astype(float)
        scores = {}
        for key, span in (('full',slice(None)),('early',slice(0,half)),('late',slice(half,None))):
            np.random.seed(seed)
            scores[key] = float(stoi(ref[span],wave[span],rate,extended=True))
        if arm=='prior' and abs(scores['full']-previous)>1e-10:
            raise ValueError('starting eSTOI differs')
        arms[arm] = dict(**scores,pcm_rms_db=float(20*np.log10(np.sqrt(np.mean(wave**2))/rms)),**metadata)
    return name,dict(stock_sha256=data.raw(reference),carrier_cells=row['carrier_cells'],arms=arms)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=('seal','score'))
    p.add_argument('--workers',type=int,default=2)
    args = p.parse_args()
    data.check(HERE/'protocol.md',PROTOCOL)
    if args.action=='score' and set(data.read(WORK/'sealed.json')['sources'])!=set(prior.subjects(0)):
        raise ValueError('incomplete forecast seal')
    with threadpool_limits(limits=1), ProcessPoolExecutor(max_workers=args.workers) as pool:
        rows = dict(pool.map(seal if args.action=='seal' else score,prior.subjects(0)))
    filename = 'sealed.json' if args.action=='seal' else 'results.json'
    data.write(WORK/filename,dict(protocol_sha256=PROTOCOL,script_sha256=data.digest(Path(__file__)),sources=rows))
