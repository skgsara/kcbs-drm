"""Recompute all solo listening distances and one stock impairment with a second FFT."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from scipy.fft import rfft

import quality


def per_word(candidate,truth):
    observed = truth.astype(float).reshape(-1,640)
    estimated = candidate.astype(float).reshape(-1,640)
    active = np.sqrt(np.mean(observed**2,axis=1)) > 32768*.001
    frequencies = np.fft.rfftfreq(640,1/32000)
    frequency_mask = (frequencies>=50)&(frequencies<=7950)
    window = np.hanning(640)
    def log_spectrum(x):
        return 20*np.log1p(np.abs(rfft(x*window,axis=1)[:,frequency_mask]))/np.log(10)
    d = log_spectrum(estimated)-log_spectrum(observed)
    return np.sqrt(np.mean(d*d,axis=1)),active


def run():
    report = json.loads((quality.HERE/"results.json").read_bytes())
    clock = json.loads((quality.HERE/"clock.json").read_bytes())
    wave,mask = quality.native()
    master,levels = quality.master(wave,mask)
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        frames = quality.stock.bits_from(master,folder)
        serial_hash = quality.stock.digest(folder/"stock.192")
    good = quality.stock.decode(b"".join(frames),len(frames))
    assert serial_hash==report["stock_g192"]==clock["stock_g192"]
    assert quality.digest_array(good)==report["stock_intact_pcm_sha256"]==clock["stock_pcm_sha256"]
    assert levels["master_pcm_sha256"]==report["levels"]["master_pcm_sha256"]==clock["master_pcm_sha256"]
    assert report["code"]==quality.stock.digest(Path(quality.__file__))
    rng = np.random.default_rng([2026120301,3,0])
    lost = rng.uniform(size=len(frames))<0.25
    lost[:10] = False
    bad = np.array([0x6b20,0],dtype="<u2").tobytes()
    impaired = quality.stock.decode(b"".join(bad if absent else intact for absent,intact in zip(lost,frames,strict=True)),len(frames))
    full = quality.at_clock(good)
    pairs = {"listener_vs_intact_stock":(wave,full),"master_vs_intact_stock":(quality.at_clock(master),full),
             "listener_vs_master":(wave,quality.at_clock(master)),"listener_vs_intact_stock_shifted_5s":(wave,quality.at_clock(good,160000)),
             "draw_zero_at_25_percent":(quality.at_clock(impaired),full)}
    errors = []
    gap_metric = None
    for key,(a,b) in pairs.items():
        distances,active = per_word(a,b)
        if key=="listener_vs_intact_stock":
            gap_metric = float(distances[~mask & active].mean())
        for name,include in quality.selected_masks(mask).items():
            panel = report["panels"][name]
            select = active & include
            if key=="draw_zero_at_25_percent":
                published = panel["calibration"]["25"]["draws"][0]
            else:
                entry = panel["comparisons"][key]
                assert entry["active_words"]==select.sum()
                published = entry["full_db"]
            discrepancy = abs(distances[select].mean()-published)
            if discrepancy>=5e-5:
                raise ValueError(f"{name} {key} differs by {discrepancy} dB")
            errors.append(discrepancy)
    for panel in report["panels"].values():
        curve = panel["calibration"]
        rates = sorted(map(int,curve))
        means = [np.mean(curve[str(r)]["draws"]) for r in rates]
        assert all(len(curve[str(r)]["draws"])==(1 if r==0 else 8) for r in rates)
        assert np.all(np.diff(means)>0)
        value = panel["comparisons"]["listener_vs_intact_stock"]["full_db"]
        assert abs(np.interp(value,means,rates)-panel["equivalent_erasure_percent"])<1e-10
        assert panel["meets_25_percent"]==(value<=means[rates.index(25)])
    quality.stock.write(quality.HERE/"verification.json",dict(scorer=quality.stock.digest(Path(__file__)),
                        result=quality.stock.digest(quality.HERE/"results.json"),clock=quality.stock.digest(quality.HERE/"clock.json"),
                        stock_frames=len(frames),draw_zero_at_25_dropped_frames=int(lost.sum()),
                        direct_cell_count=len(errors),largest_absolute_difference_db=float(max(errors)),
                        active_gap_word_distance_db=gap_metric))


if __name__=="__main__":
    run()
