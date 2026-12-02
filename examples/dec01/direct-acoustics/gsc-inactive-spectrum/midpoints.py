"""Freeze unity-gain signed midpoint WAVs before the independently timed AM magnitude comparison."""
import json
from pathlib import Path
import numpy as np
from scipy.fft import dct
from scipy.io import wavfile
from scipy.signal import resample_poly
from scipy.stats import rankdata
import soundfile as sf

from receive import HERE,WORK,digest
from score import raw_measures

def freeze():
    folder=WORK/'ordinary-final-nov28'
    report=json.loads((folder/'report.json').read_bytes())
    source=folder/report['direct_gsc_inactive_pulses']['file']
    old=json.loads((WORK/'sealed.json').read_bytes())['sources']['nov28-cf32']
    direct=folder/report['direct_slots']['file']
    assert digest(direct)==old['projection_sha256']
    origin=old['native_origin']
    uses={}
    with np.load(source) as z, np.load(WORK/'nov28-cf32.npz') as original:
        native=20*z['ticks'].astype(np.int64)+z['slots']
        np.testing.assert_array_equal(native,original['native'])
        for key in ('rank','group','physical_bin','pulse'):
            np.testing.assert_array_equal(z[key],original[key])
        assert z['final_core_bound_mask'].sum()==615
        for a,b in ((57,76),(95,114)):
            first=origin+a*50
            local=native-first
            k=(local>=0)&(local<(b-a)*50)&z['final_core_bound_mask']
            signed=z['difference_bounds'][k].astype(float).mean(axis=1)
            idx=z['physical_bin'][k]
            np.testing.assert_array_equal(np.sign(signed),z['pulse'][k])
            shape=np.zeros(((b-a)*50,256))
            shape[local[k],idx]=signed
            wave=dct(shape,type=4,norm='ortho',axis=1)
            audio=np.rint(wave)
            rails=int(((audio<-32768)|(audio>32767)).sum())
            assert rails==0
            label=f'{a}-{b}'
            path=HERE/f'nov28-{label}-core-midpoints.wav'
            wavfile.write(path,12800,audio.astype('<i2').ravel())
            values=WORK/(label+'-core-midpoints.npz')
            np.savez_compressed(values,native=native[k],physical_bin=idx,signed=signed,difference_bounds=z['difference_bounds'][k])
            uses[label]=dict(wav=path.name,wav_sha256=digest(path),fields=values.name,fields_sha256=digest(values),
                             words=int(k.sum()),silent_words=int((b-a)*50-k.sum()),samples=wave.size,
                             peak_s16=int(np.max(abs(audio))),saturated_samples=rails)
    seal=dict(protocol_sha256=digest(HERE/'midpoint-protocol.md'),source_archive_sha256=digest(source),
              normal_direct_sha256=digest(direct),origin=origin,uses=uses)
    payload=json.dumps(seal,sort_keys=True,indent=2)+'\n'
    (WORK/'midpoint-seal.json').write_text(payload)
    (HERE/'midpoint-seal.json').write_text(payload)
    return seal


def correlations(spectrum,idx,signed):
    target=spectrum[np.arange(len(idx)),idx]
    k=(signed!=0)&(target!=0)
    x,y=np.log(abs(signed[k])),np.log(abs(target[k]))
    return dict(nonzero_am_coefficients=int(k.sum()),log_magnitude_pearson=float(np.corrcoef(x,y)[0,1]),
                magnitude_spearman=float(np.corrcoef(rankdata(x),rankdata(y))[0,1]),
                signed_coefficient_cosine=float(signed@target/(np.linalg.norm(signed)*np.linalg.norm(target))),
                **raw_measures(spectrum,idx,np.sign(signed)))


def compare():
    path=WORK/'midpoint-seal.json'
    seal=json.loads(path.read_bytes())
    for k,meta in seal['uses'].items():
        assert digest(HERE/meta['wav'])==meta['wav_sha256'] and digest(WORK/meta['fields'])==meta['fields_sha256']
    am=WORK.parent/'simulcast-validation/comparison/6100.wav'
    assert digest(am)=='c9215072c875deea703b21b0ea4a9072ccbb3ec09ab720e87a7fda404207049a'
    y,fs=sf.read(am);assert fs==12000
    y=resample_poly(y,16,15)
    result={}
    for key,m in seal['uses'].items():
        with np.load(WORK/m['fields']) as source:
            t=(source['native']-seal['origin'])[:,None]*256-67328-326+np.arange(256)
            idx,signed=source['physical_bin'],source['signed']
        observed=dct(y[t],type=4,norm='ortho',axis=1)
        shifted=dct(y[t+64000],type=4,norm='ortho',axis=1)
        n=len(idx)//2
        result[key]=dict(matched=correlations(observed,idx,signed),
                         shifted_fields=correlations(observed,np.roll(idx,n),np.roll(signed,n)),
                         five_seconds_late=correlations(shifted,idx,signed))
    (HERE/'midpoint-results.json').write_text(json.dumps(dict(seal_sha256=digest(path),am_sha256=digest(am),
            windows=result),sort_keys=True,indent=2)+'\n')


if __name__=='__main__':
    freeze()
    compare()
