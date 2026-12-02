"""Render unavailable stock-mel controls on two authored Korean transmissions."""
import argparse
from collections import Counter
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import numpy as np
from scipy import fft
from scipy.io import wavfile
from scipy.signal import resample_poly
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
ACOUSTICS = HERE.parents[1]
ROOT = ACOUSTICS.parents[2]
FIELD = ROOT/'work/dec02-spectrum'
WORK = FIELD/'vocoder-spectrum/information'
PROTO = '59d263c92cbe1f6b8d97c38cb67ebcf582357bda4aebb93263639bfb03357665'
PREPROCESS = 'dfe28c073beb058fe8bbd544afb275f90b6eec0bb4d68ea5fe11df9c9be5c544'
KSS = '288547af2ec4ce8b2689a83cca59fd742bd9a76676802c831bf95d9db313527d'
FLEURS = '4f22ca97c7f4c2ab8d85587b61bffd30acfe362aa8632feccdfe24b72afc3e59'
COHORTS = {'kss':(FIELD/'kss-readback-labelled',KSS,'programme-slots.npz',0),
           'fleurs':(FIELD/'korean-readback/bandwidth-control',FLEURS,'a/programme-slots.npz',1)}
PARTS = ('coarse12','fine12','coarse24','fine24','low','mid','high')
ARMS = ('predicted','full','full_shuffle','phase_only','stock_vocos',
        *(a for part in PARTS for a in (part,part+'_shuffle')),'coarse24_stockphase','fine24_stockphase')


def vocoder():
    path = ACOUSTICS/'neural-vocoder/render.py'
    if sha256(path.read_bytes()).hexdigest()!=PREPROCESS:
        raise ValueError('the pinned Vocos transform has changed')
    spec = spec_from_file_location('frozen_oracle_vocos',path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


v = vocoder()


def mel_from_wave(path,sha,n):
    rate,pcm = wavfile.read(v.checked(path,sha))
    if pcm.dtype!=np.int16 or pcm.shape!=(n,) or rate!=32000:
        raise ValueError('wrong signed source clock')
    x = resample_poly(pcm.astype(float)/32768,3,4)
    stft = v.transform(x)
    return np.log(np.maximum(np.abs(stft).astype(np.float32)@v.filterbank(),1e-7))


def project_modes(path,sha,n,hops):
    with np.load(v.checked(path,sha),allow_pickle=False) as z:
        ticks = z['ticks']
        words = z['direct_octets']
        mask = z['direct_octet_mask']
    np.testing.assert_array_equal(ticks,ticks[0]+np.arange(n//20))
    if (words.shape!=(n//20,20,33) or words.dtype!=np.uint8 or
        not np.array_equal(mask,np.broadcast_to(np.arange(33)%3!=1,words.shape))):
        raise ValueError('incomplete received words or wrong visible columns')
    return words[:,:,0].reshape(-1)[np.minimum(np.arange(hops)*256//480,n-1)]


def time_order(modes,cohort_index):
    index = np.arange(len(modes))
    for m in np.unique(modes):
        select = np.flatnonzero(modes==m)
        rng = np.random.default_rng([20261202,274,cohort_index,int(m)])
        index[select] = rng.permutation(select)
    np.testing.assert_array_equal(np.sort(index),np.arange(len(index)))
    np.testing.assert_array_equal(modes,modes[index])
    return index


def phases(spectrum):
    amp = np.abs(spectrum)
    direction = np.ones_like(spectrum)
    np.divide(spectrum,amp,out=direction,where=amp!=0)
    return direction


def masks():
    centers_mel = np.linspace(0,2595*np.log10(1+12000/700),102,dtype=np.float32)[1:-1]
    centers = 700*(10**(centers_mel/2595)-1)
    bands = dict(low=centers<1000,mid=(centers>=1000)&(centers<4000),high=centers>=4000)
    np.testing.assert_array_equal(sum(m.astype(int) for m in bands.values()),np.ones(100))
    return centers,bands


def coarse_delta(difference,cutoff):
    # Double precision avoids losing the fine residual to subtraction.
    cep = fft.dct(difference,type=2,norm='ortho',axis=1)[:,:cutoff]
    return fft.idct(cep,n=100,type=2,norm='ortho',axis=1)


def render(name,out):
    v.checked(HERE/'protocol.md',PROTO)
    source,pin,projection,cohort_index = COHORTS[name]
    original = v.read(v.checked(source/'frozen.json',pin))
    n = original['samples']
    if n%640 or original['source_words']!=n//640 or original['sample_rate']!=32000:
        raise ValueError('unexpected authored time grid')
    target = original['files']['stock']
    shipped = original['files']['waveform']
    x = mel_from_wave(source/shipped['path'],shipped['sha256'],n)
    t = mel_from_wave(source/target['path'],target['sha256'],n)
    mode = project_modes(source/projection,original['projection_sha256'],n//640,len(x))
    order = time_order(mode,cohort_index)
    session = v.engine()
    def predict(features):
        return v.predict(session,features.astype(np.float32,copy=False),512)
    sx,st = predict(x),predict(t)
    px,pt = phases(sx),phases(st)
    centers,band_masks = masks()
    cohort = out/name
    cohort.mkdir(exist_ok=True,parents=True)
    files = {}
    def save(arm,spectrum):
        if arm in files or arm not in ARMS:
            raise ValueError('unknown or duplicate condition')
        up = resample_poly(v.inverse(spectrum,3*n//4),4,3)
        raw = np.rint(up*32768)
        if raw.shape!=(n,) or not np.isfinite(raw).all():
            raise ValueError('nonfinite or truncated waveform')
        wave = np.clip(raw,-32768,32767).astype('<i2')
        path = cohort/(arm+'.wav')
        if path.exists():
            rate,stored = wavfile.read(path)
            if rate!=32000 or not np.array_equal(wave,stored):
                raise ValueError(f'different existing oracle at {path}')
        else:
            wavfile.write(path,32000,wave)
        files[arm] = dict(path=str(path.relative_to(ROOT)),sha256=v.digest(path),samples=n,
                          saturated_samples=int(np.sum((raw< -32768)|(raw>32767))),
                          rail_samples=int(np.sum((wave==-32768)|(wave==32767))))
        print(name,arm,flush=True)
    save('predicted',sx)
    save('stock_vocos',st)
    save('phase_only',np.abs(sx)*pt)
    save('full',np.abs(st)*px)
    save('full_shuffle',np.abs(predict(t[order]))*px)
    del sx,st
    checks = {}
    for shuffled in (False,True):
        suffix = '_shuffle' if shuffled else ''
        difference = (t[order] if shuffled else t).astype(np.float64)-x
        for cutoff in (12,24):
            smooth = coarse_delta(difference,cutoff)
            fine = difference-smooth
            residual = float(np.max(np.abs((smooth+fine)-difference)))
            if residual>1e-10:
                raise ValueError('complementary cepstral substitutions do not add up')
            checks[f'{cutoff}{suffix}'] = residual
            for part,addition in [('coarse',smooth),('fine',fine)]:
                label = f'{part}{cutoff}'
                amp = np.abs(predict(x+addition))
                save(label+suffix,amp*px)
                if cutoff==24 and not shuffled:
                    save(label+'_stockphase',amp*pt)
        for band,keep in band_masks.items():
            features = x.copy()
            replacement = t[order] if shuffled else t
            features[:,keep] = replacement[:,keep]
            save(band+suffix,np.abs(predict(features))*px)
    if set(files)!=set(ARMS) or len(ARMS)!=21:
        raise ValueError('incomplete oracle roster')
    if name=='kss':
        old,stock = (v.read(v.checked(FIELD/'neural-vocoder'/f,p)) for f,p in [
                ('sealed.json','52427896e52a201fc24e92c77e39af4b3505937cddef15d255d28a98f8f28ab6'),
                ('stock.json','f58e025c3dbd881516253abb77ac7c711ad80d9a9a128e7689f33df9b27bc68c')])
        if (files['predicted']['sha256']!=old['sources']['kss']['files']['vocos']['sha256'] or
            files['stock_vocos']['sha256']!=stock['files']['vocos']['sha256']):
            raise ValueError('known KSS vocoder ceiling or IQ baseline does not reproduce')
    report = dict(protocol_sha256=PROTO,renderer_sha256=v.digest(Path(__file__)),old_seal_sha256=pin,
                  iq_sha256=original['iq_sha256'],input_word_sha256=original['projection_sha256'],
                  shipped_wav_sha256=shipped['sha256'],stock_wav_sha256=target['sha256'],samples=n,
                  onnx_sha256=v.MODEL_SHA,hop_samples_24khz=256,hops=len(order),permutation_moved=int((order!=np.arange(len(order))).sum()),
                  permutation_sha256=sha256(order.astype('<i8').tobytes()).hexdigest(),
                  received_octet_counts=dict(sorted(Counter(f'{m:02x}' for m in mode).items())),
                  regional_channels={k:np.flatnonzero(m).tolist() for k,m in band_masks.items()},mel_centers_hz=centers.tolist(),
                  cepstral_complement_max_abs_error=checks,files=files)
    v.write(cohort/'render.json',report)


def seal(out):
    sources = {}
    for name in COHORTS:
        item = v.read(out/name/'render.json')
        if (item['protocol_sha256']!=PROTO or item['renderer_sha256']!=v.digest(Path(__file__))
                or len(item['files'])!=21 or set(item['files'])!=set(ARMS)):
            raise ValueError('incomplete or differently specified render')
        for row in item['files'].values():
            v.checked(ROOT/row['path'],row['sha256'])
        sources[name] = item
    v.write(out/'sealed.json',dict(protocol_sha256=PROTO,warning='Oracle controls requiring known stock speech; diagnostic use only.',
            code_sha256=v.digest(Path(__file__)),sources=sources))


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage',choices=('kss','fleurs','seal'))
    p.add_argument('--work',type=Path,default=WORK)
    a = p.parse_args()
    if a.stage=='seal':
        seal(a.work)
    else:
        with threadpool_limits(limits=1):
            render(a.stage,a.work)
