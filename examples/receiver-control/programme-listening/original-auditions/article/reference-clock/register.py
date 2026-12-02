"""Compare the two published MP3s without consulting the original IQ or any receiver estimate."""
import hashlib
import json
from pathlib import Path
import re
import subprocess

import numpy as np
from scipy.signal import butter, fftconvolve, sosfiltfilt

HERE = Path(__file__).resolve().parent
ROOT = next(path for path in HERE.parents if (path / "pyproject.toml").exists() or (path / "scripts/listen_kcbs_iq.py").exists())
INPUT = ROOT / "work/dec02-spectrum/original-nov15-article"
RATE = 12000
HOP = 240
WINDOW = 480
CHIP = 4
HOPS = CHIP * RATE // HOP - 1
OFFSETS = (-5, -1, 1, 5)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source(key):
    path = INPUT / f"{key}.mp3"
    receipt = json.loads((INPUT / "sources.json").read_text())
    item, = [x for x in receipt["files"] if x["stored"].endswith(f"/{key}.mp3")]
    data = path.read_bytes()
    assert sha(data) == item["sha256"] and len(data) == item["bytes"]
    meta = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
        "stream=codec_name,channels,sample_rate,bit_rate,start_time,duration:format_tags", "-of", "json", path]))
    xmp = meta["format"]["tags"].get("id3v2_priv.XMP", "")
    attrs = dict(re.findall(r'(?:xmpMM:|xmp:|stEvt:)(\w+)="([^"]+)"', xmp))
    pcm = subprocess.check_output(["ffmpeg", "-v", "error", "-i", path, "-map", "0:a:0", "-ac", "1", "-ar",
                                  str(RATE), "-f", "f32le", "-acodec", "pcm_f32le", "pipe:1"])
    x = np.frombuffer(pcm, "<f4").astype(float)
    return x, dict(file=path.name, url=item["url"], sha256=item["sha256"], bytes=len(data),
                   pcm_sha256=sha(pcm), samples=len(x), seconds=len(x)/RATE, rms=float(np.sqrt(np.mean(x*x))),
                   peak=float(abs(x).max()), format=meta["streams"][0], editor=attrs)


def levels(x):
    frames = np.lib.stride_tricks.sliding_window_view(x, WINDOW)[::HOP]
    fft = abs(np.fft.rfft(frames * np.hanning(WINDOW)))**2
    bands = np.geomspace(150, 4900, 17)
    freqs = np.fft.rfftfreq(WINDOW, 1 / RATE)
    out = np.array([10*np.log10(np.maximum(fft[:, (freqs >= a) & (freqs < b)].sum(1), 1e-20))
                    for a, b in zip(bands[:-1], bands[1:])])
    return np.maximum(out, np.percentile(out, 95, axis=1)[:, None]-50)


def feature_scores(q, s):
    q = q - q.mean(1, keepdims=True)
    qa = np.sum(q*q, axis=1)
    width = q.shape[1]
    def cumulative(x):
        return np.pad(np.cumsum(x, axis=1), ((0,0),(1,0)))
    sums, powers = cumulative(s), cumulative(s*s)
    totals = sums[:, width:] - sums[:, :-width]
    variances = np.maximum(0, powers[:, width:]-powers[:, :-width] - totals*totals/width)
    good = (qa[:, None] > width*0.01) & (variances > width*0.01)
    cross = fftconvolve(s, q[:, ::-1], mode="valid", axes=1)
    corr = cross / np.sqrt(np.maximum(variances*qa[:, None], 1e-12))
    return np.where(good.sum(0)>=6, (corr*good).sum(0)/np.maximum(1, good.sum(0)), -1)


def find_features(q, s, duration):
    rows, scores = [], []
    for i in range(int(duration) // CHIP):
        rx = i*CHIP
        first = rx*RATE//HOP
        value = feature_scores(q[:, first:first+HOPS], s)
        winner = int(np.argmax(value))
        rival = float(value[abs(np.arange(len(value))-winner) > RATE//HOP].max())
        peak = float(value[winner])
        row = dict(receiver_s=rx, stream_s=winner * HOP / RATE, peak=peak, rival=rival,
                   margin=peak-rival, candidate=peak>=.35 and peak-rival>=.08, discovery=i%2==0)
        rows.append(row)
        scores.append(value)
    return rows, scores


def discover(rows):
    groups = []
    for row in rows:
        if not row["discovery"] or not row["candidate"]:
            continue
        x, y = row["receiver_s"], row["stream_s"]
        if groups:
            oldx, oldy = groups[-1][-1]
            if x-oldx<=16 and abs((y-x)-(oldy-oldx))<=.25:
                groups[-1].append((x,y))
                continue
        groups.append([(x,y)])
    clocks = []
    for g in groups:
        if len(g)<2:
            continue
        x,y = np.array(g).T
        slope, offset = np.polyfit(x,y-x,1)
        residual = abs(y-(offset+(1+slope)*x)).max()
        clocks.append(dict(discovery_rx_s=x.tolist(), offset_s=float(offset), slope_delta_ppm=float(slope*1e6),
                           peak_residual_s=float(residual), accepted=bool(abs(slope)<=.003 and residual<=.1)))
    return clocks


def wave_match(a, b, x, y):
    n = 3*RATE
    start = round((x+.5)*RATE)
    center = round((y+.5)*RATE)
    first, final = max(0,center-round(.18*RATE)), min(len(b)-n,center+round(.18*RATE))
    if final < first:
        return None
    query, area = a[start:start+n], b[first:final+n]
    power = np.r_[0., np.cumsum(area*area)]
    denom = np.sqrt(np.maximum(1e-15, (power[n:]-power[:-n])*np.dot(query,query)))
    rho = fftconvolve(area, query[::-1], mode="valid") / denom
    j = int(np.argmax(abs(rho)))
    t = (j+first)/RATE-.5
    rival = abs(rho[abs(np.arange(len(rho))-j)>.04*RATE])
    return dict(t=t, r=float(rho[j]), wrong_abs=float(rival.max()) if rival.size else None)


def interval_cover(points):
    groups = []
    for x in points:
        if groups and groups[-1][-1] == x:
            groups[-1][-1] = x+CHIP
        else:
            groups.append([x,x+CHIP])
    return groups


def main():
    stream, sp = source("stream")
    receiver, rp = source("receiver")
    rows, correlations = find_features(levels(receiver), levels(stream), len(receiver)/RATE)
    clocks = discover(rows)
    filtered = {}
    for hi in (3700,800):
        band = butter(4,[150,hi],btype="bandpass",fs=RATE,output="sos")
        filtered[hi] = (sosfiltfilt(band,receiver),sosfiltfilt(band,stream))
    for row, values in zip(rows,correlations,strict=True):
        rx = row["receiver_s"]
        model = [c for c in clocks if c["accepted"] and c["discovery_rx_s"][0]-4<=rx<=c["discovery_rx_s"][-1]+4]
        if len(model)!=1:
            continue
        c, = model
        predicted = c["offset_s"]+rx*(1+c["slope_delta_ppm"]*1e-6)
        i = int(np.clip(round(predicted*RATE/HOP),0,len(values)-1))
        controls = {str(d):float(values[i+int(d*RATE/HOP)]) for d in OFFSETS if 0<=i+d*RATE/HOP<len(values)}
        agrees = abs(predicted-row["stream_s"])<=.16
        qualifies = row["candidate"] and agrees and float(values[i])-max(controls.values())>=.08
        row.update(predicted_s=predicted,at_prediction=float(values[i]),displaced=controls,support=qualifies)
        for hi, (a,b) in filtered.items():
            peak = wave_match(a,b,rx,predicted)
            if peak is None:
                continue
            peak["shifts"]={str(d):match["r"] for d in OFFSETS if (match:=wave_match(a,b,rx,predicted+d)) is not None}
            row[f"wave_{hi}"]=peak
        if "wave_3700" in row:
            a0 = round((rx+.5)*RATE)
            b0 = round((row["wave_3700"]["t"]+.5)*RATE)
            a,b = receiver[a0:a0+3*RATE],stream[b0:b0+3*RATE]
            gain = np.dot(a,b)/max(np.dot(b,b),1e-15)
            row["stream_gain_to_receiver"] = float(gain)
            row["relative_projection_error"] = float(np.linalg.norm(a-gain*b)/max(np.linalg.norm(a),1e-15))
    result = dict(protocol=sha((HERE/"protocol.md").read_bytes()),script=sha(Path(__file__).read_bytes()),
                  source={"stream":sp,"receiver":rp}, grid_s=HOP/RATE, clocks=clocks,
                  candidate_intervals_s=interval_cover([r["receiver_s"] for r in rows if r["candidate"]]),
                  supported_intervals_s=interval_cover([r["receiver_s"] for r in rows if r.get("support")]),
                  held_intervals_s=interval_cover([r["receiver_s"] for r in rows if r.get("support") and not r["discovery"]]),
                  tiles=rows)
    (HERE/"results.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(result["clocks"], result["supported_intervals_s"])
    for r in rows:
        print(r["receiver_s"], r["stream_s"], round(r["peak"],3),round(r["margin"],3),r["candidate"],r.get("support"),
              r.get("wave_3700",{}).get("r"))

if __name__ == "__main__":
    main()
