"""Check all saved level shifts, held-out word identities and the emitted broadcast WAV."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys

import numpy as np
from model import AC,FIELD,HERE,OLD,ROOT,WORK,checked,read,save,sha

sys.path.insert(0,str(ROOT/'scripts'))
from kcbs_harmonic_speech import synthesize


def run():
    sealed=read(HERE/'seal.json')
    originals=read(AC/'contextual-speech/waveform-objective/headroom/forecasts.json')['sources']
    rows={}
    for name,record in sealed['sources'].items():
        old_current=read(OLD/'mix-seal.json')['files'][name]['arms']['received']['sha256']
        assert sha(WORK/(name+'-baseline.wav'))==old_current
        with np.load(checked(WORK/(name+'-schedule.npz'),record['schedule'])) as z:
            first=int(z['first']);family=z['family'];idx=np.flatnonzero(family==1)
            np.testing.assert_array_equal(idx+first,z['voiced_coord'])
            exact=family==2;missing=family==0
            checks={}
            for arm,d in [('received',z['shift']),('rotated',z['rotated_shift'])]:
                lags=z['baseline_lags']+d[:,None]
                np.testing.assert_allclose(np.diff(lags,axis=1),np.diff(z['baseline_lags'],axis=1),rtol=0,atol=1e-11)
                np.testing.assert_array_equal(z[arm][idx],12800/lags[:,-1])
                np.testing.assert_array_equal(z[arm][exact],z['baseline'][exact])
                assert np.isnan(z[arm][missing]).all() and np.isfinite(z[arm][~missing]).all()
                assert np.all(lags>=z['lag_low']-1e-9) and np.all(lags<=z['lag_high']+1e-9)
                cents=1200*np.abs(np.log2(z[arm][idx]/z['baseline'][idx]))
                checks[arm]=dict(unchanged_generic=int(exact.sum()),unchanged_missing=int(missing.sum()),
                    shifted_voiced=int(np.count_nonzero(np.abs(d)>1e-8)),voiced_words=int(len(idx)),
                    changed_at_least_25_cents=int((cents>=25).sum()),changed_at_least_100_cents=int((cents>=100).sum()),
                    correction_median_abs_cents=float(np.median(cents)),outside_bounds=0,changed_within_word_differences=0)
            if name=='nov28':
                a=originals[name]['candidate']
                src=checked(ROOT/a['path'],record['source_waveform'])
                with TemporaryDirectory(dir=WORK) as temp:
                    temp=Path(temp);p=temp/'runtime.wav'
                    health=synthesize(src,p,z['received'],first,temp/'scratch.raw')
                    checked(p,record['arms']['received']['sha256'])
                    checks['received']['bounded_runtime_replay']=dict(sha256=sha(p),**health)
        rows[name]=checks
    save(HERE/'audit.json',dict(reader=sha(Path(__file__)),seal=sha(HERE/'seal.json'),sources=rows))


if __name__=='__main__':run()
