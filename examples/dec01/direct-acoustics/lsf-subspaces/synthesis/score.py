"""Score all four sealed speech estimates on complete native clocks and affected words."""
import argparse
import json
from pathlib import Path
import warnings
import numpy as np
from pystoi import stoi
from scipy.io import wavfile
from threadpoolctl import threadpool_limits
import render as h
g=h.g

SEED=2026120411
CONTROLS=('source','flipped','displaced')
def check(row):
    path=g.ROOT/row['path']
    if g.digest(path)!=row['sha256']:raise ValueError(f'File differs: {path}')
    return path

def audio(row):
    path=check(row)
    if path.suffix=='.pcm':return np.fromfile(path,'<i2')
    rate,data=wavfile.read(path)
    if rate!=32000 or data.dtype!=np.int16 or data.ndim!=1:raise ValueError('Unexpected PCM format')
    return data

def mel_weights():
    mel=lambda f:2595*np.log10(1+f/700)
    edge=700*(10**(np.linspace(mel(200),mel(3500),34)/2595)-1)
    hz=np.fft.rfftfreq(2048,1/32000)
    bank=[]
    for lo,mid,hi in zip(edge[:-2],edge[1:-1],edge[2:]):
        shape=np.maximum(0.,np.minimum((hz-lo)/(mid-lo),(hi-hz)/(hi-mid)))
        bank.append(shape/shape.sum())
    return np.array(bank).T
BANK=mel_weights()
WINDOW=np.hanning(1921)[:-1]

def envelopes(wave):
    native=wave.astype('f8')/32768.
    framed=np.lib.stride_tricks.sliding_window_view(np.pad(native,(640,640)),1920)[::640]
    if len(framed)!=len(wave)//640:raise ValueError('Native mellow envelope clock differs')
    scale=2./WINDOW.sum()
    result=[]
    for i in range(0,len(framed),200):
        fft=scale*abs(np.fft.rfft(framed[i:i+200]*WINDOW,2048))
        result.extend(20*np.log10(np.maximum(1.e-4,np.sqrt((fft**2)@BANK))))
    return np.array(result)

def estoi(stock,estimate,seed):
    np.random.seed(seed)
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        return float(stoi(stock.astype('f8'),estimate.astype('f8'),32000,extended=True))

def measure(row,seed):
    idx=np.array(row['applied_word_offsets'],int)
    truth=audio(row['stock']); target=envelopes(truth)
    union=np.zeros(len(target),bool); union[idx]=True
    result=dict(words=len(union),physically_signed=row['physical_joint_observations'],eligible=int(union.sum()),
                ranges_2s=[],arms={})
    for i in range(0,len(union)-99,100):
        n=int(union[i:i+100].sum())
        if n>=3:result['ranges_2s'].append(dict(start_word=i,words=100,eligible=n,estoi={}))
    same={}
    source=audio(row['files']['source'])
    for arm in h.ARMS:
        entry=row['files'][arm]; fingerprint=entry['sha256']
        pcm=audio(entry)
        if pcm.shape!=truth.shape or np.any(pcm.reshape(-1,640)[~union]!=source.reshape(-1,640)[~union]) or np.any(pcm[source==0]):
            raise ValueError('Changed neutral samples or duration')
        if fingerprint in same:
            old=same[fingerprint]
            data=result['arms'][old].copy()
            for b in result['ranges_2s']:b['estoi'][arm]=b['estoi'][old]
        else:
            same[fingerprint]=arm
            error=np.sqrt(np.mean((envelopes(pcm)-target)**2,axis=1))
            data=dict(estoi=estoi(truth,pcm,seed),all_frame_mean_log_rms_db=float(error.mean()),
                      eligible_frame_median_log_rms_db=float(np.median(error[idx])) if len(idx) else None,
                      eligible_frame_mean_log_rms_db=float(np.mean(error[idx])) if len(idx) else None,
                      signed_wav_rail_count=int(np.count_nonzero((pcm==-32768)|(pcm==32767))))
            for b in result['ranges_2s']:
                i=b['start_word']
                sl=slice(i*640,(i+100)*640)
                b['estoi'][arm]=estoi(truth[sl],pcm[sl],seed+1+i)
        data.update(clipped=entry['clipped'],changed_samples=entry['changed_samples'])
        result['arms'][arm]=data
    return result

def summarize(rows):
    rng=np.random.default_rng(SEED)
    selected=[k for k,v in rows.items() if v['eligible']>=10]
    wins=[]
    means=[];draws=[];kept=[]
    for k in selected:
        v=rows[k]; a=v['arms']
        if all(a['matched']['eligible_frame_median_log_rms_db']<a[c]['eligible_frame_median_log_rms_db'] for c in CONTROLS):
            wins.append(k)
        if not v['ranges_2s']:continue
        x=np.array([[b['estoi']['matched']-b['estoi'][c] for c in CONTROLS] for b in v['ranges_2s']])
        choose=rng.integers(len(x),size=(10000,len(x)))
        v['eligible_block_mean_estoi_gain']={c:float(x[:,i].mean()) for i,c in enumerate(CONTROLS)}
        means.append(x.mean(0));draws.append(x[choose].mean(1));kept.append(k)
    positives=[k for k in wins if rows[k]['arms']['matched']['estoi']>rows[k]['arms']['source']['estoi']]
    pooled={}
    if kept:
        center=np.median(means,axis=0)
        dist=np.median(draws,axis=0)
        pooled={c:dict(median_source_block_mean=float(center[j]),within_source_block_95=np.quantile(dist[:,j],[.025,.975]).tolist()) for j,c in enumerate(CONTROLS)}
    gates=dict(two_sufficient_sources=len(selected)>=2,two_envelope_wins=len(wins)>=2,
               positive_whole_on_two_envelope_wins=len(positives)>=2,
               eligible_estoi_median_ge_point010=bool(kept and pooled['source']['median_source_block_mean']>=.010),
               no_added_clipping=all(v['arms']['matched']['clipped']<=v['arms']['source']['clipped'] for v in rows.values()))
    return dict(at_least_10=selected,win_envelope= wins,positive_whole_among_envelope_wins=positives,
                eligible_block_sources=kept,eligible_2s_blocks=sum(len(rows[k]['ranges_2s']) for k in kept),
                differences=pooled,gates=gates,passes=all(gates.values()))

def run(pin):
    path=h.WORK/'sealed.json'
    if g.digest(path)!=pin:raise ValueError('Incorrect complete signed forecasts')
    seal=json.loads(path.read_bytes())
    if seal['protocol_sha256']!=h.PROTO or seal['roster_sha256']!=h.ROSTER or len(seal['sources'])!=16:
        raise ValueError('Incomplete or unexpected cohort')
    for v in seal['sources'].values():
        if set(v['files'])!=set(h.ARMS):raise ValueError('Missing comparator')
        for row in v['files'].values():check(row)
    results={}
    for i,(name,val) in enumerate(sorted(seal['sources'].items())):
        results[name]=measure(val,SEED+i*20000)
        print(name,results[name]['eligible'],flush=True)
    return dict(protocol_sha256=h.PROTO,forecasts_sha256=pin,scorer_sha256=g.digest(Path(__file__)),
                sources=results,summary=summarize(results))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('forecasts_sha256')
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    with threadpool_limits(1):result=run(args.forecasts_sha256)
    with args.output.open('x') as fd:json.dump(result,fd,indent=2,allow_nan=False);fd.write('\n')
