"""Measure the sealed 110-second IQ estimate against full-history stock EVS erasures."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy.signal import resample_poly
import soundfile as sf

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import solo

ACOUSTICS = HERE.parents[4]
sys.path.insert(0, str(ACOUSTICS / "music-donor-spectrum/artist-diversity/performance-erasure"))
import measure as stock

REGISTER = "c6083c0de7a449506b0af7b094a0054fd04314aae80258ebfe0f32123a34ec69"
QUERIES = "42c385f896368bd26f89dbe9d79363479c4693bfafb0c887a016d6516e80362c"
ARCHIVE = "201767fd7f877f1561dea1c0a0794fbe331fca0eb1cdbf674445fc95ec7cf7be"
START = 4734400  # 147.95 s on the 32 kHz mono comparison clock.
SHIFT = 5*32000
LENGTH = 110*32000
PANELS = {"primary":(0,5500), "first-half":(0,2750), "second-half":(2750,5500)}


def digest_array(array):
    return sha256(array.tobytes()).hexdigest()


def native():
    seal = json.loads(solo.fp.checked(HERE.parent/"queries.json",QUERIES).read_bytes())
    q = seal["panels"]["primary"]
    path = solo.fp.checked(HERE.parent/"mothers-voice-native-0-110s.flac",q["flac_sha256"])
    waveform,rate = sf.read(path,dtype="int16")
    if rate != 32000 or waveform.shape != (LENGTH,) or digest_array(waveform) != q["signed_pcm_sha256"]:
        raise ValueError("Signed PCM query differs from primary seal")
    masks = solo.fp.checked(solo.OUT/"queries.npz",seal["all_queries"])
    with np.load(masks,allow_pickle=False) as z:
        mask = ~z["gap-primary"]
    if mask.shape != (5500,) or mask.sum() != q["received_words"] or waveform.reshape(-1,640)[~mask].any():
        raise ValueError("Native reception mask disagrees with listening timeline")
    return waveform,mask


def master(waveform,mask):
    path = solo.fp.checked(solo.fp.FIELD/"nov19-received-period/reference/173139-audio.wav",ARCHIVE)
    # Round up to a whole encoder word and keep one second beyond the shifted comparison.
    end = ((START+SHIFT+LENGTH+639)//640+50)*640
    stereo,rate = sf.read(path,always_2d=True)
    if rate != 48000 or stereo.shape[1] != 2:
        raise ValueError("Unexpected archived master channels or clock")
    source = (resample_poly(stereo.mean(1),2,3)[:end]*32768)
    if len(source) != end or not np.isfinite(source).all():
        raise ValueError("Invalid source or insufficient guard time")
    reference = source[START:START+55*32000].reshape(-1,640)
    estimate = waveform[:55*32000].reshape(-1,640)
    ok = mask[:2750] & (np.mean(reference**2,axis=1) > (32768*0.001)**2)
    window = np.hanning(640)
    def power(frames):
        bins = np.fft.rfft(frames[ok]*window,axis=1)[:,10:81]
        return float(np.sum(np.abs(bins)**2))
    fit = float(np.sqrt(power(estimate)/power(reference)))
    cap = 32760/float(np.max(abs(source)))
    gain = min(fit,cap)
    pcm = np.rint(source*gain).astype("<i2")
    return pcm,dict(gain_fit=fit,gain_cap=cap,gain_used=gain,gain_fit_words=int(ok.sum()),
                    normalized_master_peak_lsb=int(abs(pcm.astype("i4")).max()),master_pcm_sha256=digest_array(pcm))


def selected_masks(received):
    masks = {}
    for name,(first,end) in PANELS.items():
        window = np.zeros(5500,dtype=bool)
        window[first:end] = True
        masks[name+"-all"] = window
        masks[name+"-received"] = window & received
    return masks


def at_clock(x,shift=0):
    return x[START+shift:START+shift+LENGTH].reshape(-1,640)


def distance(estimate,reference,masks):
    return {name:stock.measurements(estimate[mask],reference[mask]) for name,mask in masks.items()}


def run():
    solo.fp.checked(HERE/"protocol.md",REGISTER)
    waveform,received = native()
    pcm,levels = master(waveform,received)
    with TemporaryDirectory() as directory:
        folder = Path(directory)
        frames = stock.bits_from(pcm,folder)
        serial_hash = stock.digest(folder/"stock.192")
    good = stock.decode(b"".join(frames),len(frames))
    masks = selected_masks(received)
    truth = at_clock(good)
    signed = waveform.reshape(-1,640)
    observed = {
        "listener_vs_intact_stock":distance(signed,truth,masks),
        "master_vs_intact_stock":distance(at_clock(pcm),truth,masks),
        "listener_vs_master":distance(signed,at_clock(pcm),masks),
        "listener_vs_intact_stock_shifted_5s":distance(signed,at_clock(good,SHIFT),masks),
    }
    curves = {name:{r:[] for r in stock.RATES} for name in masks}
    for rate in stock.RATES:
        for draw in range(1 if rate==0 else 8):
            drop = np.random.default_rng([2026120301,3,draw]).random(len(frames)) < rate/100
            drop[:10] = False
            if rate:
                impaired = stock.decode(b"".join(stock.LOST if lost else frame
                                        for lost,frame in zip(drop,frames,strict=True)),len(frames))
                compared = at_clock(impaired)
            else:
                compared = truth
            scores = distance(compared,truth,masks)
            for name,metrics in scores.items():
                curves[name][rate].append(metrics["full_db"])
        print(f"Finished {rate}% loss",flush=True)
    panels = {}
    for name,mask in masks.items():
        curve = {rate:dict(mean=float(np.mean(draws)),draws=draws) for rate,draws in curves[name].items()}
        means = [c["mean"] for c in curve.values()]
        value = observed["listener_vs_intact_stock"][name]["full_db"]
        monotone = bool(np.all(np.diff(means)>0))
        equivalent = float(np.interp(value,means,stock.RATES)) if monotone and means[0]<=value<=means[-1] else None
        panels[name] = dict(words=int(mask.sum()),comparisons={k:v[name] for k,v in observed.items()},
                            calibration=curve,monotone=monotone,equivalent_erasure_percent=equivalent,
                            threshold_25_db=curve[25]["mean"],meets_25_percent=value<=curve[25]["mean"])
    result = dict(protocol=REGISTER,queries=QUERIES,archive_wav=ARCHIVE,code=stock.digest(Path(__file__)),
                  stock_helper=stock.digest(Path(stock.__file__)),stock_encoder=stock.digest(stock.TOOLS/"EVS_cod"),
                  stock_decoder=stock.digest(stock.TOOLS/"EVS_dec"),stock_frames=len(frames),stock_g192=serial_hash,
                  stock_intact_pcm_sha256=digest_array(good),first_comparison_sample=START,levels=levels,panels=panels)
    (HERE/"results.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")


if __name__ == "__main__":
    run()
