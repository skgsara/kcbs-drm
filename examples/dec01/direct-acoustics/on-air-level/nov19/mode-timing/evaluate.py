"""Qualify a coarse-codec-class timing test on MP3-compressed, source-disjoint music."""
import argparse
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy.fft import next_fast_len, rfft, irfft
from scipy.signal import correlate
from sklearn.ensemble import ExtraTreesClassifier
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
sys.path.insert(0, str(ROOT/"examples/dec01/direct-acoustics/on-air-music-quality"))
from predict import DONORS, model

NAMES = ("TCX-inactive", "TCX-unvoiced", "TCX-voiced", "TCX-generic", "HQ", "generic-speech",
         "voiced-speech", "inactive-GSC", "noisy-GSC", "other")
REGIONS = ("A_first_half", "B_second_half", "V_held_out")
SEED, HOP, NATIVE_NOMINATION = 20261221, 320, 2597316839
BINS = ROOT/"work/evs_gcc_independent"
DIGEST_MP3 = "f2f124facfc0b8d73e342851eb90021bdcae87f76e1a674bd3d06871c683b1fc"
DIGEST_NATIVE = "d550cd4b248d926a341b345328911bbfed2b579870f3e46eb9d79108aa042b9b"


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def classes(byte):
    values = np.full(byte.shape, 9, np.int8)
    values[byte >= 252] = byte[byte >= 252] - 252
    for i, match in enumerate((((byte & 252) == 248), np.isin(byte & 252, [80, 152]),
                              (byte & 252) == 88, (byte & 252) == 104, (byte & 252) == 116), 4):
        values[match] = i
    return values


def features(pcm):
    n = len(pcm) // HOP
    if len(pcm) != n*HOP or n == 0:
        raise ValueError("expected whole 20 ms PCM words")
    pcm = np.pad(np.asarray(pcm, dtype=np.float64), (HOP//2, HOP//2), mode="edge")
    centers = np.arange(n)[:, None]*HOP + np.array([40, 160, 280])
    x = np.lib.stride_tricks.sliding_window_view(pcm, HOP)[centers]
    a = (x - x.mean(axis=2, keepdims=True)) * np.hanning(HOP)
    freq = np.fft.rfftfreq(512, 1/16000)
    keep = (freq >= 50) & (freq < 8000)
    freq = freq[keep]
    power = np.abs(np.fft.rfft(a, 512)[:, :, keep])**2
    total = np.sum(power, axis=2, keepdims=True)
    power = np.divide(power, total, out=np.zeros_like(power), where=total > 0)
    mel = 2595*np.log10(1+freq/700)
    edges = np.linspace(2595*np.log10(1+50/700),2595*np.log10(1+8000/700),25)
    groups = np.clip(np.searchsorted(edges, mel, side="right")-1, 0,23)
    if np.min(np.bincount(groups, minlength=24)) == 0:
        raise ValueError("empty spectral group")
    cols = [np.log(np.maximum(power[:,:,groups == i].sum(axis=2), 1e-8)) for i in range(24)]
    for lo,hi in ((50,500),(500,2000),(2000,4000),(4000,8000)):
        sub = np.maximum(power[:,:,(freq >= lo) & (freq < hi)],1e-8)
        cols.append(np.exp(np.log(sub).mean(axis=2))/sub.mean(axis=2))
    raw = np.stack(cols, axis=2).reshape(n,84).astype(np.float32)
    indices = np.clip(np.arange(n)[:,None]+np.arange(-2,3)[None,:],0,n-1)
    valid = (total[:,:,0] > 0).all(axis=1)[indices].all(axis=1)
    return raw[indices].reshape(n,420), valid


def ffmpeg_pcm(path):
    run = subprocess.run(["ffmpeg","-v","error","-nostdin","-threads","1","-i",path,
                          "-ac","1","-ar","16000","-f","s16le","-"], check=True, capture_output=True)
    return np.frombuffer(run.stdout, "<i2")


@dataclass
class Donor:
    name: str
    pcm: np.ndarray
    y: np.ndarray
    x: np.ndarray
    valid: np.ndarray
    meta: dict


def prepare(name, filename, cache, tmp):
    source = cache/"sources"/name/filename
    pinned = json.loads((cache/(name+".json")).read_text())
    if digest(source) != pinned["input_sha256"]:
        raise ValueError(f"{name} source mismatch")
    d = tmp/name
    d.mkdir()
    stream = model.envelope.create_stream(source,90,BINS/"EVS_cod",d)
    if digest(stream) != pinned["encoder_stream_sha256"]:
        raise ValueError(f"{name} encoder mismatch")
    rows = np.fromfile(stream,"<u2").reshape(-1,266)
    if len(rows) != pinned["frames"] or not np.all(rows[:,:2] == [0x6b21,264]):
        raise ValueError("invalid source words")
    octets = np.packbits(rows[:,2:10]==0x81,axis=1)[:,0]
    stock, mp3 = d/"stock.pcm",d/"control.mp3"
    subprocess.run([BINS/"EVS_dec","-q","16",stream,stock],check=True,capture_output=True)
    subprocess.run(["ffmpeg","-v","error","-nostdin","-f","s16le","-ar","16000","-ac","1","-i",stock,
                    "-threads","1","-c:a","libmp3lame","-b:a","96k",mp3],check=True,capture_output=True)
    pcm = ffmpeg_pcm(mp3)
    if len(pcm) != len(rows)*HOP or stock.stat().st_size != len(pcm)*2:
        raise ValueError("MP3 gapless duration mismatch")
    x,valid = features(pcm)
    # A structural-only predictor must ignore a scalar change in gain including sign.
    test = pcm[:120*HOP].astype(np.float64)
    x0, ok = features(test)
    x1, ok1 = features(-.3125*test)
    if not np.array_equal(ok,ok1) or not np.allclose(x0,x1,rtol=1e-6,atol=2e-6):
        raise ValueError("spectral features depend on gain")
    return Donor(name,pcm,classes(octets),x,valid,dict(name=name,frames=len(rows),usable_train_frames=int(valid.sum()),
                 input_sha256=pinned["input_sha256"],stream_sha256=digest(stream),stock_16khz_pcm_sha256=digest(stock),
                 mp3_sha256=digest(mp3),gapless_mp3_pcm_sha256=sha256(pcm.tobytes()).hexdigest()))


def train(donors):
    x = np.vstack([d.x[d.valid] for d in donors])
    y = np.concatenate([d.y[d.valid] for d in donors])
    forest = ExtraTreesClassifier(n_estimators=96,max_depth=14,min_samples_leaf=5,max_features="sqrt",
                                 class_weight="balanced",bootstrap=False,n_jobs=1,random_state=SEED)
    return forest.fit(x,y)


def section_templates(pcm, forest, guard=None):
    n = len(pcm)//HOP
    index = np.arange(n)
    search = (index % 500) < 300
    parts = np.full(n,2)
    parts[search & (index<n//2)] = 0
    parts[search & (index>=n//2)] = 1
    if guard is not None:
        parts[guard[0]:guard[1]] = -1
    # Split every file edge, guard edge, ten-second boundary and half-file boundary.
    cuts = np.unique(np.r_[0,n//2,np.flatnonzero(np.diff(parts)!=0)+1,n])
    templates = np.zeros((3,len(NAMES),n))
    selected = np.zeros((3,n),bool)
    for lo, hi in zip(cuts[:-1], cuts[1:], strict=True):
        j = parts[lo]
        if j < 0 or hi-lo<=6:
            continue
        xx, valid = features(pcm[lo*HOP:hi*HOP])
        use = np.flatnonzero(valid & (np.arange(hi-lo)>=3) & (np.arange(hi-lo)<hi-lo-3))
        if not len(use):
            continue
        prob = np.full((len(use),len(NAMES)),.001)
        prob[:,forest.classes_] += forest.predict_proba(xx[use])
        templates[j][:,lo+use] = np.log(prob).T
        selected[j,lo+use] = True
    for j,row in enumerate(selected):
        if row.any():
            templates[j][:,row] -= np.mean(templates[j][:,row],axis=1,keepdims=True)
    return templates,selected


def timing(native, base, pcm, forest, fixed, ordinal, guard=None):
    tpl, sel = section_templates(pcm,forest,guard)
    n = len(pcm)//HOP
    offsets = np.arange(-60,len(native)-n+61,dtype=np.int64)
    origins = offsets+base
    fixed_ix, = np.flatnonzero(origins==fixed)
    indices = offsets+n-1
    nfft = next_fast_len(len(native)+n-1)
    kernel = rfft(tpl[:,:,::-1],n=nfft)
    counts = np.array([np.rint(correlate((native>=0).astype(float),row.astype(float),
                                       mode="full",method="fft")[indices]).astype(int) for row in sel])
    allowed = counts >= np.maximum(100,.7*sel.sum(axis=1))[:,None]

    def scores(y):
        channels = y[None,:] == np.arange(len(NAMES))[:,None]
        wave = irfft((rfft(channels,n=nfft)[None,:,:]*kernel).sum(axis=1),n=nfft)[:,indices]
        return np.divide(wave,counts,out=np.full_like(wave,-np.inf),where=allowed)

    values = scores(native)
    rows = np.flatnonzero(native>=0)
    blocks = [rows[i:i+25] for i in range(0,len(rows),25)]
    controls = []
    for draw in range(63):
        rng = np.random.default_rng([SEED,ordinal,draw])
        perm = native.copy()
        perm[rows] = native[np.concatenate([blocks[i] for i in rng.permutation(len(blocks))])]
        controls.append(scores(perm).max(axis=1))
    controls = np.asarray(controls)
    record = {}
    for j,name in enumerate(REGIONS):
        valid = np.flatnonzero(allowed[j])
        val = values[j]
        null = controls[:,j]
        row = dict(windows=int(sel[j].sum()),eligible_candidates=len(valid),frames_at_fixed=int(counts[j,fixed_ix]),
                   passes=False,shuffled_maxima=[float(x) if np.isfinite(x) else None for x in null])
        record[name] = row
        if not len(valid) or not allowed[j,fixed_ix]:
            continue
        ordered = valid[np.argsort(-val[valid],kind="stable")]
        alt = valid[valid!=fixed_ix]
        far = valid[np.abs(valid-fixed_ix)>=10]
        near = [i for i in [fixed_ix-1,fixed_ix+1] if 0<=i<len(offsets) and allowed[j,i]]
        sc = float(val[fixed_ix])
        next_gap = float(sc-val[alt].max()) if len(alt) else None
        near_gap = float(sc-val[near].max()) if len(near)==2 else None
        far_gap = float(sc-val[far].max()) if len(far) else None
        row.update(fixed_score=sc,fixed_rank=int(np.sum(val>=sc)),best_coordinate=int(origins[ordered[0]]),
                   best_score=float(val[ordered[0]]),global_margin=next_gap,immediate_margin=near_gap,nonlocal_margin=far_gap,
                   null_exceedances=int(np.sum(null>=sc)),passes=bool(sc>.02 and next_gap is not None and next_gap>1e-10
                              and near_gap is not None and near_gap>=.001 and far_gap is not None and far_gap>=.01
                              and np.all(null<sc)))
    return dict(fixed_coordinate=int(fixed),num_candidates=len(offsets),sections=record,
                passes=all(r["passes"] for r in record.values()))


def native_classes(projection):
    with np.load(projection,allow_pickle=False) as d:
        ticks = d["ticks"].astype(np.int64)
        octets = d["direct_octets"][:,:,0]
        known = d["direct_octet_mask"][:,:,0]
        coords = (ticks[:,None]*20+np.arange(20))[known]
        if len(coords)==0 or np.any(np.diff(coords)<=0):
            raise ValueError("empty or unordered native timeline")
        base = int(coords[0])
        slots = np.full(int(coords[-1])-base+1,-1,np.int8)
        slots[coords-base] = classes(octets[known])
    return base,slots


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--a1",type=Path,default=model.BASELINE)
    p.add_argument("--output",type=Path,default=HERE/"result.json")
    args = p.parse_args()
    with threadpool_limits(limits=1), TemporaryDirectory() as tmp:
        sources = [prepare(name,file,args.a1,Path(tmp)) for name,file in DONORS]
        checks = []
        for i,s in enumerate(sources):
            lo,hi = len(s.y)//4,3*len(s.y)//4
            others = [d for d in sources if d is not s]
            check = timing(s.y,0,s.pcm[lo*HOP:hi*HOP],train(others),lo,i)
            check.update(target=s.name,donors=[d.name for d in others],passage_slots=[lo,hi])
            checks.append(check)
            print(s.name,"completed",flush=True)
        passed = all(c["passes"] for c in checks)
        broadcast = None
        if passed:
            forest = train(sources)
            mp3 = ROOT/"examples/nov19/mothers-voice.mp3"
            proj = ROOT/"work/dec01-iq/nov19-level/receiver/transport/direct-slots.npz"
            if digest(mp3)!=DIGEST_MP3 or digest(proj)!=DIGEST_NATIVE:
                raise ValueError("historical MP3 or native projection mismatch")
            pcm = ffmpeg_pcm(mp3)
            if len(pcm)!=5160*HOP:
                raise ValueError("historical MP3 grid mismatch")
            base,y = native_classes(proj)
            broadcast = timing(y,base,pcm,forest,NATIVE_NOMINATION,3,guard=(2840,3460))
            broadcast.update(mp3_sha256=DIGEST_MP3,projection_sha256=DIGEST_NATIVE,native_base=base,
                             gapless_pcm_sha256=sha256(pcm.tobytes()).hexdigest(),excluded_guard=[2840,3460])
    result = dict(method="source-disjoint coarse codec mode vs normalized spectral shape",classes=NAMES,
                  sources=[s.meta for s in sources],positive_controls=checks,controls_passed=passed,
                  paired_sections_passed=sum(int(s["passes"]) for c in checks for s in c["sections"].values()),
                  total_positive_sections=9,broadcast_mp3_opened=passed,broadcast=broadcast,
                  accepted=bool(broadcast and broadcast["passes"]),
                  native_coordinate_at_mp3_frame_zero=NATIVE_NOMINATION if broadcast and broadcast["passes"] else None,
                  protocol_sha256=digest(HERE/"protocol.md"),scorer_sha256=digest(Path(__file__)),
                  a1_preparer_sha256=digest(model.PREPARER),stock_decoder_sha256=digest(BINS/"EVS_dec"),
                  stock_encoder_sha256=digest(BINS/"EVS_cod"))
    args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
