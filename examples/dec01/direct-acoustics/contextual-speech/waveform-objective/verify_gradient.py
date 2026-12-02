"""Independent signed-sample and eSTOI gradient checks using only generated PCM."""
import argparse
import hashlib
import importlib.util as iu
import json
from pathlib import Path
import numpy as np
from scipy.signal import firwin
from pystoi import stoi
from threadpoolctl import threadpool_limits
study = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('output', type=Path, help='new JSON receipt path')
arguments = parser.parse_args()
pin='44a2ffa120b11ed5087fa2b14fa963f60f123df0f6d8cce33738a6361d9fe2a1'
assert hashlib.sha256((study/'protocol.md').read_bytes()).hexdigest()==pin
spec=iu.spec_from_file_location('checked_equalizer',study/'equalize.py');e=iu.module_from_spec(spec);spec.loader.exec_module(e)
rng=np.random.default_rng(21418);N=79;H=640;NFEAT=6;seed=613
t=np.arange(N*H)/32000
ref=21000*(.75+.23*np.cos(27*t))*np.sin(2*np.pi*(152*t+70*t**2))+7000*np.cos(2*np.pi*751*t)
x=np.rint(ref+8700*np.sin(2*np.pi*163*t+11.3)+2400*rng.normal(size=len(t))).clip(-32768,32767).astype('<i2')
x[8*H:9*H]=0;x[0:H]=0;x[-H:]=0
valid=np.repeat(np.any(x.reshape(-1,H)!=0,axis=1),H)
state=rng.normal(size=(N,NFEAT));z=np.vstack((state[0],state,state[-1]))
weights=rng.normal(scale=.58,size=(NFEAT,9))
# Independent centered linear convolution and piecewise-linear interpolation.
zp=np.pad(x.astype(float),128,mode='reflect')
lo=np.column_stack([np.convolve(zp,firwin(257,f,window='hann',fs=32000),mode='valid') for f in (200,400,700,1000,1500,2200,3100,4200,5000)])
bank=np.diff(lo,axis=1,prepend=np.zeros((len(x),1))).astype('f4');stored=e.filtered(x)
fir_error=float(np.max(np.abs(stored.astype(float)-bank)))
assert fir_error < .002
def independent(w,strength):
 center=strength*np.log(2)*np.tanh(state@w)
 loggain=np.column_stack([np.interp(np.arange(len(x)),np.arange(N)*H+320,center[:,k]) for k in range(9)])
 y=x.astype(float)+np.sum(np.expm1(loggain)*bank,axis=1);y[~valid]=0.
 return y
def objective(y):
 np.random.seed(seed);return float(stoi(ref,np.clip(y,-32768,32767),32000,extended=True))
metric=e.estoi.Estoi(ref,seed)
with threadpool_limits(limits=1):
 zero=e.render_block(x,stored,z,np.zeros_like(weights),1)[0]
 assert np.array_equal(zero,x) and np.array_equal(e.deliver(zero),x)
 raw,cache=e.render_block(x,stored,z,weights,.71);manual=independent(weights,.71)
 delta=float(np.max(np.abs(raw-manual)));assert delta<.002 and np.all(raw[~valid]==0)
 clips=(raw < -32768)|(raw > 32767);assert clips.any()
 s,ds=metric.score_gradient(np.clip(raw,-32768,32767));assert abs(s-objective(manual))<1e-10
 exact=e.backward(cache,ds*(~clips),z,weights,.71)
 comps=[]
 for ix in range(7):
  d=rng.normal(size=weights.shape);d/=np.linalg.norm(d)
  h=1e-4
  a=objective(independent(weights+h*d,.71));b=objective(independent(weights-h*d,.71))
  fd=(a-b)/(2*h);analytic=float(np.sum(d*exact));rel=abs(fd-analytic)/max(abs(fd),abs(analytic),1e-7)
  comps.append(dict(analytic=analytic,independent_difference=fd,relative_error=rel))
  assert rel<3e-4
 blocks=[]
 for begin,end in ((0,1),(1,9),(9,34),(34,70),(70,79)):
  ext=e.extended_knots(state,begin,end)
  block,_=e.render_block(x[begin*H:end*H],stored[begin*H:end*H],ext,weights,.71)
  blocks.append(block)
 chunked=np.concatenate(blocks);block_error=float(np.max(np.abs(chunked-raw))); assert block_error<1e-8 and np.array_equal(e.deliver(chunked),e.deliver(raw))
 receipt=dict(protocol_sha256=pin,implementation_sha256=hashlib.sha256((study/'equalize.py').read_bytes()).hexdigest(),synthetic_seed=21418,metric_seed=seed,
  signed_input_samples=len(x),zero_weight_exact_signed_samples=int((e.deliver(zero)==x).sum()),zero_word_samples_checked=int((~valid).sum()),
  nine_fir_bank_max_absolute_difference=fir_error,max_raw_sample_difference_independent_float=delta,
  clipped_samples=int(clips.sum()),five_piece_vs_whole_raw_max_error=block_error,five_piece_vs_whole_signed_pcm_identical=True,official_estoi=objective(manual),analytic_estoi=s,
  seven_checked_directions=comps,maximum_relative_error=max(c['relative_error'] for c in comps))
 with arguments.output.open('x') as output:
  output.write(json.dumps(receipt,indent=2)+'\n')
 print(json.dumps({k:v for k,v in receipt.items() if k!='seven_checked_directions'}))
