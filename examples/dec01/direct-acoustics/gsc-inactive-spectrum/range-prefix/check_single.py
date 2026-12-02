"""Compare a fresh single-IQ listening run to every sealed unit-shape coordinate and sample."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.fft import dct
from scipy.io import wavfile

from probe import HERE,OUT,digest


def check(folder):
    rec=json.loads((folder/'report.json').read_bytes())
    registered=json.loads((HERE/'sealed.json').read_bytes())
    archive=OUT/'nov28-certified.npz'
    assert digest(archive)==registered['archive']
    assert rec['source_sha256']=='0972ce82793b2559d6c21299f555b4db0776f7b8e349da3e6dabf1426537a7a0'
    assert rec['source_projection']=='a137bf937225c6ccb82d09fa8f7afd2426a6f0cb779ac54a14726b861e30e22e'
    assert digest(folder/rec['archive'])==rec['archive_sha256']
    wav,=rec['unit_waveforms']
    assert digest(folder/wav['file'])==wav['sha256']
    with np.load(archive) as r,np.load(folder/rec['archive']) as fresh:
        anchors=r['98_3_full_affine']
        active=np.linalg.norm(anchors,axis=1)>1e-7
        np.testing.assert_array_equal(fresh['native'],r['98_3_native'][active])
        max_error=float(np.max(abs(fresh['common_unit_projection']-anchors[active])))
        assert max_error<1e-10
        fs,samples=wavfile.read(folder/wav['file'])
        assert fs==12800 and len(samples)==wav['samples']
        wave=np.zeros((len(samples)//256,256))
        wave[r['98_3_native']-rec['native_origin'],80:96]=anchors
        expected=np.rint(.8*32767*dct(wave,type=4,norm='ortho',axis=1)).astype('<i2').ravel()
        np.testing.assert_array_equal(samples,expected)
    return dict(**rec,archive_coordinates_match=True,max_independent_direction_error=max_error,
                exact_waveform_samples=len(samples),receiver_sha256=digest(HERE/'single_iq.py'),
                verification_sha256=digest(Path(__file__)))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('receipt',type=Path)
    args=p.parse_args()
    result=check(args.folder)
    with args.receipt.open('x') as out:
        json.dump(result,out,indent=2)
        out.write('\n')
