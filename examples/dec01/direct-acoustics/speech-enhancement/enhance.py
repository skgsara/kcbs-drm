"""Test a frozen dual-stage speech restorer on the unmodified calibrated receiver waveform."""
import argparse
from hashlib import file_digest
import json
from pathlib import Path

import numpy as np
import onnxruntime as ort
from pystoi import stoi
from scipy.io import wavfile
from scipy.signal import resample_poly

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
FIELD=ROOT/'work/dec02-spectrum'
OUT=FIELD/'speech-enhancement'
PINS=('22b91cae3855e5a0620e66a917ca6c82c58db0e842c770f58d86751c5e8d4ae3',
      'e20c92f9233fccf29cddf86970d0d0161a03aebccc26d6f4d5639c4d5ec2e639')
HOP=128
WIDTH=512
STEPS=(0,.25,.5,.75,1)


def digest(path):
    with path.open('rb') as fp:
        return file_digest(fp,'sha256').hexdigest()


def checked(path,pin):
    if digest(path)!=pin:
        raise ValueError(f'changed artifact {path}')
    return path


def read(path):
    return json.loads(path.read_bytes())


def save(path,data):
    with path.open('x') as fp:
        json.dump(data,fp,indent=2,allow_nan=False)
        fp.write('\n')


def load_models():
    opts=ort.SessionOptions()
    opts.intra_op_num_threads=1
    opts.inter_op_num_threads=1
    return [ort.InferenceSession(str(checked(OUT/'model'/f'model_{i}.onnx',pin)),opts,providers=['CPUExecutionProvider'])
            for i,pin in enumerate(PINS,1)]


def network(models,x,unity=False):
    n=len(x)
    guard=WIDTH-HOP
    stream=np.pad(x.astype('f4'),(guard,(-n)%HOP+guard))
    blocks=np.lib.stride_tricks.sliding_window_view(stream,WIDTH)[::HOP]
    result=np.zeros(len(stream),dtype='f4')
    inputs=[]
    for session in models:
        signal,state=session.get_inputs()
        initial=np.zeros([d if isinstance(d,int) else 1 for d in state.shape],dtype='f4')
        inputs.append((signal.name,state.name,initial))
    for index,block in enumerate(blocks):
        if unity:
            restored=block*.25
        else:
            freq=np.fft.rfft(block)
            a,b,s=inputs[0]
            mask,state=models[0].run(None,{a:np.abs(freq).reshape(1,1,-1).astype('f4'),b:s})
            inputs[0]=(a,b,state)
            time=np.fft.irfft(mask.ravel()*freq).astype('f4').reshape(1,1,-1)
            a,b,s=inputs[1]
            estimate,state=models[1].run(None,{a:time,b:s})
            inputs[1]=(a,b,state)
            restored=estimate.ravel()
        result[index*HOP:index*HOP+WIDTH]+=restored
    return result[guard:guard+n]


def sent(pcm):
    return np.clip(np.rint(pcm),-32768,32767).astype('<i2')


def residual(models,pcm):
    x=resample_poly(pcm.astype(float)/32768,1,2)
    enhanced=network(models,x)
    delta=resample_poly(enhanced-x,2,1)[:len(pcm)]*32768
    if delta.shape!=pcm.shape or not np.isfinite(delta).all():
        raise ValueError('invalid enhancement timebase')
    return delta


def measure(stock,y,seed):
    np.random.seed(seed)
    return float(stoi(stock,y,32000,extended=True))


def train():
    models=load_models()
    rng=np.random.default_rng(483012)
    dummy=rng.uniform(-.5,.5,32117).astype('f4')
    error=float(np.max(abs(network([],dummy,unity=True)-dummy)))
    if error>1e-6:
        raise ValueError('failed exact phase and boundary unity test')
    data=read(checked(FIELD/'spectrum-trajectory/donors/manifest.json','bc21ed4caa58eaab68f0f378ea6a8865c8eb27e7ab1994441f05a8776a802ee8'))
    rows={}
    for i,(name,row) in enumerate(data['sources'].items()):
        n=20*32000
        e=row['waveform']
        rate,pcm=wavfile.read(checked(ROOT/e['path'],e['sha256']),mmap=True)
        e=row['stock']
        ref=np.memmap(checked(ROOT/e['path'],e['sha256']),dtype='<i2',mode='r')[:n]
        if rate!=32000:
            raise ValueError('incorrect donor rate')
        pcm=pcm[:n]
        delta=residual(models,pcm)
        bins=np.fft.rfftfreq(n,1/32000)
        coeff=np.fft.rfft(rng.normal(size=n))/np.sqrt(np.maximum(bins,35))
        noise=np.fft.irfft(coeff,n=n)
        noisy=sent(ref.astype(float)+noise*(np.std(ref)/np.std(noise))*10**(-5/20))
        region=slice(4*32000,18*32000)
        call=lambda seq:measure(ref[region],seq[region],2026120200+i)
        rows[name]=dict(by_dose=[call(sent(pcm+v*delta)) for v in STEPS],clean_before=call(ref),
                        clean_after=call(sent(ref+residual(models,ref))),noisy_before=call(noisy),
                        noisy_after=call(sent(noisy+residual(models,noisy))))
    av=np.mean([r['by_dose'] for r in rows.values()],axis=0)
    save(OUT/'calibration.json',dict(protocol_sha256=digest(HERE/'protocol.md'),models=list(PINS),unity_error=error,
                                    means=av.tolist(),dose=STEPS[int(np.argmax(av))],donors=rows))


def forecast():
    models=load_models()
    fit=read(OUT/'calibration.json')
    if fit['protocol_sha256']!=digest(HERE/'protocol.md'):
        raise ValueError('different model dose registration')
    master=read(checked(FIELD/'contextual-speech/forecasts.json','06a3f8e239adf1bd96f40ae7f423b3f7ea6c6279146fda195c7521f1a0c10506'))['sources']
    result={}
    for name,record in master.items():
        source=record['source']; path=checked(ROOT/source['path'],source['sha256'])
        rate,pcm=wavfile.read(path)
        if rate!=32000 or pcm.dtype!=np.int16 or len(pcm)!=source['samples']:
            raise ValueError('malformed source waveform')
        delta=residual(models,pcm)
        rows={'source':source}
        folder=OUT/name
        folder.mkdir(exist_ok=False)
        for arm,strength in [('selected',fit['dose']),('full',1.)]:
            y=pcm.astype(float)+strength*delta
            bounded=sent(y)
            dest=folder/(arm+'.wav')
            wavfile.write(dest,rate,bounded)
            rows[arm]=dict(path=str(dest.relative_to(ROOT)),sha256=digest(dest),samples=len(pcm),
                           clipped=int(np.count_nonzero((np.rint(y)>32767)|(np.rint(y)<-32768))),
                           rms=float(np.sqrt(np.mean(bounded.astype(float)**2))))
        result[name]=rows
        print('sealed',name,flush=True)
    save(OUT/'forecast.json',dict(protocol_sha256=digest(HERE/'protocol.md'),calibration_sha256=digest(OUT/'calibration.json'),sources=result))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['calibrate','forecast'])
    args=parser.parse_args()
    if args.action=='calibrate':train()
    else:forecast()
