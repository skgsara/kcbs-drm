"""Retain every archive clock, support mask and panel while testing a complete day."""
import argparse
from hashlib import file_digest
from itertools import permutations
from pathlib import Path
import subprocess
import sys

import numpy as np
from scipy.signal import oaconvolve

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import acoustic as a

PIN = "faed62050d8a03f136cbee5f9791f9d5d143023990465fb5260e3c04019bfd06"
SHA1 = "a21b03968841e09ff0b9260b2c47acc975ab8e51"
OUT = a.OUT / "full-day"
RATE = 12000
HOP = 600


def decode(source):
    with source.open("rb") as f:
        if file_digest(f, "sha1").hexdigest() != SHA1:
            raise ValueError("Complete catalogue original required")
    OUT.mkdir(parents=True, exist_ok=True)
    target = OUT / "levels.npy"
    run = subprocess.Popen(["ffmpeg","-v","error","-nostdin","-threads","1","-i",str(source),"-map","0:a:0",
                            "-ac","1","-ar",str(RATE),"-f","s16le","pipe:1"], stdout=subprocess.PIPE)
    chunk = 120 * RATE
    def fetch():
        return np.frombuffer(run.stdout.read(2*chunk), "<i2")
    current, following = fetch(), fetch()
    previous = np.empty(0, dtype="<i2")
    result = []
    samples = 0
    while len(current):
        extended = np.concatenate((previous, current, following[:RATE]))
        levels, _, _ = a.features(extended/32768., RATE)
        lo = len(previous)//HOP
        stop = min(len(levels), lo+(len(current)+HOP-1)//HOP)
        result.append(levels[lo:stop].astype("f"))
        samples += len(current)
        previous, current, following = current[-RATE:], following, fetch()
    run.stdout.close()
    if run.wait() or abs(samples/RATE-81754.24) > .05:
        raise ValueError("Archive clock or media decoder failed")
    all_levels = np.vstack(result)
    assert len(all_levels) == (samples-round(.08*RATE))//HOP+1
    np.save(target, all_levels)
    # ffmpeg may initialize resampling differently on seeking. Normalized energy
    # features should still reproduce a crop after the guard at both edges.
    crop, rate = a.load_audio(a.ARCHIVE/"kst-12000-mono.wav")
    ref, _, _ = a.features(crop, rate)
    idx = 56479*20
    x, y = ref[50:-50], all_levels[idx+50:idx+len(ref)-50]
    corrs = [float(np.corrcoef(p,q)[0,1]) for p,q in zip(x.T,y.T)]
    if min(corrs) < .997:
        raise ValueError(f"Full archive vs extracted levels: {corrs}")
    a.record(HERE/"archive.json", dict(sha1=SHA1, source_sha256=a.digest(source), frames=samples, rate=RATE,
             levels=len(all_levels), sha256=a.digest(target), reference_crop_correlations=corrs))


def search_levels(r, q, mask):
    """Batch overlap-add correlations, with a direct check on selected placements."""
    length = len(q)
    m = mask.astype(float)
    x = (q - q[mask].mean(0)) * m[:,None]
    total = np.zeros(len(r)-length+1)
    for j in range(q.shape[1]):
        data = r[:,j].astype(float)
        xy = oaconvolve(data, x[::-1,j], mode="valid")
        sums = oaconvolve(data, m[::-1], mode="valid")
        sums2 = oaconvolve(data*data, m[::-1], mode="valid")
        var = np.maximum(sums2-sums*sums/m.sum(), 0)
        denom = np.sqrt(np.dot(x[:,j], x[:,j]) * var)
        total += np.divide(xy,denom,out=np.zeros_like(xy),where=(var > 1e-8) & (denom > 1e-8))
    out = total/q.shape[1]
    for i in (0, int(out.argmax()), len(out)-1):
        cols = r[i:i+length].astype(float)[mask]
        direct = np.mean([np.corrcoef(v,w)[0,1] if v.var()*len(v)>1e-8 and w.var()>1e-10 else 0.
                          for v,w in zip(cols.T,q[mask].T)])
        np.testing.assert_allclose(out[i], direct, atol=2e-7)
    return out.astype("f")


def parities(tracks, size, order):
    n = tracks.shape[1] - (len(order)-1)*size
    even, odd = np.zeros(n,"f"), np.zeros(n,"f")
    for j,k in enumerate(order):
        (odd if j%2 else even)[:] += tracks[k, j*size:j*size+n]
    return even / (len(order)//2), odd / (len(order)//2)


def permutation_orders(count):
    all_orders = np.array(list(permutations(range(count))), dtype="i1")
    rng = np.random.default_rng(20261115)
    indices = rng.choice(np.arange(1,len(all_orders)), size=min(499,len(all_orders)-1), replace=False)
    return all_orders[indices]


def best(tracks, size, orders, physical_clock=None):
    natural = np.arange(len(tracks))
    even, odd = parities(tracks, size, natural)
    overlap = np.minimum(even,odd)
    idx, other, common = int(even.argmax()), int(odd.argmax()), int(overlap.argmax())
    positions = np.arange(len(even))
    far = abs(positions-idx)*a.STEP >= 5
    def pos(ix):
        return dict(seconds=ix*a.STEP, even=float(even[ix]), odd=float(odd[ix]), lower=float(overlap[ix]),
                    even_rank=int((even>even[ix]).sum()+1), odd_rank=int((odd>odd[ix]).sum()+1),
                    lower_rank=int((overlap>overlap[ix]).sum()+1))
    null = []
    for p in orders:
        left, right = parities(tracks,size,p)
        null.append(float(np.minimum(left,right).max()))
    prob = float((1 + sum(v>=overlap[common] for v in null))/(1+len(null)))
    result = dict(placements=len(even), discovery=pos(idx), validation=pos(other), joint=pos(common),
                  displaced=[pos(int(np.flatnonzero(far)[x[far].argmax()])) for x in (even,odd)],
                  p=prob, null_maxima=null)
    if physical_clock is not None:
        result["previous_candidate"] = pos(int(round(physical_clock/a.STEP)))
    result["passes"] = bool(abs(idx-other)*a.STEP <= .25 and min(even[idx],odd[idx]) >= .18
            and min(even[idx]-even[far].max(),odd[idx]-odd[far].max()) >= .04 and prob <= .01)
    return result


def panels(ref, q, mask, count, size):
    if len(q) < count*size or len(ref) < count*size:
        raise ValueError("Insufficient extent for all complete panels")
    scores = [search_levels(ref,q[i*size:(i+1)*size],mask[i*size:(i+1)*size]) for i in range(count)]
    return np.stack(scores)


def control():
    rng = np.random.default_rng(1127)
    raw = rng.normal(size=(1400,7))
    size = 36
    q = raw[130:130+8*size] + .12*rng.normal(size=(8*size,7))
    mask = rng.random(len(q)) > .2
    order = permutation_orders(8)
    data = panels(raw,q,mask,8,size)
    brute = a.scores(raw,q[:size],mask[:size])
    np.testing.assert_allclose(data[0], brute, atol=4e-7)
    seq = [2,7,4,3,0,5,1,6]
    left,right = parities(data,size,seq)
    direct = np.array([[data[p, j*size+i] for j,p in enumerate(seq)] for i in range(len(left))])
    np.testing.assert_allclose(left, direct[:,::2].mean(axis=1), atol=2e-7)
    np.testing.assert_allclose(right, direct[:,1::2].mean(axis=1), atol=2e-7)
    cases = {}
    for name, t in (("matched", data), ("wrong",panels(rng.normal(size=raw.shape),q,mask,8,size)),
                    ("reordered",data[seq])):
        cases[name] = best(t,size,order)
        assert cases[name]["passes"] == (name=="matched")
    assert cases["matched"]["discovery"]["seconds"] == 6.5
    folder = a.FIELD/"percussion/half-hop/duet-production"
    item, = a.json.loads((folder/"report.json").read_bytes())["files"]
    path = folder/item["file"]
    assert a.digest(path) == "1880a697fd03507e540ee16cde1030d99b805b4ae64f3d4034577bc8f3ce97f9"
    y,fs = a.load_audio(path)
    # The final 80 ms window may cross the 40 s panel boundary. Use the
    # received context from the full file when computing the known excerpt.
    levels,valid,_ = a.features(y,fs,a.mask_for(item))
    lo = int(20/a.STEP)
    study = {}
    for key in ("170940","173139"):
        path = a.FIELD/"nov19-received-period/reference"/(key+"-audio.wav")
        ref,_,_ = a.features(*a.load_audio(path))
        s = panels(ref, levels[lo:], valid[lo:], 4, 200)
        study[key] = best(s,200,permutation_orders(4),3.96)
    a.record(HERE/"control.json",dict(protocol=PIN,source=a.digest(Path(__file__)),synthetic=cases,duet=study))


def evaluate():
    seal = a.json.loads((HERE.parent/"query.json").read_bytes())
    ap = a.json.loads((HERE/"archive.json").read_bytes())
    assert a.digest(a.OUT/"queries.npz") == seal["archive"] and a.digest(OUT/"levels.npy") == ap["sha256"]
    archive = np.load(OUT/"levels.npy",mmap_mode="r")
    result = {}
    orders = permutation_orders(8)
    with np.load(a.OUT/"queries.npz",allow_pickle=False) as data:
        for key in ("music","speech"):
            parts = panels(archive,data[key],data["eligible"],8,400)
            result[key] = best(parts,400,orders,56563.75)
    a.record(HERE/"results.json", dict(protocol=PIN,study=a.digest(Path(__file__)),query=a.digest(HERE.parent/"query.json"),
             archive=a.digest(HERE/"archive.json"),control=a.digest(HERE/"control.json"),results=result))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage",choices=("control","decode","evaluate"))
    parser.add_argument("source", type=Path, nargs="?")
    args = parser.parse_args()
    assert a.digest(HERE/"protocol.md")==PIN
    if args.stage == "decode":
        decode(args.source)
    elif args.stage == "control":
        control()
    else:
        evaluate()
