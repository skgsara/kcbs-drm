"""Freeze both quadrature signs on every held artist, then score independent stock audio."""
import hashlib
from pathlib import Path
import sys
from unittest.mock import patch
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import anchor
from measure import ref
from seal import h, sources

original=anchor.anchored


def quadratures(broad,frequency,targets):
    _,plus=original(broad,frequency,targets)
    return plus,-plus


def sha(x):
    return hashlib.sha256(x.tobytes(order='C')).hexdigest()


def bootstrap(values):
    v=np.asarray(values)
    ix=np.random.default_rng(2026120326).integers(0,len(v),(10000,len(v)))
    return np.quantile(np.median(v[ix],axis=1),[.025,.975]).tolist()


def main():
    assets=anchor.runtime.load_models()
    pins=h.read(h.HERE/'forecasts.json')['forecasts']
    waves,ledger={},{}
    # This single process keeps signed forecasts in memory until the full cohort
    # is sealed. Only the test harness substitutes the pair of oscillator signs.
    with patch.object(anchor,'anchored',quadratures):
        for name,c,w,pin,count in sources():
            if not name.startswith('fma-'):continue
            assert np.all(np.diff(c)==1)
            raw=anchor.render(w,c,assets)
            signed=dict(current=raw['current'],candidate=raw['anchored'],reverse=raw['quadrature'])
            entry=pins[name]
            with np.load(h.artist.checked(h.OUT/'forecasts'/entry['file'],entry['sha256'])) as z:
                np.testing.assert_array_equal(signed['current'],z['corrected'])
            waves[name]=signed
            ledger[name]=dict(native_source=pin,words=count,signed={k:sha(y) for k,y in signed.items()},
                              rails={k:int(np.isin(y,[-32768,32767]).sum()) for k,y in signed.items()})
    assert len(ledger)==16
    h.write(HERE/'forecasts.json',dict(protocol=h.digest(HERE/'protocol.md'),candidate_renderer=h.digest(HERE.parent/'anchor.py'),
        forecast_and_scorer=h.digest(Path(__file__)),artists=ledger))
    old=h.read(h.HERE/'waveform-scores.json')['fma']
    results={}
    for name,target in ref.fma_cases():
        keep=ref.active(target); truth=ref.levels(target)
        detail={k:float(np.sqrt(np.mean((ref.levels(y)-truth)**2,axis=1))[keep].mean()) for k,y in waves[name].items()}
        assert abs(detail['current']-old[name]['arms']['corrected']['full_db'])<.001
        results[name]=dict(active_words=int(keep.sum()),scores=detail)
    assert set(results)==set(ledger)
    summaries={}
    for arm in ['current','reverse']:
        gain=np.array([r['scores'][arm]-r['scores']['candidate'] for r in results.values()])
        summaries[arm]=dict(median=float(np.median(gain)),mean=float(gain.mean()),improved=int((gain>0).sum()),
                            worst=float(gain.min()),best=float(gain.max()),artist_bootstrap95=bootstrap(gain))
    a=summaries['current']
    improves=a['improved']>=10 and a['median']>=.02 and all(v['artist_bootstrap95'][0]>0 for v in summaries.values())
    retains=a['artist_bootstrap95'][0]>-.03 and a['worst']>=-.10
    h.write(HERE/'results.json',dict(seal=h.digest(HERE/'forecasts.json'),artists=results,paired_gain=summaries,
        quality_improvement=bool(improves),within_registered_quality_margin=bool(retains)))
    print(summaries,improves,retains,flush=True)


if __name__=='__main__':
    main()
