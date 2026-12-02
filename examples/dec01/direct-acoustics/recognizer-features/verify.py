"""Independent forward, directional derivative and optional Kaldi CLI checks for the cepstral loss."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

import features as candidate


HERE = Path(__file__).resolve().parent
SAMPLE = np.arange(400)
OMEGA = (2*np.pi/512)*np.arange(257)[:,None]*SAMPLE
COS = np.cos(OMEGA).T
SIN = -np.sin(OMEGA).T
POVEY = ((1-np.cos(2*np.pi*SAMPLE/399))*.5)**.85
TAP_INDEX = np.arange(-15,16)
TAPS = .48*np.sinc(.48*TAP_INDEX)*(.5+.5*np.cos(np.pi*TAP_INDEX/15))
TAPS /= TAPS.sum()
DCT = np.sqrt(2/40)*np.cos(np.pi/40*np.outer(np.arange(40)+.5,np.arange(1,13)))
LOW = 1127*np.log(1+20/700)
HIGH = 1127*np.log(1+7600/700)
STEP = (HIGH-LOW)/41
BANK = np.zeros((257,40))
for k in range(257):
    point = (1127*np.log(1+(k*16000/512)/700)-LOW)/STEP
    for band in range(40):
        BANK[k,band] = max(0.,1-abs(point-(1+band)))


def rate16(wave):
    summed = np.zeros((len(wave)+1)//2)
    zero = np.pad(np.asarray(wave,dtype=float),15)
    for tap,coef in enumerate(TAPS):
        summed += coef * zero[tap:tap+len(wave):2]
    return summed


def transform(down):
    """Use complete frames and a real matrix DFT; the derivative uses the same linear map."""
    starts = range(0,len(down)-399,160)
    frames = []
    for offset in starts:
        row = down[offset:offset+400].copy()
        row -= sum(row)/400
        emphasized = np.r_[.03*row[0], row[1:]-.97*row[:-1]]
        frames.append(emphasized*POVEY)
    framed = np.stack(frames)
    return framed@COS, framed@SIN


def from_spectrum(real,imag):
    energy = (real*real+imag*imag)@BANK
    return np.log(np.maximum(1.,energy))@DCT,energy


def coeff(wave):
    return from_spectrum(*transform(rate16(wave)))[0]


def direction(wave,vector):
    real,imag = transform(rate16(wave))
    dr,di = transform(rate16(vector))
    features,energy = from_spectrum(real,imag)
    change = (2*(real*dr+imag*di))@BANK
    slope = np.divide(change,energy,out=np.zeros_like(change),where=energy>1)
    return features,slope@DCT


def center(values):
    return values-values.sum(axis=0)/len(values)


def loss_and_slope(ref,feature,dfeature):
    ref = center(ref)
    scale = np.maximum(1.,np.linalg.norm(ref,axis=0)/np.sqrt(len(ref)))
    residual = (center(feature)-ref)/scale
    tangent = center(dfeature)/scale
    delta = residual[1:]-residual[:-1]
    ddelta = tangent[1:]-tangent[:-1]
    return (np.sum(residual**2)/residual.size+.5*np.sum(delta**2)/delta.size,
            2*np.sum(residual*tangent)/residual.size+np.sum(delta*ddelta)/delta.size)


def check_features():
    rng = np.random.default_rng(20270202)
    n = 13607
    t = np.arange(n)/32000
    boundary = np.zeros(n)
    boundary[[0,15,318,319,320,798,799,800,n-2,n-1]] = [800,-900,2200,-9000,500,100,1300,-900,-2500,800]
    cases = {'zero':np.zeros(800), 'short_noise':rng.normal(0,1700,1121),
             'constant':np.full(n,-235.5), 'impulses':boundary,
             'modulated_voiced_tones':5000*(1+.8*np.sin(2*np.pi*3.9*t))*np.sin(2*np.pi*153*t)
                +1400*np.sin(2*np.pi*523.6*t)+110*np.cos(2*np.pi*7400*t),
             'mixed_floor':rng.normal(0,.035,n), 'signed_pcm_noise':rng.integers(-32768,32768,16512,dtype=np.int16)}
    rows={}
    for name,wave in cases.items():
        real,imag = transform(rate16(wave))
        expected,energy=from_spectrum(real,imag)
        actual=candidate.features(wave)
        err=float(np.max(np.abs(actual-expected)))
        np.testing.assert_allclose(actual,expected,rtol=1e-10,atol=5e-9)
        rows[name]=dict(samples=len(wave),frames=len(actual),max_abs_error=err,
                        floored_band_frames=int((energy<=1).sum()),active_band_frames=int((energy>1).sum()))
    assert rows['mixed_floor']['floored_band_frames'] and rows['mixed_floor']['active_band_frames']
    return rows


def check_gradients():
    rng=np.random.default_rng(20270203)
    results={}
    for name,n,scale in [('short',1121,1100.),('odd',8013,1400.),('even',10800,850.),('near_floor',8103,.035)]:
        time=np.arange(n)/32000
        truth=scale*(.8*np.sin(2*np.pi*282*time)+rng.normal(0,1.,n))
        pred=.67*truth+.7*scale*rng.normal(0,1.,n)
        fref=coeff(truth)
        obj=candidate.CepstralLoss(truth)
        actual,grad=obj.loss_gradient(pred)
        same,samegrad=obj.loss_gradient(truth)
        assert abs(same)<1e-23 and np.max(np.abs(samegrad))<1e-18
        checks=[]
        probes=[rng.normal(0,scale,n) for _ in range(6)]
        localized=np.zeros(n)
        localized[:19]=rng.normal(0,scale,19)
        probes.append(localized)
        # Test the transpose at overlapping frames and the final valid analysis support.
        localized=np.zeros(n)
        last=((len(rate16(pred))-400)//160*160+399)*2
        localized[max(0,last-45):min(n,last+13)]=scale
        probes.append(localized)
        for vector in probes:
            feats,jvp=direction(pred,vector)
            refval,target=loss_and_slope(fref,feats,jvp)
            if abs(refval-actual)>2e-11:
                raise ValueError(f'{name} independent loss difference {refval-actual}')
            reported=float(np.dot(vector,grad))
            eps=2e-6
            high=loss_and_slope(fref,coeff(pred+eps*vector),np.zeros_like(feats))[0]
            low=loss_and_slope(fref,coeff(pred-eps*vector),np.zeros_like(feats))[0]
            finite=(high-low)/(2*eps)
            np.testing.assert_allclose(reported,target,atol=6e-10,rtol=1e-8)
            np.testing.assert_allclose(reported,finite,atol=8e-8,rtol=3e-5)
            checks.append((abs(reported-target),abs(reported-finite),abs(reported-target)/max(1e-8,abs(target))))
        checks=np.array(checks)
        results[name]=dict(samples=n,frames=len(fref),directions=len(probes),independent_loss=float(refval),
                           max_loss_difference=float(abs(refval-actual)),
                           max_jvp_adjoint_absolute_error=float(max(checks[:,0])),
                           max_finite_difference_absolute_error=float(max(checks[:,1])),
                           max_jvp_adjoint_relative_error=float(max(checks[:,2])))
    zeros=np.zeros(6501)
    noise=rng.normal(0,2000,len(zeros))
    value,zero_grad=candidate.CepstralLoss(noise).loss_gradient(zeros)
    assert np.isfinite(value) and not np.any(zero_grad)
    return results


def kaldi_check():
    binary=shutil.which('compute-mfcc-feats')
    if not binary:
        return {'available':False,'reason':'No standalone compute-mfcc-feats executable in PATH.'}
    rate16_signal=np.random.default_rng(20270204).integers(-15000,15001,14577,dtype=np.int16)
    reference,energy=from_spectrum(*transform(rate16_signal.astype(float)))
    assert (energy>1).all()
    with TemporaryDirectory() as tmp:
        folder=Path(tmp)
        wav=folder/'probe.wav'
        wavfile.write(wav,16000,rate16_signal)
        (folder/'wav.scp').write_text('probe '+str(wav)+'\n')
        output=folder/'cep.ark'
        subprocess.run([binary,'--sample-frequency=16000','--dither=0','--window-type=povey',
                '--snip-edges=true','--use-energy=false','--num-ceps=13','--num-mel-bins=40',
                '--low-freq=20','--high-freq=7600','--cepstral-lifter=0',
                'scp:'+str(folder/'wav.scp'),'ark,t:'+str(output)],check=True,capture_output=True)
        text=output.read_text().strip()
        matrix=np.fromstring(text[text.index('[')+1:text.rindex(']')],sep=' ').reshape(-1,13)
    error=float(np.max(np.abs(matrix[:,1:]-reference)))
    np.testing.assert_allclose(matrix[:,1:],reference,atol=5e-4,rtol=1e-4)
    return dict(available=True,frames=len(matrix),max_abs_error=error)


def main(output):
    report=dict(protocol_sha256=sha256((HERE/'protocol.md').read_bytes()).hexdigest(),
                feature_code_sha256=sha256((HERE/'features.py').read_bytes()).hexdigest(),
                verifier_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
                method='Independent scalar framing, Hann-windowed sinc, matrix Fourier and cosine bases, forward directional derivatives, and centered finite differences on synthetic signals.',
                feature_checks=check_features(),loss_and_gradient_checks=check_gradients(),
                exact_zero_gradient_for_all_floored_estimate=True,kaldi_cli=kaldi_check())
    with output.open('x') as f:
        json.dump(report,f,indent=2,allow_nan=False)
        f.write('\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    with threadpool_limits(limits=1):
        main(p.parse_args().output)
