"""Continue the registered waveform adapter on sixteen Korean recording-2 crops."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
OLD = HERE.parent/'waveform-speech-objective'
sys.path.insert(0,str(OLD))
import train as original
import data
sys.path.insert(0,str(HERE.parent/'low-band-categorical'))
import donors as strong

WORK = data.SPECTRUM/'waveform-multispeaker'
CORPUS = data.SPECTRUM/'speaker-diversity/donors'
DONORS = ('s01','s06','s12','s16','s21','s26','s31','s37','s03','s08','s13','s18','s23','s28','s33','s38')
STARTS = 460 + 1000*np.arange(12)
SIZE = 80
SEED = 20270201
PROTOCOL = '514f223ba7f006411e00a51f998a3be722b5fac59b640cc3fa13fda36f581369'
CORPUS_SHA = '288e742a8673a174ce1e2db246faeff359104555c1f8b4d05c7f3aa6f96b75b2'
CALIBRATION = '50b9e257896841f9566a81ae15140a161547ab80addc23db23fa73b15a520871'
METRIC_SHA = '8d626bbef34e65d2f218791fee6df669725e79afbc5c4553929a803ae37756d0'
CARRIER_SHA = 'a5f2c88316cf50bf9d1e0aa433afb85ccac246c7721868b2cc81e27217cf250a'
OPTIMIZER_SHA = 'aa67ae7ba8b8d7c2cb1d12777fc753cab1ce57f5771613e0fc84617d447d8bae'
HOP = 640


def frozen(fold):
    data.check(HERE/'protocol.md',PROTOCOL)
    for filename,checksum in [('estoi.py',METRIC_SHA),('carrier.py',CARRIER_SHA),('train.py',OPTIMIZER_SHA)]:
        data.check(OLD/filename,checksum)
    cal = data.read(data.check(OLD/'level-calibration/calibration.json',CALIBRATION))['folds'][fold]
    path = data.check(data.WORK/'out'/f'weights-{fold}.npz',cal['weights_sha256'])
    with np.load(path,allow_pickle=False) as z:
        model = {k:z[k] for k in ('mean','scale','waveform')}
    return model,cal


def backbone(fold):
    duration = data.read(data.check(strong.ACOUSTICS/'speech-donor-duration/training.json',strong.REGISTRATION))
    old = data.read(data.check(strong.PREVIOUS/'manifest.json',
                     '79cb624920788de01a09a7cae998d05ca47665d0d4e68ada7929eff5e0880a6d'))
    return strong.load_weights(fold,duration['folds'][fold],old)[0]


def prepare_item(task):
    fold,name,receipt,folder = task
    src = CORPUS/name
    record = data.read(data.check(src/'manifest.json',receipt))
    if record['speaker']!=name or record['recording_number']!=2 or record['source_seconds']!=[240,480]:
        raise ValueError('Wrong donor recording or interval')
    with np.load(data.check(src/'features.npz',record['files']['features.npz']),allow_pickle=False) as z:
        words, mask, mel = z['words'], z['observed'], z['mel']
        np.testing.assert_array_equal(z['local_coords'],np.arange(12000))
    if (words.dtype!=np.uint8 or words.shape!=(12000,33) or words[:,~strong.VISIBLE].any()
            or not np.array_equal(mask,np.broadcast_to(strong.VISIBLE,words.shape))):
        raise ValueError('Invalid donor direct projection')
    model,_ = frozen(fold)
    base = strong.predict(*strong.acoustic_inputs(words),backbone(fold))[1]
    x = original.design(data.context(base),words[:,0],model['mean'],model['scale'],np.float64)
    carrier,eligible = data.seoul.carrier_from_iq(words,data.carrier_weights(fold,data.donor_registry()))
    pcm = np.memmap(data.check(src/'stock.pcm',record['files']['stock.pcm']),mode='r',dtype='<i2')
    if len(pcm)!=len(carrier) or len(pcm)!=12000*HOP:
        raise ValueError('Stock and receiver carrier durations differ')
    guard = STARTS[:,None]+np.arange(-1,SIZE+1)
    center = STARTS[:,None]+np.arange(SIZE)
    samples = STARTS[:,None]*HOP+np.arange(SIZE*HOP)
    padded = (STARTS[:,None]-1)*HOP-HOP//2+np.arange((SIZE+3)*HOP)
    out=folder/(name+'.npz')
    data.store(out,x=x[guard],baseline=base[guard],truth=mel[center,:19],eligible=eligible[guard],
               carrier=carrier[padded],pcm=pcm[samples])
    print('prepared',name,flush=True)
    return name,dict(file_sha256=data.digest(out),source_receipt_sha256=receipt,
                     stock_pcm_sha256=record['files']['stock.pcm'],whole_base_sha256=data.raw(base),
                     complete_carrier_sha256=data.raw(carrier))


def prepare(fold,workers):
    reg = data.read(data.check(CORPUS/'manifest.json',CORPUS_SHA))
    if tuple(reg['familiar']+reg['fresh'])!=DONORS:
        raise ValueError('Unexpected sixteen training speakers')
    frozen(fold)
    folder=WORK/f'fold-{fold}'/'cores'
    folder.mkdir(parents=True,exist_ok=True)
    tasks=[(fold,s,reg['source_manifests'][s],folder) for s in DONORS]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        sources=dict(pool.map(prepare_item,tasks))
    data.write(folder/'manifest.json',dict(protocol_sha256=PROTOCOL,corpus_sha256=CORPUS_SHA,fold=fold,
                                          starts=STARTS.tolist(),speakers=sources))


def fit(fold):
    path=WORK/f'fold-{fold}'
    source_path=path/'cores/manifest.json'
    reg=data.read(source_path)
    if (reg['protocol_sha256']!=PROTOCOL or tuple(reg['speakers'])!=DONORS or reg['fold']!=fold
            or reg['starts']!=STARTS.tolist()):
        raise ValueError('Invalid prepared donor set')
    frozen_model,cal=frozen(fold)
    blocks=[]
    for i,s in enumerate(DONORS):
        pin=reg['speakers'][s]['file_sha256']
        with np.load(data.check(path/'cores'/(s+'.npz'),pin),allow_pickle=False) as z:
            arrays={k:z[k] for k in z.files}
        for j,t in enumerate(STARTS):
            pulse=original.PulseBlock(arrays['carrier'][j],arrays['eligible'][j],fold,int(t-1))
            metric=original.Estoi(arrays['pcm'][j],SEED+10000*fold+100*i+j)
            blocks.append(original.Block(arrays['x'][j],arrays['baseline'][j].astype(float),
                                         arrays['truth'][j].astype(float),pulse,metric))
    wave,mse=original.Adam(),original.Adam()
    for opt in (wave,mse):
        opt.weights[:]=frozen_model['waveform']
    history=[]
    for epoch,rate in enumerate((.0006,.00025)):
        perm=np.random.default_rng([SEED,fold,epoch]).permutation(len(blocks))
        scores=[]
        for batch in perm.reshape(-1,6):
            grad_wave=np.zeros_like(wave.weights);grad_mse=np.zeros_like(mse.weights)
            for i in batch:
                g,v,a=original.loss_gradient(blocks[i],wave.weights,cal['gain'],True)
                m,_,b=original.loss_gradient(blocks[i],mse.weights,cal['gain'],False)
                grad_wave+=g
                grad_mse+=m
                scores.append((v,a,b))
            wave.update(grad_wave/6,rate)
            mse.update(grad_mse/6,rate)
        avg=np.mean(scores,axis=0)
        history.append(dict(epoch=epoch,donor_block_estoi=float(avg[0]),wave_band_mse=float(avg[1]),
                            mse_band_mse=float(avg[2]),updates=wave.step))
        print('epoch',epoch,history[-1],flush=True)
    data.store(path/'weights.npz',mean=frozen_model['mean'],scale=frozen_model['scale'],prior=frozen_model['waveform'],
               candidate=wave.weights.astype('f4'),mse=mse.weights.astype('f4'))
    data.write(path/'fit.json',dict(protocol_sha256=PROTOCOL,fold=fold,training_speakers=list(DONORS),blocks=len(blocks),
                usable_blocks=sum(bool(b.metric.usable) for b in blocks),unique_seconds=len(blocks)*1.6,
                gain=cal['gain'],old_weights_sha256=cal['weights_sha256'],weights_sha256=data.digest(path/'weights.npz'),
                prior_calibration_sha256=CALIBRATION,corpus_manifest_sha256=CORPUS_SHA,core_manifest_sha256=data.digest(source_path),
                script_sha256=data.digest(Path(__file__)),epochs=history))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage',choices=('prepare','fit'))
    p.add_argument('--fold',type=int,choices=range(4),default=0)
    p.add_argument('--workers',type=int,default=2)
    a=p.parse_args()
    with threadpool_limits(limits=1):
        if a.stage=='prepare':
            prepare(a.fold,a.workers)
        else:
            fit(a.fold)
