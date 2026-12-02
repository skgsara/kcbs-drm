"""An analytic short-time third-octave envelope objective for 32 log-magnitude bands."""
import numpy as np
from scipy.signal.windows import hann

WIDTH = 1280
HOP = 640
FREQUENCY = np.fft.rfftfreq(WIDTH, 1/32000)
MEL = 2595 * np.log10(1+FREQUENCY/700)
MEL_INDEX = np.clip(np.searchsorted(np.linspace(0, MEL[-1], 33), MEL, side='right')-1, 0, 31)
CENTERS = 150 * 2 ** (np.arange(15)/3)
MEMBERSHIP = (FREQUENCY[:, None] >= CENTERS / 2**(1/6)) & (FREQUENCY[:, None] < CENTERS * 2**(1/6))
PROJECTION = np.eye(32)[MEL_INDEX].T @ MEMBERSHIP
WINDOW = np.sqrt(hann(WIDTH, sym=False))
STARTS = np.arange(0, 29, 4)
WINDOW_ROWS = STARTS[:,None] + np.arange(20)
EPS = 1e-8


def third_octaves(pcm):
    if pcm.ndim != 1 or len(pcm)%HOP:
        raise ValueError('expected whole 20 ms stock speech frames')
    padded = np.pad(pcm,(HOP//2,HOP//2))
    frames = np.lib.stride_tricks.sliding_window_view(padded,WIDTH)[::HOP]
    result=[]
    for i in range(0,len(frames),512):
        bins=np.abs(np.fft.rfft(frames[i:i+512]*WINDOW))**2
        result.append(np.sqrt(bins @ MEMBERSHIP)*np.exp(-10))
    return np.vstack(result).astype(np.float32)


def centered_unit(values, axis):
    centered = values - values.mean(axis=axis,keepdims=True)
    norm = np.sqrt(np.sum(centered**2,axis=axis,keepdims=True)+EPS)
    return centered/norm, norm


def backward_unit(upstream, normalized, norm, axis):
    grad=(upstream - normalized*np.sum(normalized*upstream,axis=axis,keepdims=True))/norm
    return grad - grad.mean(axis=axis,keepdims=True)


def loss_grad(predicted, target_mel, target_octave, threshold, arm):
    """Return the loss and derivative with respect to each predicted log-mel magnitude."""
    residual = predicted-target_mel
    mse = np.mean(residual**2)
    grad_mse = (2/residual.size)*residual
    if arm=='mse':
        return mse,grad_mse
    if arm!='intelligibility':
        raise ValueError('unknown training objective')

    power = np.exp(2*(predicted-10))
    projection = PROJECTION.astype(power.dtype,copy=False)
    band = np.sqrt(power @ projection)
    observed = band[:,WINDOW_ROWS,:]
    truth = target_octave[:,WINDOW_ROWS,:]
    active = truth.sum(axis=-1).mean(axis=-1)>=threshold[:,None]
    if not np.any(active):
        return .10*mse,.10*grad_mse
    a,ta = centered_unit(observed,-2)
    a_norm,fa = centered_unit(a,-1)
    y,_ = centered_unit(truth,-2)
    y_norm,_ = centered_unit(y,-1)
    w = active[...,None,None]/(active.sum()*observed.shape[-2])
    corr = np.sum(w*a_norm*y_norm)
    adj = backward_unit((-w*y_norm).astype(power.dtype),a_norm,fa,-1)
    adj = backward_unit(adj,a,ta,-2)
    grad_band = np.zeros_like(band)
    for i,start in enumerate(STARTS):
        grad_band[:,start:start+20] += adj[:,i]
    grad = power*((grad_band/band) @ projection.T)
    return 1-corr+.10*mse,grad+.10*grad_mse


def gradient_check():
    rng = np.random.default_rng(390872)
    pred = rng.normal(10, .45, (2,48,32))
    target_mel = rng.normal(10,.5,pred.shape)
    target_o = np.exp(rng.normal(1,.5,(2,48,15)))
    target_o[1] *= .001
    thresholds = np.full(2,.1)
    result={}
    for arm in ('intelligibility','mse'):
        val,grad = loss_grad(pred,target_mel,target_o,thresholds,arm)
        rel=[]
        for _ in range(8):
            direction=rng.normal(size=pred.shape)
            eps=1e-5
            high=loss_grad(pred+eps*direction,target_mel,target_o,thresholds,arm)[0]
            low=loss_grad(pred-eps*direction,target_mel,target_o,thresholds,arm)[0]
            exact=np.sum(grad*direction)
            finite=(high-low)/(2*eps)
            rel.append(abs(finite-exact)/max(1e-6,abs(exact)))
        if max(rel)>1e-5 or not np.isfinite(val):
            raise ValueError(f'{arm} gradient check failed')
        result[arm]=dict(directions=len(rel), maximum_relative_error=max(rel))
    return result


if __name__=='__main__':
    print(gradient_check())
