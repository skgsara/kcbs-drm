"""Freeze a single carrier-synchronous AM reference using RF exclusively."""
import argparse
from hashlib import file_digest
import json
from pathlib import Path
import numpy as np
from scipy.signal import butter, csd, hilbert, sosfiltfilt, welch

HERE=Path(__file__).resolve().parent
PROTOCOL='6faf96586de62f757d4d21f590fc4c71c4eeac781109fed82f13a4552c61257d'
IQ='1ac44532df79af572e19fc87a6fb1a1b5b6410bedd13832d519ab7665d9c4ada'
FS=12000
TIMES=(6,12,19,38,51,54,57,76,95,114,133,152,171,190,209,228,247,266,285,296.8)
DELTA=-5.26-326/12800


def digest(p):
    with p.open('rb') as f:
        return file_digest(f,'sha256').hexdigest()


def dump(out,data):
    with out.open('x') as f:
        json.dump(data,f,indent=2,allow_nan=False)
        f.write('\n')


def filt(x,band,kind):
    return sosfiltfilt(butter(4,band,btype=kind,fs=FS,output='sos'),x)


def spectrum(x):
    return welch(x,fs=FS,nperseg=1024,noverlap=512,detrend=False)


def check_region(up,down,combined,carrier,raw):
    f,upper=spectrum(up)
    _,lower=spectrum(down)
    _,cross=csd(up,down,fs=FS,nperseg=1024,noverlap=512,detrend=False)
    _,total=spectrum(combined)
    c=[]
    for a,b in ((250,750),(750,1300),(1300,2000),(2000,3000)):
        band=(f>=a)&(f<b)
        denom=np.sqrt(upper[band].sum()*lower[band].sum())
        c.append(float(cross.real[band].sum()/max(denom,1e-30)))
    fc,p=welch(raw,fs=FS,nperseg=1024,noverlap=512,detrend=False,return_onesided=False)
    snr=float(10*np.log10(max(p[abs(fc)<=100].max(),1e-30)/max(np.median(p[(abs(fc)>=600)&(abs(fc)<=2000)]),1e-30)))
    modulation=float(np.std(combined)/max(np.median(abs(carrier)),1e-30))
    primary=total[(f>=250)&(f<3000)]
    concentration=float(np.convolve(primary,np.ones(4),'valid').max()/max(primary.sum(),1e-30))
    ok=snr>=15 and modulation>=.01 and sum(v>=.5 for v in c)>=3 and concentration<=.35
    return dict(real_cross_sideband_correlation=c,qualified_bands=sum(v>=.5 for v in c),carrier_db=snr,
                rms_over_carrier=modulation,strongest_four_bins_fraction=concentration,eligible=bool(ok))


def run(source,out):
    if digest(HERE/'protocol.md')!=PROTOCOL or digest(source)!=IQ:
        raise ValueError('AM source or registered RX changed')
    a=np.fromfile(source,'<c8')
    if len(a)!=300*FS or not np.isfinite(a).all():
        raise ValueError('Wrong IQ length or nonfinite samples')
    base=a*np.exp((2j*np.pi*54/FS)*np.arange(len(a)))
    carrier=filt(base,12,'lowpass')
    aligned=base*np.conj(carrier)/np.maximum(abs(carrier),1e-30)
    audio=filt(aligned,(70,5200),'bandpass')
    hilbert_q=hilbert(audio.imag).imag
    upper=audio.real-hilbert_q
    lower=audio.real+hilbert_q
    def guard(side):
        bins,psd=welch(side.reshape(300,FS),fs=FS,nperseg=1024,noverlap=512,detrend=False,axis=-1)
        return np.median(psd[:,(bins>=3900)&(bins<=4800)],axis=1)
    nu,nl=guard(upper),guard(lower)
    weights=np.clip(nl/np.maximum(nu+nl,1e-30),.1,.9)
    smooth=np.interp(np.arange(len(a)),FS*(np.arange(len(weights))+.5),weights)
    combined=filt(smooth*upper+(1-smooth)*lower,(100,3400),'bandpass')
    checks=[]
    for a,b in zip(TIMES[:-1],TIMES[1:]):
        v=slice(round((a+DELTA)*FS),round((b+DELTA)*FS))
        checks.append(dict(drm_seconds=[a,b],am_seconds=[a+DELTA,b+DELTA],
                      **check_region(upper[v],lower[v],combined[v],carrier[v],base[v])))
    np.save(out/'reference.npy',combined.astype('<f8'),allow_pickle=False)
    dump(out/'rf.json',dict(protocol_sha256=PROTOCOL,receiver_sha256=digest(Path(__file__)),iq_sha256=IQ,
         zero_delay=True,rate=FS,samples=len(combined),reference_sha256=digest(out/'reference.npy'),
         upper_weight_by_am_second=weights.tolist(),upper_weight_quantiles=np.quantile(weights,[0,.25,.5,.75,1]).tolist(),
         quality=checks))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('cf32',type=Path);p.add_argument('output_directory',type=Path)
    a=p.parse_args()
    a.output_directory.mkdir(parents=True,exist_ok=True)
    run(a.cf32,a.output_directory)
