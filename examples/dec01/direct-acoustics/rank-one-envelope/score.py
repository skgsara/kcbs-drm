"""Open offline stock/AM references after verifying all protected and corrected forecasts."""
import argparse
from pathlib import Path
import sys

import numpy as np
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

import envelope as h
from fit import measure
from predict import ARMS,FIT,SOURCE,model

sys.path.insert(0,str(h.HERE.parent/'simulcast-validation/extended'))
from check_pcm import waveform_quality

AM='2ddf965b43aaa1eaa454e5e50a7c1bc1e44e455cfc589978f2c8492d2ef7907d'


def levels(p,y,n):
    rms=lambda a:np.sqrt(np.mean(a.astype(float)**2))
    return dict(gain_db=float(20*np.log10(rms(y)/rms(p))),clipped_fraction=n/len(p),
                rail_count=int(np.sum((y==-32768)|(y==32767))))


def signed(item):
    sr,w=wavfile.read(h.check(h.ROOT/item['path'],item['sha256']))
    if sr!=32000 or w.dtype!=np.int16 or len(w)!=item['samples']:
        raise ValueError('Wrong signed waveform clock')
    return w


def authored(record,stock_entry,v,seed):
    bodies={k:signed(record['files'][k]) for k in ARMS}
    base=bodies['protected']
    stock=np.fromfile(h.check(h.ROOT/stock_entry['path'],stock_entry['sha256']),'<i2')
    if len(stock)!=len(base):
        raise ValueError('Mismatched stock clock')
    r=h.target(h.bands(base),h.bands(stock))
    oracle=r @ v
    candidate,n=h.render(base,oracle,v,1.)
    bodies['stock_scalar_oracle']=candidate
    scores={k:measure(stock,a,seed) for k,a in bodies.items()}
    with np.load(h.check(h.ROOT/record['coordinates']['path'],record['coordinates']['sha256'])) as q:
        correlations={k:float(np.corrcoef(oracle,q[k])[0,1]) for k in q.files}
        nmse={k:float(np.mean((q[k]-oracle)**2)/np.mean(oracle**2)) for k in q.files}
    return dict(estoi=scores,levels={k:levels(base,a,n if k=='stock_scalar_oracle' else record['files'][k]['clipped'])
                 for k,a in bodies.items()},true_variance_fraction=float(np.sum(oracle**2)/np.sum(r**2)),
                 true_scalar_sd=float(oracle.std()),scalar_correlations=correlations,scalar_mse_ratio=nmse)


def air(record):
    am=np.load(h.check(h.FIELD/'simulcast-validation/sideband-reference/reference.npy',AM),mmap_mode='r')
    prior=h.FIELD/'simulcast-validation/receiver-waveform/estimated-speech/estimate-001.wav'
    p=signed(dict(path=str(prior.relative_to(h.ROOT)),sha256='b9ea54c7423a390d7a803ee7e3aeac2f595c9630ad0aa7b7b78dc6682efb00d4',samples=14840*640))
    sl=slice(6*32000,12*32000)
    original=waveform_quality(p[sl],am,300,0,-326)
    if round(original['fixed'],3)!=.226 or round(original['shifted'],3)!=.001:
        raise ValueError('Earlier verified 6–12 s comparison differs')
    bodies={k:signed(record['files'][k]) for k in ARMS}
    return dict(registered_released_replay=original,score={k:waveform_quality(a[sl],am,300,0,-326) for k,a in bodies.items()},
                levels={k:levels(bodies['protected'],a,record['files'][k]['clipped']) for k,a in bodies.items()},
                full_source_seconds=len(p)/32000,scored_seconds=[6,12],am_sha256=AM)


def run(pin):
    seal=h.read(h.check(h.WORK/'forecasts.json',pin))
    if seal['protocol_sha256']!=h.PROTO or seal['fit_sha256']!=FIT:
        raise ValueError('Wrong forecast study')
    v,_,_=model()
    for r in seal['sources'].values():
        if set(r['files'])!=set(ARMS):
            raise ValueError('Missing arms before external scoring')
        for item in r['files'].values():
            h.check(h.ROOT/item['path'],item['sha256'])
    seoul=h.read(h.check(h.HERE.parent/'korean-contrast-abx/sources.json',SOURCE))['held_out']
    archive=h.read(h.check(h.WORK/'aircheck-inputs.json',seal['aircheck_sha256']))['admitted']
    stocks={n:r['stock'] for n,r in (seoul|archive).items()}
    if set(seal['sources'])!=(set(stocks)|{'nov28'}):
        raise ValueError('Incomplete source panel')
    reports={n:authored(seal['sources'][n],r,v,h.SEED+i) for i,(n,r) in enumerate(stocks.items())}
    radio=air(seal['sources']['nov28'])
    def gain(n,k):
        r=reports[n]['estoi']
        return r['candidate']-r[k]
    paired={}
    take=np.random.default_rng(h.SEED).integers(8,size=(10000,8))
    for k in ('protected','common','shuffled'):
        d=np.array([gain(n,k) for n in seoul])
        paired[k]=dict(median=float(np.median(d)),positive=int(np.sum(d>0)),
                       bootstrap_95=np.quantile(np.median(d[take],axis=1),[.025,.975]).tolist())
    g=paired['protected']
    ar=bool(archive) and all(gain(n,'protected')>=.005 for n in archive)
    true=radio['score']['candidate']
    guards=[r['levels']['candidate'] for r in [*reports.values(),radio]]
    gates=dict(seoul_eight_gain=g['median']>=.005 and g['positive']>=6,
          seoul_beats_both_controls=all(paired[k]['median']>0 for k in ('common','shuffled')),archive_threshold=ar,
          true_rf_threshold=true['fixed']-radio['score']['protected']['fixed']>=.005 and true['fixed']>true['shifted'],
          whole_source_levels=all(abs(q['gain_db'])<=1 for q in guards),
          whole_source_clipping=all(q['clipped_fraction']<.001 for q in guards))
    return dict(protocol_sha256=h.PROTO,fit_sha256=FIT,forecast_sha256=pin,scorer_sha256=h.digest(Path(__file__)),
                authored=reports,archive_names=list(archive),seoul_paired=paired,radio=radio,gates=gates,passed=all(gates.values()))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('forecasts_sha256')
    args=p.parse_args()
    with threadpool_limits(1):
        h.save(h.WORK/'result.json',run(args.forecasts_sha256))
