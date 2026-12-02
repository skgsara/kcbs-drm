"""Score the frozen signed forecasts, with comparison-only independent CD and stock PCM."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfiltfilt

from forecast_bass import HERE, WORK, SR, HOP, WINDOW, FREQ, PROTOCOL, digest, fit, frames, raw, write_json
from predict import periods
from score_harmonic import read_stock
from compare_cd import read_mono
import measure as prior

ARMS = ('candidate','shifted','base','previous')
BASS = (FREQ>=50) & (FREQ<350)
ANCHOR = (FREQ>=500) & (FREQ<4000)


def spectra(x):
    return abs(np.fft.rfft(frames(np.asarray(x,dtype=float)) * WINDOW,axis=1))


def active(x):
    return np.mean(np.asarray(x,dtype=float).reshape(-1,HOP)**2,axis=1) > (32768*10**(-60/20))**2


def full_distance(wave,target,keep):
    # Match the original signed-frame, 50 to <8000 Hz metric exactly.
    win=np.hanning(HOP).astype('f4')
    def db(x):
        a=np.asarray(x,dtype='f4').reshape(-1,HOP)[keep]
        return 20*np.log10(abs(np.fft.rfft(a*win,axis=1))+1)
    d=(db(wave)-db(target))[:,1:160]
    return float(np.mean(np.sqrt(np.mean(d**2,axis=1))))


def group(waves,target,stock,cd=False):
    keep=active(target)
    target_spec=spectra(target)
    gain=1.
    if cd:
        base=spectra(waves['base'])
        gain=float(np.sqrt(np.sum(base[:,ANCHOR]**2)/np.sum(target_spec[:,ANCHOR]**2)))
    scaled=np.asarray(target,dtype=float)*gain
    truth_db=20*np.log10(1+target_spec[keep][:,BASS]*gain)
    f,confidence,rms=periods(target,SR)
    mask=(confidence>=.55)&(rms>rms.max()*10**(-50/20))
    ref_keep=active(stock)
    bandpass=butter(4,(40,350),fs=SR,btype='bandpass',output='sos')
    arms={}
    for name,y in waves.items():
        m=spectra(y)[keep][:,BASS]
        def error(x):
            got=periods(x,SR)[0]
            cents=np.abs(1200*np.log2(got[mask]/f[mask]))
            hits=int((cents<=100).sum())
            return dict(within_semitone=hits,frac=hits/int(mask.sum()),median_cents=float(np.median(cents)))
        arms[name]=dict(bass_lsd_db=float(np.mean(np.sqrt(np.mean((20*np.log10(1+m)-truth_db)**2,axis=1)))),
                        full_stock_lsd_db=full_distance(y,stock,ref_keep),
                        full_reference_lsd_db=full_distance(y,scaled,keep),full_period=error(y),
                        bass_period=error(sosfiltfilt(bandpass,y.astype(float))),
                        rail_samples=int(np.sum((y==-32768)|(y==32767))))
    return dict(words=len(f),active_words=int(keep.sum()),active_stock_words=int(ref_keep.sum()),
                reference_reliable_words=int(mask.sum()),common_reference_gain=gain,arms=arms)


def load_forecasts(src,pin):
    seal=fit.load(src/'forecast.json',pin)
    if seal['protocol_sha256']!=PROTOCOL or len(seal['sources'])!=6 or len(seal['donors'])!=7:
        raise ValueError('Incomplete forecast')
    data={}
    for name,r in seal['sources'].items():
        with np.load(fit.prior.verified(src/r['file'],r['sha256']),allow_pickle=False) as z:
            waves={k:z[k] for k in ARMS}
        for k,y in waves.items():
            if y.dtype!=np.dtype('<i2') or y.shape!=(640*r['complete_words'],) or raw(y)!=r['signed_pcm_sha256'][k]:
                raise ValueError('Signed PCM seal mismatch')
        data[name]=waves
    for a,b in [('mixed-a','mixed-b'),('fresh-a','fresh-b'),('3205','6140')]:
        for k in ARMS:
            np.testing.assert_array_equal(data[a][k],data[b][k])
    return data


def history():
    # Keep the unchanged, public comparison decoder in its own import environment.
    with TemporaryDirectory() as tmp:
        path=Path(tmp)/'radio.npy'
        tool=fit.HERE.parents[1]/'on-air-music-quality'
        code="""import sys,numpy as np
from evaluate import reference
ids,_,pcm,_,_,_=reference()
assert np.array_equal(ids[260:860],np.arange(2631293400,2631294000))
np.save(sys.argv[1], pcm.reshape(-1,640)[260:860].ravel())"""
        subprocess.run([sys.executable,'-B','-c',code,path],cwd=tool,check=True)
        return np.load(path,allow_pickle=False)


def run(src,pin,out):
    data=load_forecasts(src,pin)
    # References enter only after the complete six-file seal check.
    a,b=read_stock()
    stock=history()
    align=fit.load(WORK/'performance/results.json','c475b01f11c58e4610224dcd9289c4e050770ad88fecee869413eb4e8d2aa212')
    cd,_=read_mono(WORK/'performance/track01.flac')
    first=2*(align['registration_clock']['cd_minus_radio_samples']+83200)
    cd=cd[first:first+384000]
    result={}
    for name,ref,cuts in [('mixed-a',a,prior.MIXED_CUTS),('fresh-a',b,prior.FRESH_CUTS)]:
        for key,(lo,hi) in cuts.items():
            waves={k:y[lo*640:hi*640] for k,y in data[name].items()}
            target=ref[lo:hi].ravel()
            result[key]=group(waves,target,target)
    radio=group(data['3205'],cd,stock,cd=True)
    if abs(radio['arms']['base']['full_stock_lsd_db']-9.62377)>.0001:
        raise ValueError('Published 7-donor spectral score failed to reproduce')
    med={}
    for arm in ['candidate','shifted','previous']:
        d={}
        for key in ['bass_lsd_db','full_stock_lsd_db','full_period','bass_period']:
            def value(r,k):
                v=r['arms'][k][key]
                return v['frac'] if isinstance(v,dict) else v
            d[key]=float(np.median([value(r,arm)-value(r,'base') for r in result.values()]))
        med[arm]=d
    c,s,base=(radio['arms'][k] for k in ('candidate','shifted','base'))
    checks=dict(radio_bass_vs_base=c['bass_lsd_db']<base['bass_lsd_db'],
                radio_bass_vs_shift=c['bass_lsd_db']<s['bass_lsd_db'],
                median_authored_bass_vs_base=med['candidate']['bass_lsd_db']<0,
                radio_full_period_vs_base=c['full_period']['within_semitone']>base['full_period']['within_semitone'],
                median_authored_full_period_vs_base=med['candidate']['full_period']>0,
                radio_stock_full_within_tolerance=c['full_stock_lsd_db']-base['full_stock_lsd_db']<=.10,
                median_authored_stock_full_within_tolerance=med['candidate']['full_stock_lsd_db']<=.10)
    result['radio']=radio
    write_json(out,dict(protocol_sha256=PROTOCOL,forecast_sha256=pin,scorer_sha256=digest(Path(__file__)),
                        cd_excerpt_first_sample_32k=first,cd_excerpt_sha256=raw(cd),stock_12s_sha256=raw(stock),
                        scores=result,median_authored_paired_deltas=med,gates=checks,passes_all=all(checks.values())))
    if all(checks.values()):
        wavfile.write(out.parent/'3205-estimated-bass-mix.wav',32000,data['3205']['candidate'])


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('forecasts',type=Path)
    p.add_argument('manifest_sha256')
    p.add_argument('result',type=Path)
    args=p.parse_args()
    run(args.forecasts,args.manifest_sha256,args.result)
