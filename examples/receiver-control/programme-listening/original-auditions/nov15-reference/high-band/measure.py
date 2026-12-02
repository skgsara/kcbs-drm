"""Check original high-band broadcast dynamics against the published 48 kHz web feed."""
import argparse
from pathlib import Path
import sys

import numpy as np
from scipy.stats import rankdata
import soundfile as sf

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import acoustic as a
sys.path.insert(0,str(a.ROOT/"scripts"))
from evs_direct_fd_bwe import BANDS_HZ, fd_bwe_fields

PIN = "a4f5d583a65500be9009552a3ab73bd74f1d666e469db102e097490824500387"
OUT = a.OUT/"high-band"


def select(projection, first, mask):
    with np.load(projection,allow_pickle=False) as z:
        fields = fd_bwe_fields(z["direct_octets"],z["direct_octet_mask"])
        levels = fields["spectral_levels_q1"]
        rows,slots = np.nonzero((levels>=0).all(axis=-1))
        positions = z["ticks"][rows].astype("i8")*20+slots-first
        inside = (positions>=0) & (positions<len(mask))
        rows,slots,positions = rows[inside],slots[inside],positions[inside]
        keep = mask[positions]
        rows,slots,positions = rows[keep],slots[keep],positions[keep]
        assert (np.diff(positions)>0).all()
        return dict(word=positions,levels=levels[rows,slots]/2.,classes=fields["bwe_class"][rows,slots])


def freeze():
    OUT.mkdir(parents=True,exist_ok=True)
    q = a.json.loads((HERE.parent/"query.json").read_bytes())
    p = a.FIELD/"broadcast-prosody/current-3205/radio/diversity/transport/direct-slots.npz"
    assert a.digest(p) == q["waves"]["music"]["projection"]
    with np.load(a.OUT/"queries.npz",allow_pickle=False) as n:
        original = select(p,q["first_native_word"],n["word_mask"])
    s = a.ROOT/"examples/dec01/direct-acoustics/voiced-pitch/broadcast-prosody/envelope-diagnostic/estimator/studio.json"
    ref = a.json.loads(s.read_bytes())["sources"]["s05"]
    source = a.ROOT/ref["direct"]["path"]
    assert a.digest(source)==ref["direct"]["sha256"]
    ctrl = select(source,ref["first"],np.ones(ref["words"],dtype=bool))
    seal = {}
    for k,d in (("original",original),("s05",ctrl)):
        path = OUT/(k+".npz")
        np.savez_compressed(path,**d)
        seal[k] = dict(words=len(d["word"]),unique_vectors=len(np.unique(d["levels"],axis=0)),sha256=a.digest(path))
    a.record(HERE/"query.json",dict(protocol=PIN,projection=a.digest(p),studio_projection=a.digest(source),
             studio_wave=ref["stock"],bands=BANDS_HZ,first_native_word=q["first_native_word"],queries=seal))


def energy(y,fs,words,offset):
    n = fs//50
    starts = (np.rint(offset*fs).astype("i8")+words*n).astype("i8")
    if min(starts)<0 or max(starts)+n>len(y):
        raise ValueError("Reference outside source")
    frames = y[starts[:,None]+np.arange(n)]*np.hanning(n)
    f = np.fft.rfftfreq(n,1/fs)
    # Parseval band power in the input sample's full-scale units.
    power = abs(np.fft.rfft(frames))**2 * (2/(n*np.sum(np.hanning(n)**2)))
    return np.column_stack([power[:,(f>=lo)&(f<hi)].sum(axis=1) for lo,hi in BANDS_HZ])


def ranks(x):
    r = rankdata(x,axis=0).astype(float)
    r -= r.mean(axis=0)
    denom = np.linalg.norm(r,axis=0)
    return np.divide(r,denom,out=np.zeros_like(r),where=denom>0)


def compare(rf,pcm,classes,words,shuffle):
    rf_db = 20*np.log10(np.maximum(rf,.5))
    rec_db = 10*np.log10(np.maximum(pcm,1e-10))
    x = ranks(rf_db-rf_db.mean(1,keepdims=True))
    y = ranks(rec_db-rec_db.mean(1,keepdims=True))
    cor = (x*y).sum(axis=0)
    raw = (ranks(rf)*ranks(pcm)).sum(axis=0)
    result = dict(words=len(words),raw=raw.tolist(),relative=cor.tolist(),mean=float(cor.mean()),
                  archive_rms_dbfs=(10*np.log10(np.maximum(pcm.mean(axis=0),1e-20))).tolist(),
                  archive_dbfs_p10_p50_p90=np.percentile(rec_db,[10,50,90],axis=0).tolist(),
                  tied_rf_levels=[int(len(rf)-len(np.unique(v))) for v in rf.T])
    if shuffle:
        rng = np.random.default_rng(20261115)
        groups = [np.flatnonzero((words//500==b)&(classes==c)) for b in np.unique(words//500)
                  for c in np.unique(classes)]
        mx = []
        for _ in range(499):
            ix = np.arange(len(words))
            for g in groups:
                if len(g)>1:
                    ix[g]=rng.permutation(g)
            mx.append(float(np.sum(x[ix]*y)/3))
        result.update(null_q=np.percentile(mx,[0,50,95,100]).tolist(),p=(1+sum(v>=cor.mean() for v in mx))/500)
    return result


def source(k):
    seal = a.json.loads((HERE/"query.json").read_bytes())
    f = OUT/(k+".npz")
    assert a.digest(f)==seal["queries"][k]["sha256"]
    with np.load(f,allow_pickle=False) as z:
        return dict(z),seal


def control():
    data,s = source("s05")
    p = a.ROOT/s["studio_wave"]["path"]
    assert a.digest(p)==s["studio_wave"]["sha256"]
    pcm,fs = sf.read(p)
    e = energy(pcm,fs,data["word"],0)
    r = compare(data["levels"],e,data["classes"],data["word"],True)
    a.record(HERE/"control.json",dict(query=a.digest(HERE/"query.json"),positive=r,
            passes=bool(r["words"]>=50 and r["mean"]>=.15 and r["p"]<=.01)))


def evaluate():
    positive = a.json.loads((HERE/"control.json").read_bytes())
    data,s = source("original")
    meta = a.json.loads((HERE.parent/"reference.json").read_bytes())
    result = {"first":{},"second":{}}
    for stem in ("kst","utc","kst-hourly","utc-hourly"):
        wav = a.ARCHIVE/(stem+"-48000-stereo.flac")
        expected = meta["windows"][stem]["stereo"]["sha256"]
        assert a.digest(wav)==expected
        with sf.SoundFile(wav) as f:
            assert f.samplerate==48000 and f.channels==2
            y = f.read(dtype="float32").mean(1)
        for offset in ([0,-20,-5,5,20] if stem=="kst" else [0]):
            powers = energy(y,48000,data["word"],84.75+offset)
            for key,mask in (("first",data["word"]<4920),("second",data["word"]>=4920)):
                result[key][f"{stem}/{offset}"] = compare(data["levels"][mask],powers[mask],data["classes"][mask],
                     data["word"][mask],stem=="kst" and offset==0)
    gates = {}
    for k, arms in result.items():
        r=arms["kst/0"]
        higher=r["mean"]-max(v["mean"] for arm,v in arms.items() if arm!="kst/0")
        gates[k]=dict(margin=higher,passes=bool(r["words"]>=50 and r["mean"]>=.15 and higher>=.05 and r["p"]<=.01))
    a.record(HERE/"results.json",dict(protocol=PIN,code=a.digest(Path(__file__)),sources=a.digest(HERE.parent/"reference.json"),
            query=a.digest(HERE/"query.json"),control=a.digest(HERE/"control.json"),results=result,gates=gates,
            passes=positive["passes"] and all(r["passes"] for r in gates.values())))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage",choices=("freeze","control","evaluate"))
    assert a.digest(HERE/"protocol.md")==PIN
    {"freeze":freeze,"control":control,"evaluate":evaluate}[p.parse_args().stage]()
