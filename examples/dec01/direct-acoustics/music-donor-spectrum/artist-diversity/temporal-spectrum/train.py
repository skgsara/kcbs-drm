"""Train a temporally contextual acoustic-spectrum predictor on distinct music donors."""
import argparse
import json
from pathlib import Path

import numpy as np
import torch
from torch import nn

from data import HERE, OUT, SEED, checked, digest, write

LENGTH, EDGE, BATCH, STEPS = 96,16,12,1600


class TemporalSpectrum(nn.Module):
    def __init__(self, continuous):
        super().__init__()
        self.symbols = nn.Embedding(44*16,4)
        self.register_buffer('columns',16*torch.arange(44))
        self.project = nn.Conv1d(44*4+continuous,64,1)
        self.context = nn.ModuleList([
            nn.Sequential(nn.Conv1d(64,64,3,padding=d,dilation=d),nn.GELU(),nn.Conv1d(64,64,1))
            for d in (1,2,4,8,16)
        ])
        self.output = nn.Conv1d(64,318,1)
        nn.init.zeros_(self.output.weight)
        nn.init.zeros_(self.output.bias)

    def forward(self, token, continuous):
        embeddings = self.symbols(token.long()+self.columns).flatten(2)
        hidden = self.project(torch.cat((embeddings,continuous),dim=2).transpose(1,2))
        for layer in self.context:
            hidden = hidden + layer(hidden)
        return self.output(hidden).transpose(1,2)


def batch(sources, rng):
    clips = []
    for k in rng.integers(0,len(sources),size=BATCH):
        source = sources[k]
        start = int(rng.integers(len(source['x'])-LENGTH+1))
        clips.append({name:v[start:start+LENGTH] for name,v in source.items()})
    return {name:torch.from_numpy(np.stack([clip[name] for clip in clips])) for name in clips[0]}


def losses(net, data):
    pred = net(data['token'],data['x'])[:,EDGE:-EDGE].reshape(BATCH,-1,159)
    truth = data['delta'][:,EDGE:-EDGE].reshape_as(pred)
    good = data['good'][:,EDGE:-EDGE].reshape(BATCH,-1)
    error = nn.functional.smooth_l1_loss(pred,truth,reduction='none',beta=1.).mean(2)
    return (error*good).sum() / good.sum().clamp_min(1)


def run(out):
    out.mkdir(parents=True,exist_ok=False)
    torch.set_num_threads(1)
    torch.manual_seed(SEED)
    torch.use_deterministic_algorithms(True)
    directory = OUT/'training'
    manifest = json.loads((directory/'manifest.json').read_bytes())
    cohorts = {'training':[], 'development':[]}
    for row in manifest['sources']:
        with np.load(checked(directory/(row['name']+'.npz'),row['prepared_sha256']),allow_pickle=False) as z:
            cohorts[row['role']].append({k:z[k] for k in z})
    train,dev = cohorts['training'],cohorts['development']
    mean = np.mean([s['x'].mean(0,dtype='f8') for s in train],axis=0).astype('f4')
    variance = np.mean([np.mean((s['x']-mean)**2,axis=0,dtype='f8') for s in train],axis=0)
    scale = np.maximum(.10,np.sqrt(variance)).astype('f4')
    for source in train+dev:
        source['x'] = np.clip((source['x']-mean)/scale,-6.,6.)
        if not np.isfinite(source['x']).all():
            raise ValueError('Nonfinite direct predictors')
    net = TemporalSpectrum(len(mean))
    optimizer = torch.optim.AdamW(net.parameters(),lr=.001)
    schedule = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer,STEPS,eta_min=.0001)
    rng = np.random.default_rng(SEED)
    history = []
    for step in range(1,STEPS+1):
        optimizer.zero_grad(set_to_none=True)
        loss = losses(net,batch(train,rng))
        loss.backward()
        nn.utils.clip_grad_norm_(net.parameters(),1.)
        optimizer.step()
        schedule.step()
        if step in (1,400,800,1200,1600):
            gen = np.random.default_rng(SEED+1)
            with torch.inference_mode():
                v = float(np.mean([losses(net,batch(dev,gen)).item() for _ in range(12)]))
            history.append(dict(step=step,training=float(loss.detach()),development=v))
            print(history[-1],flush=True)
    dest = out/'weights.npz'
    tensors = {k:v.detach().cpu().numpy() for k,v in net.state_dict().items()}
    np.savez_compressed(dest,mean=mean,scale=scale,**tensors)
    write(out/'fit.json',dict(protocol_sha256=digest(HERE/'protocol.md'),inputs_sha256=digest(directory/'manifest.json'),
                              trainer_sha256=digest(Path(__file__)),pytorch=torch.__version__,seed=SEED,steps=STEPS,
                              training_sources=len(train),development_sources=len(dev),history=history,weights_sha256=digest(dest)))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('directory',type=Path)
    run(p.parse_args().directory)
