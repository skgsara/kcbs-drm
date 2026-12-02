"""Unprompted clock-pip search in a signed waveform or masked native EVS octets."""
from hashlib import file_digest, sha256
from pathlib import Path
import json
import subprocess
import tempfile

import numpy as np
from scipy import signal
from scipy.io import wavfile
from sklearn.ensemble import ExtraTreesClassifier

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p/"scripts/listen_kcbs_iq.py").is_file())
PRIOR = ROOT/"examples/dec01/direct-acoustics/march-signon/hour-pips"
STORE = ROOT/"work/dec02-spectrum/march-signon/hour-pips/direct"
WORK = ROOT/"work/dec02-spectrum/original-nov15-article/time-pips"
PROTOCOL = "fa06a975b909a86e34693dad85ff7ccf6bf8716f5d06999cbc3162daa36e1d79"
ENC = dict(float=ROOT/"work/evs_gcc_independent/EVS_cod",
           fixed=ROOT/"work/dec02-spectrum/independent/fixed-src/EVS_cod")
NATIVE = ROOT/"work/dec02-spectrum/narrow-runtime/original-3205/radio/diversity/transport/direct-slots.npz"
VISIBLE = np.arange(33)%3 != 1
RATE, HOP = 32000, 640
GRID = np.arange(250, 1101, 25)
FREQ = np.unique(np.r_[GRID, 2*GRID])


def digest(path):
    with path.open("rb") as src:
        return file_digest(src, "sha256").hexdigest()


def save(path, doc):
    path.write_text(json.dumps(doc, indent=2, allow_nan=False)+"\n")


def read_words(path):
    data = np.fromfile(path, "<u2").reshape(-1,266)
    assert np.all(data[:,:2]==[0x6b21,264])
    direct = data[:,2:][:,np.repeat(VISIBLE,8)]
    assert np.isin(direct,[127,129]).all()
    return np.packbits(direct==129,axis=1)


def encode(folder, encoder, audio):
    pcm, encoded = folder/"test.s16", folder/"test.g192"
    pcm.write_bytes(audio.tobytes())
    subprocess.run([encoder,"-q","-max_band","SWB","13200","32",pcm,encoded],
                   stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,check=True)
    words = read_words(encoded)
    n = len(audio)//HOP
    assert n <= len(words) <= n+1
    return words[:n]


def noise(rng, n, db):
    y = rng.standard_normal(n)
    pole = rng.uniform(0,.92)
    y = signal.lfilter([1], [1,-pole], y)
    return y*(32767*10**(db/20)/np.sqrt(np.mean(y*y)))


def tone(rng, n, hz, db):
    t = np.arange(n)/RATE
    x = 32767*10**(db/20)*np.sin(2*np.pi*t*hz+rng.uniform(-np.pi,np.pi))
    edge = np.sin(np.linspace(0,np.pi/2,160))**2
    x[:160] *= edge
    x[-160:] *= edge[::-1]
    return x


def quantize(x):
    return np.clip(np.rint(x),-32768,32767).astype("<i2")


def features(words):
    bits = np.unpackbits(words,axis=1).astype("f4")
    padded = np.pad(bits,((2,2),(0,0)),mode="edge")
    windows = np.lib.stride_tricks.sliding_window_view(padded,5,axis=0)
    return np.concatenate((windows.mean(axis=2),np.abs(np.diff(windows,axis=2)).mean(axis=2)),axis=1)


def train(folder):
    rng = np.random.default_rng(37095313)
    freq = 250+2000*(np.arange(720)+rng.random(720))/720
    freq = np.r_[freq, np.full(80,-1)]
    rng.shuffle(freq)
    x, labels = [], []
    fingerprint = sha256()
    for start in range(0,len(freq),20):
        wave = []
        for hz in freq[start:start+20]:
            n = RATE
            db = rng.uniform(-29,-7)
            bg = noise(rng,n,db-rng.uniform(13,45))
            if hz > 0:
                bg += tone(rng,n,hz,db)
            elif rng.random()<.13:
                bg[:] = 0
            wave.append(quantize(bg))
        pcm = np.concatenate(wave)
        words = encode(folder,ENC["float"],pcm)
        fingerprint.update(words.tobytes())
        for hz,seg in zip(freq[start:start+20],words.reshape(-1,50,22),strict=True):
            block = features(seg)[5:46:5]
            x.append(block)
            labels.extend([round(hz/50)*50 if hz>0 else 0]*len(block))
    forest = ExtraTreesClassifier(n_estimators=96,min_samples_leaf=3,max_depth=18,max_features=36,
                                  random_state=47031,n_jobs=1)
    forest.fit(np.concatenate(x),labels)
    return forest, fingerprint.hexdigest()


def held_wave(i, kind):
    rng = np.random.default_rng([893411,i])
    hz, db = rng.uniform(300,1075),rng.uniform(-25,-9)
    first = int(rng.integers(26,84))
    spacing = (30,70)[i%2] if kind=="spacing" else 50
    wave = noise(rng,8*RATE,db-rng.uniform(15,39))
    for j in range(4):
        h = hz if j<3 or kind=="frequency" else 2*hz
        n = HOP*(10 if j<3 else 100)
        x = tone(rng,n,h,db)
        off = HOP*(first+j*spacing)
        if kind!="noise":
            wave[off:off+n] += x
    return quantize(wave),float(hz),first


def window_series(wav):
    # The 100 ms analysis is centered on the native 20 ms grid.
    n = 5*HOP
    frames = np.lib.stride_tricks.sliding_window_view(np.pad(wav,(n//2,n//2)),n)[::HOP][:len(wav)//HOP]
    bins = np.fft.rfftfreq(n,1/RATE)
    def bands(r):
        return np.array([np.searchsorted(bins, FREQ-r),np.searchsorted(bins,FREQ+r,side="right")])
    lo, hi = bands(20)
    a, b = bands(130)
    data = []
    for first in range(0,len(frames),128):
        power = abs(np.fft.rfft(frames[first:first+128]*np.hanning(n)))**2
        cs = np.pad(power.cumsum(axis=1),((0,0),(1,0)))
        data.append((cs[:,hi]-cs[:,lo])/np.maximum(1.,cs[:,b]-cs[:,a]))
    return np.concatenate(data)


def field_series(forest,words):
    classes = forest.classes_.astype(float)
    smooth = np.exp(-.5*((classes[:,None]-FREQ)/32)**2)
    smooth[classes==0] = 0
    return forest.predict_proba(features(words))@smooth


def find(data, avail, threshold):
    # An onset must have all five analysis words at the scored coordinates.
    ok = np.convolve(np.pad(avail.astype(int),(2,2)),np.ones(5,dtype=int),mode="valid")==5
    cs = np.pad(np.cumsum(data,axis=0),((1,0),(0,0)))
    csok = np.r_[0,ok.cumsum()]
    start = np.arange(max(0,len(data)-240+1))
    fi = np.searchsorted(FREQ,GRID)
    estimates = []
    for k in range(4):
        idx = np.searchsorted(FREQ,2*GRID) if k==3 else fi
        left,right = ((160,240) if k==3 else (50*k+3,50*k+8))
        # Use the preceding inter-pip interval for the long tone.
        bl,br = ((130,140) if k==3 else (50*k+20,50*k+30))
        main = (cs[start+right][:,idx]-cs[start+left][:,idx])/(right-left)
        background = (cs[start+br][:,idx]-cs[start+bl][:,idx])/(br-bl)
        missing = ((csok[start+right]-csok[start+left]!=right-left) |
                   (csok[start+br]-csok[start+bl]!=br-bl))
        diff = main-background
        diff[missing] = -np.inf
        estimates.append(diff)
    curve = np.min(estimates,axis=0)
    count = int(np.isfinite(curve[:,0]).sum())
    calls = []
    while np.isfinite(curve).any():
        t,f = np.unravel_index(np.argmax(curve),curve.shape)
        score = float(curve[t,f])
        if calls and score<threshold:
            break
        calls.append(dict(first_s=float(t/50),final_s=float(t/50+3),base_hz=int(GRID[f]),
                          score=score,accepted=score>=threshold,
                          contrasts=[float(item[t,f]) for item in estimates]))
        curve[max(0,t-249):t+250] = -np.inf
    return dict(eligible_onsets=count,events=calls)


def classify(method,series,available=None):
    if available is None:
        available = np.ones(len(series),bool)
    return find(series,available,.12 if method=="field" else .33)


def stable_music(compact, models, synthesize):
    words = np.zeros((len(compact),33),dtype="u1")
    words[:,VISIBLE] = compact
    coords = np.arange(880000,880000+len(compact),dtype="i8")
    return np.concatenate(list(synthesize(words,coords,models,stable_phase=True))).ravel()


def released_models():
    import sys
    path = ROOT/"examples/dec01/direct-acoustics/music-donor-spectrum/artist-diversity/half-hop"
    sys.path.insert(0,str(path))
    import half_hop_runtime as music
    return music.load_models(),music.synthesize


def real_iq(forest):
    path = ROOT/"work/original-iq-listening/3205-music.wav"
    mask = np.zeros(9840,bool)
    compact = np.zeros((len(mask),22),"u1")
    with np.load(NATIVE,allow_pickle=False) as z:
        keep = z["direct_octet_mask"][:,:,VISIBLE].all(axis=2)
        rows,slots = np.nonzero(keep)
        pos = z["ticks"][rows].astype("i8")*20+slots-2580295440
        take = (pos>=0)&(pos<len(mask))
        mask[pos[take]] = True
        compact[pos[take]] = z["direct_octets"][rows[take],slots[take]][:,VISIBLE]
    rate,pcm = wavfile.read(path)
    assert rate==RATE and len(pcm)==len(mask)*HOP and mask.sum()==8376 and not pcm.reshape(-1,HOP)[~mask].any()
    assert digest(path)=="d1dc538a8c9d19102525f18e088dec759f2b5327e20ea756e2b96e2b08591b61"
    assert digest(NATIVE)=="be3f975d9cf0da7f3c5c5f501e109992fa5ba4d595c6fd786856a3e0b142e29a"
    series = dict(field=field_series(forest,compact),music=window_series(pcm))
    # Persist the full IQ-only score fields for the subsequent reference comparison.
    np.savez_compressed(WORK/"iq-only.npz",available=mask,**series)
    return dict(projection_sha256=digest(NATIVE),music_sha256=digest(path),native_origin=2580295440,
                complete_words=int(mask.sum()),timeline_words=len(mask),
                fields_sha256=digest(WORK/"iq-only.npz"),
                scans={key:classify(key,r,mask) for key,r in series.items()})


def counts(held):
    summary = {}
    for codec,data in held.items():
        summary[codec] = {}
        for key in ("clear","field","music"):
            passed,wrong,position,frequency = 0,0,[],[]
            for row in data:
                event = row[key]["events"][0]
                if row["kind"]!="correct":
                    wrong += int(event["accepted"])
                    continue
                dt,dh = abs(event["first_s"]-row["first_s"]),abs(event["base_hz"]-row["base_hz"])
                position.append(dt)
                frequency.append(dh)
                passed += int(event["accepted"] and dt<=.16000001 and dh<=40)
            summary[codec][key] = dict(correct=passed,false_positives=wrong,
                                       median_time_error_s=float(np.median(position)),
                                       median_frequency_error_hz=float(np.median(frequency)))
    return summary


def main():
    assert digest(HERE/"protocol.md")==PROTOCOL
    WORK.mkdir(parents=True,exist_ok=True)
    models,synthesize = released_models()
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        forest,bank = train(folder)
        print("Trained field calibration.",flush=True)
        iq = real_iq(forest)
        save(HERE/"iq-only.json",dict(protocol=PROTOCOL,script=digest(Path(__file__)),**iq))
        print("Sealed whole IQ scan.",flush=True)
        held = {}
        for name, encoder in ENC.items():
            held[name] = []
            for i in range(32):
                kind = "correct" if i<16 else ("spacing","frequency","noise")[(i-16)%3]
                pcm,hz,first = held_wave(i%16,kind)
                words = encode(folder,encoder,pcm)
                music = stable_music(words,models,synthesize)
                held[name].append(dict(kind=kind,base_hz=hz,first_s=first/50,
                    projected_sha256=sha256(words.tobytes()).hexdigest(),pcm_sha256=sha256(pcm.tobytes()).hexdigest(),
                    clear=classify("clear",window_series(pcm)),field=classify("field",field_series(forest,words)),
                    music=classify("music",window_series(music))))
            print("Finished",name,"independent controls.",flush=True)
        arch = {}
        old = json.loads((PRIOR/"direct/transfer.json").read_text())
        for label in ("reiff","williams"):
            root = STORE/label
            words = read_words(root.with_suffix(".192"))
            expected = old["archives"][label]
            pcm = np.fromfile(root.with_suffix(".pcm"),"<i2")
            words = words[:len(pcm)//HOP]
            assert sha256(words.tobytes()).hexdigest()==expected["projection_prefix_sha256"]
            # Full archived prefix, including ordinary audio elsewhere, is searched.
            music = stable_music(words,models,synthesize)
            arch[label] = dict(expected_final_s=expected["known_file_clock_seconds"],
                projection_sha256=expected["projection_prefix_sha256"],clear=classify("clear",window_series(pcm)),
                field=classify("field",field_series(forest,words)),music=classify("music",window_series(music)))
        result = dict(protocol=PROTOCOL,script=digest(Path(__file__)),training_direct_sha256=bank,
                      stock_encoders={name:digest(path) for name,path in ENC.items()},
                      iq_only_sha256=digest(HERE/"iq-only.json"),held=held,summary=counts(held),archives=arch)
        save(HERE/"calibration.json",result)
        print(json.dumps(result["summary"]),flush=True)


if __name__=="__main__":
    main()
