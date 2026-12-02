"""Reconstruct every held signed prediction with independent channel-by-channel FFTs."""
from pathlib import Path

import numpy as np
from scipy.fft import irfft, rfft
import soundfile as sf

from study import COHORTS, EARLIER, ESTIMATOR, HELD, HERE, OUT, ROOT, WORK, carriers, checked, digest, direct, geometry, read, save


def verify():
    shape, base = geometry()
    fit = read(HERE/"fit.json")
    seal = read(HERE/"seal.json")
    scored = read(HERE/"results.json")
    assert digest(HERE/"seal.json") == scored["seal"] and digest(HERE/"fit.json") == seal["fit"]
    held = read(checked(ESTIMATOR/"forecasts.json",HELD))["files"]
    results = {}
    with np.load(checked(HERE/"weights.npz",fit["model"]),allow_pickle=False) as model, np.load(checked(OUT/"forecasts.npz",seal["forecasts"]),allow_pickle=False) as saved, np.load(checked(WORK/"partial-stock-controls/forecasts.npz",base["forecasts"]),allow_pickle=False) as prior:
        for name,location in COHORTS.items():
            words,m = direct(held[name],held[name]["words"])
            ids,active,expected = (saved[name+"_"+k] for k in ("indices","active","waves"))
            np.testing.assert_array_equal(prior[name+"_indices"],ids)
            np.testing.assert_array_equal(prior[name+"_features"],active)
            calculated = np.zeros_like(expected)
            checked_rows = np.zeros(len(ids),bool)
            tags = np.column_stack((prior[name+"_mode"],prior[name+"_geometry"]))
            for i,(mode,cols) in enumerate(shape):
                layout = sum(1 for earlier,_ in shape[:i] if earlier==mode)
                take = np.flatnonzero((tags == [mode,layout]).all(1))
                assert not np.any(checked_rows[take]) and m[ids[take]][:,cols].all()
                checked_rows[take] = True
                payload = np.zeros((len(take),33),dtype=np.uint8)
                payload[:,cols] = words[ids[take]][:,cols]
                mask = np.zeros_like(payload,bool)
                mask[:,cols] = True
                x = carriers(payload,mask)
                for arm in range(2):
                    y = sum(irfft(rfft(x[:,:,c],axis=1)*model[f"h{i}"][:,c,arm],axis=1) for c in range(3))
                    assert np.isfinite(y).all() and np.max(abs(y)) < 32767.5
                    calculated[take,:,arm] = np.rint(y).astype("<i2")
            assert checked_rows.all() and not calculated[~active].any()
            np.testing.assert_array_equal(expected,calculated)
            folder = WORK/location
            spec = read(folder/"frozen.json")["files"]["stock"]
            wave,sr = sf.read(checked(folder/spec["path"],spec["sha256"]),dtype="int16")
            assert sr==32000
            reference = wave.reshape(-1,640)[ids[active]].astype(float).ravel()
            forecast = calculated[active,:,0].astype(float).ravel()
            target_energy = np.dot(reference,reference)
            cov = np.dot(reference,forecast)
            estimated_energy = np.dot(forecast,forecast)
            oracle = cov/estimated_energy
            expected_error = (target_energy + estimated_energy - 2*cov)/target_energy
            observed = scored["results"][name]["scores"]["model"]["0"]["active"]["squared_error_over_silence"]
            np.testing.assert_allclose(expected_error,observed,atol=1e-12,rtol=0)
            results[name] = dict(verified_signed_samples_two_arms=int(calculated.size),
                                 silent_words=int((~active).sum()),posthoc_optimal_global_gain=float(oracle),
                                 best_global_gain_relative_error=float(1 - cov*cov/(estimated_energy*target_energy)))
    save(HERE/"verification.json",dict(code=digest(Path(__file__)),results=digest(HERE/"results.json"),checks=results))


if __name__ == "__main__":
    verify()
