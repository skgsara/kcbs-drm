"""Apply the frozen single-component speech correction to an ordinary IQ reception."""
import argparse
from pathlib import Path
import subprocess
import sys

import numpy as np
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

import envelope as h
from predict import FIT,model

sys.path.insert(0,str(h.ROOT/'scripts'))
from estimate_kcbs_speech import observed


def run(iq,out,dream,sample_rate):
    out.mkdir(parents=True,exist_ok=False)
    playback=out/'reception'
    args=[sys.executable,'-B',str(h.ROOT/'scripts/listen_kcbs_iq.py'),str(iq),str(playback),'--contextual-speech','--dream',str(dream)]
    if sample_rate:
        args+=['--sample-rate',str(sample_rate)]
    with (out/'receive.log').open('wb') as log:
        subprocess.run(args,stdout=log,stderr=subprocess.STDOUT,check=True)
    summary=h.read(playback/'report.json')
    protected=summary['speech']
    if protected['profile']!='protected_contextual_speech':
        raise ValueError('Different parent waveform estimator')
    if not protected['files']:
        raise ValueError('No source speech estimates were decoded')
    native=h.read(h.check(playback/summary['receiver_report'],summary['receiver_report_sha256']))
    projection=h.check(playback/'radio'/native['direct_slots']['file'],protected['projection_sha256'])
    coords,words=observed(projection)
    v,dose,m=model()
    output=[]
    for i,row in enumerate(protected['files']):
        sr,source=wavfile.read(h.check(playback/row['file'],row['sha256']))
        if sr!=32000 or len(source)!=row['samples'] or len(source)%640:
            raise ValueError('Invalid native timeline')
        result=np.zeros_like(source)
        start=row['first_native_tick']*20+row['first_slot']
        nclipped=0
        for lo,hi in row['received_ranges']:
            native_start=int(np.searchsorted(coords,start+lo))
            cut=slice(native_start,native_start+hi-lo)
            if not np.array_equal(coords[cut],np.arange(start+lo,start+hi)):
                raise ValueError('Observed and generated native clocks disagree')
            p=source[lo*640:hi*640]
            x,y=h.design(words[cut],h.bands(p))
            delta=h.predict(np.column_stack((x,y)),m['direct'])
            result[lo*640:hi*640],n=h.render(p,delta,v,dose)
            nclipped+=n
        path=out/f'candidate-{i+1:03d}.wav'
        wavfile.write(path,sr,result)
        output.append(dict(file=path.name,sha256=h.digest(path),samples=len(result),clipped=nclipped,
                           first_native_word=start,received_ranges=row['received_ranges'],protected_sha256=row['sha256']))
    h.save(out/'report.json',dict(protocol_sha256=h.PROTO,fit_sha256=FIT,iq_sha256=summary['iq_sha256'],
        implementation_sha256=h.digest(Path(__file__)),native_source_sha256=h.digest(projection),
        services=summary['services'],crc_valid_packets=protected['crc_valid_packets'],files=output))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('iq',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--dream',type=Path,default=h.ROOT/'work/dream-clear-control/dream')
    p.add_argument('--sample-rate',type=int)
    args=p.parse_args()
    with threadpool_limits(1):
        run(args.iq.resolve(),args.out.resolve(),args.dream.resolve(),args.sample_rate)
