"""Export transient clicks from one normal KCBS listening delivery."""
import argparse
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.io import wavfile
from scipy.ndimage import binary_erosion
from scipy.signal import resample_poly

from measure import HERE,check,flux,hits,read


def extract(directory, name, start, words, output, detector):
    if start<0 or words<=0:
        raise ValueError('Start must be nonnegative and duration positive, in 20 ms words')
    report=read(directory/'report.json')
    entries={v['file']:v for v in report['music']['files']}
    item=entries[name]
    path=check(directory/item['file'],item['sha256'])
    rate,pcm=wavfile.read(path,mmap=True)
    n=item['timeline_slots']
    if rate!=32000 or pcm.dtype!=np.int16 or pcm.shape!=(n*640,) or start+words>n:
        raise ValueError('Invalid signed listening timeline or extract range')
    observed=np.zeros(n,bool)
    for first,length in item['received_ranges']:
        observed[first:first+length]=True
    margin=10 if detector=='learned' else 7
    safe=binary_erosion(observed,structure=np.ones(2*margin+1,bool))[start:start+words]
    # Two seconds of genuine WAV context fully covers the FIR and spectral median.
    lo=max(0,start-100); hi=min(n,start+words+100)
    samples=pcm[lo*640:hi*640]
    if samples.reshape(-1,640)[~observed[lo:hi]].any():
        raise ValueError('Nonzero samples in a missing native interval')
    x=resample_poly(samples.astype(float)/32768,1,2)
    if detector=='learned':
        from studio import feature
        model=check(HERE/'onset-model.npz','ee55e38fdee27cd3fd5377e4b97206de48cb9ebed453b8295a5992b88ac19e44')
        with np.load(model,allow_pickle=False) as m:
            features=feature(x,(start-lo)/50,words)
            strength=((features-m['mean'])/m['scale'])@m['coeff']
    else:
        strength=flux(x,(start-lo)/50,words,True)
    hit=hits(strength,safe)
    click=np.rint(11000*np.sin(2*np.pi*1100*np.arange(640)/32000)*np.hanning(640)).astype('<i2')
    y=np.zeros((words,640),dtype='<i2')
    y[hit]=click
    with output.open('xb') as f:
        sf.write(f,y.ravel(),32000,subtype='PCM_16',format='FLAC')
    return int(hit.sum())


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('listening',type=Path,help='normal listening output containing report.json')
    p.add_argument('output',type=Path,help='new output FLAC')
    p.add_argument('--part',default='music-001.wav',help='music WAV listed in report.json')
    p.add_argument('--start-word',type=int,default=0,help='zero-based word within that WAV')
    p.add_argument('--words',type=int,required=True,help='number of 20 ms words to extract')
    p.add_argument('--detector',choices=('fixed','learned'),default='fixed')
    a=p.parse_args()
    print(extract(a.listening,a.part,a.start_word,a.words,a.output,a.detector),'received transient clicks')
