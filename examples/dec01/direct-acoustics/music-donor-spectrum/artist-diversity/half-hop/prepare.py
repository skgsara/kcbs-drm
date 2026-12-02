"""Prepare signed 119-artist model outputs only on the fixed training cohort."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

import halfhop as h

ASSETS = None


def init():
    global ASSETS
    threadpool_limits(limits=1)
    ASSETS = h.models()


def render(row):
    name = f"{row['track_id']:06d}"
    src = h.artist.checked(h.WORK/"stock"/(name+".npz"),row["track_sha256"])
    out = h.OUT/"training"/(name+".npz")
    with np.load(src,allow_pickle=False) as z:
        words = z["words"]
    coords = np.arange(90_000_000,90_000_000+len(words),dtype="i8")
    pcm,prior,direct = h.original(words,coords,ASSETS)
    np.savez(out,baseline=pcm,prior=prior,direct=direct.astype("f4"))
    return dict(name=name,artist=row["artist_id"],genre=row["genre"],source=row["track_sha256"],
                prepared=h.digest(out),words=len(words))


def run():
    h.register()
    dest = h.OUT/"training"
    dest.mkdir(parents=True,exist_ok=False)
    rows = sorted((row for row in h.read(h.WORK/"stock/stock.json")["sources"] if row["role"]=="training"),
                  key=lambda row:row["track_id"])
    assert len({r["artist_id"] for r in rows})==len(rows)==112
    with ProcessPoolExecutor(max_workers=2,initializer=init) as pool:
        results = []
        for info in pool.map(render,rows):
            results.append(info)
            if len(results)%8==0:
                print("Signed training recordings",len(results),flush=True)
    reserved = {next(r["name"] for r in results if r["genre"]==g) for g in {r["genre"] for r in results}}
    assert len(reserved)==8
    for r in results:
        r["development"] = r["name"] in reserved
    h.write(dest/"sources.json",dict(protocol=h.REG,code=h.digest(Path(__file__)),runtime=h.digest(Path(h.__file__)),
                                    artist=h.artist.ARTIST_SHA,bass=h.artist.BASS_SHA,period=h.artist.PERIOD_SHA,sources=results))


if __name__=="__main__":
    run()
