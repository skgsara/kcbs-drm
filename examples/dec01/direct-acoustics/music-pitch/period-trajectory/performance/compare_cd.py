"""Compare the sealed single-IQ musical repeat-rate waveform to its published performance."""
import argparse
from hashlib import file_digest
import json
from math import gcd
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, correlate, resample_poly, sosfiltfilt
import soundfile as sf

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import score_period as analysis
from predict import ROOT, WORK, digest, fit, write_json
from score import chroma

FLAC_SHA1='b11333861dd79fb1c423e5acfecba51e8f9c2973'


def read_mono(path):
    with path.open('rb') as f:
        if file_digest(f,'sha1').hexdigest()!=FLAC_SHA1:
            raise ValueError('unexpected 1991 track')
    snd,rate=sf.read(path,always_2d=True)
    factor=gcd(rate,32000)
    return resample_poly(snd.mean(axis=1),32000//factor,rate//factor)*32768,rate


def align(cd16,historical):
    filt=butter(4,(75,3500),btype='bandpass',fs=16000,output='sos')
    cd=sosfiltfilt(filt,cd16)
    radio=sosfiltfilt(filt,historical.astype(float))
    start,end=round(1.60*16000),5*16000
    query=radio[start:end]
    query-=query.mean()
    center=round(123.64*16000)
    first=center-8000
    area=cd[first:center+8000+len(query)]
    r=correlate(area,query,mode='valid',method='fft')
    cumulative=np.r_[0,np.cumsum(area)]
    power=np.r_[0,np.cumsum(area**2)]
    norm=power[len(query):]-power[:-len(query)]-(cumulative[len(query):]-cumulative[:-len(query)])**2/len(query)
    r=r/np.sqrt(np.maximum(norm*sum(query**2),1e-16))
    peak=int(np.argmax(abs(r)))
    offset=first+peak-start
    sign=float(np.sign(r[peak]))
    held=[]
    for start,end in [(5.2,11.2),(11.2,17.2)]:
        a,b=round(start*16000),round(end*16000)
        held.append(float(np.corrcoef(radio[a:b],sign*cd[a+offset:b+offset])[0,1]))
    return offset,dict(sample_rate=16000,cd_minus_radio_samples=offset,cd_minus_radio_seconds=offset/16000,
                       fit_signed_correlation=float(r[peak]),fixed_polarity=sign,heldout_signed_correlations=held)


def run(cdpath,out):
    seal=json.loads((WORK/'forecast/forecast.json').read_bytes())
    with np.load(fit.prior.verified(WORK/'forecast/3205.npz',seal['forecasts']['3205']['sha256'])) as z:
        pred={k:z[k] for k in z.files}
    primary=analysis.ROOT/'examples/nov27/fully-supplied-12s.wav'
    fit.prior.verified(primary,'e0e60f6b4cb9f24a214e94c1c47fd0602d4fff86a6a6f73f3733d3e85c1754c0')
    with TemporaryDirectory() as d:
        hist=Path(d)/'published.wav'
        subprocess.run([sys.executable,'-B',str(ROOT/'examples/nov27/replay.py'),'--out',str(hist)],check=True,capture_output=True)
        sr,historical=wavfile.read(hist)
        if sr!=16000 or len(historical)!=480000:
            raise ValueError('unmatched historical tape')
        radio_sha=digest(hist)
    osc_file=WORK/'3205-repeat-rate.wav'
    s,osc=wavfile.read(osc_file)
    if s!=32000 or not np.array_equal(osc,pred['waveform']):
        raise ValueError('sonification differs from forecast')
    coarse_path=fit.BASE/'music-donor-spectrum/nov27-3205-seven-donor-estimate.wav'
    s,coarse=wavfile.read(coarse_path)
    if s!=32000 or coarse.shape!=osc.shape or coarse.dtype!=np.int16:
        raise ValueError('wrong coarse benchmark')
    cd,original_rate=read_mono(cdpath)
    offset,clock=align(resample_poly(cd,1,2),historical)
    lo=2*(offset+83200)
    sample=cd[lo:lo+len(osc)]
    if len(sample)!=384000:
        raise ValueError('CD excerpt length differs')
    rate,canonical=wavfile.read(primary)
    if rate!=16000 or not np.array_equal(canonical,historical[83200:275200]):
        raise ValueError('historical segment differs')
    result={}
    for name,y in [('performance',sample),('historic',resample_poly(canonical.astype(float),2,1))]:
        target=chroma.chroma(y)
        result[name]={k:chroma.compare(target,chroma.chroma(w)) for k,w in [('estimated_period_audio',osc),('coarse_music_audio',coarse)]}
    write_json(out,dict(protocol_sha256=digest(HERE/'protocol.md'),scorer_sha256=digest(Path(__file__)),cd_sha256=digest(cdpath),
              cd_declared_sha1=FLAC_SHA1,cd_original_sample_rate=original_rate,registration_clock=clock,
              historical_30s_wav_sha256=radio_sha,single_iq_wav_sha256=digest(osc_file),coarse_receiver_sha256=digest(coarse_path),
              cd_repeat_rate=analysis.compare(sample,32000,pred),chroma=result))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('original_cd_flac',type=Path);p.add_argument('fresh_output',type=Path)
    a=p.parse_args()
    run(a.original_cd_flac,a.fresh_output)
