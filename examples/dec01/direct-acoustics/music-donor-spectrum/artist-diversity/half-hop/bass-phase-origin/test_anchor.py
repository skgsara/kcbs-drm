"""Check carrier-origin invariance, silence, and two boundary/loudness controls."""
import numpy as np
from anchor import anchored, HOP, RATE


def test():
    n=120
    centers=HOP*np.arange(n)+HOP//2
    t=np.arange(n*HOP)
    frequency=np.linspace(62,86,n)
    phase=np.cumsum(2*np.pi/RATE*np.interp(t,centers,frequency))
    broad=np.rint(3000*np.cos(phase+.7)+1200*np.cos(2*phase-.5)).astype('i2')
    targets=np.zeros((n,44))
    targets[:,:2]=np.log1p(900/64)
    y,q=anchored(broad,frequency,targets)
    y2,q2=anchored(broad,frequency,targets,origin=1.73)
    assert np.max(abs(y-y2))<1e-7 and np.max(abs(q-q2))<1e-7
    cut=40*HOP
    s,_=anchored(broad[cut:],frequency[40:],targets[40:])
    np.testing.assert_allclose(y[cut+5*HOP:-4*HOP],s[5*HOP:-4*HOP],rtol=0,atol=1e-5)
    zero=anchored(np.zeros_like(broad),frequency,targets)
    assert not zero[0].any() and not zero[1].any()
    # This noise-free stable example provides a sign and quadrature control
    # independent of the broadcast. Interior RMS is set by the received fields.
    c=np.corrcoef(y[5*HOP:-5*HOP],broad[5*HOP:-5*HOP])[0,1]
    cq=np.corrcoef(q[5*HOP:-5*HOP],broad[5*HOP:-5*HOP])[0,1]
    assert c>.85 and abs(cq)<.02
    print('Gauge maximum',np.max(abs(y-y2)),'crop maximum',np.max(abs(y[cut+5*HOP:-4*HOP]-s[5*HOP:-4*HOP])),
        'matching and quadrature correlations',c,cq)


if __name__=='__main__':
    test()
