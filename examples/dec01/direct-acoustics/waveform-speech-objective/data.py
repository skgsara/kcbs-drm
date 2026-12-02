"""Build guarded, chronological, known-source training intervals with frozen receiver models."""
import argparse
from hashlib import file_digest, sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
from scipy.linalg import solve
from threadpoolctl import threadpool_limits

from carrier import HOP, HERE, published
import score_seoul as seoul

ROOT = HERE.parents[3]
ACOUSTICS = HERE.parent
SPECTRUM = ROOT / "work/dec02-spectrum"
WORK = SPECTRUM / "waveform-speech-objective"
BASE = SPECTRUM / "low-band-categorical/donors"
START, END, CACHED_START = 7800, 10200, 3000
DONORS = ('s01','s06','s07','s12','s16','s17','s21','s22','s26','s31','s32','s37')
PROTOCOL = 'c9fef1de332c894f0967b99835179e93968acf0d84518bab42ecb338b6f3a035'
causal = published.causal


def digest(path):
    with Path(path).open('rb') as f:
        return file_digest(f,'sha256').hexdigest()


def check(path, expected):
    if digest(path)!=expected:
        raise ValueError(f'checksum mismatch for {path}')
    return path


def read(path):
    return json.loads(path.read_bytes())


def raw(a):
    return sha256(np.ascontiguousarray(a).tobytes()).hexdigest()


def store(path, **values):
    path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_suffix('.tmp')
    with temp.open('wb') as f:
        np.savez(f,**values)
    temp.replace(path)


def write(path, values):
    with path.open('x') as f:
        json.dump(values,f,indent=2,allow_nan=False)
        f.write('\n')


def context(bands):
    rows=np.arange(len(bands))
    return np.concatenate([bands[np.clip(rows+d,0,len(bands)-1)] for d in (-2,0,2)],axis=1)


def donor_registry():
    check(HERE/'protocol.md',PROTOCOL)
    return read(check(BASE/'manifest.json','16ab30092b2a51885ef4d94a176cc4ad9ae8d51f8fddecc522c922474c453c60'))


def carrier_weights(fold, registry):
    if fold==0:
        path=check(SPECTRUM/'partial-speech-rf/model.npz','872ea667c3fc14732eb518b9d2bb819880ccebac212450931e18a97d9fd20c30')
        with np.load(path,allow_pickle=False) as z:
            return {k:z[k] for k in z.files if k.startswith('lpc_')}
    donor_data=read(ACOUSTICS/'voiced-pitch/trajectory/waveform/result.json')['folds']
    pins={r['recording']:r for r in donor_data}
    xs,ys=[],[]
    for f in registry['folds']:
        if f['fold']==fold:
            continue
        name=f['target']
        p=pins[name]
        stream=check(ROOT/'work/dec01-iq/issue4-acelp/run1'/name/'speech.192',p['stream_sha256'])
        trace=check(ROOT/'work/dec01-iq/speech-endpoint-control'/name/'filters.bin',p['trace_sha256'])
        words=causal.direct_words(stream)
        idx=np.flatnonzero(np.isin(words[:,0]&0xfc,(0x50,0x98,0x58)))
        rows=np.fromfile(trace,causal.TRACE)
        rows=rows[np.isin(rows['slot'],idx)]
        np.testing.assert_array_equal(rows['slot'],idx)
        xs.append(causal.training_features(words)[idx])
        ys.append(np.arctanh(causal.step_down(rows['filter'][:,2:])).reshape(len(idx),64))
    x=np.concatenate(xs).astype(float)
    y=np.concatenate(ys)
    mean,scale=x.mean(axis=0),np.maximum(x.std(axis=0),.05)
    x=np.clip((x-mean)/scale,-8,8)
    center=x.mean(axis=0)
    x-=center
    gram=x.T@x
    gram.flat[::len(gram)+1]+=500
    coeff=solve(gram,x.T@(y-y.mean(axis=0)),assume_a='pos')
    return dict(lpc_mean=mean,lpc_scale=scale,lpc_center=center,lpc_coeff=coeff,
                lpc_intercept=y.mean(axis=0),lpc_low=y.min(axis=0),lpc_high=y.max(axis=0))


def prepare(fold, work):
    registry=donor_registry()
    if list(registry['sources'])!=list(DONORS) or registry['crop_frames_half_open']!=[3000,11000]:
        raise ValueError('unexpected donor registry')
    weights=carrier_weights(fold,registry)
    decoder=check(ROOT/'work/evs_gcc_independent/EVS_dec','e07384175dad995379fb738a79e949cd2d25b002f65ad0fa6bda6b8f7a1f0184')
    guarded=slice(START-CACHED_START-1,END-CACHED_START+1)
    center=slice(START-CACHED_START,END-CACHED_START)
    target=work/'donors'/f'fold-{fold}'
    rows={}
    for name,pin in registry['sources'].items():
        stream=check(ROOT/'work/dec01-iq/seoul-speech/prepared'/name/'speech.192',pin['stream_sha256'])
        words=causal.direct_words(stream)
        if words.shape!=(12000,33) or words[:,~causal.VISIBLE].any():
            raise ValueError('expected 240 s of direct masked donor words')
        with TemporaryDirectory() as tmp:
            stock=Path(tmp)/'stock.pcm'
            subprocess.run([decoder,'-q','32',stream,stock],check=True,capture_output=True)
            pcm=np.memmap(check(stock,pin['stock_pcm_sha256']),dtype='<i2',mode='r')
            if len(pcm)!=len(words)*HOP:
                raise ValueError('stock decoding timeline differs')
            local_stock=pcm[START*HOP:END*HOP].copy()
            labels=published.fusion.spectral.spectral_labels(pcm[(START-1)*HOP:(END+1)*HOP])[1:-1,:19]
        with np.load(check(BASE/pin['file'],pin['sha256']),allow_pickle=False) as z:
            np.testing.assert_array_equal(labels,z['mel'][center,:19])
            np.testing.assert_array_equal(words[START-1:END+1],z['words'][guarded])
        entry=registry['folds'][fold]['outputs'][name]
        baseline=np.load(check(BASE/entry['file'],entry['sha256']),allow_pickle=False)
        carrier,eligible=seoul.carrier_from_iq(words,weights)
        dest=target/(name+'.npz')
        store(dest,baseline=baseline[guarded],continuous=context(baseline)[guarded],modes=words[START-1:END+1,0],
              truth=labels,stock=local_stock,carrier=carrier[(START-1)*HOP-HOP//2:(END+1)*HOP+HOP//2],
              eligible=eligible[START-1:END+1])
        rows[name]=dict(file_sha256=digest(dest),full_carrier_sha256=causal.wave_hash(carrier),
                        stock_pcm_sha256=pin['stock_pcm_sha256'],stream_sha256=pin['stream_sha256'],
                        complete_duration_candidate_bands_archive_sha256=entry['sha256'],
                        center_pcm_sha256=raw(local_stock),low_mel_sha256=raw(labels))
        print(f'fold {fold} {name}: 2400 donor rows prepared',flush=True)
    write(target/'manifest.json',dict(protocol_sha256=PROTOCOL,fold=fold,donors=rows,center_frames=[START,END],
              lpc_weights_sha256={k:raw(v) for k,v in weights.items()},full_carrier_donors=[
                  f['target'] for f in registry['folds'] if f['fold']!=fold]))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('fold',type=int,choices=range(4))
    p.add_argument('--work',type=Path,default=WORK)
    args=p.parse_args()
    with threadpool_limits(limits=1):
        prepare(args.fold,args.work)
