"""Fit lead-vocal and competing bass tracks on the MUSDB training artists."""
import argparse
import json

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

from corpus import ARCHIVE, ENCODER, HERE, PROTOCOL, ROOT, WORK, digest, save
import kcbs_music_repeat_rate as previous


class Block(nn.Module):
    def __init__(self, dilation):
        super().__init__()
        self.conv = nn.Conv1d(64, 64, 5, padding=2*dilation, dilation=dilation)
        self.norm = nn.BatchNorm1d(64)
        self.drop = nn.Dropout(.15)

    def forward(self, x):
        return x + self.drop(F.gelu(self.norm(self.conv(x))))


class Melody(nn.Module):
    def __init__(self, inputs):
        super().__init__()
        self.trunk = nn.Sequential(nn.Conv1d(inputs, 64, 1), nn.BatchNorm1d(64), nn.GELU(),
                                   *[Block(d) for d in (1,3,9)])
        self.voice = nn.Conv1d(64, 57, 1)
        self.bass = nn.Conv1d(64, 61, 1)

    def forward(self, x):
        y = self.trunk(x)
        return self.voice(y), self.bass(y)


def loss(logits, y, mask):
    # Separate conditional F0 and voiced/unvoiced probabilities, so the number
    # of possible pitches does not intrinsically favor the silence state.
    active = (y > 0) & mask
    voicing = F.binary_cross_entropy_with_logits(logits[:,0][mask], (y[mask]>0).float())
    pitch = F.cross_entropy(logits[:,1:].transpose(1,2)[active], y[active]-1)
    return voicing + pitch


def extract_tracks(split):
    names = json.loads((WORK/'inventory.json').read_bytes())
    for key,name in names.items():
        if name.startswith(split+'/'):
            yield key, name


def train():
    rng = np.random.default_rng(1447)
    torch.manual_seed(1447)
    training = []
    for key,name in extract_tracks('train'):
        for shift in (-2,0,2):
            with np.load(WORK/f'{key}_{shift}.npz') as z:
                training.append((z['x'], z['y'].T))
    x = np.concatenate([track for track,_ in training])
    mean = x.mean(axis=0, dtype=np.float64).astype(np.float32)
    scale = np.maximum(x.std(axis=0, dtype=np.float64), .02).astype(np.float32)
    b = len(training)
    t = max(len(d) for d,_ in training)
    x = np.zeros((b, len(mean), t), np.float32)
    y = np.zeros((b,2,t), np.int64)
    mask = np.zeros((b,t), bool)
    for i,(d,target) in enumerate(training):
        x[i,:, :len(d)] = np.clip((d-mean)/scale, -7, 7).T
        y[i,:, :len(d)] = target.T
        mask[i,5:len(d)-5] = True
    model = Melody(len(mean))
    opt = torch.optim.AdamW(model.parameters(), lr=.0015, weight_decay=.004)
    epochs = []
    x, y, mask = map(torch.from_numpy, (x,y,mask))
    for epoch in range(30):
        order = rng.permutation(b)
        total = 0.
        for first in range(0,b,10):
            ids = order[first:first+10]
            voice,bass = model(x[ids])
            objective = loss(voice,y[ids,0],mask[ids]) + .4*loss(bass,y[ids,1],mask[ids])
            opt.zero_grad()
            objective.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 3.)
            opt.step()
            total += float(objective.detach()) * len(ids)
        epochs.append(total/b)
        print('epoch',epoch+1,'training loss',round(total/b,4),flush=True)
    # Named NumPy parameters keep the locally fitted model portable, with no object deserialization.
    np.savez_compressed(WORK/'model.npz', mean=mean, scale=scale,
                        **{k:v.detach().numpy() for k,v in model.state_dict().items()})
    save(WORK/'training.json', dict(protocol=PROTOCOL, implementation=digest(HERE/'model.py'),
            corpus=digest(HERE/'corpus.py'), inventory_sha256=digest(WORK/'inventory.json'),
            studio_archive_sha256=ARCHIVE, stock_encoder_sha256=ENCODER,
            features_sha256=digest(ROOT/'scripts/kcbs_music_repeat_rate.py'),
            pitch_detector_sha256=digest(HERE.parent/'period-trajectory/performance-stems/pitches.py'),
            trained_tracks=b//3, sequences=b, word_examples=int(mask.sum()), epochs=epochs,
            model_sha256=digest(WORK/'model.npz')))


def load():
    with np.load(WORK/'model.npz') as z:
        mean, scale = z['mean'], z['scale']
        model = Melody(len(mean))
        model.load_state_dict({k:torch.from_numpy(z[k]) for k in z.files if k not in ('mean','scale')})
    return model.eval(),mean,scale


def ordered(logits, low):
    pv = 1/(1+np.exp(-np.clip(logits[0],-40,40)))
    pitch = logits[1:].T.astype(np.float64)
    score = np.column_stack((np.log(np.maximum(1-pv,1e-8)), pitch-pitch.max(axis=1,keepdims=True)
                             +np.log(np.maximum(pv[:,None],1e-8))))
    score[pv<.25,1:] = -1e10
    size = score.shape[1]
    states = np.arange(size)
    cost = np.minimum(.7*np.abs(states[:,None]-states),3.7)
    cost[0,1:] = .9
    cost[1:,0] = .9
    prior = score[0]
    back = np.empty(score.shape, np.uint8)
    for i in range(1,len(score)):
        steps = prior[:,None]-cost
        back[i] = np.argmax(steps,axis=0)
        prior = score[i]+steps[back[i],states]
    track = np.empty(len(score),int)
    track[-1] = np.argmax(prior)
    for i in range(len(track)-2,-1,-1):
        track[i] = back[i+1,track[i+1]]
    return np.where(track, 440*2**((track-1+low-69)/12), np.nan), pv


def predict(x, fit):
    model,mean,scale = fit
    data = np.clip((x-mean)/scale,-7,7)
    with torch.inference_mode():
        voice,bass = model(torch.from_numpy(data.T[None]))
    voice,pv = ordered(voice[0].numpy(),40)
    bass,pb = ordered(bass[0].numpy(),25)
    return dict(voice=voice,bass=bass,voicing=pv,bass_voicing=pb)



def oscillator(hz):
    """Audible pitch trace on the exact 20 ms clock, with silence at abstentions."""
    samples = 320
    phase = 0.
    pcm = np.zeros((len(hz), samples), np.int16)
    edge = .5-.5*np.cos(np.linspace(0,np.pi,64))
    for i,f in enumerate(hz):
        if not np.isfinite(f):
            phase = 0.
            continue
        angles = phase + 2*np.pi*f*np.arange(1,samples+1)/16000
        tone = 5600*(np.sin(angles) + .16*np.sin(2*angles))
        if i == 0 or not np.isfinite(hz[i-1]):
            tone[:len(edge)] *= edge
        if i+1 == len(hz) or not np.isfinite(hz[i+1]):
            tone[-len(edge):] *= edge[::-1]
        pcm[i] = np.rint(tone).astype(np.int16)
        phase = angles[-1] % (2*np.pi)
    return pcm.ravel()


def freeze():
    from scipy.io import wavfile
    fit = load()
    previous_model = previous.load_model(ROOT/'models/kcbs-music-repeat-rate-v1.npz')
    records = {}
    audition_key = None
    for key, _ in extract_tracks('test'):
        with np.load(WORK/f'{key}_0.npz') as z:
            pred = predict(z['x'],fit)
            seq,_,_ = previous.infer(z['words'],previous_model)
            pred['previous'] = previous.HZ[seq]
        path = WORK/f'{key}-forecast.npz'
        np.savez_compressed(path,**pred)
        if audition_key is None and np.isfinite(pred['voice']).sum() >= 25:
            audition_key = key
            wavfile.write(HERE/'studio-holdout-forecast.wav', 16000, oscillator(pred['voice']))
        records[key] = digest(path)
    save(HERE/'forecasts.json', dict(protocol=PROTOCOL, trained_parameters=digest(WORK/'model.npz'),
                                      corpus=digest(HERE/'corpus.py'), forecaster=digest(HERE/'model.py'),
                                      inputs=digest(WORK/'inventory.json'), audition_key=audition_key,
                                      oscillator_sha256=digest(HERE/'studio-holdout-forecast.wav') if audition_key else None,
                                      test_forecasts=records))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('stage',choices=['train','freeze'])
    args = parser.parse_args()
    assert digest(HERE/'protocol.md') == PROTOCOL
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    train() if args.stage == 'train' else freeze()
