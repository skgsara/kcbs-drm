"""Freeze bass, pitched and displaced forecasts using observed words from each source."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import json
import sys

import numpy as np
from scipy.io import wavfile

import partials as p
import train
from train import WORK, check, digest, records, save

BASS=p.HERE.parent/'bass-synthesis'
sys.path.insert(0,str(BASS))
from bass_runtime import chunks as bass_chunks, load as load_bass, predict as predict_bass
from estimate_kcbs_speech import observed
from kcbs_music_waveform import load_model as load_prior
import kcbs_music_refinement as refined

BASS_WORK=WORK.parent/'bass-synthesis'
SOURCE=p.ROOT/'work/dec02-spectrum'
DIRECT=np.arange(33)%3!=1
BASS_PIN='afe9c8e711f14c0a7d887b5a572b6c11f9ced48e8ff00dde29fd4e440a50065b'
ARCHIVE='b4a0678dd0532d162f3e3a79a97a319d9b562935cae4c43bc79aff63e4276d95'
WAVS={'3205':'work/dec01-iq/nov27-research/KCBS2_20261127T061722Z_3205kHz_IQ.wav',
      '6140':'work/dec01-iq/nov27-research/KCBS2_20261127T061722Z_6140kHz_IQ.wav'}
PINS={'3205':'c3a47ab1cbe110e3cb428660273dc3204acad4dd489a1a2d0509b5c49fa7190c',
      '6140':'9f708e4e206605ad934d9dcddeb183b7f0a011f631b7a998674aa74c5662c6ab'}


def raw(x):
    return sha256(np.ascontiguousarray(x).tobytes()).hexdigest()


def native(folder,first,n,pin):
    source=check(folder/'direct-slots.npz',pin)
    coords,w=observed(source)
    use=(coords>=first)&(coords<first+n)
    if not np.array_equal(coords[use],np.arange(first,first+n)):
        raise ValueError('Missing native word')
    return w[use]


def sources(period_model,bass_model):
    old=json.loads(check(BASS_WORK/'forecast/forecast.json',ARCHIVE).read_bytes())['sources']
    for name in ['mixed-a','mixed-b','fresh-a','fresh-b']:
        r=old[name]
        if name.startswith('mixed'):
            d=SOURCE/'programme-selection/source-trained/controls'/name[-1]/'rx'
        else:
            d=SOURCE/'music-donor-spectrum/calibration/controls'/name/'native'
        w=native(d,r['native_first'],r['complete_words'],r['projection_sha256'])
        with np.load(check(BASS_WORK/'forecast'/r['file'],r['sha256']),allow_pickle=False) as z:
            base=z['candidate']
        if raw(base)!=r['signed_pcm_sha256']['candidate'] or raw(w)!=r['words_sha256']:
            raise ValueError('Published control changed')
        f=p.period.HZ[p.period.infer(w,period_model)[0]]
        yield name,w,f,base,dict(projection_sha256=r['projection_sha256'],first_native=r['native_first'])
    for station,folder in [('3205','real-crop'),('6140','6140-crop')]:
        check(p.ROOT/WAVS[station],PINS[station])
        d=BASS_WORK/folder/'radio'
        r=json.loads((d/'report.json').read_bytes())
        pin=old[station]['projection_sha256']
        info=json.loads((d/r['estimated_music']['report_file']).read_bytes())
        rec,=info['files']
        if info['refinement_sha256']!=refined.MODEL_SHA256 or info['projection_sha256']!=pin:
            raise ValueError('Different raw IQ or seven-donor broadband product')
        s,coarse=wavfile.read(check(d/'estimated-music'/rec['file'],rec['sha256']))
        if s!=32000 or coarse.dtype!=np.int16 or rec['received_ranges']!=[[0,rec['timeline_slots']]]:
            raise ValueError('Invalid continuous RF base')
        first=20*rec['first_native_tick']+rec['first_slot']
        for label,origin,n in [('main',2631293400,600),('next',2631294050,500)]:
            words=native(d/'transport',origin,n,pin)
            f=p.period.HZ[p.period.infer(words,period_model)[0]]
            coarse_cut=coarse[(origin-first)*640:(origin+n-first)*640]
            targets=predict_bass(words,bass_model)
            base=np.concatenate([v.ravel() for _,v,_ in bass_chunks(coarse_cut,f,targets)])
            if label=='main' and raw(base)!=old[station]['signed_pcm_sha256']['candidate']:
                raise ValueError('Primary IQ bass did not reproduce')
            yield station+'-'+label,words,f,base,dict(iq_sha256=PINS[station],projection_sha256=pin,first_native=origin)
    broad=(load_prior(),refined.load_model())
    for r in records():
        if r['role']!='test':continue
        key=f"{r['track_id']:06d}"
        path=check(train.SOURCE/'stock'/(key+'.npz'),r['track_sha256'])
        # The training-independent stock comparison array is not loaded here.
        with np.load(path,allow_pickle=False) as z:
            w=z['words']
        native_start=90000000
        coords=np.arange(native_start,native_start+len(w))
        f=p.period.HZ[p.period.infer(w,period_model)[0]]
        coarse=np.concatenate(list(refined.iter_run(w,coords,broad))).ravel()
        base=np.concatenate([v.ravel() for _,v,_ in bass_chunks(coarse,f,predict_bass(w,bass_model))])
        yield 'fma-'+key,w,f,base,dict(artist_id=r['artist_id'],genre=r['genre'],first_native=native_start,
                                      source_sha256=r['source_sha256'],direct_archive_sha256=r['track_sha256'])


def run(model_dir,out):
    out.mkdir(parents=True,exist_ok=False)
    fit=json.loads((model_dir/'fit.json').read_bytes())
    if fit['protocol_sha256']!=train.PIN or fit['target_code_sha256']!=digest(p.HERE/'partials.py'):
        raise ValueError('Fit and protocol differ')
    with np.load(check(model_dir/'model.npz',fit['model_sha256']),allow_pickle=False) as z:m={k:z[k] for k in z}
    period_model=p.period.load_model(check(train.PERIOD_FILE,'92ba15322c829cf83c17e739e40ea54016f1511789bd394cf907eead215f3053'))
    bass_model=load_bass(check(BASS/'bass-model.npz',BASS_PIN))
    ledger={}
    for name,w,f,base,provenance in sources(period_model,bass_model):
        response=train.infer(p.features(w,f),m)
        prob=np.interp(response[:,:p.NB],m['cal_x'],m['cal_y'])
        level=p.select(prob,response[:,p.NB:],m['prior'])
        candidate,clip=p.render(base,level)
        # Smoothing, confidence and separation are local to the observed input.
        # The circular control shifts the whole predictor trajectory before the local energy is sampled.
        shifted_level=p.select(np.roll(prob,100,axis=0),np.roll(response[:,p.NB:],100,axis=0),m['prior'])
        shifted,wrong_clip=p.render(base,shifted_level)
        check_unity,_=p.render(base[:12800],np.zeros((20,p.NB)))
        np.testing.assert_array_equal(check_unity,base[:12800])
        waves=dict(base=base,candidate=candidate,shifted=shifted)
        path=out/(name+'.npz')
        with path.open('xb') as fsave:np.savez_compressed(fsave,**waves)
        ledger[name]=dict(file=path.name,sha256=digest(path),pcm_sha256={k:raw(v) for k,v in waves.items()},
                          words=len(w),word_sha256=raw(w),repeat_hz_sha256=raw(f),base_sha256=raw(base),
                          eligible_note_centers=int(np.count_nonzero(level)),no_peak_words=int(np.sum(np.all(level==0,axis=1))),
                          clip_counts=dict(candidate=clip,shifted=wrong_clip),**provenance)
        print(name,len(w),ledger[name]['no_peak_words'],flush=True)
    for a,b in [('mixed-a','mixed-b'),('fresh-a','fresh-b'),('3205-main','6140-main'),('3205-next','6140-next')]:
        if ledger[a]['pcm_sha256']!=ledger[b]['pcm_sha256']: raise ValueError('Independent receptions differ')
    if len(ledger)!=24:raise ValueError('Missing forecast')
    save(out/'seal.json',dict(protocol_sha256=train.PIN,model_sha256=fit['model_sha256'],
        fit_sha256=digest(model_dir/'fit.json'),forecaster_sha256=digest(Path(__file__)),sources=ledger))


if __name__=='__main__':
    ap=ArgumentParser(description=__doc__)
    ap.add_argument('model',type=Path);ap.add_argument('fresh_output',type=Path)
    a=ap.parse_args();run(a.model,a.fresh_output)
