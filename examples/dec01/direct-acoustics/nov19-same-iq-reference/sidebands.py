"""Identify a common source only when independently demodulated AM sidebands both reproduce it."""
import json
from pathlib import Path
import subprocess

import numpy as np
from scipy.signal import hilbert
import soundfile as sf
from threadpoolctl import threadpool_limits

from match import FS, TRACKS, condition, search
from receive import HERE, PROTOCOL, RATE, ROOT, WORK, checked, digest, filt, save

SECOND = '9522f9b83fe24c307e98ff7463b94bb16430df711cefacec1da8345e90540172'


def verdict(up,lo):
    if not (up['passes'] and lo['passes']):
        return dict(passes=False,reason='both independent sidebands must pass')
    hit = lambda r:{t['center'] for t in r['test'] if t['hit']}
    common = sorted(hit(up)&hit(lo))
    aligned = up['polarity']==lo['polarity'] and abs(up['delay_seconds']-lo['delay_seconds'])<=.040001
    return dict(passes=bool(aligned and len(common)>=4 and common[-1]-common[0]>=6),
                common_test_centers=common,consistent_polarity_and_delay=aligned)


def validate():
    rng = np.random.default_rng(2026120273)
    r = condition(rng.normal(size=36*12000))
    results = {}
    for scene in ('shared_source','independent'):
        branches=[]
        for side in range(2):
            y = condition(rng.normal(size=64*12000))
            start = int(14.733*FS)
            if scene=='shared_source':
                y[start:start+len(r)] += .27*r
            branches.append(search(r,y,np.ones(len(y),bool)))
        result = verdict(*branches)
        if bool(result['passes'])!=(scene=='shared_source'):
            raise ValueError(f'wrong two-branch control: {scene}')
        results[scene] = dict(verdict=result,upper=branches[0],lower=branches[1])
    return results


def branches(key,row):
    channel,fs = sf.read(WORK/(key+'-channel.wav'))
    if fs!=RATE or len(channel)!=row['samples']:
        raise ValueError('different channelization grid')
    base=(channel[:,0]+1j*channel[:,1])*np.exp(-2j*np.pi*row['center_relative_hz']*np.arange(len(channel))/fs)
    carrier=filt(base,12,'lowpass')
    aligned=base*np.conj(carrier)/np.maximum(abs(carrier),1e-30)
    audio=filt(aligned,(70,5200),'bandpass')
    q=hilbert(audio.imag).imag
    up,lo=audio.real-q,audio.real+q
    a,b=condition(up),condition(lo)
    valid=np.zeros(len(a),bool)
    for reg in row['regions']:
        valid[reg['start']*FS:reg['stop']*FS]=reg['carrier_db']>=25 and reg['rms_over_carrier']>=.05
    return a,b,valid


def evaluate():
    checked(HERE/'protocol.md',PROTOCOL)
    checked(HERE/'sideband-protocol.md',SECOND)
    positive=validate()
    rf=json.loads((WORK/'rf.json').read_bytes())
    references={}
    for name,(file,pin,_) in TRACKS.items():
        cmd=['ffmpeg','-v','error','-i',str(checked(ROOT/'examples/nov19'/file,pin)),'-ar','12000','-ac','1','-f','f64le','pipe:1']
        references[name]=condition(np.frombuffer(subprocess.check_output(cmd),'<f8'))
    pairs={}
    for k,record in rf['sources'].items():
        up,lo,valid=branches(k,record)
        for name,ref in references.items():
            result=[search(ref,track,valid) for track in (up,lo)]
            pairs[f'{name}-{k}']=dict(verdict=verdict(*result),correct_pair=TRACKS[name][2]==k,
                                      upper=result[0],lower=result[1],carrier_eligible_seconds=float(valid.sum()/FS))
            print('finished',name,k,flush=True)
    save(WORK/'sidebands.json',dict(protocol_sha256=SECOND,rf_receipt_sha256=digest(WORK/'rf.json'),
                                   code_sha256=digest(Path(__file__)),authored=positive,pairs=pairs))


if __name__=='__main__':
    with threadpool_limits(limits=1):
        evaluate()
