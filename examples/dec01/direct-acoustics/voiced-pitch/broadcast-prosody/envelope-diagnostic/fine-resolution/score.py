"""Test fine time and frequency resolution using gain-only changes on the genuine IQ carrier."""
from pathlib import Path
import sys

import numpy as np
from scipy.io import wavfile
from scipy.signal import sosfiltfilt

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import diagnose as earlier
from forecast import FIELD

PIN = "6b74c3460455f24efdb1006a6737149a6b9e8894d4372c9e12ef6c84b37abd1e"
APPLY = (earlier.FREQ > 100) & (earlier.FREQ < 3400)
FREQ = earlier.FREQ[APPLY]
PRIMARY = ("57-76", "95-114")


def frequency_grids():
    grids = {}
    for name, divisions in (("third", 3), ("sixth", 6)):
        nominal = 125 * 2.**(np.arange(14 * divisions // 3 + 1) / divisions)
        limits = 2.**(.5 / divisions)
        bands = [np.flatnonzero((earlier.FREQ >= c/limits) & (earlier.FREQ < c*limits)) for c in nominal]
        grids[name] = (nominal, bands)
    for name, limit in (("bin_matched", 3175), ("bin_full", 3375)):
        index = np.flatnonzero((earlier.FREQ >= 125) & (earlier.FREQ <= limit))
        grids[name] = (earlier.FREQ[index], [np.array([i]) for i in index])
    return grids


def interpolation(centers):
    nodes = np.log(np.r_[100, centers, 3400])
    return np.stack([np.interp(np.log(FREQ), nodes, weights) for weights in np.eye(len(nodes))[1:-1]])


def curve(before, after, centers, bands):
    supported = np.array([bool(b.size) for b in bands])
    active = [b for b in bands if b.size]
    if all(len(b)==1 for b in active):
        i = np.array(active).ravel()
        denominator, numerator = before[:,i], after[:,i]
    else:
        denominator = np.column_stack([before[:,b].sum(axis=1) for b in active])
        numerator = np.column_stack([after[:,b].sum(axis=1) for b in active])
    gains = np.clip(10*np.log10((numerator+1e-20)/(denominator+1e-20)), -18, 18)
    return gains @ interpolation(centers[supported])


def analysis(wave):
    frames = np.lib.stride_tricks.sliding_window_view(np.pad(wave, 640), 1280)[::160]
    return np.fft.rfft(frames * earlier.WINDOW)


def synthesis(spectrum, n, hop):
    if hop==320:
        return earlier.synthesize(spectrum, n)
    frames = np.fft.irfft(spectrum) * earlier.WINDOW
    total = np.zeros(n+1280)
    norm = np.zeros(n+1280)
    for i, frame in enumerate(frames):
        segment = slice(i*hop,i*hop+1280)
        total[segment] += frame
        norm[segment] += earlier.WINDOW**2
    return total[640:640+n]/norm[640:640+n]


def render(original, gains, wave, taper, reference, hop):
    modified = original.copy()
    positive = 10.**(gains/20.)
    assert np.all(np.isfinite(positive)) and np.min(positive)>0
    modified[:,APPLY] *= positive
    assert np.array_equal(modified[:,~APPLY],original[:,~APPLY])
    phase_difference = float(np.max(np.abs(np.angle(modified[:,APPLY]*original[:,APPLY].conj()))))
    assert phase_difference < 1e-12
    out = wave + taper * (synthesis(modified, len(wave), hop)-wave)
    scale = min(1., 31456/max(1.,float(np.max(abs(out)))))
    signed = np.rint(out*scale).astype('<i2')
    peak = int(np.max(abs(signed.astype(int))))
    rails = int(np.count_nonzero((signed==-32768)|(signed==32767)))
    assert peak<=31456 and not rails
    return dict(estoi=earlier.estoi(reference,signed),scale=scale, peak=peak,rails=rails,
                maximum_frame_phase_error_rad=phase_difference)


def aligned_cases(original, curves, wave, taper, ref):
    cases = {}
    differences = {}
    for grid, full in curves.items():
        ten = full.copy()
        ten[1::2] = (full[:-2:2]+full[2::2])/2
        missing = (full-ten)[1::2]
        differences[grid]=dict(median_abs_midpoint_db=float(np.median(abs(missing))),
                               rms_midpoint_db=float(np.sqrt(np.mean(missing**2))))
        for label,gains in (("5ms",full),("10ms",ten)):
            cases[f"{grid}_{label}"] = render(original,gains,wave,taper,ref,160)
    cases["bridge_third_10ms"] = render(original[::2],curves["third"][::2],wave,taper,ref,320)
    for name,gains in (("bin_matched_5ms_gain75",.75*curves["bin_matched"]),
                       ("bin_matched_5ms_half_innovation",.5*(curves["third"]+curves["bin_matched"]))):
        cases[name] = render(original,gains,wave,taper,ref,160)
    return dict(cases=cases,intermediate_measurements=differences)


def main():
    earlier.checked(HERE/"protocol.md",PIN)
    grids=frequency_grids()
    grid_info={k:[dict(center=float(c), fft_frequencies_hz=earlier.FREQ[b].tolist()) for c,b in zip(v[0],v[1],strict=True)]
               for k,v in grids.items()}
    clean = earlier.read(HERE.parents[1]/"clean-speech.json")
    rate, source=wavfile.read(earlier.checked(earlier.WORK/"nov28-selected-received.wav",
                                              clean["files"]["listening/speech-001.wav"]))
    assert rate==32000 and source.dtype==np.int16 and source.ndim==1
    frozen=earlier.read(earlier.WORK/"mix-seal.json")["files"]["nov28"]
    assert frozen["arms"]["received"]["sha256"]==clean["files"]["listening/speech-001.wav"]
    native=earlier.read(FIELD/"programme-listening/expanded/cf32/report.json")["speech"]
    assert native["projection_sha256"]==clean["native_projection"]
    mask=np.zeros(frozen["timeline_words"],bool)
    for start, count in native["files"][0]["received_ranges"]:
        mask[start:start+count]=True
    assert len(source)==len(mask)*640 and np.count_nonzero(mask)==clean["estimated_words"]
    sys.path.append(str(FIELD/"open-speech/python"))
    am=earlier.load_module("fine_envelope_sidebands",earlier.AC/"simulcast-validation/sideband-reference/listening/compare.py")
    sidebands=am.sidebands()
    published=earlier.read(HERE.parent/"results.json")["panels"]
    panels={}
    for a,b in earlier.PANELS:
        panel=f"{a}-{b}"
        wave=source[a*rate:b*rate].astype(float)
        support=mask[50*a:50*b]
        assert support.all()
        taper=earlier.taper(support)
        original=analysis(wave)
        before=abs(original)**2
        unity={}
        for hop in (160,320):
            restored=synthesis(original[::hop//160], len(wave), hop)
            np.testing.assert_array_equal(np.rint(restored).astype('<i2'),wave)
            unity[str(hop)]=float(np.max(abs(wave-restored)))
        rms_wave=np.sqrt(np.mean(sosfiltfilt(earlier.BAND,wave)**2))
        directions={}
        for g,r in (("upper","lower"),("lower","upper")):
            ref=am.aligned(sidebands[r],a,len(wave))
            right=am.aligned(sidebands[g],a,len(wave))
            entry=dict(reference=r,baseline=earlier.estoi(ref,wave),mutual_reference=earlier.estoi(ref,right),
                       noiseless=earlier.estoi(ref,ref))
            for shift in (0,5):
                guide=am.aligned(sidebands[g],a+shift,len(wave))
                scale=rms_wave/np.sqrt(np.mean(sosfiltfilt(earlier.BAND,guide)**2))
                after=abs(analysis(guide*scale))**2
                curves={k:curve(before,after,c,bands) for k,(c,bands) in grids.items()}
                result=aligned_cases(original,curves,wave,taper,ref)
                result["rms_match_scale"]=float(scale)
                entry[str(shift)]=result
                if g=="upper":
                    expected=published[panel]["scores"]["full" if shift==0 else "shifted"]["estoi"]
                    np.testing.assert_allclose(result["cases"]["bridge_third_10ms"]["estoi"],expected,atol=1e-10,rtol=0)
            directions[g]=entry
        panels[panel]=dict(received=int(support.sum()), native_words=len(support), unity_errors=unity,
                           directions=directions)
        print(f"Scored {panel}",flush=True)
    keys=panels[PRIMARY[0]]["directions"]["upper"]["0"]["cases"].keys()
    summary={}
    for name in keys:
        s={}
        for scope,labels in (("primary",PRIMARY),("all",tuple(panels))):
            rows=[d for p in labels for d in panels[p]["directions"].values()]
            matched=np.array([r["0"]["cases"][name]["estoi"] for r in rows])
            displaced=np.array([r["5"]["cases"][name]["estoi"] for r in rows])
            gap=float((matched-displaced).min())
            s[scope]=dict(comparisons=len(rows),minimum=float(matched.min()),maximum=float(matched.max()),
                          minimum_displacement_gap=gap,minimum_060_and_gap=bool(matched.min()>=.60 and gap>=.10),
                          minimum_062_and_gap=bool(matched.min()>=.62 and gap>=.10))
        summary[name]=s
    earlier.save(HERE/"results.json",dict(protocol=PIN,scorer=earlier.sha(Path(__file__)), iq=clean["iq"],
        speech=clean["files"]["listening/speech-001.wav"],projection=clean["native_projection"],
        am_iq=am.am.IQ,previous=earlier.sha(HERE.parent/"results.json"),metadata=dict(
        open_low_frequency=100,open_high_frequency=3400,affected_fft_bins=len(FREQ),fields=grid_info),
        reference_guided_offline=True,panels=panels,summary=summary))


if __name__=="__main__":
    main()
