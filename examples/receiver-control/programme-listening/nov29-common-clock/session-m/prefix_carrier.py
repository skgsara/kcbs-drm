"""Test the carrier independently selected in the first 28 seconds."""
from pathlib import Path
import sys

import numpy as np
from scipy import signal
from scipy.io import wavfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from evaluate import HELD, am_health
from reference import baseband, filtered
from listen import digest, read, save


def main(work):
    src=work/'recordings/7l4iou/part-01.flac'
    assert digest(src)==read(work/'recordings/7l4iou/parts.json')['parts'][0]['sha256']
    earlier=read(HERE.parent/'reference-access/results.json')['analogue_sample']
    fixed=earlier['carrier_relative_hz']
    old=read(work/'recordings/offline-am/7l4iou/am.json')
    assert earlier['passed'] and fixed==0. and old['hz_relative_to_6100']==-87.
    raw=baseband(src)
    pilot=filtered(raw,12)
    aligned=raw*np.conj(pilot)/np.maximum(abs(pilot),1e-20)
    re=filtered(aligned.real,75,3750)
    quadrature=signal.hilbert(filtered(aligned.imag,75,3750)).imag
    full=filtered(re-quadrature,100,3400)
    floats={'upper':full,'upper-common':filtered(full,200,1400),
            'lower-common':filtered(filtered(re+quadrature,100,3400),200,1400)}
    f,power=signal.welch(raw,12000,nperseg=12000,noverlap=6000,return_onesided=False,detrend=False)
    floor=np.median(power[(abs(f-fixed)>50)&(abs(f-fixed)<250)])
    db={str(h):float(10*np.log10(power[f==h].item()/floor)) for h in (0,-87)}
    prior={}
    for key in ('upper','upper-common','lower-common'):
        path=work/'recordings/offline-am/7l4iou'/(key+'.wav')
        assert digest(path)==old['tracks'][key]['wav_sha256']
        _,prior[key]=wavfile.read(path,mmap=True)
    scores={}
    for label,tracks in [('prefix_zero_hz',floats),('full_minus87_hz',prior)]:
        scores[label]={f'{a}-{b}':am_health(tracks,a,b) for a,b in HELD}
    passed=any(v['passed'] for v in scores['prefix_zero_hz'].values())
    result=dict(protocol_sha256=digest(HERE/'prefix-carrier.md'),code_sha256=digest(Path(__file__)),
                primary_result_sha256=digest(HERE/'results.json'),fixed_hz=fixed,
                carrier_db_above_shared_local_median=db,held_unshifted=scores,passed=passed)
    if passed:
        dest=work/'fixed-carrier-reference';dest.mkdir(exist_ok=True)
        tracks={}
        for k,v in floats.items():
            scale=.92*32767/max(abs(v))
            path=dest/(k+'.wav')
            wavfile.write(path,12000,np.rint(v*scale).astype('<i2'))
            tracks[k]=dict(wav_sha256=digest(path),scale=float(scale),samples=len(v))
        save(dest/'am.json',dict(survey_sha256=digest(HERE.parent/'reference-access/results.json'),source_sha256=digest(src),
                                hz_relative_to_6100=fixed,tracks=tracks))
    save(HERE/'prefix-carrier.json',result)
    print(passed)

if __name__=='__main__':
    main(Path(sys.argv[1]))
