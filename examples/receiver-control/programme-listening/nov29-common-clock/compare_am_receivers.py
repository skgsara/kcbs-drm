"""Confirm two-site AM modulation at an independently timed held clock."""
from pathlib import Path
import sys
import numpy as np
from scipy.io import wavfile
from scipy.signal import correlate
from fetch import HERE, SITES
from listen import digest, read, save
from evaluate import correlation

PIN='e97701a340a583a97fad259f8c69914e8e37ffca70c7385c25d5d11199bdfe0e'


def main(source):
    assert digest(HERE/'am-comparison.md')==PIN
    tracks=[];starts=[];pins=[]
    for site in SITES:
        meta=read(source/'digital-results'/site/'input.json')
        offset,ns=meta['clock']['first_direct_pair_and_ns']
        starts.append(ns-round(offset*1e9/48000))
        folder=source/'recordings/offline-am'/site
        f=folder/'upper-common.wav'
        assert digest(f)==read(folder/'am.json')['tracks']['upper-common']['wav_sha256']
        rate,pcm=wavfile.read(f)
        assert rate==12000
        tracks.append(pcm.astype(float));pins.append(digest(f))
    x,y=tracks
    clock=round((starts[0]-starts[1])*rate/1e9)
    lo,hi=10*rate,50*rate
    residual=np.arange(-240,241)
    # For each offset, the numerator uses centred Edogawa audio and the varying
    # Yokohama slice. Its exact norm comes from two rolling cumulative sums.
    xx=x[lo:hi]-x[lo:hi].mean()
    yy=y[lo+clock-240:hi+clock+240]
    moving=np.r_[0,np.cumsum(yy)];power=np.r_[0,np.cumsum(yy**2)]
    n=len(xx);mean=moving[n:]-moving[:-n]
    norm=np.sqrt(power[n:]-power[:-n]-mean*mean/n)
    corr=correlate(yy,xx,mode='valid',method='fft')/(norm*np.linalg.norm(xx))
    off=clock+int(residual[np.argmax(corr)])
    real=[];shift=[]
    for start in range(70*rate,290*rate,2*rate):
        target=x[start:start+2*rate]
        real.append(correlation(target,y[start+off:start+off+2*rate]))
        shift.append(correlation(target,y[start+off+5*rate:start+off+7*rate]))
    delta=np.array(real)-shift
    save(HERE/'am-comparison.json',dict(protocol=PIN,code=digest(Path(__file__)),track_sha256=pins,
         sample_start_unix_ns=starts,rate=rate,timestamp_prediction_samples=clock,selected_offset_samples=off,
         residual_ms=1000*(off-clock)/rate,training_r=float(max(corr)),held_cells=len(real),
         matched_percentiles=np.percentile(real,[10,50,90]).tolist(),control_percentiles=np.percentile(shift,[10,50,90]).tolist(),
         median_advantage=float(np.median(delta)),passed=bool(np.median(real)>=.5 and np.median(delta)>=.2)))


if __name__=='__main__':
    main(Path(sys.argv[1]))
