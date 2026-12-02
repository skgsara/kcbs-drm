"""Test the registered music timing rule with three source-disjoint complete public recordings."""
import inspect
import json
from hashlib import file_digest,sha256
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
MUSIC=HERE.parent/'music-waveform-training'
CORPUS=ROOT/'work/dec02-spectrum/music-waveform-training'
OUT=ROOT/'work/dec02-spectrum/nov19-duet/validation/controls'
NAMES=('librosa-brahms','librosa-fishin','librosa-vibeace')
ORIGINS=(100,150,200)
PROTOCOL='4cea854e06cecb9de4422f0e390d7ca45813789e6a4ae027e72d39c329e4a8de'
TRAINING='ca7bf986007298c861e4edf12e18196721806908c8e67ddf050bcfcac69ca166'
RESULT='6bb042653973148e61779f52faa66c53610af3f55375173b5056a7c30b30258b'


def sha(path):
    with path.open('rb') as f:
        return file_digest(f,'sha256').hexdigest()


def checked(path,pin):
    if sha(path)!=pin:
        raise ValueError(f'unexpected input: {path}')
    return path


def read(path):
    return json.loads(path.read_bytes())


def raw(a):
    return sha256(np.ascontiguousarray(a).tobytes()).hexdigest()


def save(path,r):
    with path.open('x') as f:
        json.dump(r,f,indent=2,allow_nan=False)
        f.write('\n')


def prepare():
    # Only complete public donor-fold predictions and donor references enter this process.
    sys.path.insert(0,str(MUSIC))
    import score_music as model
    held=read(checked(MUSIC/'result.json',RESULT))['folds']
    training=read(checked(MUSIC/'training.json',TRAINING))
    expected=training['byte_identical_model_and_prediction_files']
    records={}
    for i,(name,origin) in enumerate(zip(NAMES,ORIGINS,strict=True)):
        pin=held[name]
        donors=set(NAMES)-{name}
        if set(pin['donors'])!=donors or pin['target']!=name:
            raise ValueError('not the source-disjoint holdout')
        model_path=checked(CORPUS/'models'/(name+'.npz'),expected[name+'.npz'])
        model_weights=checked(CORPUS/'models'/f'weights-{i}.npz',expected[f'weights-{i}.npz'])
        fit=read(checked(CORPUS/'models'/f'fit-{i}.json',pin['donor_fit_receipt_sha256']))
        if set(fit['donors'])!=donors or fit['weights_sha256']!=sha(model_weights):
            raise ValueError('fold provenance mismatch')
        with np.load(model_path,allow_pickle=False) as z:
            coords,bands=z['coordinates'],z['candidate']
        if not np.array_equal(coords,np.arange(len(coords))) or raw(bands.astype('<f4'))!=pin['arms']['candidate']['predicted_log_bands_sha256']:
            raise ValueError('musical source or native grid changed')
        reconstruction=np.clip(np.rint(model.prior.synthesize(bands,coords)),-32768,32767).astype('<i2')
        stock=np.load(CORPUS/'input/pcm'/(name+'.npy'),allow_pickle=False)
        if (stock.dtype!=np.int16 or stock.shape!=reconstruction.shape or stock.shape!=(len(coords),640) or
                raw(stock)!=pin['stock_pcm_sha256'] or raw(reconstruction)!=pin['arms']['candidate']['in_memory_waveform_sha256']):
            raise ValueError('reference or estimate waveform changed')
        observed=coords%32<15
        received=np.zeros_like(reconstruction)
        received[observed]=reconstruction[observed]
        reference=stock[origin:origin+1620].copy()
        assert reference.shape==(1620,640) and not received[~observed].any()
        dest=OUT/(name+'.npz')
        with dest.open('xb') as f:
            np.savez(f,received=received,observed=observed,reference=reference)
        records[name]=dict(donors=sorted(donors),frames=len(coords),injected_origin_words=origin,
                           full_estimate_pcm_sha256=raw(reconstruction),full_stock_pcm_sha256=raw(stock),
                           zero_filled_pcm_sha256=raw(received),reference_slice_pcm_sha256=raw(reference),
                           observed_mask_sha256=raw(observed),selected_reference_frames=1620,
                           received_full_frames=int(observed.sum()),received_reference_slice_frames=int(observed[origin:origin+1620].sum()),
                           cached_npz_sha256=sha(dest),model_prediction_sha256=sha(model_path),model_weights_sha256=sha(model_weights))
    save(OUT/'prepared.json',dict(protocol_sha256=PROTOCOL,training_receipt_sha256=TRAINING,result_receipt_sha256=RESULT,
                                  rows=records))


def test():
    import timing
    record=read(OUT/'prepared.json')
    if record['protocol_sha256']!=PROTOCOL or tuple(record['rows'])!=NAMES:
        raise ValueError('different or incomplete positive controls')
    inputs={}
    for n,p in record['rows'].items():
        with np.load(checked(OUT/(n+'.npz'),p['cached_npz_sha256']),allow_pickle=False) as z:
            received=z['received'].ravel().astype(float)/32768.
            ref=z['reference'].ravel().astype(float)/32768.
            mask=z['observed']
        inputs[n]=(timing.descriptor(received,mask),timing.descriptor(ref))
    pairs={}
    for name in NAMES:
        rx=inputs[name][0]
        for other in NAMES:
            result=timing.locate(rx,inputs[other][1])
            pairs[name+'/'+other]=result
    positive={}
    for n,origin in zip(NAMES,ORIGINS,strict=True):
        r=pairs[n+'/'+n]
        scores=r['scores']
        ok=(r['origin'] is not None and abs(r['origin']-origin)<=1 and
            all(c is not None and c>.08 for c in scores[1:3]))
        positive[n]=bool(ok)
    save(OUT/'results.json',dict(protocol_sha256=PROTOCOL,control_implementation_sha256=sha(Path(__file__)),
                                 timing_sha256=sha(Path(inspect.getfile(timing))),inputs=record['rows'],pairings=pairs,
                                 qualified_controls=positive,controls_passed=sum(positive.values())>=2))


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('prepare','test'))
    args=parser.parse_args()
    checked(HERE/'protocol.md',PROTOCOL)
    OUT.mkdir(parents=True,exist_ok=True)
    with threadpool_limits(limits=1):
        prepare() if args.action=='prepare' else test()
