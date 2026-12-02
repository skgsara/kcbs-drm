"""Check the receiver model, native high-band directions, external guard and one-IQ reproduction."""
import argparse
from pathlib import Path

import numpy as np
from scipy.fft import dct
from scipy.io import wavfile
import inactive as h


def algebra():
    impulse=h.basis(0)
    expected=np.eye(256)[112:144]
    np.testing.assert_allclose(dct(impulse,type=4,norm='ortho',axis=1),expected,atol=4e-14)
    for lag in range(1,9):
        b=h.basis(lag)
        assert not np.any(b[:,:lag])
        p=impulse[:,:-lag]
        np.testing.assert_allclose(b[:,lag:],p/np.linalg.norm(p,axis=1,keepdims=True),atol=4e-14)
    rows=h.get(h.STUDIES/'rank-one-envelope/donors.json')['sources']
    w=np.load(h.pinned(rows['s01']['words']))[:2600]
    silent=np.zeros(len(w)*640,dtype='<i2')
    synthetic={'groups':{str(g):dict(delay=delay,weights=[1600.,0,0,0],maximum=1600) for g,delay in [(7,1),(8,8)]}}
    bins,sign,arms=h.render(w,silent,synthetic)
    assert (bins[sign!=0]//16==7).any() and (bins[sign!=0]//16==8).any()
    np.testing.assert_array_equal(arms['matched'][0],-arms['flipped'][0])
    assert not np.array_equal(arms['matched'][0],arms['displaced'][0])
    for wave,num in arms.values():
        assert num==0 and not np.any(wave.reshape(-1,640)[sign==0])
    no_observations=np.zeros((5,33),np.uint8)
    source=np.zeros(5*640,np.int16)
    source[21]=-32768
    b,s,o=h.render(no_observations,source,synthetic)
    assert not np.any(s) and np.all(b==-1)
    for wave,clip in o.values():
        assert not clip
        np.testing.assert_array_equal(wave,source)
    return dict(orthonormal_exact_bins_112_143=True,all_eight_causal_delays_agree=True,synthetic_sign_flip_sample_exact=True,
                synthetic_displacement_changes_wav=True,all_inactive_untouched=True,signed_rail_preserved=True)


def replay():
    d=h.WORK/'replay'
    receipt=h.get(d/'report.json')
    row=h.get(h.HERE/'sealed.json')['sources']['nov28']
    f,=receipt['files']
    assert f['received_ranges']==[[0,14840]] and receipt['contributing_words']==3326
    assert f['sha256']==row['files']['matched']['sha256']
    assert f['baseline_sha256']==row['files']['source']['sha256']
    assert receipt['projection_sha256']==row['projection']['sha256'] and receipt['iq_sha256']==row['iq_sha256']
    sr,signal=wavfile.read(h.check(d/f['file'],f['sha256']))
    sr2,base=wavfile.read(h.pinned(row['files']['source']))
    assert sr2==sr==32000 and len(base)==len(signal)==14840*640
    with np.load(h.pinned(row['fields'])) as z:
        sign=z['sign']
    np.testing.assert_array_equal(signal.reshape(-1,640)[sign==0],base.reshape(-1,640)[sign==0])
    difference=signal.astype(float)-base.astype(float)
    cuts={}
    for a,b in [(57,76),(95,114)]:
        sl=slice(a*32000,b*32000)
        path=h.HERE/f'nov28-{a}-{b}-overlay.wav'
        wavfile.write(path,sr,signal[sl])
        existing=h.STUDIES/f'contextual-speech/waveform-objective/headroom/nov28-{a}-{b}.wav'
        rate,older=wavfile.read(existing)
        assert rate==sr
        np.testing.assert_array_equal(older,base[sl])
        delta=difference[sl]
        cuts[f'{a}-{b}']=dict(verified_baseline=h.entry(existing),overlay=h.entry(path),signed_words=int(np.count_nonzero(sign[a*50:b*50])),
                                peak_delta=int(np.max(abs(delta))),rms_delta=float(np.sqrt(np.mean(delta**2))))
    return dict(**receipt,all_ineligible_samples_exact=True,all_full_forecast_pcm_samples_exact=True,
                changed_samples=int(np.count_nonzero(difference)),excerpts=cuts)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--with-replay',action='store_true')
    arg=p.parse_args()
    h.registration()
    result=algebra()
    if arg.with_replay:
        result['one_iq_replay']=replay()
    result['protocol_sha256']=h.PROTOCOL
    result['verification_sha256']=h.digest(Path(__file__))
    h.save(h.HERE/('verification.json' if arg.with_replay else 'algebra.json'),result)
