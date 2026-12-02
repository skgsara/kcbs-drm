"""Match a physically observed excitation field to externally published audio."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
from scipy import signal

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "scripts/listen_kcbs_iq.py").is_file())
FIELD = ROOT / "work/dec02-spectrum"
BASE = FIELD / "original-nov15-article"
NATIVE = FIELD / "narrow-runtime/original-3205/radio/diversity/transport/direct-slots.npz"
sys.path.insert(0, str(ROOT / "scripts"))
from evs_direct_acoustics import scaled_innovation_energy

PROTOCOL = "c9efd7069a1f60c64359cdb1b63243bf98d335f02f70be034f2b085c7d2e1a84"
POSITIVE = HERE.parents[2] / "nov29-common-clock/direct-energy/positive.json"


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def extract():
    with np.load(NATIVE, allow_pickle=False) as src:
        words, mask, ticks = (src[k] for k in ("direct_octets", "direct_octet_mask", "ticks"))
    positions = (20*ticks.astype("i8")[:,None] + np.arange(20) - 2580295440).ravel()
    energies = scaled_innovation_energy(words, mask)[1].ravel()
    code = (words[...,0] >> 2).ravel()
    use = (positions >= 0) & (positions < 9840) & np.isfinite(energies)
    assert np.unique(positions[use]).size == use.sum()
    e = np.zeros(9840)
    c = np.full(9840,-1)
    e[positions[use]] = energies[use]
    c[positions[use]] = code[use]
    return e,c


def article(path):
    raw = subprocess.check_output(["ffmpeg","-v","error","-i",str(path),"-map","0:a:0",
                                   "-ac","1","-ar","12000","-f","f64le","-"])
    wav = np.frombuffer(raw, dtype="<f8")
    sos = signal.butter(5,(200,3000),btype="bandpass",fs=12000,output="sos")
    filt = signal.sosfiltfilt(sos,wav)
    rms = np.mean(filt[:len(filt)//240*240].reshape(-1,240)**2,axis=1)
    return 10*np.log10(np.maximum(rms,1e-22))


def cc(a,b):
    return signal.correlate(a,b,mode="full",method="fft")


def scores(e, c, r, selection):
    select = selection.astype(float)
    n = len(e) + len(r) - 1
    count, xx, yy, xy = np.zeros((4,n))
    for code in (0x14,0x16):
        present = (c==code).astype(float)
        number = np.rint(cc(present,select)).clip(0)
        denom = np.maximum(number,1)
        x = cc(e*present,select)
        y = cc(present,r*select)
        xx += cc(e*e*present,select) - x*x/denom
        yy += cc(present,r*r*select) - y*y/denom
        xy += cc(e*present,r*select) - x*y/denom
        count += number
    score = np.divide(xy,np.sqrt(np.maximum(xx*yy,0)),out=np.full(n,np.nan),
                      where=(xx>1e-6)&(yy>1e-6)&(count>2))
    overlap = np.rint(cc(np.ones_like(e),select))
    return count,score,overlap


def measurement(e,c,r,a,b,split,global_clock):
    grid = np.arange(len(r))
    within = (grid>=50*a)&(grid<50*b)
    pre = within&split
    post = within&~split
    stats = [scores(e,c,r,v) for v in (pre,post)]
    limit = 150 if global_clock else 90
    valid = np.ones(len(stats[0][0]),dtype=bool)
    for (n,s,o),select in zip(stats,(pre,post)):
        valid &= (n>=limit)&np.isfinite(s)&(o>=(1000 if global_clock else select.sum()))
    halves = []
    if global_clock:
        halves = [scores(e,c,r,v&(grid<2000)) for v in (pre,post)]
        halves += [scores(e,c,r,v&(grid>=2000)) for v in (pre,post)]
        for n,s,_ in halves:
            valid &= (n>=30)&np.isfinite(s)
    ix = np.flatnonzero(valid)
    if not len(ix):
        return dict(eligible=0,passed=False)
    lags = signal.correlation_lags(len(e),len(r),mode="full")
    def pick(s):
        return int(ix[np.lexsort((lags[ix],abs(lags[ix]),-s[ix]))[0]])
    i,j = [pick(x[1]) for x in stats]
    nc,sc,_ = stats[1]
    controls = {str(v):float(sc[i+v*50]) for v in (*range(-12,-1),*range(2,13))
                if 0 <= i+v*50 < len(valid) and valid[i+v*50]}
    threshold = float(np.quantile(list(controls.values()),.99 if global_clock else 1)) if controls else None
    def row(k):
        return dict(iq_minus_article_words=int(lags[k]), seconds=float(lags[k]/50),
                    discovery_r=float(stats[0][1][k]),held_r=float(sc[k]),
                    discovery_observations=int(stats[0][0][k]),held_observations=int(nc[k]))
    cutoff = .25 if global_clock else .30
    hs = [float(x[1][i]) for x in (halves[1],halves[3])] if halves else []
    return dict(eligible=len(ix),discovery=row(i),held_independent=row(j),held_halves=hs,
                displaced_r=controls,displaced_threshold=threshold,
                passed=bool(len(controls)>=10 and abs(i-j)<=5 and min(stats[0][1][i],sc[i])>=cutoff
                            and sc[i]>=threshold+.05 and all(v>=.10 for v in hs)))


def main():
    assert digest(HERE/"protocol.md")==PROTOCOL
    assert digest(NATIVE)=="be3f975d9cf0da7f3c5c5f501e109992fa5ba4d595c6fd786856a3e0b142e29a"
    positive=json.loads(POSITIVE.read_bytes())
    assert positive["passed"]
    sources=json.loads((BASE/"sources.json").read_bytes())
    result = dict(protocol=PROTOCOL,projection=digest(NATIVE),code=digest(Path(__file__)),
                  positive=digest(POSITIVE),sources=digest(BASE/"sources.json"),files={})
    for key in ("speech","music"):
        wave=ROOT/f"work/original-iq-listening/3205-{key}.wav"
        pin=json.loads((HERE.parents[1]/"bundled-stable/3205.json").read_bytes())["audio"][key]["sha256"]
        assert digest(wave)==pin
        result[key+"_wav"]=pin
    e,c = extract()
    for label,source in zip(("stream","receiver"),sources["files"][:2]):
        path=ROOT/source["stored"]
        assert digest(path)==source["sha256"]
        ref=article(path)
        grid=np.arange(len(ref))
        global_result=measurement(e,c,ref,2,78,(grid-100)//400%2==0,True)
        locals_=[measurement(e,c,ref,a,a+12,grid<(a+6)*50,False) for a in range(2,63,12)]
        pairs=[2+12*j for j,(a,b) in enumerate(zip(locals_,locals_[1:]))
               if a["passed"] and b["passed"] and abs(a["discovery"]["iq_minus_article_words"]-
                                                       b["discovery"]["iq_minus_article_words"])<=5]
        result["files"][label]=dict(sha256=digest(path),bins=len(ref),global_result=global_result,
                                    local_results=dict(zip(range(2,63,12),locals_)),adjacent_clip_starts=pairs)
    (HERE/"results.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
