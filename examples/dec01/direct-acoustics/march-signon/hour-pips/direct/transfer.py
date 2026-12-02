"""Test the archived clock-pip sequence against directly known signed innovations."""
import argparse
from functools import lru_cache
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import subprocess
import sys

import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
CODEC = ROOT / "examples/dec01/direct-acoustics"
ENCODER = ROOT / "work/evs_gcc_independent/EVS_cod"
WORK = ROOT / "work/dec02-spectrum/march-signon"
PROTOCOL = "df342bf0e9b818036df4b9a243f561177ba5686fabb0b826b8f2189b6d0476f2"


def module(name, path):
    spec = spec_from_file_location(name, path)
    item = module_from_spec(spec)
    spec.loader.exec_module(item)
    return item


earlier = module("released_pip_transfer", HERE.parent/"transfer.py")
decoder = module("direct_innovation", CODEC/"march-tone/fine-frequency/measure.py")
HERTZ = tuple(sorted(set(earlier.FREQUENCIES) | {2*f for f in earlier.FREQUENCIES}))


def sha(file):
    return sha256(file.read_bytes()).hexdigest()


def encode_wave(path, pcm):
    output = path.with_suffix(".192")
    path.write_bytes(pcm.astype("<i2").tobytes())
    subprocess.run([ENCODER, "-q", "-max_band", "SWB","13200","32",path,output],check=True,
                   stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
    return output


def compact(stream, length):
    symbols = np.memmap(stream,mode="r",dtype="<u2").reshape(-1,266)
    if len(symbols)<length or not np.all(symbols[:length,:2]==[0x6b21,264]):
        raise ValueError("Unexpected authored word header")
    received = symbols[:length,2:][:,np.repeat(decoder.VISIBLE,8)]
    if not np.isin(received,(127,129)).all():
        raise ValueError("Invalid directly carried symbol")
    return np.packbits(received==129,axis=1)


class Evidence:
    def __init__(self, compact_words):
        signed = decoder.events(compact_words)
        word, sample = np.nonzero(signed)
        n = len(signed)
        weights = signed[word,sample].astype(np.float64)
        self.active = np.r_[0,np.any(signed,axis=1).cumsum()]
        self.count = np.r_[0,np.sum(signed!=0,axis=1).cumsum()]
        self.total = np.r_[0,np.abs(signed).sum(axis=1).cumsum()]
        self.sums = {}
        absolute = word.astype(np.int64)*256 + sample
        for hz in HERTZ:
            rotor = np.exp((-2j*np.pi/12800) * ((absolute*hz)%12800))
            val = rotor*weights
            sums = np.bincount(word,weights=val.real,minlength=n) + 1j*np.bincount(word,weights=val.imag,minlength=n)
            self.sums[hz] = np.r_[0j,sums.cumsum()]
        self.n = n

    def bounds(self, hz, final, separation, short_delta=0):
        rows = []
        for k in range(4):
            begin = final-(3-k)*separation + (2+short_delta if k<3 else 10)
            end = begin + (6 if k<3 else 80)
            if begin<0 or end>self.n:
                return None
            atoms = int(self.count[end]-self.count[begin])
            occupied = int(self.active[end]-self.active[begin])
            mass = self.total[end]-self.total[begin]
            eligible = occupied >= (3 if k<3 else 10) and atoms >= (5 if k<3 else 20)
            carrier = self.sums[hz if k<3 else 2*hz]
            coherence = abs(carrier[end]-carrier[begin])/mass if mass else None
            rows.append(dict(nonzero_samples=atoms,words_with_evidence=occupied,
                             coherence=None if coherence is None else float(coherence),eligible=eligible))
        return rows

    @lru_cache(maxsize=32768)
    def score(self, hz, nominal, spacing, delta=0):
        best = None
        for when in range(nominal-2,nominal+3):
            vals = self.bounds(hz,when,spacing,delta)
            if vals and all(v["eligible"] for v in vals):
                val = float(np.mean([s["coherence"] for s in vals]))
                if best is None or val>best:
                    best=val
        return best


def outcome(evidence,hz,when,historic=False):
    direct=evidence.score(hz,when,50)
    frequencies={f:evidence.score(f,when,50) for f in earlier.FREQUENCIES}
    wrong_cadences=[evidence.score(hz,when,spacing) for spacing in (30,70)]
    offsets=[-50,-20,20,50]+([-250,250] if historic else [])
    wrong_times=[evidence.score(hz,when+delta,50) for delta in offsets]
    comparands=[v for f,v in frequencies.items() if f!=hz and v is not None]
    rivals=[v for v in wrong_times+wrong_cadences if v is not None]+comparands
    candidate=max((f for f in frequencies if frequencies[f] is not None), key=frequencies.get,default=None)
    coverage=any(v is not None for v in wrong_cadences) and sum(v is not None for v in wrong_times)>=(4 if historic else 3)
    return dict(nominal_hz=int(hz), scored_clock_seconds=when/50, correct_coherence=direct,
                strongest_base_hz=candidate, strongest_alternative_frequency=max(comparands,default=None),
                wrong_cadence=wrong_cadences, wrong_clock_seconds=[d/50 for d in offsets],
                wrong_clock=wrong_times, close_short_offset=[evidence.score(hz,when,50,d) for d in (-1,1)],
                center_support=evidence.bounds(hz,when,50), passes=bool(coverage and direct is not None
                         and len(rivals) and direct>max(rivals)))


def new_tones(work):
    rng=np.random.default_rng(2026120716)
    offsets=rng.integers(-6,7,4)
    y=rng.normal(0,32767*10**(-42/20),4*10*32000)
    for i,level in enumerate((-13,-17,-21,-25)):
        for j in range(4):
            n=6400 if j<3 else 64000
            f=550 if j<3 else 1100
            x=np.sin(2*np.pi*f*np.arange(n)/32000+rng.uniform(0,2*np.pi))
            ramp=.5-.5*np.cos(np.linspace(0,np.pi,160))
            x[:160]*=ramp
            x[-160:]*=ramp[::-1]
            start=(10*i+2+j)*32000+int(offsets[i])*640
            y[start:start+n]+=x*32767*10**(level/20)
    signed=np.rint(y).astype("<i2")
    return compact(encode_wave(work/"fresh.pcm",signed),len(signed)//640),offsets


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("new_work",type=Path)
    parser.add_argument("new_result",type=Path)
    args=parser.parse_args()
    if sha(HERE/"protocol.md")!=PROTOCOL:
        raise ValueError("Source registration changed")
    args.new_work.mkdir(parents=True,exist_ok=False)
    receipt=json.loads((HERE.parent/"transfer.json").read_bytes())
    previous=WORK/"hour-pips/calibration"
    # The only candidate-specific values available here are the pinned authored stock words.
    words=compact(previous/"authored.192",6000)
    if sha256(words.tobytes()).hexdigest()!=receipt["projection_sha256"]:
        raise ValueError("Original synthetic input changed")
    old=Evidence(words)
    originals=[]
    for i,r in enumerate(receipt["synthetic"]["source"]["rows"]):
        originals.append(outcome(old,r["hz"],i*500+250))
    added,offsets=new_tones(args.new_work)
    fresh=Evidence(added)
    extras=[outcome(fresh,550,i*500+250+int(j)) for i,j in enumerate(offsets)]
    archives={}
    ledger=json.loads((HERE.parents[1]/"reference/working-controls.json").read_bytes())["records"]
    for name, clock in (("reiff",145.05),("williams",88.76)):
        path=ROOT/ledger[name]["file"]
        if sha(path)!=ledger[name]["sha256"]:
            raise ValueError("Reference changed")
        stop=int(clock)+10
        data=subprocess.check_output(["ffmpeg","-loglevel","error","-i",str(path),"-t",str(stop),"-map","0:a:0",
                                      "-ar","32000","-ac","1","-f","s16le","pipe:1"],stderr=subprocess.DEVNULL)
        pcm=np.frombuffer(data,"<i2")
        words=compact(encode_wave(args.new_work/(name+".pcm"),pcm),len(pcm)//640)
        lo=round((int(clock)-9)*50)
        support=Evidence(words[lo:])
        row=outcome(support,550,int(np.floor(clock*50+.5))-lo,historic=True)
        row.update(known_file_clock_seconds=clock,scored_file_clock_seconds=round(row["scored_clock_seconds"]+lo/50,2),
                   projection_prefix_sha256=sha256(words.tobytes()).hexdigest())
        archives[name]=row
    result=dict(protocol_sha256=PROTOCOL, prior_transfer_sha256=sha(HERE.parent/"transfer.json"),
                stock_encoder_sha256=sha(ENCODER), direct_extractor_sha256=sha(Path(decoder.__file__)),
                authored_rows=originals,new_authored_rows=extras,archives=archives,
                passing_nominal=sum(x["passes"] for x in originals if x["nominal_hz"]==550),
                passing_alternatives=sum(x["passes"] for x in originals if x["nominal_hz"]!=550),
                passing_fresh_nominal=sum(x["passes"] for x in extras),
                passing_archives=sum(x["passes"] for x in archives.values()),
                permits_march=all(x["passes"] for x in [*originals,*extras,*archives.values()]))
    with args.new_result.open("x") as dest:
        json.dump(result,dest,indent=2,allow_nan=False)
        dest.write("\n")


if __name__=="__main__":
    main()
