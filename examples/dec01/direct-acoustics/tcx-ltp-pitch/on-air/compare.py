"""Validate original 3205 and 6140 IQ pitch observations on the Nov 27 12-second excerpt."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from math import floor, log2
from pathlib import Path
import sys
import wave

import numpy as np
from scipy.signal import resample_poly

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
NOV = ROOT / "examples/nov27"
sys.path[:0] = [str(ROOT / "scripts"), str(NOV / "validation")]
from evs_direct_tcx import tcx_envelope_fields
from evs_direct_tcx_pitch import tcx_ltp_pitch_fields
from score_iq_projection import differences, read_programme, read_projection
from trace_reference import load_trace


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def repeat_lags(pcm16, first, stop):
    """Independent lag waveform statistic, timed from the canonical 16 kHz historical PCM."""
    x = resample_poly(pcm16.astype(np.float64), 4, 5)[256*first:256*stop]
    lags = np.arange(29,232)
    result = {}
    for frame in range(first,stop):
        mid = 256*(frame-first)+128
        if mid < 384 or mid+384 > len(x):
            continue
        a = x[mid-384:mid+384]
        if a.max() == a.min():
            continue
        a = a-a.mean()
        # The direct product form is independent of the A1 scorer's FFT implementation.
        correlations = []
        for lag in lags:
            left, right = a[:-lag], a[lag:]
            norm = np.linalg.norm(left)*np.linalg.norm(right)
            correlations.append((left @ right)/norm if norm else -np.inf)
        if np.isfinite(correlations).any():
            result[frame] = int(lags[np.argmax(correlations)])
    return result


def acoustic(rows):
    eligible = [r for r in rows if r["wave_lag"] is not None]
    mode = np.array([r["mode"] for r in eligible])
    types, counts = np.unique(mode, return_counts=True)
    usable = np.isin(mode, types[counts > 1])
    rows = [r for r,k in zip(eligible,usable,strict=True) if k]
    mode = mode[usable]
    if len(rows) < 2:
        return dict(whole_windows=len(eligible), paired_frames=0)
    delays = np.array([r["wave_lag"] for r in rows])
    bounds = np.array([[r["pitch"][layout+"_lag_samples"] for layout in ("short","long")] for r in rows])
    def hits(bounds):
        return int(((bounds[:,:,0] <= delays[:,None]) & (delays[:,None] <= bounds[:,:,1])).any(axis=1).sum())
    actual_hits = hits(bounds)
    strata = [np.flatnonzero(mode == m) for m in np.unique(mode)]
    seed = hashlib.sha256(b"tcx-ltp-pitch/nov27-on-air-12s").digest()[:8]
    rng = np.random.Generator(np.random.PCG64(int.from_bytes(seed,"big")))
    controls = []
    for _ in range(31):
        order = np.arange(len(rows))
        for s in strata:
            cycle = rng.permutation(s)
            order[cycle] = np.roll(cycle,1)
        controls.append(hits(bounds[order]))
    return dict(whole_windows=len(eligible), paired_frames=len(rows), hits=actual_hits,
                fraction=actual_hits/len(rows), shuffled_hits=controls,
                shuffled_fraction=float(np.mean(controls)/len(rows)),
                difference=float((actual_hits-np.mean(controls))/len(rows)))


def compare(values,known,ref_words,supplied,parsed,wave_lags,first,stop,ledger):
    scores, failed, layouts, gains, modes, octaves, sources = [Counter() for _ in range(7)]
    pitch_rows = []
    def check(label, condition):
        scores[label] += 1
        failed[label] += int(not condition)
    sel = slice(first,stop)
    received = known[sel,0]
    comparable = received & supplied[sel]
    require(not differences(values[sel],ref_words[sel],known[sel] & supplied[sel,None]), "direct IQ mismatch")
    for i in np.flatnonzero(comparable & (values[sel,0] >= 0xfc))+first:
        mode = int(values[i,0])
        obs = tcx_envelope_fields(values[i],known[i])
        pitch = tcx_ltp_pitch_fields(values[i],known[i])
        s = parsed[int(i)]
        layouts[s["layout"]] += 1
        modes[f"{mode:02x}"] += 1
        sources[ledger[i]["source"]] += 1
        if "gain_index_low" in obs:
            check("global_gain_equals_direct_endpoint",s["global_gain_index"] in
                  (obs["gain_index_low"],obs["gain_index_high"]))
        if "gain_index_known_mask" in obs:
            check("global_gain_invariant_bits",(s["global_gain_index"] & obs["gain_index_known_mask"])
                  == obs["gain_index_known_value"])
        if "gain_index" in obs:
            check("exact_global_gain_index",s["global_gain_index"] == obs["gain_index"])
        if "ltp_enabled" in obs:
            check("direct_ltp_enable",obs["ltp_enabled"] == int(s["ltp_enabled"]))
            if not obs["ltp_enabled"]:
                check("direct_disabled_predictor_gain_zero", s["gain"] == 0)
        if not pitch:
            continue
        gains[str(s["gain_index"])] += 1
        actual_layout = s["layout"]
        for key,actual in (("index",s["pitch_index"]), ("lag_samples",s["lag_samples"]), ("hz",s["hz"])):
            intervals = [pitch[k+"_"+key] for k in ("short","long")]
            check("pitch_"+key+"_in_union", any(lo <= actual <= hi for lo,hi in intervals))
            lo,hi = pitch[actual_layout+"_"+key]
            check("pitch_"+key+"_in_stock_layout", lo <= actual <= hi)
        if "scientific_pitch_octave" in pitch:
            octaves[str(pitch["scientific_pitch_octave"])] += 1
            check("named_octave",pitch["scientific_pitch_octave"] == floor(log2(s["hz"]/16.3515978312874)))
        pitch_rows.append(dict(frame=int(i), mode=mode, pitch=pitch, stock_lag=s["lag_samples"],
                               wave_lag=wave_lags.get(int(i))))
    observed = known[sel].any(axis=1)
    summary = dict(all_excerpt_frames=stop-first, received_slots=int(observed.sum()),
                   supplied_in_overlap=int((observed & supplied[sel]).sum()), comparable_tcx=sum(modes.values()),
                   directly_compared_bits=int((known[sel] & supplied[sel,None]).sum())*8,
                   tcx_modes=dict(modes), tcx_reference_sources=dict(sources), stock_overlap_layouts=dict(layouts),
                   eligible_ltp_pitch=len(pitch_rows), observed_octaves=dict(octaves),
                   active_ltp_gain_indices_from_stock_only=dict(gains), compared_fields=dict(scores),
                   mismatches=dict(failed), acoustic=acoustic(pitch_rows))
    return summary, pitch_rows


def plot(rows, target):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.collections as mc
    freq = lambda t: 12800/t
    fig, axes = plt.subplots(2,1,figsize=(10,5.5), sharex=True,layout="constrained")
    height = [60, 120, 240, 440]
    for ax in axes:
        ax.set(yscale="log",ylim=(53,455),xlim=(5.20,17.20))
        ax.set_yticks(height, labels=[str(h) for h in height])
        ax.grid(axis="y",alpha=.2)
        ax.set_ylabel("Frequency (Hz)")
    for layout,offset,color in (("short",-0.003,"#2c7d76"),("long",0.003,"#bb8052")):
        bars = [[(.02*r["frame"]+.01+offset, y) for y in r["pitch"][layout+"_hz"]] for r in rows]
        axes[0].add_collection(mc.LineCollection(bars, colors=color, linewidths=1.4, alpha=.85,
                                                label=f"{layout.capitalize()} overlap interval"))
    time = lambda r: .02*r["frame"]+.01
    axes[0].scatter([time(r) for r in rows],[freq(r["stock_lag"]) for r in rows],label="Stock reference LTP",
                    c="#27313b",s=8,zorder=5)
    for hit,color,tag in ((True,"#2c7d76","Inside either observed interval"),(False,"#a84932","Outside both intervals")):
        chosen = [r for r in rows if r["wave_lag"] is not None and
                  any(lo <= r["wave_lag"] <= hi for lo,hi in [r["pitch"][k+"_lag_samples"]
                      for k in ("short","long")])==hit]
        axes[1].scatter([time(r) for r in chosen],[freq(r["wave_lag"]) for r in chosen],s=13,c=color,label=tag)
    axes[0].set_title("6140 kHz IQ pitch intervals and the historical decoder",loc="left")
    axes[1].set_title("Strongest repeat in a 60 ms window of historical PCM",loc="left")
    axes[1].set_xlabel("Time from the start of the 30 s programme (s)")
    for ax in axes: ax.legend(loc="upper center",bbox_to_anchor=(.5,-.16),ncol=3,frameon=False,fontsize=8)
    fig.savefig(target,dpi=160)
    plt.close(fig)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work",type=Path,required=True)
    args=p.parse_args()
    args.work.mkdir(exist_ok=True,parents=True)
    require(sha(HERE/"protocol.md")== (HERE/"protocol.sha256").read_text().split()[0], "protocol differs")
    pk=NOV/"validation/iq-projection-score.json"
    pin=json.loads(pk.read_bytes())
    manifest=json.loads((NOV/"replay.json").read_bytes())
    excerpt=manifest["fully_supplied_excerpt"]
    first=round(excerpt["start_seconds"]/.02)
    stop=first+round(excerpt["duration_seconds"]/.02)
    require((first,stop)==(260,860), "unexpected fully supplied excerpt")
    ledger_path,stream=NOV/"frames.csv", NOV/"programme.192.gz"
    require(sha(ledger_path)==pin["ledger"]["sha256"] and sha(stream)==pin["stream"]["sha256"],"source mismatch")
    coords,reference,supplied=read_programme(ledger_path,stream)
    with ledger_path.open(newline="") as f: ledger=list(csv.DictReader(f))
    require(len(set(coords.values())) == len(supplied) == 1500 and supplied[first:stop].all(),
            "historical excerpt or ledger differs")
    parsed,pcm,trace_info=load_trace(args.work/"trace")
    require(len(pcm)==480000,"historical canonical sample count differs")
    published_clip = NOV / "fully-supplied-12s.wav"
    require(sha(published_clip)==excerpt["wav_sha256"], "published excerpt WAV digest differs")
    with wave.open(str(published_clip), "rb") as clip:
        clip_pcm = clip.readframes(clip.getnframes())
    require(clip_pcm == pcm[first*320:stop*320].astype("<i2").tobytes(), "original 12-second PCM crop differs")
    lags=repeat_lags(pcm,first,stop)
    reports, paired, original_projections = {}, {}, {}
    for khz in ("3205","6140"):
        record=pin["receivers"][khz]
        path=ROOT/record["input"]["file"]
        require(sha(path)==record["input"]["sha256"] and record["service_id"]=="A00002","IQ provenance mismatch")
        w,m,outside=read_projection(path,coords)
        require(not outside,"IQ evidence outside the published ledger")
        original_projections[khz]=(w,m)
        reports[khz],paired[khz]=compare(w,m,reference,supplied,parsed,lags,first,stop,ledger)
        reports[khz]["projection_sha256"]=sha(path)
        require(not any(reports[khz]["mismatches"].values()), "stock field comparison failed")
    (a,ak),(b,bk)=original_projections.values()
    common=ak[first:stop]&bk[first:stop]
    require(not differences(a[first:stop],b[first:stop],common),"cross-frequency direct mismatch")
    plot(paired["6140"],args.work/"pitch.png")
    out=dict(excerpt_start_frame=first, excerpt_stop_exclusive=stop, excerpt_start_s=5.2, excerpt_duration_s=12,
             total_historical_erasures=int((~supplied).sum()), historical_erasures_before_excerpt=int((~supplied[:first]).sum()),
             historical_erasures_inside_excerpt=int((~supplied[first:stop]).sum()), shared_direct_bits=int(common.sum())*8,
             compared=reports, sources=trace_info, hashes={str(k.relative_to(ROOT)):sha(k) for k in
             [ledger_path,stream,published_clip,pk,HERE/"protocol.md",Path(__file__),HERE/"trace_reference.py",
              ROOT/"scripts/evs_direct_tcx_pitch.py",ROOT/"scripts/evs_direct_tcx.py"]})
    payload=json.dumps(out,indent=2,allow_nan=False)+"\n"
    with (args.work/"result.json").open("x") as out: out.write(payload)


if __name__=="__main__":
    main()
