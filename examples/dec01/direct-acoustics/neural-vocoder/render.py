"""Reconstruct the packaged receiver waveform from its 24 kHz mel spectrum with frozen Vocos."""
import argparse
from hashlib import file_digest
import json
from pathlib import Path

import numpy as np
import onnxruntime as ort
from scipy import fft
from scipy.io import wavfile
from scipy.signal import resample_poly
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
WORK = ROOT/'work/dec02-spectrum/neural-vocoder'
FIELD = WORK.parent
PROTOCOL = 'f407ebc3f8e12dde3564a99d723e0569b1a67eeed6213b5c94b8cde1d760854b'
MODEL_SHA = 'a84c58728a769e8a98eeca75bb89102987db0028e5e3d44b45af2ae3ef0104e2'
N, HOP = 1024, 256
WINDOW = np.hanning(N+1)[:-1]


def digest(path):
    with path.open('rb') as file:
        return file_digest(file,'sha256').hexdigest()


def checked(path, expected):
    if digest(path)!=expected:
        raise ValueError(f'different artifact: {path}')
    return path


def read(path):
    return json.loads(path.read_bytes())


def write(path, value):
    with path.open('x') as output:
        json.dump(value,output,indent=2,allow_nan=False)
        output.write('\n')


def transform(audio):
    padded = np.pad(audio,(0,(-len(audio))%HOP))
    framed = np.pad(padded,(N//2,N//2),mode='reflect')
    frames = np.lib.stride_tricks.sliding_window_view(framed,N)[::HOP]
    return fft.rfft(frames*WINDOW)


def inverse(spectrum, length):
    frames = fft.irfft(spectrum,n=N,axis=1)*WINDOW
    output = np.zeros((len(frames)-1)*HOP+N)
    norm = np.zeros_like(output)
    for i in range(0,N,HOP):
        # Sum a whole hop of each frame at once, retaining the waveform origin.
        segment = slice(i,i+len(frames)*HOP)
        output[segment] += frames[:,i:i+HOP].reshape(-1)
        norm[segment].reshape(-1,HOP)[:] += WINDOW[i:i+HOP]**2
    owned = slice(N//2,N//2+length)
    return output[owned]/norm[owned]


def filterbank():
    mel = np.linspace(0,2595*np.log10(1+12000/700),102,dtype=np.float32)
    vertices = 700*(10**(mel/2595)-1)
    hz = np.linspace(0,12000,513,dtype=np.float32)[:,None]
    rising = (hz-vertices[:-2])/(vertices[1:-1]-vertices[:-2])
    falling = (vertices[2:]-hz)/(vertices[2:]-vertices[1:-1])
    return np.maximum(0,np.minimum(rising,falling))


def predict(session,features,block):
    result = np.empty((len(features),N//2+1),np.complex64)
    for start in range(0,len(features),block):
        stop = min(len(features),start+block)
        lo,hi = max(0,start-48),min(len(features),stop+48)
        tensor = np.ascontiguousarray(features[lo:hi].T[None],dtype=np.float32)
        mag,x,y = session.run(['mag','x','y'],{'mels':tensor})
        if mag.shape!=(1,N//2+1,hi-lo) or x.shape!=mag.shape or y.shape!=mag.shape:
            raise ValueError('unexpected vocoder spectrum')
        spectrum = (mag*(x+1j*y))[0].T
        result[start:stop] = spectrum[start-lo:stop-lo]
    return result


def synthesize(signal,session,block=512):
    spectrum = transform(signal)
    mel = np.log(np.maximum(np.abs(spectrum).astype(np.float32)@filterbank(),1e-7))
    return inverse(predict(session,mel,block),len(signal))


def engine():
    config = ort.SessionOptions()
    config.intra_op_num_threads = 1
    config.inter_op_num_threads = 1
    return ort.InferenceSession(str(checked(WORK/'vocos.onnx',MODEL_SHA)),config,providers=['CPUExecutionProvider'])


def selfcheck(session):
    t = np.arange(24_000*7+131)/24_000
    source = .14*np.sin(2*np.pi*(125*t+21*t*t))+.03*np.random.default_rng(1202).normal(size=len(t))
    error = float(np.max(abs(inverse(transform(source),len(t))-source)))
    whole = synthesize(source,session,10000)
    chunk = synthesize(source,session,512)
    peak = float(np.max(np.abs(whole-chunk)))
    if error>1e-12 or peak>1e-4 or not np.isfinite(chunk).all():
        raise ValueError(f'failed signed self-check: {error}, {peak}')
    return dict(stft_identity_max_error=error,block_vs_full_max_error=peak,block_vs_full_rms=float(np.sqrt(np.mean((whole-chunk)**2))))


def render_source(name,path,pin,session):
    rate,pcm = wavfile.read(checked(path,pin))
    if rate!=32000 or pcm.ndim!=1 or pcm.dtype!=np.int16:
        raise ValueError('expected the original signed 32 kHz receiver output')
    source = pcm.astype(float)/32768
    audio = resample_poly(source,3,4)
    if len(pcm)*3!=len(audio)*4:
        raise ValueError('duration must fall on both sample grids')
    result = {'source':dict(path=str(path.relative_to(ROOT)),sha256=pin,samples=len(pcm))}
    folder = WORK/name
    folder.mkdir(exist_ok=False)
    for arm,track in [('src',audio),('vocos',synthesize(audio,session))]:
        up = resample_poly(track,4,3)
        if up.shape!=source.shape or not np.isfinite(up).all():
            raise ValueError('wrong output clock or nonfinite sample')
        rounded = np.rint(up*32768)
        delivered = np.clip(rounded,-32768,32767).astype('<i2')
        file = folder/(arm+'.wav')
        wavfile.write(file,32000,delivered)
        result[arm] = dict(path=str(file.relative_to(ROOT)),sha256=digest(file),samples=len(pcm),
                           saturated_samples=int(np.sum((rounded>32767)|(rounded< -32768))),
                           rail_samples=int(np.sum((delivered==32767)|(delivered== -32768))),
                           rms=float(np.sqrt(np.mean(delivered.astype(float)**2))))
    print('sealed',name,flush=True)
    return dict(rate=32000,files=result)


def freeze():
    session = engine()
    checks = selfcheck(session)
    kss = read(HERE.parent/'kss-readback/rf.json')
    radio = read(ROOT/'examples/receiver-control/estimated-speech/waveform-scores.json')
    fresh = read(HERE.parent/'waveform-speech-objective/level-calibration/fresh-eight.json')
    paths = {'kss':(FIELD/'kss-readback-labelled'/kss['files']['waveform']['path'],kss['files']['waveform']['sha256']),
             'nov28':(FIELD/'simulcast-validation/receiver-waveform/estimated-speech/estimate-001.wav',radio['wav_sha256'])}
    for r in fresh['sources']:
        name = r['source']
        path = FIELD/'waveform-speech-objective/level-calibration/fresh-eight'/name/'waveform.wav'
        paths[name] = path,r['arms']['waveform']['wav_sha256']
    rows = {n:render_source(n,*args,session) for n,args in paths.items()}
    write(WORK/'sealed.json',dict(protocol_sha256=PROTOCOL,onnx_sha256=MODEL_SHA,runtime_version=ort.__version__,
                                  renderer_sha256=digest(Path(__file__)),tests=checks,sources=rows))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=('forecast','stock'))
    args = parser.parse_args()
    checked(HERE/'protocol.md',PROTOCOL)
    with threadpool_limits(limits=1):
        if args.stage=='forecast':
            freeze()
        else:
            check = read(WORK/'sealed.json')
            if check['protocol_sha256']!=PROTOCOL:
                raise ValueError('wrong forecast seal')
            r = read(HERE.parent/'kss-readback/rf.json')['files']['stock']
            row = render_source('stock',FIELD/'kss-readback-labelled'/r['path'],r['sha256'],engine())
            write(WORK/'stock.json',row)
