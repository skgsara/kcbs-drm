"""Render the fixed signed INACTIVE high-band overlay from one broadcast IQ input."""
import argparse
from pathlib import Path
import subprocess
import sys

import numpy as np
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

import inactive as h
from estimate_kcbs_speech import observed


def run(iq,out,dream,rate):
    h.registration()
    fit=h.get(h.HERE/'fit.json')
    if fit['code']['inactive.py']!=h.digest(h.HERE/'inactive.py') or fit['protocol_sha256']!=h.PROTOCOL:
        raise ValueError('Mismatched frozen gain model')
    out.mkdir(parents=True,exist_ok=False)
    reception=out/'received'
    args=[sys.executable,'-B',h.ROOT/'scripts/listen_kcbs_iq.py',iq,reception,'--contextual-speech','--dream',dream]
    if rate:
        args+=['--sample-rate',str(rate)]
    with (out/'receive.log').open('wb') as log:
        subprocess.run(args,check=True,stdout=log,stderr=subprocess.STDOUT)
    report=h.get(reception/'report.json')
    native=h.get(h.check(reception/report['receiver_report'],report['receiver_report_sha256']))
    speech=report['speech']
    if speech['profile']!='protected_contextual_speech':
        raise ValueError('Expected protected speech carrier')
    z=h.check(reception/'radio'/native['direct_slots']['file'],speech['projection_sha256'])
    coords,words=observed(z)
    files=[];total=0
    for idx,r in enumerate(speech['files'],1):
        sr,wav=wavfile.read(h.check(reception/r['file'],r['sha256']))
        if sr!=32000 or wav.dtype!=np.int16 or len(wav)!=r['samples']:
            raise ValueError('Unexpected native output')
        result=wav.copy()
        start=r['first_native_tick']*20+r['first_slot']
        nclip=0
        for offset,length in r['received_ranges']:
            first=np.searchsorted(coords,start+offset)
            sl=slice(first,first+length)
            if not np.array_equal(coords[sl],start+offset+np.arange(length)):
                raise ValueError('Incorrect timing')
            grid=slice(640*offset,640*(offset+length))
            bins,sign,arms=h.render(words[sl],wav[grid],fit,arms=('matched',))
            result[grid],count=arms['matched']
            nclip+=count;total+=np.count_nonzero(sign)
        path=out/f'inactive-speech-{idx:03}.wav'
        wavfile.write(path,sr,result)
        files.append(dict(file=path.name,sha256=h.digest(path),baseline_sha256=r['sha256'],
                          first_native_word=start,received_ranges=r['received_ranges'],clipped=nclip,samples=len(result)))
    summary=dict(iq_sha256=report['iq_sha256'],consumed_pairs=report['consumed_sample_pairs'],
                 projection_sha256=speech['projection_sha256'],files=files,received_words=len(words),
                 contributing_words=int(total),protocol_sha256=h.PROTOCOL,fit_sha256=h.digest(h.HERE/'fit.json'),
                 confirmed_audio_words=report['verified_audio_words'],receiver_sha256=h.digest(Path(__file__)))
    h.save(out/'report.json',summary)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('iq',type=Path);p.add_argument('out',type=Path)
    p.add_argument('--dream',type=Path,default=h.ROOT/'work/dream-clear-control/dream')
    p.add_argument('--sample-rate',type=int)
    a=p.parse_args()
    with threadpool_limits(1):
        run(a.iq.resolve(),a.out.resolve(),a.dream.resolve(),a.sample_rate)
