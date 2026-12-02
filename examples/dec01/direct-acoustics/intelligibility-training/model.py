"""Bounded residual band predictor and Adam updates."""
import numpy as np

from objective import loss_grad


class Corrector:
    def __init__(self, dimensions, seed):
        rng=np.random.default_rng(seed)
        self.weights = [
            (rng.standard_normal((dimensions,96))/np.sqrt(dimensions)).astype(np.float32),
            np.zeros(96,np.float32), np.zeros((96,32),np.float32), np.zeros(32,np.float32)]
        self.first=[np.zeros_like(w) for w in self.weights]
        self.second=[np.zeros_like(w) for w in self.weights]
        self.step=0

    def forward(self, x, base):
        w1,b1,w2,b2=self.weights
        h=np.tanh(x @ w1+b1)
        t=np.tanh((h @ w2+b2)/2)
        raw=base+2*t
        return np.clip(raw,0,20),(h,t,(raw>=0)&(raw<=20))

    def update(self, x, base, mel, octaves, threshold, arm, rate):
        flat=x.reshape(-1,x.shape[-1])
        pred,(h,t,keep)=self.forward(flat,base.reshape(-1,32))
        loss,d_pred=loss_grad(pred.reshape(mel.shape),mel,octaves,threshold,arm)
        g=d_pred.reshape(-1,32)*keep*(1-t**2)
        dh=(g @ self.weights[2].T)*(1-h**2)
        grads=(flat.T @ dh,dh.sum(axis=0),h.T @ g,g.sum(axis=0))
        self.step+=1
        for w,m,v,grad in zip(self.weights,self.first,self.second,grads,strict=True):
            m *= .9
            m += .1*grad
            v *= .999
            v += .001*np.square(grad)
            w -= rate*(m/(1-.9**self.step))/(np.sqrt(v/(1-.999**self.step))+1e-8)
        if not np.isfinite(loss):
            raise ValueError('nonfinite training loss')
        return float(loss)
