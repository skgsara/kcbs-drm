"""Independently verify both baseline clocks, restoration of signed samples and changed-band energy."""
from pathlib import Path
import sys

import numpy as np
import soundfile as sf
from scipy.signal import welch

import common as c
from common import s
import score_spectra as first
sys.path.insert(0,str(c.HERE/"additive"))
import access
import partial as a


def band_energy(before,after):
    d = (after.astype(float)-before).ravel()
    freq,power = welch(d,32000,nperseg=4096,noverlap=2048)
    total = power.sum()
    return dict(rms_signed_units=float(np.sqrt(np.mean(d*d))),
               fraction_below_500hz=float(power[freq<500].sum()/total) if total else None,
               fraction_above_1khz=float(power[freq>=1000].sum()/total) if total else None)


def phase_test():
    n=100
    t=np.arange(n*640)/32000
    frequency=440*2**((40-69)/12)
    fundamental=np.cos(2*np.pi*frequency*t+.32)
    base=np.rint(1100*fundamental+650*np.cos(2*np.pi*1100*t+.91)).astype("<i2").reshape(n,640)
    hz=np.full(n,frequency)
    words=np.zeros((n,33),np.uint8)
    words[:,0],words[:,6]=252,24
    n_features=a.o.features(base,words,hz)[0].shape[1]
    control=dict(mean=np.zeros(n_features),sd=np.ones(n_features),coef=np.zeros((n_features,4)),
                 target_mean=np.array([1.2,0,0,0]))
    delta=a.effects(base,words,hz,hz,control)["candidate"]
    sl=slice(16000,-16000)
    phase=float(np.corrcoef(delta[sl],fundamental[sl])[0,1])
    contrast=[abs(delta[sl]@np.exp(-2j*np.pi*f*t[sl])) for f in (frequency,1100)]
    leak=float(contrast[1]/contrast[0])
    assert phase>.9999 and leak<.001
    return dict(note="E2",frequency_hz=frequency,phase_correlation=phase,ratio_at_unrelated_1100_hz=leak)


def common_context():
    inputs=s.read(c.HALF/"forecasts.json")["forecasts"]
    cutoff=1320
    fit=s.read(a.HERE/"fit.json")
    with np.load(s.checked(c.HERE/"weights.npz",fit["source_model"])) as z:
        model=dict(z)
    old=c.assets()[1:]
    out={}
    histories={}
    full=s.read(c.HERE/"forecasts.json")["cases"]
    for label in ("3205","6140"):
        r=full[label]
        native=s.FIELD/f"programme-selection/receiver/nov27-{label}/transport/direct-slots.npz"
        coords,words=c.observed(s.checked(native,r["input"]))
        words=words[:cutoff]
        coords=coords[:cutoff]
        prior=inputs[label]
        with np.load(s.checked(c.HWORK/"forecasts"/prior["file"],prior["sha256"])) as z:
            base=z["corrected"]
            np.testing.assert_array_equal(z["coordinates"],coords)
        note=c.notes.predict(words,*old)
        corrections=a.effects(base,words,note["new"],note["original"],model)
        out[label]={k:s.raw(a.o.render(base,v,fit["tested"])[0]) for k,v in corrections.items()}
        with np.load(s.checked(c.WORK/"forecasts"/r["file"],r["sha256"])) as z:
            histories[label]=z["baseline"][:cutoff]
    assert out["3205"]==out["6140"]
    bad=np.flatnonzero((histories["3205"]!=histories["6140"]).any(axis=1))
    return dict(common_words=cutoff,independent_signed=out,default_different_full_context_words=int(len(bad)),
                first_differing_word_with_full_context=int(bad[0]) if len(bad) else None)

def complete_carriers():
    cases = access.cases()
    short,short_mask = access.waves(cases["3205"])
    long,long_mask = access.waves(cases["6140"])
    assert (len(short_mask),len(long_mask))==(1320,1340)
    np.testing.assert_array_equal(short_mask,long_mask[:1320])
    panels = {"primary":slice(120,720),"second":slice(720,1320)}
    return {k:{label:int(np.count_nonzero(short[k][sl]!=long[k][sl])) for label,sl in panels.items()}
            for k in a.ARMS}


def run():
    c.register()
    rec = s.read(c.HERE/"forecasts.json")
    add = s.read(a.HERE/"forecasts.json")
    shelf_err = max(r["max_relative_shelf_energy_error"] for r in add["cases"].values())
    assert shelf_err<1e-9
    masks = {}
    files = {}
    spans = {"3205":(2.4,14.4),"duet":(20,35),"solo":(55,70)}
    for key,pin in access.cases().items():
        base,mask = first.checked_waves(rec["cases"][key])
        new,same = access.waves(pin)
        np.testing.assert_array_equal(mask,same)
        np.testing.assert_array_equal(base["baseline"],new["baseline"])
        for arm in new:
            assert new[arm].dtype==np.int16 and new[arm].shape==base["baseline"].shape and not new[arm][~mask].any()
        if key not in spans: continue
        start,stop=spans[key]
        sl=slice(round(50*start),round(50*stop))
        lo,hi=int(sl.start),int(sl.stop)
        masks[key] = dict(timeline=len(mask),received=int(mask.sum()),first=pin["first"],pairs=pin["pairs"],shelf_energy_error=pin["max_relative_shelf_energy_error"],
                  replaced=band_energy(base["baseline"][sl],base["candidate"][sl]),added=band_energy(new["baseline"][sl],new["candidate"][sl]))
        # Each stereo channel uses the same unchanged PCM16 gain; channel 1
        # is default, channel 2 is additive. No reference sound enters either.
        stereo = np.column_stack([new[k][sl].ravel() for k in ("baseline","candidate")])
        f = a.HERE/(key+"-default-left-added-right.flac")
        sf.write(f,stereo,32000,subtype="PCM_16")
        heard,rate=sf.read(f,dtype="int16")
        assert rate==32000
        np.testing.assert_array_equal(heard,stereo)
        files[key] = dict(file=f.name,seconds=[start,stop],native_first=pin["first"]+lo,words=hi-lo,
                          received=int(mask[sl].sum()),sha256=s.digest(f))
    decision = {}
    for folder in (c.HERE,a.HERE):
        spect = s.read(folder/"spectra.json")
        pitch = s.read(folder/"pitch.json")
        assert spect["forecasts"]==pitch["forecasts"]==s.digest(folder/"forecasts.json")
        decision[folder.name] = dict(spectra=spect["passes"],signed_pitch=pitch["passes"],all_gates=spect["passes"] and pitch["passes"])
    s.save(c.HERE/"verification.json",dict(protocol=c.REG,added_protocol=a.REG,variants=len(rec["cases"]),all_signed_shapes_and_rf_masks=True,
        phase_control=phase_test(),equal_context=common_context(),different_full_context_samples=complete_carriers(),
        shelf_max_energy_error=shelf_err,windows=masks,paired_files=files,decisions=decision,verifier=s.digest(Path(__file__))))


if __name__=="__main__":
    run()
