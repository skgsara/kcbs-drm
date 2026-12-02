"""Apply frozen upper partials on one supplied IQ; report coverage without a reference score."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
from scipy.io import wavfile

import partials as p
import train
from forecast import BASS
from estimate_kcbs_music import MusicFiles
from estimate_kcbs_speech import observed


def run(iq,dest,dream):
    dest.mkdir(parents=True,exist_ok=False)
    base=dest/'bass'
    with (dest/'receiver.log').open('x') as log:
        subprocess.run([sys.executable,'-B',str(BASS/'receive.py'),str(iq),str(base),'--dream',str(dream)],
                       stdout=log,stderr=subprocess.STDOUT,check=True)
    report=json.loads((base/'report.json').read_bytes())
    native=base/'radio';r=json.loads((native/'report.json').read_bytes())
    if report['received_words']==0:
        raise ValueError('Expected a received A00002 projection in this capture')
    coords,w=observed(native/r['direct_slots']['file'])
    record=r['estimated_repeat_rate']
    with np.load(train.check(native/record['track_file'],record['track_sha256'])) as z:
        np.testing.assert_array_equal(coords,z['native_word'])
        hz=z['repeat_hz']
    meta=json.loads((p.HERE/'fit.json').read_bytes())
    with np.load(train.check(p.HERE/'model.npz',meta['model_sha256']),allow_pickle=False) as z:
        model={k:z[k] for k in z}
    out=dest/'experimental-upper'
    out.mkdir()
    writer=MusicFiles(out,int(coords[0]))
    whole=np.empty((len(w),640),'<i2')
    count=0
    for item in report['files']:
        path=train.check(base/'bass-music'/item['file'],item['sha256'])
        rate,y=wavfile.read(path,mmap=True)
        if (rate,y.dtype)!=(32000,np.dtype('i2')):
            raise ValueError('Unexpected bass waveform format')
        first=20*item['first_native_tick']+item['first_slot']
        for i,n in item['received_ranges']:
            np.testing.assert_array_equal(np.arange(first+i,first+i+n),coords[count:count+n])
            whole[count:count+n]=y.reshape(-1,640)[i:i+n]
            count+=n
    if count!=len(w):raise ValueError('Missing base words')
    bounds=np.r_[0,np.flatnonzero(np.diff(coords)!=1)+1,len(w)]
    peaks=none=clips=0
    received_hash=sha256()
    try:
        for a,b in zip(bounds,bounds[1:]):
            response=train.infer(p.features(w[a:b],hz[a:b]),model)
            prob=np.interp(response[:,:p.NB],model['cal_x'],model['cal_y'])
            chosen=p.select(prob,response[:,p.NB:],model['prior'])
            peaks+=int(np.count_nonzero(chosen))
            none+=int(np.all(chosen==0,axis=1).sum())
            wave,clipped=p.render(whole[a:b].ravel(),chosen)
            clips+=clipped
            writer.append(int(coords[a]),wave.reshape(-1,640))
            received_hash.update(wave.tobytes())
    finally:
        writer.finish()
    silence=sum(v['silence_samples'] for v in writer.files)
    if silence!=report['silence_samples']:
        raise ValueError('Missing samples do not match normal receiver holes')
    train.save(dest/'result.json',dict(iq_sha256=train.digest(iq),projection_sha256=report['projection_sha256'],
        model_sha256=meta['model_sha256'],native_receiver_sha256=train.digest(native/'report.json'),bass_waves_sha256=[
            v['sha256'] for v in report['files']],received_words=len(w),interior_contiguous_runs=len(bounds)-1,
        silence_samples=silence,selected_note_centers=peaks,no_peak_words=none,
        estimated_wav_files=writer.files,signed_received_samples_sha256=received_hash.hexdigest(),before_clip_samples=clips,
        has_independent_reference=False))


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('iq',type=Path);parser.add_argument('fresh_output',type=Path)
    parser.add_argument('--dream',type=Path,required=True)
    a=parser.parse_args();run(a.iq,a.fresh_output,a.dream)
