"""Make native-word-clock descriptors for the speaker-disjoint Seoul contrast study."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from scipy.fft import dct, rfft
from scipy.signal.windows import hann
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

import sources

SOURCES_PIN = 'daced22cf3095798b4baca996d0d5158d88cfd3215a86e7988a63a497788ca0f'
PHYSICAL_PIN = '384998a60a09fbbc9f202d55fb527c14c10b626664428c027185c7efaba7b1c0'
FIELD_DIR = sources.AC/'speech-generalization'
sources.checked(FIELD_DIR/'physical_features.py',PHYSICAL_PIN)
sys.path.insert(0,str(FIELD_DIR))
from physical_features import physical_features

RATE=32000
HOP=640
WIDTH=1280
FFT_SIZE=2048
FILTERS=40

def register(path, record):
    return sources.checked(path/record['path'], record['sha256'])

def mel_bank():
    mel = lambda f: 2595*np.log10(1+f/700)
    hz = lambda t: 700*(10**(t/2595)-1)
    edges=hz(np.linspace(mel(80),mel(8000),FILTERS+2))
    bins=np.fft.rfftfreq(FFT_SIZE,1/RATE)
    left,mid,right=edges[:-2],edges[1:-1],edges[2:]
    bank=np.clip(np.minimum((bins[:,None]-left)/(mid-left),(right-bins[:,None])/(right-mid)),0,1)
    return edges,bank

def signed_pcm(row, n):
    path=register(sources.ROOT,row)
    if path.suffix=='.pcm':
        data=np.fromfile(path,dtype='<i2',count=n*HOP)
    else:
        rate,full=wavfile.read(path,mmap=True)
        if rate!=RATE:
            raise ValueError('Unexpected signed WAV rate')
        data=full[:n*HOP]
    if data.shape!=(n*HOP,) or data.dtype!=np.int16:
        raise ValueError('Wrong signed mono clock or encoding')
    return data

def cepstra(pcm,bank):
    if pcm.dtype!=np.int16 or not len(pcm) or len(pcm)%HOP:
        raise ValueError('Expected signed 32 kHz mono spanning entire native words')
    y=np.pad(np.asarray(pcm,float)/32768,(320,320),mode='reflect')
    chunks=np.lib.stride_tricks.sliding_window_view(y,WIDTH)[::HOP]
    window=hann(WIDTH,sym=False)
    result=np.empty((len(pcm)//HOP,19),dtype='f4')
    if len(chunks)!=len(result):
        raise ValueError('Word and analysis clocks differ')
    for i in range(0,len(result),256):
        X=rfft(chunks[i:i+256]*window,n=FFT_SIZE,axis=1)
        power=X.real**2+X.imag**2
        bands=np.log(np.maximum(power@bank,1e-10))
        result[i:i+256]=dct(bands,type=2,axis=1,norm='ortho')[:,1:20]
    return result

def selfcheck(bank):
    rng=np.random.default_rng(20261203)
    x=rng.integers(-32768,32768,size=7*HOP,dtype=np.int16)
    exact=cepstra(x,bank)
    # Reconstruct the reflected sample coordinates directly without creating a padded signal.
    direct=[]
    for t in range(7):
        indices=320+640*t+np.arange(-640,640)
        folded=indices%(2*len(x)-2)
        indices=np.where(folded<len(x),folded,2*len(x)-2-folded)
        y=x[indices].astype(float)*(0.5-0.5*np.cos(np.arange(WIDTH)*2*np.pi/WIDTH))/32768
        power=np.abs(np.fft.rfft(y,n=FFT_SIZE))**2
        logfold=np.log(np.maximum([np.dot(power,w) for w in bank.T],1e-10))
        cosine=np.cos(np.pi*np.outer(np.arange(1,20),np.arange(40)+.5)/40)*np.sqrt(2/40)
        direct.append(cosine@logfold)
    delta=float(np.max(np.abs(exact-direct)))
    if delta>2e-6 or np.max(np.abs(cepstra(np.zeros_like(x),bank)))>1e-6:
        raise ValueError('Failed independent half-hop clock or digital-zero check')
    return delta

def extract(name,row,training,bank,out):
    n=6000 if training else 3000
    obs = 'words' if training else 'projection'
    path=register(sources.ROOT,row[obs])
    if training:
        seq=np.load(path,allow_pickle=False,mmap_mode='r')[:n]
        mask=np.broadcast_to(sources.MASK,seq.shape)
    else:
        with np.load(path,allow_pickle=False) as z:
            seq,mask=z['words'],z['observed']
    if seq.shape!=(n,33) or seq.dtype!=np.uint8 or np.any(seq[:,~sources.MASK]):
        raise ValueError('Changed direct sequence')
    np.testing.assert_array_equal(mask,np.broadcast_to(sources.MASK,seq.shape))
    arrays={'mode':seq[:,0].astype('f4'),'physical':physical_features(seq,mask)}
    if arrays['physical'].shape!=(n,315) or arrays['physical'].dtype!=np.float32:
        raise ValueError('Changed physical feature dimensions')
    pins={obs:row[obs]['sha256']}
    zero={}
    arrays_sha={}
    for key in ('stock','released') if training else ('stock','released','protected'):
        pcm=signed_pcm(row[key],n)
        arrays[key]=cepstra(pcm,bank)
        zero[key]=~np.any(pcm.reshape(n,HOP),axis=1)
        pins[key]=row[key]['sha256']
        arrays_sha[key]=sha256(pcm.astype('<i2',copy=False).tobytes()).hexdigest()
    if not training and np.any(zero['released'] & ~zero['protected']):
        raise ValueError('Received silent word changed in protected treatment')
    filename=out/(name+'.npz')
    for arr in arrays.values():
        if arr.dtype!=np.float32 or arr.shape[0]!=n or not np.isfinite(arr).all():
            raise ValueError('Invalid feature array')
    np.savez_compressed(filename,**arrays)
    return dict(frames=n, record=row['recording'], analysis_clock_seconds=[0,n/50],
        input_file_sha256=pins, signed_pcm_excerpt_sha256=arrays_sha,
        digital_zero_native_words={key:int(m.sum()) for key,m in zero.items()},
        zero_word_mask_sha256={key:sha256(m.tobytes()).hexdigest() for key,m in zero.items()},
        original_silent_words_preserved=True if not training else None,
        file=str(filename.relative_to(sources.ROOT)),sha256=sources.digest(filename),
        array_sha256={k:sha256(np.ascontiguousarray(v).tobytes()).hexdigest() for k,v in arrays.items()})

def run(out):
    registry=sources.read(sources.HERE/'sources.json', SOURCES_PIN)
    out=out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    edges,bank=mel_bank()
    delta=selfcheck(bank)
    result=dict(source_manifest_sha256=SOURCES_PIN, feature_code_sha256=sources.digest(Path(__file__)), physical_code_sha256=PHYSICAL_PIN,
        audio_hz=RATE, native_step_samples=HOP, first_center_sample=320, centered_window_samples=WIDTH, fft_length=FFT_SIZE,
        periodic_hann=True, endpoint_padding='reflect without duplicated endpoint, at each selected clip boundary',
        mel_breakpoints_hz=edges.tolist(), mel_shape='linear in Hz, continuous peak one', power_floor=1e-10,
        coefficients=list(range(1,20)),sample_scale=1/32768, synthetic_max_abs_error=delta,training={},held_out={})
    for label in ('training','held_out'):
        for name,row in registry[label].items():
            result[label][name]=extract(name,row,label=='training',bank,out)
    with (out/'manifest.json').open('x') as f:
        json.dump(result,f,indent=2,allow_nan=False)
        f.write('\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,default=sources.WORK/'features')
    a=p.parse_args()
    with threadpool_limits(1):
        run(a.output)
