"""Export the fixed 120-second directly projected donor streams for spectral trajectory fitting."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
import wave

import numpy as np
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0,str(HERE.parent/'vocoder-spectrum'))
from prepare_seoul import FIELD, REGISTRY, SOURCE, VISIBLE, bandwidth_table, checked, digest, estimate, speech

PROTOCOL = '8726cfbd0c9a748013ad8e2e69020495040a0c2ab5d59f92d798df1c834c5166'
PREVIOUS = 'e28de1d03f807023db52a75e99f00f5c34d89eaa80ec77bf5dc25fd1db82c511'
DONORS = ('s01','s06','s12','s16','s21','s26','s31','s37','s03','s08','s13','s18','s23','s28','s33','s38')
HOLDOUT = ('s05','s10','s15','s20','s25','s30','s35','s40')
N, HOP = 6000, 640
DEFAULT = FIELD/'spectrum-trajectory/donors'


def save(path,content):
    with path.open('x') as out:
        json.dump(content,out,indent=2,allow_nan=False)
        out.write('\n')


def file_pin(path):
    return dict(path=str(path.relative_to(ROOT)),sha256=digest(path))


def check_prefix(source,prior,words,waveform,stock):
    if 'seoul-'+source not in prior:
        return 0
    record=prior['seoul-'+source]
    def resolve(arm):
        v=record[arm]
        return checked(ROOT/v['path'],v['sha256'])
    n=record['frames']
    np.testing.assert_array_equal(np.load(resolve('words'),allow_pickle=False),words[:n])
    np.testing.assert_array_equal(np.fromfile(resolve('stock'),dtype='<i2'),stock[:n*HOP])
    rate,earlier=wavfile.read(resolve('waveform'),mmap=True)
    if rate!=32000 or earlier.dtype!=np.int16:
        raise ValueError('different earlier donor format')
    np.testing.assert_array_equal(earlier,waveform[:n*HOP])
    return n


def prepare(job):
    source,out,meta_pin,prior,bands=job
    upstream=SOURCE/source
    target=out/source
    target.mkdir(exist_ok=True)
    m=json.loads(checked(upstream/'manifest.json',meta_pin).read_bytes())
    if (m['speaker']!=source or m['recording_number']!=2 or m['source_seconds']!=[240,480] or
            m['gain_source_seconds']!=[0,240] or m['local_frame_indices']!=[0,12000] or m['sample_rate']!=32000):
        raise ValueError('wrong registered donor release')
    files={f:checked(upstream/f,m['files'][f]) for f in ('speech.192','stock.pcm','input.pcm','features.npz')}
    with np.load(files['features.npz'],allow_pickle=False) as archive:
        words=archive['words']
        np.testing.assert_array_equal(archive['local_coords'],np.arange(12000))
    if words.dtype!=np.uint8 or words.shape!=(12000,33) or np.any(words[:,~VISIBLE]):
        raise ValueError('different projected donor clock or unavailable octets set')
    g192=np.memmap(files['speech.192'],dtype='<u2',mode='r').reshape(12000,266)
    if not np.all(g192[:,:2]==[0x6b21,264]):
        raise ValueError('incorrect coded words')
    bits=g192[:,2:][:,np.repeat(VISIBLE,8)]
    if not np.isin(bits,[0x7f,0x81]).all():
        raise ValueError('malformed observable G.192 symbol')
    known=np.packbits(bits==0x81,axis=1)
    np.testing.assert_array_equal(known,words[:,VISIBLE])
    if sha256(known.tobytes()).hexdigest()!=m['direct_octets_sha256']:
        raise ValueError('complete direct words disagree with original registry')
    if files['stock.pcm'].stat().st_size!=12000*HOP*2:
        raise ValueError('incorrect stock clock')
    stock=np.memmap(files['stock.pcm'],dtype='<i2',mode='r',shape=(12000*HOP,))[:N*HOP]
    profile,profile_hash=speech.load_waveform_profile()
    checked(speech.MODEL,speech.MODEL_SHA)
    buffer=BytesIO()
    with threadpool_limits(limits=1), wave.open(buffer,'wb') as dest:
        dest.setparams((1,2,32000,0,'NONE','not compressed'))
        speech.write_run(dest,words[:N+50],partial(estimate,spectrum_profile=profile))
    buffer.seek(0)
    with wave.open(buffer,'rb') as full:
        if full.getnframes()!=(N+50)*HOP:
            raise ValueError('incomplete donor render')
        pcm=np.frombuffer(full.readframes(N*HOP),dtype='<i2')
    nprior=check_prefix(source,prior,words,pcm,stock)
    outputs={k:target/v for k,v in [('words','words.npy'),('waveform','shipping.wav'),('stock','stock.pcm')]}
    with outputs['words'].open('xb') as f:
        np.save(f,words[:N],allow_pickle=False)
    with wave.open(str(outputs['waveform']),'wb') as wav:
        wav.setparams((1,2,32000,0,'NONE','not compressed'))
        wav.writeframes(pcm.tobytes())
    with outputs['stock'].open('xb') as f:
        f.write(stock.tobytes())
    counts=Counter(bands[int(i)>>3] for i in words[:N,0])
    print('Prepared',source,flush=True)
    return source,dict(name=source,cohort='seoul',recording=m['recording'],frames=N,samples=N*HOP,
                       native_seconds=[240,360],parent_seconds=[240,480],word_indices=[0,N],
                       lookahead_end_word=N+50,verified_prior_frames=nprior,bandwidth=dict(sorted(counts.items())),
                       swb_fraction=counts.get('SWB',0)/N,**{k:file_pin(p) for k,p in outputs.items()},
                       full_input_sha256=m['files']['input.pcm'],full_word_sha256=m['files']['speech.192'],
                       full_stock_sha256=m['files']['stock.pcm'],feature_archive_sha256=m['files']['features.npz'],
                       complete_observed_sha256=m['direct_octets_sha256'],source_manifest_sha256=meta_pin,
                       base_model_sha256=speech.MODEL_SHA,profile_sha256=profile_hash)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,default=DEFAULT)
    p.add_argument('--workers',type=int,default=3)
    a=p.parse_args()
    checked(HERE/'donor-protocol.md',PROTOCOL)
    registry=json.loads(checked(SOURCE/'manifest.json',REGISTRY).read_bytes())
    prior=json.loads(checked(FIELD/'vocoder-spectrum/donors/seoul/manifest.json',PREVIOUS).read_bytes())['sources']
    if tuple(registry['familiar']+registry['fresh'])!=DONORS or set(HOLDOUT)&set(DONORS):
        raise ValueError('incorrect training speaker roster')
    out=a.out.resolve()
    out.mkdir(parents=True,exist_ok=True)
    table=bandwidth_table()
    # Start the independently checked familiar and fresh speakers first.
    order=tuple(dict.fromkeys(('s01','s03',*DONORS)))
    jobs=[(n,out,registry['source_manifests'][n],prior,table) for n in order]
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        sources=dict(pool.map(prepare,jobs))
    save(out/'manifest.json',dict(protocol_sha256=PROTOCOL,prepare_sha256=digest(Path(__file__)),registry_sha256=REGISTRY,
                    prior_40s_sha256=PREVIOUS,frame_samples=HOP,sample_rate=32000,
                    sources={n:sources[n] for n in DONORS}))
