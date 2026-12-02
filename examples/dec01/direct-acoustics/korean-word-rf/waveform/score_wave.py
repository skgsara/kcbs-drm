"""Score the fixed clean-speech classifier against waveforms rendered before reading any annotations."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from pystoi import stoi
from scipy.io import wavfile
from scipy.signal import resample_poly
from sklearn.metrics import confusion_matrix

from run import ACOUSTICS, CORPUS, DIRECT_COLUMNS, FOLDS, HERE, MODEL_SHA, PROTOCOL_SHA, ROOT, digest, stock
from lexical import fit, predict
from evaluate_words import balanced, matched_duration
from prepare_words import CLASSES


def mel_features(wave, centers):
    """Match the 40 ms normalized spectral features of the original lexical study."""
    raw = resample_poly(wave.astype(np.float64), 1, 2)
    offset = (centers*320 + 160)[...,None] + np.arange(-320,320)
    if offset.min() < 0 or offset.max() >= len(raw):
        raise ValueError('scoring window crosses the recording boundary')
    samples = raw[offset]
    power = np.abs(np.fft.rfft(samples * np.hanning(640), 1024))**2
    mel = np.log(np.maximum(power @ stock.base.mel_weights().T, 1e-12))
    return (mel-mel.mean(axis=-1,keepdims=True)).astype(np.float32)


def measure_one(task):
    person, work, token_path, pins, stock_ref = task
    run = work / person
    rx = run / 'rx'
    with np.load(token_path, allow_pickle=False) as z:
        tokens = {k:z[k] for k in ('frames','duration','y','clean')}
    if digest(token_path) != pins['prepared_sha256'][person]:
        raise ValueError('token manifest mismatch')
    sender = json.loads((run/'sender.json').read_bytes())
    rendered = json.loads((rx/'rendered/render.json').read_bytes())
    stream = CORPUS/'prepared'/person/'speech.192'
    if (sender['iq_sha256'] != digest(run/'challenge.wav') or rendered['model_sha256'] != MODEL_SHA
            or sender['source_stream_sha256'] != stock_ref['stream_sha256']
            or digest(stream) != stock_ref['stream_sha256']):
        raise ValueError('unexpected transmitter, model or source encoding')
    expected = stock.base.direct_words(stream)
    projection = rx/'native/direct-slots.npz'
    with np.load(projection,allow_pickle=False) as z:
        ticks=z['ticks']
        use=~np.isin((ticks//3)>>16,[0x0f80,0x0f81])
        if (np.any(np.diff(ticks[use]) != 1) or not z['packet_ok'][use].all()
                or not np.array_equal(z['direct_octet_mask'][use],np.broadcast_to(DIRECT_COLUMNS,(600,20,33)))):
            raise ValueError('gap or missing octet in four-minute reception')
        np.testing.assert_array_equal(z['direct_octets'][use].reshape(-1,33),expected)
    original = np.fromfile(CORPUS/'prepared'/person/'input.pcm', '<i2').astype(np.float64)/32768.
    np.testing.assert_array_equal(mel_features(original,tokens['frames']),tokens['clean'])
    ref_bin = ROOT/'work/evs_gcc_independent/EVS_dec'
    with TemporaryDirectory() as temp:
        out=Path(temp)/'stock.s16'
        subprocess.run([ref_bin,'-q','32',stream,out],check=True,capture_output=True)
        if digest(out) != stock_ref['stock_pcm_sha256']:
            raise ValueError('normal-delay stock-decode hash mismatch')
        ref = np.fromfile(out,'<i2').astype(np.float64)/32768.
    metrics = {}
    for arm in ('ordered','noise'):
        path = rx/'rendered'/(arm+'.wav')
        sample_rate, wave = wavfile.read(path)
        if (sample_rate!=32000 or wave.shape!=(12000*640,) or not np.isfinite(wave).all()
                or digest(path) != rendered['waveforms'][arm]['wave_sha256']):
            raise ValueError('unexpected waveform grid')
        tokens[arm] = mel_features(wave,tokens['frames'])
        tokens[arm+'_shift'] = mel_features(np.roll(wave, 20*sample_rate), tokens['frames'])
        np.random.seed(20261202)
        quality = float(stoi(ref, wave.astype(np.float64), sample_rate, extended=True))
        metrics[arm]=dict(estoi=quality, **rendered['waveforms'][arm])
    info=dict(iq_sha256=sender['iq_sha256'], native_projection_sha256=digest(projection),
              source_stream_sha256=stock_ref['stream_sha256'],stock_pcm_sha256=stock_ref['stock_pcm_sha256'],
              words=len(expected), matched_direct_octets=len(expected)*22, arms=metrics)
    return person,tokens,info


def score_tokens(data, previous):
    people=FOLDS[0]+FOLDS[1]
    rows=[dict(person=person,fold=fold,**{k:v[i] for k,v in data[person].items()})
          for fold,group in enumerate(FOLDS) for person in group for i in range(len(data[person]['y']))]
    y=np.array([r['y'] for r in rows])
    fold=np.array([r['fold'] for r in rows])
    person=np.array([r['person'] for r in rows])
    dur=np.array([r['duration'] for r in rows])
    matched=matched_duration(y,dur)
    guesses={}
    for arm in ('clean','ordered','ordered_shift','noise','noise_shift','duration'):
        guesses[arm]=np.empty(len(rows),int)
    for f in range(2):
        train=fold!=f
        test=fold==f
        clean_weights=fit([r['clean'].ravel() for r,t in zip(rows,train) if t],y[train])
        duration_weights=fit(dur[train,None],y[train])
        for arm in guesses:
            if arm=='duration':
                scores=predict(duration_weights,dur[test,None])
            else:
                x=np.stack([r[arm].ravel() for r,t in zip(rows,test) if t])
                scores=predict(clean_weights,x)
            guesses[arm][test]=scores.argmax(axis=1)
    draws=np.random.default_rng(19371).integers(0,16,(10000,16))
    measured={}
    sims={}
    for name,pred in guesses.items():
        per_person=np.stack([confusion_matrix(y[person==p],pred[person==p],labels=np.arange(5)) for p in people])
        cm=per_person.sum(axis=0)
        sims[name]=balanced(per_person[draws].sum(axis=1))
        measured[name]=dict(balanced_accuracy=float(balanced(cm)),ci95_speakers=np.quantile(sims[name],[.025,.975]).tolist(),
               by_fold=balanced(per_person.reshape(2,8,5,5).sum(axis=1)).tolist(),confusion=cm.tolist(),
               recall_by_class=(cm.diagonal()/cm.sum(axis=1)).tolist(),
               matched_duration_balanced=float(balanced(confusion_matrix(y[matched],pred[matched],labels=np.arange(5)))))
    for arm in ('clean','duration'):
        if measured[arm] != previous['arms'][arm]:
            raise ValueError(f'did not reproduce prior {arm} classifier')
    deltas={}
    for b in ('ordered_shift','duration','noise'):
        a='ordered'
        deltas[b]=dict(difference=measured[a]['balanced_accuracy']-measured[b]['balanced_accuracy'],
                       ci95_speakers=np.quantile(sims[a]-sims[b],[.025,.975]).tolist(),
                       by_fold=(np.array(measured[a]['by_fold'])-measured[b]['by_fold']).tolist())
    gate=(measured['ordered']['balanced_accuracy']>=.4 and
          all(deltas[b]['ci95_speakers'][0]>0 and min(deltas[b]['by_fold'])>0 for b in ('ordered_shift','duration')))
    return rows,dict(arms=measured,ordered_minus_controls=deltas,lexical_gate=gate)


def montage(rows,work,destination):
    clips=[]
    manifest=[]
    pos=0
    for label,word in enumerate(CLASSES):
        items=[r for r in rows if r['y']==label]
        median=np.median([r['duration'] for r in items])
        chosen=min(items,key=lambda r:(abs(r['duration']-median),r['person'],r['frames'][0]))
        length=int(chosen['duration'])
        start=int(chosen['frames'][0])-int(np.floor(.5*length/6))
        rate,wave=wavfile.read(work/chosen['person']/'rx/rendered/ordered.wav',mmap=True)
        clip=wave[640*start:640*(start+length)]
        manifest.append(dict(word=word,person=chosen['person'],first_word=start,original_word_count=length,
                             montage_start_sample=pos,montage_end_sample=pos+len(clip)))
        clips.append(clip)
        pos+=len(clip)
        if label+1<len(CLASSES):
            clips.append(np.zeros(16000,np.float32))
            pos+=16000
    with destination.open('xb') as out:
        wavfile.write(out,rate,np.concatenate(clips))
    return dict(sha256=digest(destination),rate_hz=32000,examples=manifest)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('tokens',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('montage',type=Path)
    p.add_argument('--workers',type=int,default=2)
    a=p.parse_args()
    previous=json.loads((HERE.parent/'result.json').read_bytes())
    ref_source=ACOUSTICS/'seoul-temporal/receipt.json'
    stock_refs={r['speaker']:r for r in json.loads(ref_source.read_bytes())['training_sources']}
    people=FOLDS[0]+FOLDS[1]
    tasks=[(who,a.work,a.tokens/(who+'.npz'),previous,stock_refs[who]) for who in people]
    data,receipts={},{}
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        for person,tokens,info in pool.map(measure_one,tasks):
            data[person],receipts[person]=tokens,info
            print(f'Scored {person}',flush=True)
    rows,metrics=score_tokens(data,previous)
    illustrative=montage(rows,a.work,a.montage)
    quality={}
    for arm in ('ordered','noise'):
        e=[r['arms'][arm]['estoi'] for r in receipts.values()]
        quality[arm]=dict(median=float(np.median(e)),min=min(e),max=max(e),above_roadmap=int(np.sum(np.asarray(e)>=.60)))
    report=dict(protocol_sha256=PROTOCOL_SHA,model_sha256=MODEL_SHA,classes=CLASSES,tokens=len(rows),
                iq_recordings=len(data),minutes=4*len(data),matched_direct_octets=sum(r['matched_direct_octets'] for r in receipts.values()),
                speakers=receipts,estoi=quality,**metrics,illustration=illustrative,
                code_sha256={p:digest(HERE/p) for p in ('run.py','score_wave.py')},
                original_word_results_sha256=digest(HERE.parent/'result.json'),
                stock_decoder_sha256=digest(ROOT/'work/evs_gcc_independent/EVS_dec'))
    with a.output.open('x') as target:
        json.dump(report,target,indent=2,allow_nan=False,ensure_ascii=False)
        target.write('\n')


if __name__=='__main__':
    main()
