"""Blind local-clock search against complete, checksum-authenticated receiver renders."""
from hashlib import file_digest, sha256
import json
from pathlib import Path
import subprocess

import numpy as np
from scipy.signal import butter, oaconvolve, sosfiltfilt
import soundfile as sf

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / ".git").is_dir())
FIELD = ROOT / "work/dec02-spectrum"
ARTICLE = FIELD / "public-reference-access/nov15-news"
PROTOCOL = "55dcdc53e9ebf9431c353e1d657c8dfad048d62aae79cb682e4ded947ea068ec"
DATES = ("programme-listening/original-3205", "fade-recovery/delivered/3205",
         "broadcast-prosody/current-3205", "narrow-runtime/original-3205",
         "programme-listening/original-6140", "programme-listening/nov19-duet")
TILES = list(range(2, 75, 6))
FS = 8000
FRAME = 160
PARAMS = {"wave": (FS, .30,.10,.08), "spectrum": (50,.35,.08,.08), "gap": (50,.65,.12,.12)}
MASKS = {"receiver": ("KCBS_1100UTC_DRM_EVS.mp3","95c1bb39e60dfef082b43e578e30f340e561e4a2cd0ecee098b73b2db56523a9"),
         "stream": ("KCBS_1100UTC_STREAM.mp3","0ffa880723b59caa49154f4c604416c481501ce89eb544b6d0d896a5f9f9dca4")}


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def runs(items, rate, minimum=.060):
    starts, stops = np.flatnonzero(np.diff(np.r_[False,items,False])).reshape(-1,2).T
    return [[round(s/rate,5),round(e/rate,5)] for s,e in zip(starts,stops) if e-s >= minimum*rate]


def pcm(path, rate):
    raw = subprocess.check_output(["ffmpeg","-v","error","-i",str(path),"-ac","1","-ar",str(rate),
                                   "-f","s16le","-"])
    return np.frombuffer(raw, "<i2")


def features(signed):
    x = signed.astype(np.float64)/32768
    cells = x[:len(x)//FRAME*FRAME].reshape(-1,FRAME)
    gap = (np.mean(cells**2,axis=1) < 1.e-6).astype(float)
    windows = np.lib.stride_tricks.sliding_window_view(x,320)[::FRAME]
    power = np.abs(np.fft.rfft(windows*np.hanning(320),axis=1))**2
    hz = np.fft.rfftfreq(320,1/FS)
    bands = np.geomspace(100,3700,20)
    spec = np.array([np.log1p(power[:,(hz>=a)&(hz<b)].sum(1)*1e5)
                     for a,b in zip(bands,bands[1:])])
    wave = sosfiltfilt(butter(4,[120,3500],fs=FS,btype="bandpass",output="sos"), x)
    return {"wave": wave[None,:],"spectrum":spec,"gap":gap[None,:]}


def moving_sum(array, n):
    cumulative = np.pad(np.cumsum(array,axis=1,dtype=float),((0,0),(1,0)))
    return cumulative[:,n:]-cumulative[:,:-n]


class Search:
    def __init__(self, values, method):
        self.method = method
        self.rate = PARAMS[method][0]
        self.n = 4*self.rate
        self.values = values
        sums = moving_sum(values,self.n)
        self.energy = np.maximum((moving_sum(values**2,self.n)-sums**2/self.n).sum(0),0)

    def tile(self, article, second):
        q = article[:,second*self.rate:second*self.rate+self.n].copy()
        if self.method == "gap" and np.count_nonzero(np.diff(q[0]))<2:
            return None
        q -= q.mean(axis=1,keepdims=True)
        query_energy = np.sum(q*q)
        if query_energy < 1e-12:
            return None
        corr = sum(oaconvolve(x, y[::-1],mode="valid") for x,y in zip(self.values,q))
        denominator = np.sqrt(query_energy*self.energy)
        # Exclude machine-zero and effectively silent local windows.
        valid = self.energy > (self.n*1e-10 if self.method=="wave" else 1e-9)
        ratio = np.divide(corr,denominator,out=np.zeros_like(corr),where=valid)
        ranking = np.abs(ratio) if self.method=="wave" else ratio
        best = int(np.argmax(ranking))
        outside = np.abs(np.arange(len(ratio))-best)>self.rate
        rival = float(np.max(ranking[outside]))
        return dict(second=second,target_s=best/self.rate,offset_s=best/self.rate-second,
                    score=float(ratio[best]),magnitude=float(ranking[best]),rival=rival,
                    lead=float(ranking[best])-rival)


def panel(search, article):
    rows = [search.tile(article,s) for s in TILES]
    _,cut,margin,tol = PARAMS[search.method]
    passed = {i:r for i,r in enumerate(rows) if r and r["magnitude"]>=cut and r["lead"]>=margin}
    discovery = [r for i,r in passed.items() if i%2==0]
    held = [r for i,r in passed.items() if i%2==1]
    polarity = lambda r: np.sign(r["score"]) if search.method=="wave" else 1
    def nearby(pool,r):
        return [x for x in pool if abs(x["offset_s"]-r["offset_s"])<=tol and polarity(x)==polarity(r)]
    clusters = [nearby(discovery,r) for r in discovery]
    cluster = max(clusters,key=lambda c:(len(c),sum(x["magnitude"] for x in c)),default=[])
    confirmed = False
    held_near = []
    offset = None
    if cluster:
        offset = float(np.median([r["offset_s"] for r in cluster]))
        anchor = dict(score=cluster[0]["score"],offset_s=offset)
        cluster = nearby(discovery,anchor)
        held_near = nearby(held,anchor)
        times = [r["second"] for r in cluster+held_near]
        confirmed = len(cluster)>=2 and len(held_near)>=2 and max(times)-min(times)>=18
    return dict(local_offset_s=offset,qualified=confirmed,discovery_tiles=[r["second"] for r in cluster],
                held_tiles=[r["second"] for r in held_near],individually_qualified=[r["second"] for r in passed.values()],
                tiles=rows)


def main():
    assert digest(HERE/"protocol.md")==PROTOCOL
    tracks = {}
    sources = {}
    for name,(file,expected) in MASKS.items():
        path = ARTICLE/file
        assert digest(path)==expected
        signed = pcm(path,44100)
        sources[name]=dict(source_sha256=expected,samples_at_44100=len(signed),signed_pcm=sha256(signed).hexdigest(),
                           exact_zero_runs_s=runs(signed==0,44100),
                           within_four_counts_runs_s=runs(abs(signed.astype(int))<=4,44100))
        tracks[name] = features(pcm(path,FS))
        sources[name]["minus_60_dbfs_runs_s"]=runs(tracks[name]["gap"][0].astype(bool),50)
    results = {}
    seen = {}
    for i,source in enumerate(DATES):
        folder = FIELD/source
        receipt = json.loads((folder/"report.json").read_bytes())
        if i<4:
            assert receipt["iq_sha256"] == "39d8c862b82af3797531f4df53c374c220f89e6d95e8c1746000c445633959f0"
        for arm in ("music","speech"):
            item, = receipt[arm]["files"]
            path = folder/item["file"]
            assert digest(path)==item["sha256"]
            sample,rate = sf.read(path,dtype="int16")
            assert rate==32000 and sample.ndim==1
            signed = sha256(sample.tobytes()).hexdigest()
            key = source+"/"+arm
            row = dict(source_iq=receipt["iq_sha256"],file_sha256=item["sha256"],signed_pcm_sha256=signed,
                       report_sha256=digest(folder/"report.json"),seconds=len(sample)/rate,
                       first_native_word=item["first_native_tick"]*20+item["first_slot"])
            results[key]=row
            if signed in seen:
                row["identical_to"]=seen[signed]
                continue
            seen[signed]=key
            row["exact_zero_runs_s"]=runs(sample==0,rate)
            row["within_four_counts_runs_s"]=runs(abs(sample.astype(np.int32))<=4,rate)
            f=features(pcm(path,FS))
            row["minus_60_dbfs_runs_s"]=runs(f["gap"][0].astype(bool),50)
            row["search"]={name:{} for name in tracks}
            for method,arrays in f.items():
                search=Search(arrays,method)
                for name,query in tracks.items():
                    row["search"][name][method]=panel(search,query[method])
            print(key,[(name,m,r["local_offset_s"]) for name,pa in row["search"].items()
                       for m,r in pa.items() if r["qualified"]],flush=True)
    result=dict(protocol=PROTOCOL,script=digest(Path(__file__)),sources=sources,targets=results)
    (HERE/"results.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
