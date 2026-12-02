"""Independent peak limiter, direct Fourier envelope and official eSTOI checks on synthetic audio."""
import argparse
import hashlib
import importlib.util as iu
import json
from pathlib import Path
import numpy as np
from pystoi import stoi
from threadpoolctl import threadpool_limits

study = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('output', type=Path, help='new JSON receipt path')
arguments = parser.parse_args()
pin='5e704ad8930a060ba48ba7cd45bc01c1d3f4d0a1417e38f1b1c65b45e5338f67'
sha=lambda q:hashlib.sha256(q.read_bytes()).hexdigest()
assert sha(study/'protocol.md')==pin
spec=iu.spec_from_file_location('audited_protect',study/'protection.py');p=iu.module_from_spec(spec);spec.loader.exec_module(p)
rng=np.random.default_rng(9347)
C=.96*32767;W=160;H=640;N=137;seed=9189
def limit(x):
 peak=np.max(abs(x.reshape(-1,W)),axis=1)
 end=np.minimum(1,C/np.maximum(C,np.r_[peak[0],np.maximum(peak[1:],peak[:-1]),peak[-1]]))
 return x*np.interp(np.arange(len(x)),np.arange(0,len(x)+W,W),end)
# Use direct sin/cos projections, without the estimated waveform's FFT or its derivative code.
steps=np.arange(N)
mt=np.arange(1,1+N//2);mt=mt[(mt*50/N>=1.5)&(mt*50/N<=8.)]
cs=np.cos(2*np.pi*steps[:,None]*mt/N);sn=np.sin(2*np.pi*steps[:,None]*mt/N)
proj=2/N*(cs@cs.T+sn@sn.T)
freq=np.arange(3,100);grid=np.exp(-2j*np.pi*np.arange(H)[:,None]*freq/H)
win=.5-.5*np.cos(2*np.pi*np.arange(H)/H)
def features(y):
 spectrum=(y.reshape(-1,H)*win)@grid
 powers=np.abs(spectrum)**2/win.sum()**2
 bands=np.column_stack([powers[:,(50*freq>=a)&(50*freq<b)].mean(axis=1) for a,b in [(150,500),(500,1500),(1500,3000),(3000,5000)]])
 lp=np.log1p(bands);shape=proj@(lp-lp.mean(axis=0));return shape/np.sqrt((shape*shape).sum(axis=0)+1e-8)
def official(ref,y):
 np.random.seed(seed);return float(stoi(ref,y,32000,extended=True))
with threadpool_limits(limits=1):
 edge=0;err=0;over=0
 for n in (1,2,3,7,37):
  for typ in range(6):
   x=rng.normal(size=n*W)*40000
   if typ==1:x.fill(0.)
   if typ==2:x=rng.uniform(-C+.5,C-.5,len(x))
   if typ==3:x.fill(0.);x[::W]=2*C;x[W-1::W]=-2*C
   if typ==4:x.fill(0.);x[-1]=-C*50
   if typ==5:x.fill(C)
   a,_=p.protect(x);b=limit(x)
   err=max(err,float(np.max(abs(a-b))));over=max(over,float(np.max(abs(a)))-C)
   if typ in (1,2,5):np.testing.assert_allclose(a,x,rtol=0,atol=1.e-11)
   np.testing.assert_allclose(a,b,rtol=1e-14,atol=2e-10);edge+=1
 t=np.arange(N*H)/32000
 ref=np.sin(2*np.pi*(187*t+22*t*t))*(10500+3200*np.sin(2*np.pi*4*t))+rng.normal(0,1600,len(t))
 x=ref+5400*np.sin(2*np.pi*476*t)+rng.normal(0,1500,len(t));x[::557]*=4.5
 x[18*H:19*H]=0
 actual,cache=p.protect(x);expected=limit(x)
 assert np.all(actual[18*H:19*H]==0); np.testing.assert_allclose(actual,expected,atol=2e-10,rtol=1e-14)
 metric=p.eq.estoi.Estoi(ref,seed);se,dse=metric.score_gradient(actual)
 mod=p.Modulation(ref);sm,dsm=mod.score_gradient(actual);target=features(ref)
 def direct_mod(y):return float((target*features(y)).sum(axis=0).mean())
 assert abs(official(ref,expected)-se)<1e-10 and abs(direct_mod(expected)-sm)<1e-10
 grads=[p.protection_adjoint(cache,v) for v in (dse,dsm)]
 directions=[]
 for i in range(6):
  d=rng.normal(size=len(x))
  if i%2:d[np.unique(cache[2])]*=8
  d/=np.sqrt(np.mean(d*d));step=.05
  a,b=(limit(x+sign*step*d) for sign in (1,-1))
  fde=(official(ref,a)-official(ref,b))/(2*step);fdm=(direct_mod(a)-direct_mod(b))/(2*step)
  dot=[float(g@d) for g in grads]
  errs=[abs(l-r)/max(abs(l),abs(r),1e-8) for l,r in zip(dot,(fde,fdm),strict=True)]
  assert max(errs)<5e-4,(i,errs,dot,fde,fdm)
  directions.append(dict(estoi_analytic=dot[0],estoi_difference=fde,estoi_relative=errs[0],mod_analytic=dot[1],mod_difference=fdm,mod_relative=errs[1]))
 q=dict(protocol_sha256=pin,implementation_sha256=sha(study/'protection.py'),synthetic_samples=len(x),peak_edge_cases=edge,
  ceiling=C,largest_ceiling_excess_roundoff=over,independent_limiting_max_error=err,zero_word_samples=H,
  amplitude_exceedances_before=int(np.count_nonzero(abs(x)>C)),amplitude_exceedances_after=int(np.count_nonzero(abs(expected)>C+1e-10)),
  estoi_official=official(ref,expected),estoi_analytic=se,mod_fourier_direct=direct_mod(expected),mod_analytic=sm,
  directions=directions,max_relative_estoi=max(a['estoi_relative'] for a in directions),max_relative_mod=max(a['mod_relative'] for a in directions))
 with arguments.output.open('x') as output:
  output.write(json.dumps(q,indent=2)+'\n')
 print({k:v for k,v in q.items() if k!='directions'})
