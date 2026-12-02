"""Find every qualified independent performance placement and test counter spacing."""
from ctypes import CDLL,c_size_t
from hashlib import sha256
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from prepare import HERE,OUT,STUDY,fp,read

WINDOWS={"170940":((8,23),(24,34),(36,46)),"173139":((151,175),(183,207),(223,247))}
DELTA=1154.80
DISPLACED=tuple(DELTA+s*d for d in (30,60,120,300,600) for s in (-1,1))+(-DELTA,)
STEP=1365/11025


def scanner(temp):
    out=temp/"hamming.so"
    subprocess.run(["cc","-O3","-mpopcnt","-fPIC","-shared","-o",out,HERE/"hamming.c"],check=True)
    so=CDLL(str(out))
    arr=np.ctypeslib.ndpointer(dtype=np.uint32,ndim=1,flags="C_CONTIGUOUS")
    so.scan.argtypes=[arr,c_size_t,arr,c_size_t,arr]
    so.scan.restype=None
    def distances(daily,query):
        result=np.empty(len(daily)-len(query)+1,np.uint32)
        so.scan(daily,len(daily),query,len(query),result)
        i=int(np.argmin(result))
        if int(result[i])!=sum(int(w).bit_count() for w in np.bitwise_xor(daily[i:i+len(query)],query)):
            raise ValueError("Independent Hamming audit failed")
        return result
    return distances


def codes(x):
    return np.ascontiguousarray(x,dtype=np.uint32)


def window(daily,track,start,end,scan):
    a,b=round(start/STEP),round(end/STEP)
    if b>len(track):
        return None
    part=track[a:b]
    costs=scan(daily,part)
    denominator=32*len(part)
    winner=int(np.argmin(costs))
    def record(i):
        return {"archive_song_zero_s":float((i-a)*STEP),"archive_query_start_s":float(i*STEP),
                "bit_error":float(costs[i]/denominator),"bit_errors":int(costs[i])}
    eligible=np.flatnonzero(costs<=.20*denominator)
    chosen=[]
    if len(eligible):
        score_order=eligible[np.argsort(costs[eligible],kind="stable")]
        separation=round(5/STEP)
        for j in score_order:
            if all(abs(int(j)-k)>separation for k in chosen):
                chosen.append(int(j))
    return dict(studio_seconds=[start,end],codes=len(part),placements=len(costs),best=record(winner),
                matching_positions_before_merge=len(eligible),occurrences=[record(k) for k in sorted(chosen)])


def track_search(daily,ref,windows,scan):
    scans=[window(daily,ref,a,b,scan) for a,b in windows]
    if any(s is None for s in scans):
        raise ValueError("Query exceeds known performance")
    full=[]
    for first in scans[0]["occurrences"]:
        t=first["archive_song_zero_s"]
        other=[[r for r in s["occurrences"] if abs(r["archive_song_zero_s"]-t)<=.5] for s in scans[1:]]
        if all(other):
            matches=[first]+[min(items,key=lambda r:r["bit_error"]) for items in other]
            full.append(dict(song_zero_s=t,window_offsets=[s["archive_song_zero_s"] for s in matches],
                             window_bit_errors=[s["bit_error"] for s in matches]))
    return dict(windows=scans,qualified=full)


def pairs(a,b,sep):
    return [dict(duet=x["song_zero_s"],solo=y["song_zero_s"],difference=y["song_zero_s"]-x["song_zero_s"])
            for x in a for y in b if abs(y["song_zero_s"]-x["song_zero_s"]-sep)<=.75]


def main():
    inputs=read(OUT/"inputs.json")
    fp.checked(HERE/"protocol.md",inputs["protocol"])
    prior=read(STUDY/"results.json")["references"]
    with np.load(fp.checked(OUT/"tracks.npz",inputs["track_codes"]),allow_pickle=False) as store:
        tracks={k:codes(store[k]) for k in store}
    for k,w in tracks.items():
        if sha256(w.tobytes()).hexdigest()!=prior[k]["fingerprint_sha256"]:
            raise ValueError("Reference track changed")
    results={}
    positive={}
    with TemporaryDirectory() as folder:
        temp=Path(folder)
        run=scanner(temp)
        for key,windows in WINDOWS.items():
            src=fp.sources()[key]
            f=temp/(key+".m4a")
            subprocess.run(["ffmpeg","-nostdin","-v","error","-i",src,"-ac","1","-ar","8000","-af",
                 "highpass=f=300,lowpass=f=3000","-c:a","aac","-b:a","24k",f],check=True)
            evals=track_search(codes(fp.fingerprint(f)),tracks[key],windows,run)
            supported=[v for v in evals["qualified"] if abs(v["song_zero_s"])<=.50]
            positive[key]=dict(known_zero=supported,global_best=[s["best"] for s in evals["windows"]])
        for clock,src in inputs["sources"].items():
            file=np.load(OUT/(clock+".npy"),mmap_mode="r",allow_pickle=False)
            if sha256(file.tobytes()).hexdigest()!=src["fingerprint_sha256"]:
                raise ValueError("Archive fingerprint changed")
            daily=codes(file)
            found={}
            for k,ref in tracks.items():
                found[k]=track_search(daily,ref,WINDOWS.get(k,WINDOWS["170940"]),run)
            first,second=[found[k]["qualified"] for k in WINDOWS]
            results[clock]=dict(targets={k:found[k] for k in WINDOWS},other_track_summary={
                k:dict(qualified=v["qualified"],discovery_best=v["windows"][0]["best"],discovery_placements=v["windows"][0]["placements"])
                for k,v in found.items() if k not in WINDOWS},
                accepted_spacing_pairs=pairs(first,second,DELTA),
                displaced_pair_counts={str(x):len(pairs(first,second,x)) for x in DISPLACED})
            print("scanned",clock,{k:len(found[k]["qualified"]) for k in WINDOWS},flush=True)
    yes=[(k,r) for k,v in results.items() for r in v["accepted_spacing_pairs"]]
    maximum=max(sum(v["displaced_pair_counts"][str(x)] for v in results.values()) for x in DISPLACED)
    fp.write(HERE/"results.json",dict(protocol=inputs["protocol"],scorer=fp.digest(Path(__file__)),
             hamming_backend=fp.digest(HERE/"hamming.c"),archive_inputs=inputs,source_signatures=fp.digest(OUT/"inputs.json"),
             performance_control=positive,expected_song_zero_separation_s=DELTA,
             results=results,max_displaced_pairs=maximum,accepted_clock=yes[0] if len(yes)==1 and maximum==0 and all(v["known_zero"] for v in positive.values()) else None))


if __name__=="__main__":
    main()
