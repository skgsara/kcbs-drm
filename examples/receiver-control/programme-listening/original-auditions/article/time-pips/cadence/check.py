"""Frozen file-level clock-cadence competition, independent of actual acoustic pitch."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import scan

PROTOCOL = "aea4090f6c0800732348059a4529e553c86c9a72019f85546e92abeceea4bb34"
SPACINGS = (25,31,37,41,50,59,63,69,75)


def best(csum,valid,spacing,octave):
    indices = np.arange(max(0,len(valid)-3*spacing-90))
    if len(indices)==0:
        return None
    base = np.searchsorted(scan.FREQ,scan.GRID)
    long = np.searchsorted(scan.FREQ,2*scan.GRID) if octave else base
    def average(lo,hi,idx):
        return (csum[indices+hi][:,idx]-csum[indices+lo][:,idx])/(hi-lo)
    def supported(lo,hi):
        return valid[indices+hi]-valid[indices+lo]==hi-lo
    curve = np.ones((len(indices),len(base)))
    eligible = np.ones(len(indices),bool)
    for k in range(4):
        if k==3:
            lo,hi = 3*spacing+10,3*spacing+90
            bl,br = 3*spacing-20,3*spacing-10
            idx = long
        else:
            lo,hi = k*spacing+3,k*spacing+8
            # Keep the scoring window inside the inter-pip background, including at .5 s.
            bl,br = k*spacing+round(.40*spacing),k*spacing+round(.60*spacing)
            idx = base
        curve = np.minimum(curve,average(lo,hi,idx)-average(bl,br,idx))
        eligible &= supported(lo,hi)&supported(bl,br)
    if not np.any(eligible):
        return None
    curve[~eligible] = -np.inf
    i,j = np.unravel_index(np.argmax(curve),curve.shape)
    return dict(first_s=float(i/50),score=float(curve[i,j]))


def competition(fields,mask=None):
    if mask is None:
        mask = np.ones(len(fields),bool)
    ok = np.convolve(np.pad(mask.astype(int),(2,2)),np.ones(5,int),mode="valid")==5
    valid = np.r_[0,np.cumsum(ok)]
    cs = np.pad(fields.cumsum(axis=0),((1,0),(0,0)))
    data = {f"{s}:{o}":best(cs,valid,s,o) for s in SPACINGS for o in (0,1)}
    correct = data.pop("50:1")
    if not correct or not all(data.values()):
        return dict(candidate=correct,accepted=False,competitors=data)
    rival = max(0.,max(r["score"] for r in data.values()))
    score = correct["score"]
    return dict(candidate=correct,worst_rival=rival,accepted=score>0 and score>=1.5*rival and score>=rival+.008,
                competitors=data)


def wave(j,kind):
    rng = np.random.default_rng([73064219,j])
    hz,db = rng.uniform(300,1075),rng.uniform(-28,-9)
    start = int(rng.integers(25,201))
    spacing = rng.choice([25,31,37,41,59,63,69,75]) if kind=="cadence" else 50
    out = scan.noise(rng,12*scan.RATE,db-rng.uniform(12,39))
    mute = j%3
    for k in range(4):
        n = (10 if k<3 else 100)*scan.HOP
        f = hz if k<3 or kind=="frequency" else 2*hz
        tone = scan.tone(rng,n,f,db)
        p = (start+spacing*k)*scan.HOP
        if kind!="noise" and not (kind=="missing" and k==mute):
            out[p:p+n] += tone
    return scan.quantize(out),float(hz),start/50


def main():
    assert scan.digest(HERE/"protocol.md")==PROTOCOL
    old = json.loads((scan.HERE/"calibration.json").read_text())
    assert scan.digest(scan.HERE/"scan.py")==old["script"]
    result = dict(protocol=PROTOCOL,code=scan.digest(Path(__file__)),first_study=scan.digest(scan.HERE/"calibration.json"),
                  held={},summary={},historical={},unrelated={})
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        forest,bank = scan.train(folder)
        assert bank==old["training_direct_sha256"]
        def receive(words):
            return competition(scan.field_series(forest,words))
        for codec,path in scan.ENC.items():
            scored = []
            for i in range(48):
                kind = "correct" if i<24 else ("cadence","frequency","noise","missing")[(i-24)%4]
                pcm,hz,first = wave(i%24,kind)
                compact = scan.encode(folder,path,pcm)
                call = receive(compact)
                scored.append(dict(kind=kind,first_s=first,base_hz=hz,pcm_sha256=sha256(pcm.tobytes()).hexdigest(),
                                   direct_sha256=sha256(compact.tobytes()).hexdigest(),call=call))
            result["held"][codec] = scored
            result["summary"][codec] = dict(correct=sum(r["call"]["accepted"] and abs(
                r["first_s"]-r["call"]["candidate"]["first_s"])<=.16000001 for r in scored[:24]),
                wrong=sum(r["call"]["accepted"] for r in scored[24:]),
                correct_time=sum(abs(r["first_s"]-r["call"]["candidate"]["first_s"])<=.16000001 for r in scored[:24]))
            print(codec,result["summary"][codec],flush=True)
        for name in ("reiff","williams"):
            words = scan.read_words(scan.STORE/(name+".192"))
            expected = old["archives"][name]
            assert sha256(words.tobytes()).hexdigest()==expected["projection_sha256"]
            result["historical"][name] = dict(final_s=expected["expected_final_s"],call=receive(words))
        op = scan.ROOT/"work/dec01-iq"
        for source in sorted((op/"pulse-ablation/inputs").glob("*/stream.192")):
            meta = json.loads((source.parent/"manifest.json").read_text())
            assert meta["a1_encoder_stream_sha256"]==scan.digest(source)
            result["unrelated"][source.parent.name] = dict(stream=scan.digest(source),call=receive(scan.read_words(source)))
        for name in ("librosa-brahms","librosa-fishin","librosa-vibeace"):
            p = op/"observed-acoustics/gsc"/(name+".192")
            meta = json.loads((op/"a1-baseline"/(name+".json")).read_text())
            assert meta["encoder_stream_sha256"]==scan.digest(p)
            result["unrelated"][name] = dict(stream=scan.digest(p),call=receive(scan.read_words(p)))
        assert len(result["unrelated"])==7
    assert scan.digest(scan.WORK/"iq-only.npz")==json.loads((scan.HERE/"iq-only.json").read_text())["fields_sha256"]
    with np.load(scan.WORK/"iq-only.npz") as z:
        result["november_exploratory"] = competition(z["field"],z["available"])
    gates = dict(stock=all(r["correct"]>=18 and r["wrong"]<=1 for r in result["summary"].values()),
                 historical=all(r["call"]["accepted"] and abs(r["final_s"]-r["call"]["candidate"]["first_s"]-3)<=.200001
                                for r in result["historical"].values()),
                 unrelated=not any(r["call"]["accepted"] for r in result["unrelated"].values()))
    result["gates"] = gates
    scan.save(HERE/"results.json",result)
    print("Gates:",gates,flush=True)


if __name__=="__main__":
    main()
