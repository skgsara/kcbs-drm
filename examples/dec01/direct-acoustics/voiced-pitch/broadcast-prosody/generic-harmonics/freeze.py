"""Seal additional GENERIC pitch schedules and signed waveforms before held reference scoring."""
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from fit import AC, FIELD, HERE, OUT, PIN, ROOT, WORK, candidates, checked, predict, read, save, sha
from forecast import RX
from held_mix import known_pitch
from kcbs_harmonic_speech import synthesize


def projection(name):
    if name=='nov28':
        root=RX/'radio'
        report=read(root/'report.json')
        record=report.get('diversity',{}).get('direct_slots') or report['direct_slots']
        return checked(root/record['file'],read(WORK/'sealed.json')['projection'])
    root=FIELD/('kss-readback-labelled' if name=='kss' else 'korean-readback/bandwidth-control')
    return checked(root/('programme-slots.npz' if name=='kss' else 'a/programme-slots.npz'),
                   read(root/'frozen.json')['projection_sha256'])


def schedules(path,original,f0,mean,params):
    with np.load(path) as z:
        coordinates=(20*z['ticks'].astype(np.int64)[:,None]+np.arange(20)).ravel()
        words=z['direct_octets'].reshape(-1,33)
        masks=z['direct_octet_mask'].reshape(-1,33)
    row,pitch,kind,x=candidates(words,masks,coordinates)
    local=coordinates[row]-mean
    inside=(local>=0)&(local<len(f0))
    local,pitch,kind,x=local[inside],pitch[inside],kind[inside],x[inside]
    if np.isfinite(f0[local]).any():
        raise ValueError('Original and additional pitch classes overlap')
    probability=predict(x,params)
    take=(probability>=float(params['cutoff'])) & original.reshape(-1,640)[local].any(axis=1)
    received=np.full(len(f0),np.nan)
    received[local[take]]=pitch[take]
    family=np.zeros(len(f0),np.uint8)
    family[local[take]]=kind[take]
    rotated=received.copy()
    for k in (1,2):
        selected=family==k
        rotated[selected]=np.roll(received[selected],int(selected.sum())//2)
    return dict(candidate_rows=local, candidate_hz=pitch, candidate_class=kind, probability=probability,
                family=family,received=received,rotated=rotated)


def main():
    checked(HERE/'protocol.md',PIN)
    train=read(HERE/'training.json')
    model_path=checked(OUT/'model.npz',train['model'])
    old=read(WORK/'mix-seal.json')
    if old['selected']!={'upper':4000,'power':1.0}:
        raise ValueError('Incorrect baseline harmonic treatment')
    files={}
    with np.load(model_path) as params:
        for name,baseline in old['files'].items():
            path=checked(WORK/f'{name}-selected-received.wav',baseline['arms']['received']['sha256'])
            fs,pcm=wavfile.read(path,mmap=True)
            first,f0,_=known_pitch(name,len(pcm)//640)
            assert fs==32000 and int(np.isfinite(f0).sum())==baseline['eligible']
            direct=projection(name)
            schedules_=schedules(direct,pcm,f0,first,params)
            fields=OUT/f'{name}-pitch.npz'
            np.savez_compressed(fields,first=first,**schedules_)
            row=dict(first=first,words=len(f0),old_pitch_rows=baseline['eligible'],
                     fields=sha(fields),direct=sha(direct),baseline=sha(path),arms={})
            for k,arm in [(1,'one_branch'),(2,'estimated_branch')]:
                row[arm]=dict(candidates=int((schedules_['candidate_class']==k).sum()),retained=int((schedules_['family']==k).sum()))
            for arm in ('received','rotated'):
                target=OUT/f'{name}-{arm}.wav'
                health=synthesize(path,target,schedules_[arm],first,OUT/f'{name}-{arm}.raw')
                _,rendered=wavfile.read(target,mmap=True)
                gap=~pcm.reshape(-1,640).any(axis=1)
                np.testing.assert_array_equal(rendered.reshape(-1,640)[gap],np.zeros((int(gap.sum()),640),np.int16))
                row['arms'][arm]=dict(sha256=sha(target),**health,silent_words=int(gap.sum()),filled_silent_words=0)
            files[name]=row
            print(name,row['one_branch'],row['estimated_branch'],flush=True)
    save(HERE/'forecasts.json',dict(protocol=PIN,training=sha(HERE/'training.json'),model=sha(model_path),
          implementation=sha(Path(__file__)),synthesis=sha(ROOT/'scripts/kcbs_harmonic_speech.py'),
          original=sha(WORK/'mix-seal.json'),files=files))


if __name__=='__main__':
    main()
