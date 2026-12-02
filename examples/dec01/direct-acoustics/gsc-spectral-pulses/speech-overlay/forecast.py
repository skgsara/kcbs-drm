"""Seal complete IQ-derived research WAVs and reference identities without opening test stock."""
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

import overlay as h
from estimate_kcbs_speech import observed


def registry():
    field=h.WORK.parents[1]
    north=field/'north-korean-narration'
    ref=h.STUDIES/'north-korean-narration'
    result={}
    for name in ['address','snow','weather','un-floor']:
        folder=north/'prepared'/name
        meta=h.read(folder/'receipt.json')
        independent=name=='un-floor'
        if independent:
            stock=h.read(ref/'independent-address/results.json')['result']['stock_sha256']
            base=h.read(ref/'independent-address/forecasts.json')['arms']['baseline']['sha256']
        else:
            stock=h.read(ref/'results.json')['authored'][name]['stock_sha256']
            base=h.read(north/'baseline.json')['sources'][name]['wav_sha256']
        result[name]=dict(projection=h.entry(folder/'trimmed.npz', meta['trimmed_sha256']),
                          stock=h.entry(folder/'evaluation-stock.pcm',stock),
                          source=h.entry(north/'baseline'/name/'protected.wav',base))
    for name,row in h.read(h.STUDIES/'rank-one-envelope/aircheck/transmissions.json')['sources'].items():
        files=row['files']
        result[name]=dict(projection=files['trimmed.npz'],stock=files['stock.pcm'],source=files['protected.wav'])
    for name,row in h.read(h.STUDIES/'korean-contrast-abx/sources.json')['held_out'].items():
        result[name]=dict(projection=row['projection'],stock=row['stock'],source=row['protected'])
    return result


def get_words(path):
    with np.load(path,allow_pickle=False) as z:
        if 'words' in z:
            words,known,coords=(z[k] for k in ['words','observed','coords'])
            if not np.all(known==h.DIRECT_COLUMNS):
                raise ValueError('Unexpected study mask')
        else:
            coords,words=observed(path)
    if not np.all(np.diff(coords)==1):
        raise ValueError('Held transmission is not contiguous')
    return coords,words


def run():
    model=h.read(h.HERE/'fit.json')
    if model['protocol_sha256']!=h.PROTOCOL or model['implementation']['overlay.py']!=h.digest(h.HERE/'overlay.py'):
        raise ValueError('Changed model or registration')
    out={}
    for name,row in registry().items():
        coords,words=get_words(h.verified(row['projection']))
        base=h.verified(row['source'])
        rate,pcm=wavfile.read(base)
        if rate!=32000 or len(pcm)!=640*len(words) or pcm.dtype!=np.int16:
            raise ValueError('Invalid held source')
        p,arms=h.predict(pcm,words,model)
        folder=h.WORK/'forecasts'/name
        folder.mkdir(parents=True,exist_ok=True)
        fields=folder/'fields.npz'
        np.savez_compressed(fields,p=p.astype('f4'),eligible=p.any(axis=1))
        files={'source':dict(row['source'],samples=len(pcm),clipped=0)}
        for key,(wav,clipped) in arms.items():
            if np.array_equal(wav,pcm):
                path=base
            else:
                path=folder/(key+'.wav')
                wavfile.write(path,rate,wav)
            files[key]=dict(h.entry(path),samples=len(wav),clipped=clipped)
        out[name]=dict(stock=row['stock'],projection=row['projection'],fields=h.entry(fields),
                       first_native_word=int(coords[0]),files=files)
    seal=dict(protocol_sha256=h.PROTOCOL,fit_sha256=h.digest(h.HERE/'fit.json'),
              forecast_sha256=h.digest(Path(__file__)),sources=out)
    h.save(h.WORK/'sealed.json',seal)
    h.save(h.HERE/'sealed.json',seal)


if __name__=='__main__':
    with threadpool_limits(1):
        run()
