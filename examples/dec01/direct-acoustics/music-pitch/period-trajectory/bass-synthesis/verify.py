"""Compare portable forest and chunked renderer to all prior signed predictions and radio runs."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import wave

import numpy as np

import bass_runtime as portable
import forecast_bass as research
from receive import MODEL, MODEL_SHA, playback
from predict import fit, raw, digest, write_json


def wav(path):
    with wave.open(str(path)) as f:
        if (f.getnchannels(),f.getframerate(),f.getsampwidth())!=(1,32000,2):
            raise ValueError('Wrong playback encoding')
        return np.frombuffer(f.readframes(f.getnframes()),'<i2')


def registered(model):
    frozen=fit.load(research.HERE/'forecast.json','b4a0678dd0532d162f3e3a79a97a319d9b562935cae4c43bc79aff63e4276d95')
    period=fit.load(research.WORK/'forecast/forecast.json',research.PERIOD_SEAL)
    results={}
    for name,src,pin,first,n,_ in fit.inputs():
        item=frozen['sources'][name]
        with np.load(fit.prior.verified(src,pin)) as z:
            ids=(20*z['ticks'][:,None]+np.arange(20)).ravel()
            take=(ids>=first)&(ids<first+n)
            words=z['direct_octets'].reshape(-1,33)[take]
            mask=z['direct_octet_mask'].reshape(-1,33)[take]
        if not np.all(mask==research.VISIBLE) or raw(words)!=item['words_sha256']:
            raise ValueError('Direct input differs')
        x=portable.predict(words,model)
        if raw(x)!=item['learned_predictions_sha256']:
            raise ValueError('Frozen float64 forest predictions disagree')
        p=period['forecasts'][name]
        with np.load(fit.prior.verified(research.WORK/'forecast'/p['file'],p['sha256'])) as z:
            f=z['sequence']
        coarse,_=research.coarse_for(name,ids[take])
        chunks=list(portable.chunks(coarse,f,x))
        y=np.concatenate([part.ravel() for _,part,_ in chunks])
        if raw(y)!=item['signed_pcm_sha256']['candidate']:
            raise ValueError('Chunked bass waveform differs')
        results[name]=dict(verified_direct_words=n,identical_float64_amplitude_and_floor_values=x.size,
                           identical_signed_samples=y.size,signed_pcm_sha256=raw(y))
    return results


def received(work):
    results={}
    by_name={}
    for name in ['real-crop','6140-crop','3205-full','gap-nov19']:
        root=work/name
        r=json.loads((root/'report.json').read_bytes())
        native=json.loads((root/'radio/report.json').read_bytes())
        out=root/r['waveform_directory']
        words=pads=0
        spans=[]
        for item in r['files']:
            p=out/item['file']
            y=wav(p)
            if digest(p)!=item['sha256']:
                raise ValueError('WAV hash changed')
            begin=20*item['first_native_tick']+item['first_slot']
            cursor=0
            for start,count in item['received_ranges']:
                if start<cursor or np.any(y[cursor*640:start*640]):
                    raise ValueError('A missing word produced nonzero output')
                pads+=(start-cursor)*640
                words+=count
                spans.append((begin+start,count,y[start*640:(start+count)*640]))
                cursor=start+count
            if cursor*640!=len(y):
                raise ValueError('Unexpected trailing samples')
        if words!=r['received_words'] or pads!=r['silence_samples']:
            raise ValueError('Sample accounting differs')
        if name.endswith('crop') and raw(spans[0][2])!='d1f3ad446a062b8fbf769236c7fbbdbaa89131ed3163a6d9ce30b47047c7a786':
            raise ValueError('Raw IQ receiver differs from the independently frozen waveform')
        if name=='gap-nov19':
            with TemporaryDirectory() as tmp:
                for j,(first,count,samples) in enumerate(spans):
                    dest=Path(tmp)/str(j)
                    replay=playback(root/'radio',dest,first,count)
                    item,=replay['files']
                    if not np.array_equal(samples,wav(dest/item['file'])):
                        raise ValueError('A previous run affected synthesis across an RF gap')
        results[name]=dict(iq_sha256=r['iq_sha256'],consumed_pairs=native['consumed_sample_pairs'],
                           words=words,contiguous_runs=r['contiguous_runs'],silent_gap_samples=pads,
                           signed_wav_files=[item['sha256'] for item in r['files']],
                           independently_rendered_runs=len(spans) if name=='gap-nov19' else None)
        by_name[name]=spans
    first,count,complete=by_name['3205-full'][0]
    ix=2631293400-first
    full=complete[640*ix:640*(ix+600)]
    crop=by_name['real-crop'][0][2]
    stats=dict(unconditional_excerpt_pcm_sha256=raw(full),identical_signed_samples_vs_crop=int((full==crop).sum()),
               total_compared=full.size)
    return results,stats


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('reception_work',type=Path)
    p.add_argument('result',type=Path)
    a=p.parse_args()
    if digest(MODEL)!=MODEL_SHA:
        raise ValueError('Wrong installed model')
    model=portable.load(MODEL)
    rf,crop=received(a.reception_work)
    write_json(a.result,dict(model_sha256=MODEL_SHA,bytes=MODEL.stat().st_size,
                trees=len(model['roots']),nodes=len(model['feature']),leaves=len(model['values']),
                six_frozen_inputs=registered(model),raw_receptions=rf,full_vs_cropped=crop))
