"""Apply the fixed KCBS-2 speech-band estimator to one receiver's signed speech."""
from hashlib import file_digest
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import wave

import numpy as np
from scipy.io import wavfile
from scipy.ndimage import uniform_filter1d
from scipy.signal.windows import hann
from threadpoolctl import threadpool_limits

from kcbs_station_fields import NativeObservations

MODEL = Path(__file__).resolve().parents[1]/"models/kcbs-station-speech-v1.npz"
MODEL_SHA = "577385dc5124e7ca460497826e773b6055183a94d6b9696a9a7b65018e872110"
RATE = 32000
WORD = 640
HOP = 320
WINDOW = hann(1280, sym=False)
CENTERS = 125 * 2.**(np.arange(15)/3)
FREQ = np.fft.rfftfreq(len(WINDOW),1/RATE)
BANDS = np.array([(FREQ >= f*2**(-1/6)) & (FREQ < f*2**(1/6)) for f in CENTERS],float)
BINS = (FREQ>100) & (FREQ<3400)
BLEND = np.array([np.interp(np.log(FREQ[BINS]), np.log(np.r_[100,CENTERS,3400]), row)
                  for row in np.eye(17)[1:-1]])
RAMP = np.sin(np.linspace(0,np.pi/2,160))**2
BLOCK = 256


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream,"sha256").hexdigest()


def frames(pcm, start, stop):
    """Return centered 40 ms windows at the requested 10 ms centers."""
    left = start*HOP-WORD
    right = (stop-1)*HOP+WORD
    lo,hi = max(0,left),min(len(pcm),right)
    local = np.pad(pcm[lo:hi],(lo-left,right-hi))
    return np.lib.stride_tricks.sliding_window_view(local,len(WINDOW))[::HOP]


def band_powers(pcm, moments):
    for lo in range(0,len(moments),BLOCK):
        hi = min(lo+BLOCK,len(moments))
        spectrum = np.fft.rfft(frames(pcm,lo,hi)*WINDOW)
        moments[lo:hi] = (spectrum.real**2+spectrum.imag**2) @ BANDS.T


def context(powers, lo, hi, mean):
    # The largest 51-hop mean needs 25 hops on each side. The original
    # nearest endpoint and gradient rules apply at the two true WAV edges.
    a,b = max(0,lo-25),min(len(powers),hi+25)
    logged = 10*np.log10(np.maximum(powers[a:b]/mean,1e-9))
    core = slice(lo-a,hi-a)
    columns = [logged[core],np.gradient(logged,axis=0)[core]]
    for width in (5,21,51):
        smoothed = uniform_filter1d(logged,width,axis=0,mode="nearest")
        columns.append((logged-smoothed)[core])
    return columns


def gains(pcm, native, first, segment, powers, mean, model, lo, hi):
    hops = np.arange(lo,hi)
    word = np.minimum(hops//2,len(pcm)//WORD-1)
    a,b = max(0,int(word[0])-2),min(len(pcm)//WORD,int(word[-1])+3)
    (features, compact, pitch), observed = native.features(first+a,first+b,*segment)
    t = word-a
    neighbors = [compact[np.clip(t+d,0,b-a-1)] for d in (-2,-1,1,2)]
    local = np.column_stack((features[t], *neighbors, *context(powers,lo,hi,mean), hops%2, pitch[t])).astype(np.float32)
    z = np.clip((local[:,model["columns"]]-model["mean"])/model["scale"],-8.,8.)
    hidden = np.tanh(z@model["basis"] + model["bias"])
    forecast = np.column_stack((z,hidden)) @ model["coef"] + model["offset"]
    active = observed & pcm[a*WORD:b*WORD].reshape(-1,WORD).any(axis=1)
    return np.clip(forecast,-18.,18.) * (.5*active[t])[:,None]


def blend_edges(adjusted, pcm, start, stop, native, first):
    total = len(pcm)//WORD
    a,b = max(0,start-1),min(total,stop+1)
    _,mask = native.words(first+a,first+b)
    active = mask.any(1) & pcm[WORD*a:WORD*b].reshape(-1,WORD).any(1)
    before = np.r_[False,active[:-1]]
    after = np.r_[active[1:],False]
    own = slice(start-a,stop-a)
    taper = np.broadcast_to(active[own,None],(stop-start,WORD)).astype(float)
    taper[(active & ~before)[own],:160] = RAMP
    taper[(active & ~after)[own],-160:] = RAMP[::-1]
    source = pcm[start*WORD:stop*WORD]
    return source + taper.ravel()*(adjusted-source)


def synthesize_block(pcm, scheduled, start, stop, native, first):
    lo = max(0,2*start-1)
    hi = min(len(scheduled),2*stop+2)
    spectrum = np.fft.rfft(frames(pcm,lo,hi)*WINDOW)
    multiplier = np.power(10.,(scheduled[lo:hi]@BLEND)/20)
    spectrum[:,BINS] *= multiplier
    time = np.fft.irfft(spectrum)*WINDOW
    summed = np.zeros((hi-lo-1)*HOP+len(WINDOW))
    norm = np.zeros_like(summed)
    for i,row in enumerate(time):
        span = slice(i*HOP,i*HOP+len(WINDOW))
        summed[span] += row
        norm[span] += WINDOW**2
    crop = (start*WORD-lo*HOP)+WORD
    span = slice(crop,crop+(stop-start)*WORD)
    return blend_edges(summed[span]/norm[span],pcm,start,stop,native,first)


def render(native, source, dest, first, samples, model, scratch):
    rate,pcm = wavfile.read(source,mmap=True)
    if rate!=RATE or pcm.ndim!=1 or pcm.dtype!=np.int16 or len(pcm)!=samples or not samples or samples%WORD:
        raise ValueError("Expected signed 32 kHz speech on a native 20 ms grid")
    total = samples//WORD
    hops = total*2+1
    moments = np.memmap(scratch/"band-powers",mode="w+",dtype=np.float64,shape=(hops,15))
    band_powers(pcm,moments)
    # A compact scalar per hop reproduces the original global mean without
    # allocating a duration-sized floating-point waveform.
    totals = np.memmap(scratch/"power-sum",mode="w+",dtype=np.float64,shape=(hops,))
    for lo in range(0,hops,BLOCK):
        hi = min(lo+BLOCK,hops)
        totals[lo:hi] = moments[lo:hi].sum(axis=1)
    mean = max(float(np.mean(totals)),1e-20)
    segment = native.segment(first,first+total)
    schedule = np.memmap(scratch/"gains",mode="w+",dtype=np.float64,shape=(hops,15))
    for lo in range(0,hops,BLOCK):
        hi = min(lo+BLOCK,hops)
        schedule[lo:hi] = gains(pcm,native,first,segment,moments,mean,model,lo,hi)
    del moments,totals
    (scratch/"band-powers").unlink()
    (scratch/"power-sum").unlink()
    # Two bounded synthesis passes preserve one peak factor for the entire
    # WAV. Neither pass needs a duration-sized raw PCM scratch file.
    peak = 0.
    for start in range(0,total,BLOCK):
        stop = min(start+BLOCK,total)
        floating = synthesize_block(pcm,schedule,start,stop,native,first)
        peak = max(peak,float(np.max(abs(floating))))
    factor = min(1.,31456/max(1.,peak))
    delivered_peak = 0
    with wave.open(str(dest),"wb") as stream:
        stream.setparams((1,2,RATE,0,"NONE","not compressed"))
        for start in range(0,total,BLOCK):
            stop = min(start+BLOCK,total)
            raw = synthesize_block(pcm,schedule,start,stop,native,first)*factor
            signed = np.rint(raw).astype("<i2")
            delivered_peak = max(delivered_peak,int(np.abs(signed.astype(np.int32)).max()))
            stream.writeframesraw(signed.tobytes())
    return dict(gain=factor,peak=delivered_peak)


def apply_received(radio_dir, directory, rows):
    """Update the staged pitch-synchronous files and their listening ledger."""
    if not rows:
        return
    if digest(MODEL)!=MODEL_SHA:
        raise ValueError("Station speech model differs from its signed release")
    radio = json.loads((radio_dir/"report.json").read_bytes())
    diversity = radio.get("diversity",{})
    selected = diversity if diversity.get("status")=="combined" else radio
    paths = [radio_dir/selected[key]["file"] for key in ("direct_slots","direct_lsf_endpoint_bounds","estimated_voiced_pitch")]
    with TemporaryDirectory(dir=directory) as temp, np.load(MODEL,allow_pickle=False) as weights, threadpool_limits(limits=1):
        scratch = Path(temp)
        model = {key:weights[key] for key in weights}
        native = NativeObservations(*paths,scratch)
        updates = []
        for index,row in enumerate(rows):
            source = directory/row["file"]
            if digest(source)!=row["sha256"]:
                raise ValueError("Pitch-synchronous speech differs from its signed receipt")
            name = f"station-{index:03d}.wav"
            target = scratch/name
            first = 20*row["first_native_tick"]+row["first_slot"]
            with TemporaryDirectory(dir=scratch) as working:
                levels = render(native,source,target,first,row["samples"],model,Path(working))
            update = dict(file=name, sha256=digest(target), station_source_sha256=row["sha256"],
                          station_model_sha256=MODEL_SHA, station_gain=levels["gain"], station_peak=levels["peak"],
                          gain=levels["gain"], maximum_signed_magnitude=levels["peak"])
            for original, previous in (("gain", "harmonic_gain"), ("maximum_signed_magnitude", "harmonic_peak")):
                if original in row:
                    update[previous] = row[original]
            updates.append(update)
        for row,update in zip(rows,updates,strict=True):
            (scratch/update["file"]).replace(directory/update["file"])
            row.update(update)
