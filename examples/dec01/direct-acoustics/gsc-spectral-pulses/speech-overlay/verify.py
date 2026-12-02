"""Independent algebra and locality checks using a registered training source."""
import numpy as np
from scipy.fft import dct
from scipy.io import wavfile

import overlay as h


def run():
    folder=h.WORK.parents[1]/'north-korean-narration'
    words=np.load(folder/'prepared/flats/words.npy')
    sr,speech=wavfile.read(folder/'baseline/flats/protected.wav')
    assert sr==32000
    old=h.read(h.HERE.parent/'results.json')['complete_known_inputs']['flats']
    test={'bands':[{'weights':[3000.,0.,0.,0.],'maximum':3000.}]*2}
    silent=np.zeros_like(speech)
    p,arms=h.predict(silent,words,test)
    assert p[:,16:].any(axis=1).sum()==old['signed_400_800_nonzero_words']
    assert p[:,:16].any(axis=1).sum()==old['signed_0_400_words']
    np.testing.assert_array_equal(arms['flipped'][0],-arms['matched'][0])
    assert np.any(arms['matched'][0]!=arms['displaced'][0])
    assert all(n==0 for _,n in arms.values())
    assert not np.any(arms['matched'][0].reshape(-1,640)[~p.any(axis=1)])

    # Independently sum signed basis functions with the analytical DCT-IV matrix.
    idx=np.arange(256)+.5
    basis=np.cos(np.pi/256*(np.arange(32)[:,None]+.5)*idx[None,:])*np.sqrt(2/256)
    gold=np.fromfile(h.WORK.parent/'basis.f32','<f4').reshape(32,256)
    err=float(np.max(abs(gold-basis)))
    assert err<5e-8
    core=(p@basis)*1500
    recover=dct(core,type=4,norm='ortho',axis=1)
    np.testing.assert_allclose(recover[:,:32],p*1500,atol=1e-10)
    assert np.max(abs(recover[:,32:]))<1e-10
    # The native branch gate must reject every silent/ineligible word.
    invisible=np.zeros((10,33),np.uint8)
    original=speech[:6400].copy()
    original[234]=-32768
    pu,unchanged=h.predict(original,invisible,test)
    assert not np.any(pu)
    for wave,nclip in unchanged.values():
        assert nclip==0
        np.testing.assert_array_equal(original,wave)
    rec={'verified_donor':'flats','verified_donor_words':len(p),'counts':[int(p[:,:16].any(1).sum()),int(p[:,16:].any(1).sum())],
         'basis_max_absolute_difference':err,'silent_source_sign_flip_exact':True,
         'unchanged_unobserved_s16_rails':True,'protocol_sha256':h.PROTOCOL,'verify_sha256':h.digest(h.HERE/'verify.py')}
    h.save(h.HERE/'verification.json',rec)


if __name__=='__main__':
    run()
