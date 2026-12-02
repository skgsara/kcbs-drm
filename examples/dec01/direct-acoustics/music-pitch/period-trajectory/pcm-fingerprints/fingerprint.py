"""Blindly locate stock Chromaprint fingerprints from signed single-IQ listening audio."""
import argparse
from ctypes import CDLL, c_char_p, c_int, c_void_p
from ctypes.util import find_library
from hashlib import file_digest, sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt
import soundfile as sf

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[5]
FIELD=ROOT/"work/dec02-spectrum"
OUT=FIELD/"music-period-trajectory/pcm-fingerprints"
PIN="b6bfb463fcf14b640e5c1f6a82efd12fa9c6b9e11ca28f12519996dce5995da2"
NOV="3f749fa5ba862a87879a0afc99fd140ebd2f7c24cf263d438700e4d35b81c7f9"
DUET="0aa19bf983dcfa01180ed490139111cd9a4c2b7c83e1ebf9bb70a27427d49e90"
PANELS={"nov27-whole":("track-01",124.8531875),"nov19-duet":("170940",3.96),
        "nov27-first":("track-01",127.2531875),"nov27-second":("track-01",139.2531875)}


def digest(path, algo="sha256"):
    with path.open("rb") as f:
        return file_digest(f,algo).hexdigest()


def checked(path,pin,algo="sha256"):
    if digest(path,algo)!=pin:
        raise ValueError(f"Unexpected asset {path}")
    return path


def write(path, obj):
    with path.open("x") as f:
        json.dump(obj,f,indent=2,allow_nan=False)
        f.write("\n")


def clock():
    lib=CDLL(find_library("chromaprint"))
    lib.chromaprint_get_version.restype=c_char_p
    lib.chromaprint_new.restype=c_void_p
    lib.chromaprint_new.argtypes=[c_int]
    ctx=lib.chromaprint_new(1)
    if not ctx:
        raise RuntimeError("No Chromaprint algorithm 1 available")
    try:
        measures=[]
        for name in ("get_item_duration","get_sample_rate","get_delay"):
            fn=getattr(lib,"chromaprint_"+name)
            fn.argtypes=[c_void_p];fn.restype=c_int
            measures.append(fn(ctx))
        hop,rate,delay=measures
        return dict(version=lib.chromaprint_get_version().decode(),hop=hop,rate=rate,
                    step_seconds=hop/rate,delay_samples=delay)
    finally:
        lib.chromaprint_free.argtypes=[c_void_p]
        lib.chromaprint_free(ctx)


def fingerprint(path=None,samples=None,sr=32000):
    if path is None:
        stream=BytesIO()
        wavfile.write(stream,sr,np.clip(np.rint(samples),-32768,32767).astype("<i2"))
        data,name=stream.getvalue(),"pipe:0"
    else:
        data,name=None,str(path)
    command=["ffmpeg","-nostdin","-v","error","-threads","1","-i",name,"-map","0:a:0","-ac","1",
             "-ar","11025","-f","chromaprint","-algorithm","1","-fp_format","raw","pipe:1"]
    output=subprocess.run(command,input=data,check=True,stdout=subprocess.PIPE).stdout
    res=np.frombuffer(output,"<u4").copy()
    if len(res)==0:
        raise ValueError("Not enough samples for a fingerprint")
    return res


def queries():
    OUT.mkdir(parents=True,exist_ok=False)
    nov=checked(FIELD/"programme-listening/expanded/nov27/music-001.wav",NOV)
    duet=checked(HERE.parent/"artist-diversity/broadcast-transfer/duet-native-20-60s.flac",DUET)
    pcm,sr=sf.read(nov,dtype="int16")
    other,fs=sf.read(duet,dtype="int16")
    if sr!=32000 or fs!=32000 or len(pcm)!=1320*640 or len(other)!=2000*640:
        raise ValueError("Wrong original listening extents")
    crops={"nov27-whole":pcm,"nov19-duet":other,"nov27-first":pcm[120*640:720*640],"nov27-second":pcm[720*640:]}
    fps={k:fingerprint(samples=v) for k,v in crops.items()}
    gaps={k:~np.any(v.reshape(-1,640),axis=1) for k,v in crops.items()}
    if sum(gaps["nov19-duet"])!=101 or any(gaps["nov27-whole"]):
        raise ValueError("Expected retained silent gaps changed")
    np.savez(OUT/"queries.npz",**fps,**{"gap-"+k:v for k,v in gaps.items()})
    write(OUT/"queries.json",dict(protocol=PIN,script=digest(Path(__file__)),clock=clock(),nov27=NOV,duet=DUET,
        fingerprint_archive=digest(OUT/"queries.npz"),panels={k:dict(samples=len(crops[k]),codes=len(v),
        fingerprint_sha256=sha256(v.tobytes()).hexdigest()) for k,v in fps.items()}))


def sources():
    album=FIELD/"music-period-trajectory/album/audio"
    inventory=json.loads((HERE.parent/"album-acoustics/features.json").read_bytes())["tracks"]
    cd=FIELD/"music-period-trajectory/performance/track01.flac"
    pin=json.loads((FIELD/"music-period-trajectory/performance/results.json").read_bytes())["cd_sha256"]
    result={"track-01":checked(cd,pin)}
    for row in inventory:
        n=row["track"]
        if n!=1:
            name=f"track-{n:02d}"
            result[name]=checked(album/(name+".mp3"),row["reference_sha1"],"sha1")
    for name,pin in [("170940","5e328208aba100fa72ccf8a752cd02c034fb6154b651ffd168e596212fca6e18"),
                     ("173139","201767fd7f877f1561dea1c0a0794fbe331fca0eb1cdbf674445fc95ec7cf7be")]:
        result[name]=checked(FIELD/"nov19-received-period/reference"/(name+"-audio.wav"),pin)
    if len(result)!=20:
        raise ValueError("Catalogue count changed")
    return result


BITS=np.arange(32,dtype=np.uint32)
def signed_bits(fp):
    return (2*((fp[:,None]>>BITS)&1).astype(np.float32)-1)


class Catalogue:
    def __init__(self, references):
        self.refs=references
        self.bits={k:signed_bits(v) for k,v in references.items()}
        self.prepared={}

    def errors(self, query):
        from scipy.fft import rfft,irfft,next_fast_len
        n=len(query)
        nfft=next_fast_len(max(map(len,self.refs.values()))+n-1)
        if nfft not in self.prepared:
            self.prepared[nfft]={k:rfft(v.T,nfft,axis=1) for k,v in self.bits.items()}
        q=rfft(signed_bits(query)[::-1].T,nfft,axis=1)
        res={}
        for k,spec in self.prepared[nfft].items():
            corr=irfft(np.sum(q*spec,axis=0),nfft)[n-1:len(self.refs[k])]
            res[k]=np.rint((32*n-corr)/2).astype(int)
        return res


def compare(query, catalogue, target, seconds, step):
    errors=catalogue.errors(query)
    picks=sorted((int(v.min()),k,int(v.argmin())) for k,v in errors.items())
    def row(record):
        d,k,i=record
        return dict(track=k,seconds=i*step,differing_bits=d,mean_bit_error=d/(len(query)*32))
    idx=int(round(seconds/step))
    known=int(errors[target][idx])
    # Verify the FFT Hamming search directly at its chosen best and the expected alignment.
    for k,j in [(target,idx),(picks[0][1],picks[0][2])]:
        xor=query^catalogue.refs[k][j:j+len(query)]
        direct=np.unpackbits(xor.view(np.uint8)).sum()
        if direct!=errors[k][j]:
            raise ValueError("Direct Hamming distance differs")
    wrong=abs(np.arange(len(errors[target]))*step-seconds)>5
    ix=np.flatnonzero(wrong)
    i=int(ix[errors[target][ix].argmin()])
    return dict(query_codes=len(query),placements=sum(map(len,errors.values())),best=row(picks[0]),
        best_incorrect_track=row(next(v for v in picks if v[1]!=target)),
        nearest_expected=row((known,target,idx)),best_displaced_same_track=row((int(errors[target][i]),target,i)),
        placements_strictly_better_than_expected=sum(int((v<known).sum()) for v in errors.values()),
        correct_within_half_second=picks[0][1]==target and abs(picks[0][2]*step-seconds)<=.5)


def score():
    info=json.loads((OUT/"queries.json").read_bytes())
    if info["protocol"]!=PIN or info["clock"]!=clock():
        raise ValueError("Fingerprint source or clock changed")
    step=info["clock"]["step_seconds"]
    with np.load(checked(OUT/"queries.npz",info["fingerprint_archive"]),allow_pickle=False) as f:
        queries={k:f[k] for k in PANELS};gaps={k:f["gap-"+k] for k in PANELS}
    paths=sources()
    inventory={k:dict(source_sha256=digest(p)) for k,p in paths.items()}
    codes={k:fingerprint(path=p) for k,p in paths.items()}
    for k,v in codes.items():
        inventory[k].update(codes=len(v),fingerprint_sha256=sha256(v.tobytes()).hexdigest())
    catalogue=Catalogue(codes)
    rng=np.random.default_rng(20261202)
    results={}
    for name,(target,start) in PANELS.items():
        query=queries[name]
        iq=compare(query,catalogue,target,start,step)
        # Telephone-band positive control at source rate. Use the same mono clock and
        # gap times after filtering. No source PCM enters the IQ fingerprint above.
        with sf.SoundFile(paths[target]) as f:
            rate=f.samplerate
            f.seek(round(start*rate))
            y=f.read(round(len(gaps[name])*rate/50),always_2d=True).mean(axis=1)
        y=sosfilt(butter(4,[300,3400],btype="bandpass",fs=rate,output="sos"),y)
        missing=gaps[name][np.minimum(np.arange(len(y))*50//rate,len(gaps[name])-1)]
        y[missing]=0
        positive=compare(fingerprint(samples=32768*y,sr=rate),catalogue,target,start,step)
        data=dict(target=target,target_seconds=start,positive=positive,iq=iq)
        if name in ("nov27-whole","nov19-duet") and iq["correct_within_half_second"]:
            length=round(2/step)
            blocks=[query[i:i+length] for i in range(0,len(query),length)]
            null=[]
            for _ in range(99):
                shuffled=np.concatenate([blocks[i] for i in rng.permutation(len(blocks))])
                null.append(min(int(v.min()) for v in catalogue.errors(shuffled).values()))
            data["shuffled_best_differing_bits"]=null
            data["accepted"]=positive["correct_within_half_second"] and iq["best"]["differing_bits"]<min(null)
        else:
            data["accepted"]=False
        results[name]=data
    write(OUT/"results.json",dict(protocol=PIN,queries=digest(OUT/"queries.json"),clock=clock(),
        references=inventory,results=results,score_code=digest(Path(__file__))))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage",choices=["queries","score"])
    args=parser.parse_args()
    checked(HERE/"protocol.md",PIN)
    {"queries":queries,"score":score}[args.stage]()
