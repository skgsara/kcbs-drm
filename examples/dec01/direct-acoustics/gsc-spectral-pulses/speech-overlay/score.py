"""Independently evaluate the sealed signed GSC overlay against matching stock PCM."""
import argparse
from hashlib import file_digest
import json
from pathlib import Path
import warnings

import numpy as np
from pystoi import stoi
from scipy.fft import dct
from scipy.io import wavfile
from scipy.signal import resample_poly
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
WORK = ROOT/'work/dec02-spectrum/gsc-spectral-pulses/speech-overlay'
PROTOCOL = '173375255283755acaeefaa5012e612c236cac2d95e26d086fc961fd4ea49d9e'
ARMS = ('source','matched','flipped','displaced')
CONTROLS = ('source','flipped','displaced')
BANDS = {'0-400':slice(0,16),'400-800':slice(16,32),'0-800':slice(0,32)}
SEED = 2026120319
DRAWS = 10000

def digest(path):
    with path.open('rb') as stream:
        return file_digest(stream,'sha256').hexdigest()

def checked(row):
    path = ROOT/row['path']
    if digest(path) != row['sha256']:
        raise ValueError(f'File differs: {path}')
    return path

def samples(path):
    if path.suffix == '.pcm':
        return np.fromfile(path,'<i2')
    rate, pcm = wavfile.read(path)
    if (rate,pcm.ndim,pcm.dtype) != (32000,1,np.dtype('<i2')):
        raise ValueError(f'Expected mono 32 kHz PCM16: {path}')
    return pcm

def energy(x):
    a = np.asarray(x,dtype=np.float64).ravel()
    return float(a@a)

def db(a,b):
    return float(10*np.log10(a/b)) if a>0 and b>0 else None

def level(x):
    v = energy(x)/len(x)
    return dict(rms_pcm_units=float(np.sqrt(v)),rms_dbfs=db(v,32768.**2),
                peak_abs=int(np.abs(x.astype(np.int32)).max()),
                pcm_rails=int(np.count_nonzero((x==-32768)|(x==32767))),
                at_symmetric_delivery_limit=int(np.count_nonzero((x<=-32767)|(x==32767))))

def spectral(x):
    y = resample_poly(x.astype(np.float64),2,5)
    return dct(y.reshape(-1,256),type=4,norm='ortho',axis=1)[:,:32]

def similarity(a,b):
    if len(a)==0:
        return dict(rows=0,defined_row_cosines=0,pooled_cosine=None,mean_row_cosine=None,normalized_squared_error=None)
    xx = np.einsum('ij,ij->i',a,a)
    yy = np.einsum('ij,ij->i',b,b)
    xy = np.einsum('ij,ij->i',a,b)
    denom = float(np.sqrt(xx.sum()*yy.sum()))
    good = (xx>0)&(yy>0)
    return dict(rows=len(a),defined_row_cosines=int(good.sum()),
                pooled_cosine=float(xy.sum()/denom) if denom else None,
                mean_row_cosine=float(np.mean(xy[good]/np.sqrt(xx[good]*yy[good]))) if good.any() else None,
                normalized_squared_error=energy(a-b)/float(yy.sum()) if yy.sum()>0 else None)

def estoi(truth,wav,seed):
    np.random.seed(seed)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always')
        score=float(stoi(truth.astype('f8'),wav.astype('f8'),32000,extended=True))
    if not np.isfinite(score):
        raise ValueError('Invalid eSTOI')
    return score, any('not enough' in str(item.message).lower() for item in caught)

def bands(a,b,p,eligible):
    result={}
    for name,sl in BANDS.items():
        mask=np.any(p[:,sl]!=0,axis=1)
        result[name]=similarity(a[mask,sl],b[mask,sl])
        if not np.array_equal(mask,eligible):
            result[name]['union_rows_diagnostic']=similarity(a[eligible,sl],b[eligible,sl])
    return result

def source(row,seed):
    with np.load(checked(row['fields']),allow_pickle=False) as z:
        eligible=z['eligible']
        p=z['p']
    if eligible.dtype!=np.bool_ or p.shape!=(len(eligible),32) or not np.isfinite(p).all():
        raise ValueError('Invalid physical masks or unit projections')
    if not np.array_equal(eligible,np.any(p!=0,axis=1)):
        raise ValueError('Eligibility differs from nonzero physical observations')
    ref=samples(checked(row['stock']))
    native=samples(checked(row['files']['source']))
    if len(ref)!=len(eligible)*640 or native.shape!=ref.shape:
        raise ValueError('Mismatched stock, received and estimation clocks')
    ref_energy=energy(ref)
    if not ref_energy:
        raise ValueError('Silent stock reference')
    target=spectral(ref)
    masks={k:int(np.count_nonzero(np.any(p[:,sl]!=0,axis=1))) for k,sl in BANDS.items()}
    blocks=[dict(first_word=i,stop_word=i+100,eligible=int(eligible[i:i+100].sum()),estoi={},short_reference={})
            for i in range(0,len(eligible)-99,100) if eligible[i:i+100].sum()>=10]
    arms={}
    by_pcm={}
    for arm in ARMS:
        entry=row['files'][arm]
        y=native if arm=='source' else samples(checked(entry))
        if native.shape!=y.shape:
            raise ValueError(f'Wrong sample count for {arm}')
        changed=(y!=native).reshape(-1,640)
        if np.any(changed[~eligible]):
            raise ValueError(f'Changed PCM outside eligible words: {arm}')
        prev=next((k for k,v in by_pcm.items() if np.array_equal(v,y)),None)
        if prev is not None:
            score,short,measures,error=(arms[prev][k] for k in ('estoi','short_reference','bands','pcm_nmse'))
            for block in blocks:
                for key in ('estoi','short_reference'):
                    block[key][arm]=block[key][prev]
        else:
            by_pcm[arm]=y
            score,short=estoi(ref,y,seed)
            measures=bands(spectral(y),target,p,eligible)
            error=energy(y.astype('f8')-ref)/ref_energy
            for block in blocks:
                start=block['first_word']
                samples_slice=slice(640*start,640*(start+100))
                value,small=estoi(ref[samples_slice],y[samples_slice],seed+start+1)
                block['estoi'][arm]=value
                block['short_reference'][arm]=small
        levels=level(y)
        levels['rms_db_re_source']=db(energy(y),energy(native))
        levels['rms_db_re_stock']=db(energy(y),ref_energy)
        levels['preclip_samples']=entry.get('clipped',entry.get('preclip'))
        levels['preclip_fraction']=None if levels['preclip_samples'] is None else levels['preclip_samples']/len(y)
        arms[arm]=dict(estoi=score,short_reference=short,pcm_nmse=error,bands=measures,levels=levels,
                       changed_samples=int(changed.sum()),changed_words=int(changed.any(axis=1).sum()),
                       previously_equal_pcm=prev)
    delta={k:arms['matched']['estoi']-arms[k]['estoi'] for k in CONTROLS}
    return dict(samples=len(ref),native_words=len(eligible),eligible=masks,complete_2s_blocks=len(eligible)//100,
                trailing_unscored_block_words=len(eligible)%100,stock_levels=level(ref),arms=arms,
                whole_estoi_difference=delta,window_count=len(blocks),windows=blocks)

def window_differences(row):
    return np.asarray([[b['estoi']['matched']-b['estoi'][c] for c in CONTROLS] for b in row['windows']],dtype='f8').reshape(-1,3)

def interval(center,draws):
    return {k:dict(effect=float(center[i]),percentile_95=np.quantile(draws[:,i],[.025,.975]).tolist()) for i,k in enumerate(CONTROLS)}

def summaries(rows):
    rng=np.random.default_rng(SEED)
    means={}
    draws={}
    for name,row in rows.items():
        diffs=window_differences(row)
        if not len(diffs):
            row['paired_block_means']=None
            continue
        means[name]=diffs.mean(axis=0)
        idx=rng.integers(len(diffs),size=(DRAWS,len(diffs)))
        draws[name]=diffs[idx].mean(axis=1)
        row['paired_block_means']=interval(means[name],draws[name])
    def group(names):
        names=sorted(names)
        if not names:
            return dict(names=[],independent_sources=0,eligible_blocks=0,paired=None)
        center=np.median([means[k] for k in names],axis=0)
        dist=np.median([draws[k] for k in names],axis=0)
        return dict(names=names,independent_sources=len(names),eligible_blocks=sum(rows[k]['window_count'] for k in names),
                    paired=interval(center,dist))
    enough={k for k,v in rows.items() if v['eligible']['0-800']>=25}
    signed=[]
    for k in sorted(enough):
        a=rows[k]['arms']
        errors={arm:val['bands']['0-800']['normalized_squared_error'] for arm,val in a.items()}
        if all(e is not None for e in errors.values()) and all(errors['matched']<errors[c] for c in CONTROLS):
            signed.append(k)
    eligible=group(enough.intersection(means))
    # The registered listening contrast is matched minus zero correction.
    positive=[k for k in eligible['names'] if rows[k]['whole_estoi_difference']['source']>0]
    with_both=group(set(signed).intersection(means))
    excess=[]
    for k,row in rows.items():
        a=row['arms']
        level_m=a['matched']['levels']
        current=level_m['preclip_samples']
        baseline=a['source']['levels']['preclip_samples']
        if ((current is not None and current>(baseline or 0))
                or level_m['pcm_rails']>a['source']['levels']['pcm_rails']):
            excess.append(k)
    signed_pass=len(signed)>=2
    quality=bool(eligible['paired'] and eligible['paired']['source']['effect']>=.010)
    gates=dict(signed_error_better_than_all_on_two_sufficient_sources=signed_pass,
               median_qualifying_window_gain_at_least_point010=quality,
               positive_whole_estoi_on_two_sufficient_window_sources=len(positive)>=2,
               no_excess_clipping=not excess)
    return dict(all_window_sources=group(means),qualifying_window_sources=eligible,
                qualifying_directions_with_windows=with_both,sufficient_signed_sources=sorted(enough),
                improved_signed_sources=signed,positive_qualifying_whole_sources=positive,excess_clipping_sources=excess,
                gates=gates,signed_signal_gate=signed_pass,listening_gate=all(gates.values()))

def run(pin,path):
    seal_path=WORK/'sealed.json'
    if digest(HERE/'protocol.md')!=PROTOCOL or digest(seal_path)!=pin:
        raise ValueError('Study or forecast seal differs')
    seal=json.loads(seal_path.read_bytes())
    if seal['protocol_sha256']!=PROTOCOL:
        raise ValueError('Forecast registration mismatch')
    required={'address','snow','un-floor','weather','oct08','oct09','hourly','oct04_3205',
              's05','s10','s15','s20','s25','s30','s35','s40'}
    entries=seal['sources']
    if set(entries)!=required:
        raise ValueError(f'Unrecognized cohort: {set(entries)^required}')
    for name,row in entries.items():
        if set(row['files'])!=set(ARMS):
            raise ValueError(f'Wrong conditions for {name}')
        for entry in [*row['files'].values(),row['fields']]:
            checked(entry)
    # All prediction and direction hashes have now closed before any stock is opened.
    rows={}
    for i,name in enumerate(sorted(entries)):
        rows[name]=source(entries[name],SEED+20000*i)
        print(name,rows[name]['eligible']['0-800'],rows[name]['window_count'],flush=True)
    summary=summaries(rows)
    result=dict(protocol_sha256=PROTOCOL,forecasts_sha256=pin,scorer_sha256=digest(Path(__file__)),
                rate=32000,window_words=100,minimum_window_eligible=10,minimum_source_eligible=25,
                bootstrap_seed=SEED,bootstrap_draws=DRAWS,
                interval='Fixed source roster; resample eligible complete native 2s blocks within each source, then median of source means.',
                scores=rows,**summary)
    with path.open('x') as fd:
        json.dump(result,fd,allow_nan=False,indent=2)
        fd.write('\n')
    return result

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('forecast_sha256')
    parser.add_argument('new_result',type=Path)
    args=parser.parse_args()
    with threadpool_limits(1):
        run(args.forecast_sha256,args.new_result)
