"""Verify new raw-IQ listening outputs, including their native coordinates and gap silence."""
import json
from pathlib import Path
import sys

import numpy as np
from scipy.io import wavfile

from prepare_artists import HERE, WORK, digest, write


def read_native(directory):
    meta=json.loads((directory/'report.json').read_bytes())
    chunks=[]
    coordinates=[]
    gaps=0
    for r in meta['files']:
        path=directory/meta['music_directory']/r['file']
        if digest(path)!=r['sha256']:
            raise ValueError('changed delivered WAV')
        rate,pcm=wavfile.read(path)
        if rate!=32000 or pcm.dtype!=np.int16 or len(pcm)!=640*r['timeline_slots']:
            raise ValueError('different native word duration')
        y=pcm.reshape(-1,640)
        observed=np.zeros(len(y),bool)
        start=r['first_native_tick']*20+r['first_slot']
        for offset,count in r['received_ranges']:
            observed[offset:offset+count]=True
        if np.any(y[~observed]) or int((~observed).sum())*640!=r['silence_samples']:
            raise ValueError('incorrect gap playback')
        gaps+=int((~observed).sum())*640
        chunks.append(y[observed])
        coordinates.append(start+np.flatnonzero(observed))
    coords=np.concatenate(coordinates)
    samples=np.concatenate(chunks)
    if len(coords)!=meta['received_slots'] or gaps!=meta['silence_samples'] or len(coords)*640!=meta['estimated_samples']:
        raise ValueError('reported reception counts differ')
    return meta,coords,samples


def run(out):
    result={}
    for name,src,dataset,arm in [('3205','receive-3205','forecast','augmented'),('3205-bass','receive-bass-3205','bass-forecast','augmented_bass'),
                                 ('6140-bass','receive-6140','bass-forecast','augmented_bass'),('edogawa','receive-edogawa',None,None)]:
        meta,coords,samples=read_native(WORK/src)
        r=dict(input_sha256=meta['iq_sha256'],consumed_sample_pairs=meta['consumed_sample_pairs'],words=len(coords),
               gap_samples=meta['silence_samples'],rail_samples=meta['pcm_rail_samples'],
               wav_sha256=[v['sha256'] for v in meta['files']],report_sha256=digest(WORK/src/'report.json'))
        if dataset:
            station=name.split('-')[0]
            ledger=json.loads((WORK/dataset/'forecast.json').read_bytes())['forecasts'][station]
            p=WORK/dataset/ledger['file']
            if digest(p)!=ledger['sha256']:
                raise ValueError('forecast changed')
            with np.load(p) as z:
                forecast=z[arm]
            if not np.array_equal(coords[:1320],np.arange(2631293280,2631294600)):
                raise ValueError('native context differs')
            same=np.all(samples[:1320]==forecast,axis=1)
            if not same.all() and station=='3205':
                raise ValueError('raw IQ output differs from sealed full-span forecast')
            if not same[120:720].all():
                raise ValueError('disjoint RF context changed the primary 12 seconds')
            r.update(forecast_matched_words_in_common_1320=int(same.sum()),primary_matching_samples=384000,
                     first_diverging_word=int(np.flatnonzero(~same)[0]) if not same.all() else None)
        result[name]=r
    write(out,result)


if __name__=='__main__':
    run(Path(sys.argv[1]))
