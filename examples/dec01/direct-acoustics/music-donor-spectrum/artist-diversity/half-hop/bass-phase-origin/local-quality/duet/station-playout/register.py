"""Authenticate the station AAC range and freeze a reference-to-reference clock and gain."""
from hashlib import sha1, sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen

import numpy as np
from scipy.signal import butter, fftconvolve, resample_poly, sosfiltfilt
import soundfile as sf

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "scripts/listen_kcbs_iq.py").is_file())
FIELD = ROOT / "work/dec02-spectrum"
DAILY = ROOT / "examples/dec01/direct-acoustics/nov19-duet/received-period/daily-clock"
ERASURE = HERE.parents[4] / "performance-erasure/duet.json"
RATE = 32000
RADIO_START = 3428
ITEM = "kcbs2.2026-11-19"
FILE = ITEM + ".04_17_21.m4a"
BASE = f"https://archive.org/download/{ITEM}/"
DISCOVERY = (0.5, 50., 78., 88.)
HELD = (11., 30., 70.)


def digest(data):
    return sha256(data).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def save(path, result):
    path.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")


def bdecode(blob):
    """Read torrent metadata integers, strings, lists and dictionaries."""
    def take(pos):
        kind = blob[pos:pos+1]
        if kind == b"i":
            end = blob.index(b"e",pos)
            return int(blob[pos+1:end]), end+1
        if kind in (b"d",b"l"):
            items = []
            pos += 1
            while blob[pos:pos+1] != b"e":
                value,pos = take(pos)
                items.append(value)
            return (dict(zip(items[::2],items[1::2],strict=True)) if kind==b"d" else items), pos+1
        sep = blob.index(b":",pos)
        size = int(blob[pos:sep])
        return blob[sep+1:sep+1+size],sep+1+size
    value, end = take(0)
    assert end == len(blob)
    return value


def fetch(folder):
    metadata = read(FIELD/"public-reference-access"/(ITEM+".json"))
    entry, = [f for f in metadata["files"] if f["name"].endswith("_archive.torrent")]
    with urlopen(BASE+entry["name"],timeout=35) as response:
        torrent = response.read(int(entry["size"])+1)
    assert len(torrent)==int(entry["size"]) and sha1(torrent).hexdigest()==entry["sha1"]=="d8ffa60e9aebf949c016b09bfcf952bce971a2f8"
    info = bdecode(torrent)[b"info"]
    offset = 0
    for item in info[b"files"]:
        if item[b"path"] == [FILE.encode()]:
            break
        offset += item[b"length"]
    else:
        raise ValueError("archive source missing from piece table")
    original = read(DAILY/"results.json")["archive_inputs"]["sources"]["04_17_21"]
    size = item[b"length"]
    assert size==original["size"] and item.get(b"sha1",bytes.fromhex(original["sha1"])) in (
        original["sha1"].encode(),bytes.fromhex(original["sha1"]))
    chunk_bytes, hashes = info[b"piece length"], info[b"pieces"]
    index = FIELD/"march-signon/references"/FILE
    with index.open("rb") as f:
        header=f.read(8_000_000)
    assert digest(header)==original["previous_ranges"][0][2]
    media = folder/FILE
    with media.open("wb") as target:
        target.write(header)
        target.truncate(size)
    packets = json.loads(subprocess.check_output(["ffprobe","-v","error","-read_intervals","3424%3531",
        "-select_streams","a:0","-show_entries","packet=pts_time,pos,size","-of","json",media],
        stderr=subprocess.DEVNULL))["packets"]
    first = min(int(p["pos"]) for p in packets)
    end = max(int(p["pos"])+int(p["size"]) for p in packets)
    first_piece,last_piece = (offset+first)//chunk_bytes,(offset+end-1)//chunk_bytes
    begin,stop = first_piece*chunk_bytes-offset,(last_piece+1)*chunk_bytes-offset
    assert 0 <= begin < stop <= size and stop-begin<4_000_000
    request = Request(BASE+FILE,headers={"Range":f"bytes={begin}-{stop-1}"})
    with urlopen(request,timeout=45) as response:
        assert response.status==206 and response.headers["Content-Range"]==f"bytes {begin}-{stop-1}/{size}"
        raw=response.read(stop-begin+1)
    assert len(raw)==stop-begin
    pieces = []
    for j in range(first_piece,last_piece+1):
        a=(j-first_piece)*chunk_bytes
        actual=sha1(raw[a:a+chunk_bytes]).digest()
        assert actual==hashes[20*j:20*(j+1)]
        pieces.append(dict(index=j,sha1=actual.hex()))
    with media.open("r+b") as f:
        f.seek(begin)
        f.write(raw)
    out = subprocess.check_output(["ffmpeg","-v","error","-ss",str(RADIO_START),"-i",media,
        "-t","100","-map","0:a:0","-f","f32le","-acodec","pcm_f32le","-"])
    x=np.frombuffer(out,"<f4").astype(float).reshape(-1,2)
    assert len(x)==100*48000 and np.isfinite(x).all()
    return resample_poly(x.mean(1),2,3), dict(item=ITEM,file=FILE,whole_archive_sha256=original["sha256"],
        torrent_sha1=entry["sha1"],torrent_bytes=len(torrent),piece_size=chunk_bytes,first_expected_packet=first,
        end_expected_packet=end,range_half_open=[begin,stop],range_bytes=len(raw),range_sha256=digest(raw),pieces=pieces,
        verified_local_index_bytes=len(header),index_sha256=digest(header),source_window_seconds=[3428,3528],
        station_stereo_48k_float32_sha256=digest(out))


def reference_clock():
    result=read(DAILY/"results.json")["results"]["04_17_21"]["targets"]["170940"]
    assert result["qualified"]
    values=[w["best"]["archive_song_zero_s"] for w in result["windows"]]
    assert np.ptp(values)<0.001
    return float(np.median(values))


def anchor(master,station,start,coarse):
    n=3*RATE
    ref=master[round(start*RATE):round(start*RATE)+n]
    nominal=round((start+coarse-RADIO_START)*RATE)
    first=nominal-round(.6*RATE)
    search=station[first:nominal+round(.6*RATE)+n]
    sums=np.r_[0.,np.cumsum(search**2)]
    energy=(sums[n:]-sums[:-n])*np.dot(ref,ref)
    rho=fftconvolve(search,ref[::-1],mode="valid")/np.maximum(np.sqrt(np.maximum(energy,0)),1e-12)
    i=int(np.argmax(np.abs(rho)))
    rival=float(np.max(abs(rho[abs(np.arange(len(rho))-i)>.08*RATE])))
    clock=RADIO_START+(first+i)/RATE-start
    corr=float(rho[i])
    return dict(clip_start_s=start,center_s=start+1.5,archive_minus_performance_s=clock,r=corr,
                wrong_lag_abs_r=rival,qualifies=abs(corr)>=.40 and abs(corr)-rival>=.12)


def align(station,n,intercept,slope):
    """Read on the performance clock with a 33-tap fractional-delay sinc."""
    out=np.empty(n)
    delta=np.arange(-16,17)
    window=np.kaiser(len(delta),8)
    for first in range(0,n,8192):
        ix=np.arange(first,min(first+8192,n))
        sample=(intercept-RADIO_START)*RATE+(1+slope)*ix
        center=np.rint(sample).astype(int)
        weights=np.sinc((sample-center)[:,None]-delta)*window
        out[ix]=np.sum(station[center[:,None]+delta]*weights,axis=1)/weights.sum(1)
    return out


def register(folder):
    daily,acquisition=fetch(folder)
    registered=read(ERASURE)
    original=FIELD/"nov19-received-period/reference/170940-audio.wav"
    assert digest(original.read_bytes())==registered["reference_sha256"]
    master,rate=sf.read(original,frames=94*48000,always_2d=True)
    assert rate==48000
    master=resample_poly(master.mean(1),2,3)
    coarse=reference_clock()
    band=butter(4,[100,5000],btype="bandpass",fs=RATE,output="sos")
    a,b=sosfiltfilt(band,master),sosfiltfilt(band,daily)
    train=[anchor(a,b,s,coarse) for s in DISCOVERY]
    result=dict(protocol=digest((HERE/"protocol.md").read_bytes()),source_code=digest(Path(__file__).read_bytes()),
                source=acquisition,studio=registered["reference_sha256"],archive_fingerprint_s=coarse,
                discovery=train,confirmed=False)
    eligible=[r for r in train if r["qualifies"]]
    if len(eligible)<2 or np.ptp([r["center_s"] for r in eligible])<30 or len({np.sign(r["r"]) for r in eligible})!=1:
        return result,None
    x=np.array([r["center_s"] for r in eligible]); y=np.array([r["archive_minus_performance_s"] for r in eligible])
    slope,intercept=np.polyfit(x,y,1)
    residual=np.max(abs(y-(intercept+slope*x)))
    result.update(intercept_s=float(intercept),rate_delta_ppm=float(1e6*slope),maximum_fit_residual_ms=float(1000*residual))
    if abs(slope)>500e-6 or residual>.003:
        return result,None
    signed=align(daily,len(master),intercept,slope)*np.sign(eligible[0]["r"])
    ratios=[]
    for row in eligible:
        i=round(row["clip_start_s"]*RATE)
        sl=slice(i,i+3*RATE)
        ratios.append(float(np.linalg.norm(master[sl])/np.linalg.norm(signed[sl])))
    gain=registered["common_gain"]*np.median(ratios)
    controls=[anchor(a,b,s,coarse) for s in HELD]
    for r in controls:
        r["residual_ms"]=1000*(r["archive_minus_performance_s"]-intercept-slope*r["center_s"])
    result.update(gains_to_studio=ratios,station_to_frozen_gain=gain,polarity=int(np.sign(eligible[0]["r"])),
                  held=controls)
    if not all(r["qualifies"] and np.sign(r["r"])==result["polarity"] and abs(r["residual_ms"])<=3 for r in controls):
        return result,None
    pcm=np.rint(signed[:2549*640]*32768*gain)
    assert np.max(np.abs(pcm))<=32767
    pcm=pcm.astype("<i2")
    result.update(confirmed=True,station_master_pcm_sha256=digest(pcm.tobytes()),peak=int(abs(pcm.astype(int)).max()))
    return result,pcm


if __name__=="__main__":
    with TemporaryDirectory(dir=os.environ.get("TMPDIR")) as scratch:
        folder=Path(scratch)
        result,pcm=register(folder)
        save(HERE/"registration.json",result)
        print("Reference clock confirmed:",result["confirmed"],flush=True)
        if pcm is not None:
            audio=folder/"aligned.pcm"
            pcm.tofile(audio)
            subprocess.run([sys.executable,"-B",HERE/"evaluate.py",audio],check=True)
