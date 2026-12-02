"""Compare the authored stock reference to its own EnCodec copy after all forecasts are sealed."""
import argparse
import json
from pathlib import Path

import numpy as np
from pystoi import stoi
from scipy.io import wavfile
import soundfile as sf
from threadpoolctl import threadpool_limits

from codec import CHECKPOINT, pcm16
from codec_fast import FastCodec
import latent as l


RUNTIME = '77372b61d52e59be6a451682be63f90e14cbc784292909385722bf7241d9e366'
DISPATCH = 'ad1f243011028a1a4a8686371db1d76c4631ecd3fe7530ca47284e32baa602dc'
DISPATCH_PROTOCOL = 'e01072c4ad3a3dce9a1cddfe1efdd25f11c58e956305879e3715beef014d7aef'
PANEL = {'kss', 'fleurs', 'nov28', 's05', 's10', 's15', 's20', 's25', 's30', 's35', 's40'}
READINGS = {
    'kss': ('kss-readback-labelled', '288547af2ec4ce8b2689a83cca59fd742bd9a76676802c831bf95d9db313527d', 32),
    'fleurs': ('korean-readback/bandwidth-control', '4f22ca97c7f4c2ab8d85587b61bffd30acfe362aa8632feccdfe24b72afc3e59', 24),
}


def verify_before_references(pin):
    seal = l.read(l.check(l.WORK/'forecasts.json',pin))
    l.check(l.HERE/'protocol.md', l.PROTOCOL)
    l.check(l.HERE/'decoder-dispatch.md', DISPATCH_PROTOCOL)
    l.check(l.HERE/'codec.py',RUNTIME)
    l.check(l.HERE/'codec_fast.py',DISPATCH)
    fit = l.read(l.check(l.WORK/'fit.json',seal['fit_sha256']))
    prior = l.read(l.check(l.FIELD/'spectrum-trajectory/sealed.json',l.SOURCE))['sources']
    if (seal['protocol_sha256'] != l.PROTOCOL or seal['previous_released_sources_sha256'] != l.SOURCE
            or seal['renderer_sha256'] != l.digest(l.HERE/'forecast.py')
            or set(prior) != PANEL or set(seal['sources']) != PANEL or set(seal['native']) != PANEL):
        raise ValueError('Different EnCodec forecast, provenance or external panel')
    if (fit['protocol_sha256'] != l.PROTOCOL or fit['registry_sha256'] != l.REGISTRY
            or fit['codec_sha256'] != RUNTIME or fit['decoder_dispatch_sha256'] != DISPATCH
            or fit['model_sha256'] != l.digest(l.HERE/'latent.py')
            or fit['training_sha256'] != l.digest(l.HERE/'train.py')
            or set(fit['model_weights']) != {'direct','spectral'}
            or set(fit['calibration']) != set(l.NAMES)):
        raise ValueError('Different donor study, weights or cohort')
    l.check(l.PRIOR/'donors/manifest.json',l.REGISTRY)
    for name,model_pin in fit['model_weights'].items():
        l.check(l.WORK/(name+'.npz'),model_pin)
    median = float(np.median([v['stock_continuous_copy'] for v in fit['calibration'].values()]))
    if not fit['score_external'] or median <= .75 or median != fit['stock_copy_median']:
        raise ValueError('Registered donor stock-copy gate failed')
    # Every source and all six arms must exist with their sealed bytes and native clock.
    for name, arms in seal['sources'].items():
        if (set(arms) != set(l.ARMS) or arms['source']['sha256'] != prior[name]['shipped_wav_sha256']
                or seal['native'][name]['projection_sha256'] != prior[name]['projection_sha256']):
            raise ValueError(f'Source or comparison mismatch for {name}')
        for arm,row in arms.items():
            path = l.ROOT/row['path']
            if path != l.WORK/'out'/name/(arm+'.wav'):
                raise ValueError('Unexpected forecast artifact location')
            info = sf.info(l.check(path,row['sha256']))
            if ((info.channels,info.samplerate,info.subtype) != (1,32000,'PCM_16')
                    or info.frames != row['samples'] or info.frames != 640*prior[name]['words']):
                raise ValueError('Invalid forecast duration or native format')
    return seal,fit


def measurements(reference,y,start,end,idx):
    # Matches the original controlled reading score's seed, native rate and scaling.
    np.random.seed(20261202+idx)
    return float(stoi(reference[start:end].astype('f8'), y[start:end].astype('f8'),
                      32000,extended=True))


def score_one(name, desc, files, codec, destination):
    subdir, pin, count = desc
    folder = l.FIELD/subdir
    seal = l.read(l.check(folder/'frozen.json',pin))
    item = seal['files']['stock']
    path = l.check(folder/item['path'],item['sha256'])
    expected_samples = files['source']['samples']
    info = sf.info(path)
    if (info.channels,info.samplerate,info.subtype,info.frames) != (1,32000,'PCM_16',expected_samples):
        raise ValueError('Stock differs from complete signed programme clock')
    ledger = seal['utterances']
    prior_end = 0
    if len(ledger) != count or len({r['filename'] for r in ledger}) != count:
        raise ValueError('Wrong author reading count or repeat')
    for row in ledger:
        start,end = row['start_sample'],row['end_sample']
        if not prior_end <= start < end <= expected_samples:
            raise ValueError('Invalid authored word boundary')
        prior_end = end
    stock = sf.read(path,dtype='int16')[0]
    source = sf.read(l.ROOT/files['source']['path'],dtype='int16')[0]
    latents = codec.encode(stock)
    raw = codec.decode_float(latents,len(stock))
    copied = pcm16(raw)
    dest = destination / (name+'-offline-stock-copy.wav')
    tmp = dest.with_suffix('.tmp.wav')
    wavfile.write(tmp,32000,copied)
    tmp.replace(dest)
    rows=[]
    for i,r in enumerate(ledger):
        start,end = r['start_sample'],r['end_sample']
        rows.append(dict(filename=r['filename'],start_sample=start,end_sample=end,
                         stock_codec_copy_estoi=measurements(stock,copied,start,end,i),
                         released_iq_estimate_estoi=measurements(stock,source,start,end,i)))
    def summary(k):
        scores=np.array([r[k] for r in rows])
        return dict(median=float(np.median(scores)),count_at_or_above_060=int(np.sum(scores>=.6)))
    return dict(offline=True,source_type='authored stock EVS-decoder waveform used as both codec input and evaluation reference',
                input_registry=str((folder/'frozen.json').relative_to(l.ROOT)),input_registry_sha256=pin,
                input_path=str(path.relative_to(l.ROOT)),input_stock_wav_sha256=item['sha256'],
                released_iq_wav_sha256=files['source']['sha256'],
                offline_copy_path=str(dest.relative_to(l.ROOT)),offline_copy_sha256=l.digest(dest),
                rate=32000,samples=len(stock),codec_hops=len(latents),quantizers=0,alignment_samples=0,
                clipped_samples=int(np.sum((np.rint(raw)<-32768)|(np.rint(raw)>32767))),
                readings=len(rows),stock_copy=summary('stock_codec_copy_estoi'),
                released=summary('released_iq_estimate_estoi'),per_reading=rows)


def run(forecasts_sha256):
    seal,fit = verify_before_references(forecasts_sha256)
    dest = l.WORK/'offline-stock-ceiling'
    dest.mkdir(exist_ok=True)
    c=FastCodec()
    groups={}
    for name,desc in READINGS.items():
        groups[name]=score_one(name,desc,seal['sources'][name],c,dest)
        print(name,groups[name]['stock_copy'],groups[name]['released'],flush=True)
    report=dict(description='Offline authored-reference codec ceiling. Both EnCodec input and scoring reference contain stock information unavailable from IQ.',
                protocol_sha256=l.PROTOCOL,forecast_sha256=forecasts_sha256,verified_source_count=len(PANEL),
                verified_arms_per_source=len(l.ARMS),fit_sha256=seal['fit_sha256'],donor_stock_copy_median=fit['stock_copy_median'],
                model_weights=fit['model_weights'],codec_checkpoint_sha256=CHECKPOINT,runtime_sha256=RUNTIME,
                decoder_dispatch_sha256=DISPATCH,scorer_sha256=l.digest(Path(__file__)),sources=groups)
    final=l.HERE/'stock-ceiling.json'
    temp=dest/'stock-ceiling.tmp.json'
    temp.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    temp.replace(final)
    print('report',l.digest(final),flush=True)


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--forecasts-sha256',required=True)
    args=parser.parse_args()
    with threadpool_limits(limits=1):
        run(args.forecasts_sha256)
