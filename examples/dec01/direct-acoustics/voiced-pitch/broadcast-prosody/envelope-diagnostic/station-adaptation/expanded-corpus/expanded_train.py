"""Stream balanced station-clip regression without retaining large feature matrices."""
import argparse
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy.io import wavfile
import soundfile as sf

HERE=Path(__file__).resolve().parent
PARENT=HERE.parent
sys.path.insert(0,str(PARENT))
from prepare import OUT, EST, design, digest, prepare, rawhash, state
from screen import save

PIN="d6cb8abb895331dedef433a9a5cce37e0c71d32da6ab86b7b7db3d766108c11b"
CACHE=OUT/"expanded"


def read(path):
    return json.loads(path.read_bytes())


def earlier():
    allowed={r["source"] for r in read(PARENT/"training.json")["examples"]}
    return [r for r in read(PARENT/"screen.json")["selected"] if r["role"]=="train" and r["pcm"] in allowed]


def expanded():
    result=[r for r in read(HERE/"screen.json")["selected"] if r["role"]=="train"]
    assert all(r["day"]==15 for r in result) and not ({r["pcm"] for r in result} & {r["pcm"] for r in earlier()})
    return earlier()+result


def folder(row):
    return CACHE/f'day{row["day"]}-{row["t"]}'


def pack(rows):
    props=state()
    CACHE.mkdir(exist_ok=True)
    for row in rows:
        dest=folder(row)
        if (dest/"proof.json").is_file():
            assert read(dest/"proof.json")["source"]==row["pcm"]
            continue
        with TemporaryDirectory(dir=CACHE) as tmp:
            tmp=Path(tmp)
            data,proof=prepare(row,tmp,props)
            save_dir=tmp/"packed"; save_dir.mkdir()
            sf.write(save_dir/"carrier.flac",data["carrier"],32000,subtype="PCM_16")
            y,rate=sf.read(save_dir/"carrier.flac",dtype="int16")
            assert rate==32000 and rawhash(y)==proof["receiver"]
            shutil.copyfile(tmp/"direct.npz",save_dir/"direct.npz")
            np.savez_compressed(save_dir/"residual.npz",target=data["residual"])
            proof["carrier_flac"]=digest(save_dir/"carrier.flac")
            proof["residual"]=digest(save_dir/"residual.npz")
            save(save_dir/"proof.json",proof)
            save_dir.rename(dest)
        print("packed donor",row["t"],flush=True)


def arrays(row):
    src=folder(row); proof=read(src/"proof.json")
    assert proof["source"]==row["pcm"] and digest(src/"direct.npz")==proof["masked"]
    assert digest(src/"carrier.flac")==proof["carrier_flac"] and digest(src/"residual.npz")==proof["residual"]
    with TemporaryDirectory(dir=CACHE) as tmp:
        p=Path(tmp)/"carrier.wav"
        y,rate=sf.read(src/"carrier.flac",dtype="int16")
        assert rate==32000 and rawhash(y)==proof["receiver"]
        wavfile.write(p,32000,y)
        x,active,_,_,_=design(p,src/"direct.npz",0)
        with np.load(src/"residual.npz",allow_pickle=False) as z:
            target=z["target"][active]
        return x[active].astype(np.float64),target


def fit(rows):
    # Each donor contributes one vote regardless of the number of active hops.
    mean=square=None
    for row in rows:
        x,_=arrays(row)
        if mean is None:
            mean=np.zeros(x.shape[1]); square=np.zeros_like(mean)
        mean += x.mean(axis=0)/len(rows)
        square += (x*x).mean(axis=0)/len(rows)
    scale=np.sqrt(np.maximum(0,square-mean*mean))
    columns=np.flatnonzero(scale>1e-4)
    n=len(columns); rng=np.random.default_rng(26891)
    basis=rng.normal(0.,1./np.sqrt(n),(n,128))
    bias=rng.normal(0.,.7,128)
    mean=mean[columns]; scale=scale[columns]
    dim=n+128; zsum=np.zeros(dim); gram=np.zeros((dim,dim))
    ysum=np.zeros((2,15)); rhs=np.zeros((2,dim,15))
    for row in rows:
        x,y=arrays(row)
        z=np.clip((x[:,columns]-mean)/scale,-8.,8.)
        z=np.column_stack((z,np.tanh(z@basis+bias)))
        divisor=len(rows)*len(z)
        zsum+=z.sum(axis=0)/divisor
        gram+=z.T@z/divisor
        for i,a in enumerate((y,np.roll(y,len(y)//2,axis=0))):
            ysum[i]+=a.sum(axis=0)/divisor
            rhs[i]+=z.T@a/divisor
    gram-=np.outer(zsum,zsum)
    gram.flat[::dim+1]+=.03
    states={}
    for i,key in enumerate(("base","null")):
        coef=np.linalg.solve(gram,rhs[i]-np.outer(zsum,ysum[i]))
        for name,val in dict(columns=columns,mean=mean,scale=scale,basis=basis,bias=bias,
                            coef=coef,offset=ysum[i]-zsum@coef).items():
            states[key+"_"+name]=val
    return states


def train(which):
    assert digest(HERE/"protocol.md")==PIN
    rows=earlier() if which=="nested" else expanded()
    assert len({r["pcm"] for r in rows})==len(rows)
    pack(rows)
    learned=fit(rows)
    if which=="nested":
        prior=PARENT/"weights.npz"
        differences={}
        with np.load(prior,allow_pickle=False) as z:
            assert set(z)==set(learned)
            for k,a in learned.items():
                assert a.shape==z[k].shape
                differences[k]=float(np.max(np.abs(a-z[k])))
                np.testing.assert_allclose(a,z[k],rtol=2.e-7,atol=1.e-7)
        save(HERE/"nested.json",dict(protocol=PIN,model=digest(prior),code=digest(Path(__file__)),absolute_differences=differences))
    else:
        dest=HERE/"weights.npz"; np.savez_compressed(dest,**learned)
        proofs=[read(folder(r)/"proof.json") for r in rows]
        save(HERE/"training.json",dict(protocol=PIN,screen=digest(HERE/"screen.json"),code=digest(Path(__file__)),
            model=digest(dest),original=digest(PARENT/"training.json"),nested_check=digest(HERE/"nested.json"),
            donors=proofs,count=len(rows),seconds=24*len(rows),
            packed_bytes=sum(p.stat().st_size for p in CACHE.rglob("*") if p.is_file())))
        # These checked working copies can be recreated from the authenticated archive.
        for r in rows:
            shutil.rmtree(folder(r))
        print("expanded sources",len(rows),flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage",choices=("nested","expanded"))
    train(parser.parse_args().stage)
