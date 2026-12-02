"""Measure individual article lines and compare them with the previously sealed IQ-only fields."""
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

from scan import FREQ, HERE, HOP, NATIVE, RATE, ROOT, VISIBLE, WORK, classify, digest, save, window_series

sys.path.insert(0,str(ROOT/"scripts"))
from evs_direct_tcx_pitch import tcx_ltp_pitch_fields
from evs_direct_hq_harmonic import hq_harmonic_suffix


def read_pcm(path):
    raw = subprocess.check_output(["ffmpeg","-v","error","-i",str(path),"-ac","1","-ar",str(RATE),
                                   "-f","s16le","pipe:1"])
    return np.frombuffer(raw,"<i2")


def peaks_and_levels(pcm):
    # Find the actual maximum and interpolate its frequency without candidate-frequency input.
    n = 2560
    raw = np.pad(pcm,(n//2,n//2))
    windows = np.lib.stride_tricks.sliding_window_view(raw,n)[::HOP]
    window = np.hanning(n)
    freq = np.fft.rfftfreq(8192,1/RATE)
    band = np.flatnonzero((freq>=350)&(freq<=1600))
    peak_hz, share, peak_db = [],[],[]
    for first in range(0,len(windows),120):
        mag = abs(np.fft.rfft(windows[first:first+120]*window,8192))**2
        k = band[np.argmax(mag[:,band],axis=1)]
        row = np.arange(len(k))
        left,mid,right = np.log(mag[row[:,None],k[:,None]+np.arange(-1,2)]+1e-14).T
        off = .5*(left-right)/np.minimum(-1e-12,left-2*mid+right)
        peak_hz.extend((k+np.clip(off,-.5,.5))*RATE/8192)
        peak_db.extend(10*np.log10((mag[row,k]+1e-12)/(32767*window.sum()/2)**2))
        centered = k[:,None]+np.arange(-6,7)
        share.extend(mag[row[:,None],centered].sum(axis=1)/np.maximum(1.,mag[:,band].sum(axis=1)))
    return np.array(peak_hz),np.array(share),np.array(peak_db)


def lines(pcm):
    peaks,power,db = peaks_and_levels(pcm)
    good = np.where((power>=.70)&(db>=-50))[0]
    seq = np.split(good,np.where((np.diff(good)>1)|(np.abs(np.diff(peaks[good]))>12))[0]+1)
    return [dict(start_s=int(r[0])/50,stop_s=(int(r[-1])+1)/50,duration=len(r)/50,
                 hz=float(np.median(peaks[r])),median_fraction=float(np.median(power[r])),
                 peak_dbfs=float(max(db[r]))) for r in seq if len(r)>=5]


def four(lines_found):
    events = []
    for i,r in enumerate(lines_found):
        if not .10<=r["duration"]<=.45:
            continue
        picks = [r]
        for j in range(1,4):
            potential = [s for s in lines_found[i+1:] if abs(s["start_s"]-r["start_s"]-j)<.20
                        and abs(s["hz"]/r["hz"]-(2 if j==3 else 1))<.035
                        and ((1.25<=s["duration"]<=3) if j==3 else (.10<=s["duration"]<=.45))]
            if len(potential)!=1:
                break
            picks.append(potential[0])
        if len(picks)==4:
            events.append(picks)
    return events


def native_layout():
    with np.load(NATIVE,allow_pickle=False) as z:
        raw,mask,ticks = [z[key] for key in ("direct_octets","direct_octet_mask","ticks")]
    rows,slots = np.nonzero(mask[:,:,VISIBLE].all(axis=2))
    idx = ticks[rows].astype("i8")*20+slots-2580295440
    return {int(i):word for i,word in zip(idx,raw[rows,slots],strict=True)}


def comparison(line,series,mask,words,clock,music_peaks):
    start,end = np.rint(50*(np.array([line["start_s"],line["stop_s"]])+clock)).astype(int)
    pos = np.arange(max(0,start+2),min(end-2,len(mask)))
    pos = pos[mask[pos]]
    hz = line["hz"]
    if not len(pos):
        return dict(available_interior_words=0, scheduled_interior_words=int(max(0,end-start-4)))
    observed = np.array([words[i] for i in pos])
    tcx = [tcx_ltp_pitch_fields(w,VISIBLE) for w in observed]
    tcx = [r for r in tcx if r]
    harmonic = sum(hq_harmonic_suffix(w,VISIBLE) is not None for w in observed)
    nearest = int(abs(FREQ-hz).argmin())
    method = {}
    for key,s in series.items():
        scores = s[pos].mean(axis=0)
        highest = int(np.argmax(scores))
        method[key] = dict(nearest_grid_hz=int(FREQ[nearest]),mean_score=float(scores[nearest]),
                            highest_grid_hz=int(FREQ[highest]),highest_grid_value=float(scores[highest]))
    peaks,power,db = music_peaks
    match = np.abs(peaks[pos]-hz)<=25
    return dict(iq_start_s=start/50,iq_stop_s=end/50,available_interior_words=len(pos),
                scheduled_interior_words=int(max(0,end-start-4)),modes=dict(Counter(f"{w[0]:02x}" for w in observed)),
                unambiguous_tcx_ltp_fields=len(tcx),hq_harmonic_suffixes=harmonic,
                music_global_peak_within_25hz=int(match.sum()),
                music_pure_peak_within_25hz=int(np.sum(match & (power[pos]>=.70)&(db[pos]>=-50))),
                grid_measurements=method)


def main():
    frozen = json.loads((HERE/"iq-only.json").read_text())
    assert frozen["fields_sha256"]==digest(WORK/"iq-only.npz")
    timing = HERE.parent/"native-clock/results.json"
    clock = json.loads(timing.read_text())["files"]["receiver"]["global_result"]["discovery"]["seconds"]
    assert clock==109.16
    with np.load(WORK/"iq-only.npz",allow_pickle=False) as data:
        mask = data["available"]
        series = {key:data[key] for key in ("music","field")}
    from scipy.io import wavfile
    rate,music = wavfile.read(ROOT/"work/original-iq-listening/3205-music.wav")
    assert rate==RATE
    music_peaks = peaks_and_levels(music)
    words = native_layout()
    sources = ROOT/"work/dec02-spectrum/original-nov15-article/sources.json"
    result = dict(iq_seal_sha256=digest(HERE/"iq-only.json"),source_list=digest(sources),
                  registered_receiver_clock_s=clock,clock_record=digest(timing),code=digest(Path(__file__)),files={})
    # The unprompted IQ winner fixes this timing independently of the stream or its clock.
    chosen = frozen["scans"]["field"]["events"][0]
    result["blind_iq_winner_interiors"] = []
    for k in range(4):
        onset = chosen["first_s"]+k
        line = dict(start_s=onset, stop_s=onset+(.20 if k<3 else 2.0),
                    hz=chosen["base_hz"]*(1 if k<3 else 2))
        result["blind_iq_winner_interiors"].append(comparison(line,series,mask,words,0,music_peaks))
    for src,name in zip(json.loads(sources.read_text())["files"][:2],("stream","receiver"),strict=True):
        path = ROOT/src["stored"]
        assert digest(path)==src["sha256"]
        wave = read_pcm(path)
        found = lines(wave)
        matches = four(found)
        # Use only the established receiver clock for direct observations.
        mapped = [dict(line=line,iq=comparison(line,series,mask,words,clock,music_peaks)) for line in found
                  if name=="receiver" and 120.40<=line["start_s"]+clock<=128.80]
        hypothetical = []
        if name=="stream":
            for seq in matches:
                hypothetical.append([comparison(row,series,mask,words,clock,music_peaks) for row in seq])
        result["files"][name] = dict(stream_lines_if_receiver_clock_applied=hypothetical,sha256=digest(path),all_narrow_lines=found,four_event_sequences=matches,
            complete_scan=classify("clear",window_series(wave)),mapped_lines_in_reported_interval=mapped)
    save(HERE/"reference.json",result)
    for key,row in result["files"].items():
        print(key,len(row["all_narrow_lines"]),"lines,",len(row["four_event_sequences"]),"four-event patterns",
              [(round(x["line"]["hz"]), x["iq"]["available_interior_words"] if "available_interior_words" in x["iq"] else 0) for x in row["mapped_lines_in_reported_interval"]])


if __name__=="__main__":
    main()
