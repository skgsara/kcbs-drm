"""Can a native reception restart timestamp the return from historical decoder concealment?"""
import argparse
import csv
from decimal import Decimal
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent
sys.path.insert(0, str(PARENT))
import evaluate_nov19 as nov19

level = nov19.level
ROOT = nov19.ROOT
DIGEST = level.digest
SAMPLES = 320
CONTROL_SHIFTS = np.arange(-20, 21)
MP3_FRAMES = 5160
GUARD = (2840, 3460)


def acoustic_rise(pcm):
    x = pcm.reshape(-1, SAMPLES).astype(np.float64)
    logpower = 10*np.log10(np.maximum((x*x).mean(axis=1), 1))
    rise = np.full(len(x), np.nan)
    rise[3:] = np.clip(logpower[3:] - (logpower[:-3]+logpower[1:-2]+logpower[2:-1])/3, 0, 40)
    return rise


def run(cmd):
    return subprocess.run(cmd, capture_output=True, check=True).stdout


def donor_control(name, filename, cache, scratch):
    source = cache / "sources" / name / filename
    pinned = json.loads((cache / (name+".json")).read_text())
    if DIGEST(source) != pinned["input_sha256"]:
        raise ValueError("donor hash mismatch")
    binaries = ROOT / "work/evs_gcc_independent"
    original = level.model.envelope.create_stream(source, 90, binaries/"EVS_cod", scratch)
    if DIGEST(original) != pinned["encoder_stream_sha256"]:
        raise ValueError("donor encoding mismatch")
    rows = np.fromfile(original, "<u2").reshape(-1, 266)
    if len(rows) != pinned["frames"] or not np.all(rows[:, :2] == [0x6b21, 264]):
        raise ValueError("expected original all-good donor")
    returns = np.arange(200, len(rows)-20, 150)
    lost = np.zeros(len(rows), bool)
    for j, end in enumerate(returns):
        lost[end-(20,40,60,80)[j%4]:end] = True
    impaired, raw, mp3 = (scratch/s for s in ("impaired.192","reference.pcm","reference.mp3"))
    loss_word = np.array([0x6b20, 0], dtype="<u2").tobytes()
    with impaired.open("wb") as out:
        for drop, row in zip(lost, rows, strict=True):
            out.write(loss_word if drop else row.tobytes())
    run([binaries/"EVS_dec", "-q", "16", impaired, raw])
    run(["ffmpeg","-y","-nostdin","-loglevel","error","-f","s16le","-ar","16000","-ac","1",
         "-i",raw,"-c:a","libmp3lame","-b:a","96k",mp3])
    pcm = np.frombuffer(run(["ffmpeg","-nostdin","-loglevel","error","-i",mp3,
                             "-ar","16000","-ac","1","-f","s16le","pipe:1"]), "<i2")
    if len(pcm) != len(rows)*SAMPLES:
        raise ValueError("MP3 roundtrip changed the donor length")
    rise = acoustic_rise(pcm)
    trials = {}
    for j, label in enumerate(("even","odd")):
        pos = returns[j::2]
        per = rise[pos[:,None] + CONTROL_SHIFTS]
        avg = np.mean(per, axis=0)
        top = int(CONTROL_SHIFTS[avg.argmax()])
        neighbor = float(avg[20] - max(avg[19],avg[21]))
        near = np.arange(-3,4)
        near_best = near[np.argmax(rise[pos[:,None]+near],axis=1)]
        trials[label] = dict(events=len(pos), event_frame_ordinals=pos.tolist(), best_shift_frames=top,
                             mean_rise_db_at_true=float(avg[20]), mean_rise_db_by_shift=avg.tolist(),
                             advantage_vs_best_immediate_neighbor_db=neighbor,
                             median_absolute_individual_peak_frames=float(np.median(abs(near_best))),
                             passes=bool(len(pos)>=5 and top==0 and (avg==avg.max()).sum()==1 and neighbor>=.5))
    return dict(source=name, source_sha256=DIGEST(source), stream_sha256=DIGEST(original), frames=len(rows),
                return_events=len(returns), trials=trials, impaired_stream_sha256=DIGEST(impaired),
                stock_pcm_sha256=DIGEST(raw), mp3_sha256=DIGEST(mp3))


def mode_presence(projection):
    with np.load(projection, allow_pickle=False) as src:
        keep = src["direct_octet_mask"][:, :, 0]
        coords = (20*src["ticks"].astype(np.int64)[:,None] + np.arange(20))[keep]
    if not len(coords) or not np.all(np.diff(coords)>0):
        raise ValueError("missing or unordered native observations")
    return coords


def restarts(coords):
    return coords[1:][np.diff(coords) >= 21]


def transfer(nov27_dir):
    ledger = ROOT / "examples/nov27/frames.csv"
    pinned = json.loads((ROOT/"examples/nov27/replay.json").read_text())
    if DIGEST(ledger) != pinned["frames_csv_sha256"]:
        raise ValueError("unexpected loss-status ledger")
    ids, good = [], []
    with ledger.open() as stream:
        for i, row in enumerate(csv.DictReader(stream)):
            if Decimal(row["time_seconds"])*50 != i:
                raise ValueError("ledger timeline mismatch")
            ids.append(60*int(row["counter"])+20*int(row["phase"])+4*int(row["cycle"])+int(row["position"])-1)
            good.append(row["source"] != "erasure")
    ids = np.array(ids)
    if len(ids)!=1500 or not np.all(np.diff(ids)==1):
        raise ValueError("historical reference timing")
    archive = restarts(ids[np.array(good)])
    channels = {}
    for ch, (_, expected) in level.PROJECTIONS.items():
        proj = nov27_dir / f"rf-{ch}/transport/direct-slots.npz"
        if DIGEST(proj)!=expected:
            raise ValueError("unexpected Nov27 transport")
        coords = mode_presence(proj)
        coords = coords[(coords>=ids[0]) & (coords<=ids[-1])]
        radio = restarts(coords)
        distance = [int(abs(radio-e).min()) for e in archive] if len(radio) else []
        channels[ch] = dict(native_restarts=radio.tolist(), historical_restarts=archive.tolist(),
                            matched_historical_restarts_by_frame_tolerance={str(k):sum(d<=k for d in distance)
                                                                         for k in (0,1,10)})
    return dict(ledger_sha256=DIGEST(ledger), receivers=channels)


def sections():
    t = np.arange(MP3_FRAMES)
    safe = ((t<GUARD[0]) | (t-3>=GUARD[1])) & (t>=3)
    return (safe & (t<MP3_FRAMES//2), safe & (t-3>=MP3_FRAMES//2))


def scans(events, candidate, rise, use):
    scores = np.full(len(candidate), -np.inf)
    n = np.zeros(len(candidate), int)
    for j, origin in enumerate(candidate):
        positions = events-origin
        positions = positions[(positions>=0) & (positions<MP3_FRAMES)]
        positions = positions[use[positions]]
        n[j]=len(positions)
        if len(positions)>=4:
            scores[j] = np.mean(rise[positions])
    return scores, n


def on_air(mp3, events, candidates):
    pcm = np.frombuffer(run(["ffmpeg","-nostdin","-v","error","-i",mp3,"-ar","16000","-ac","1",
                             "-f","s16le","pipe:1"]),"<i2")
    if len(pcm)!=MP3_FRAMES*SAMPLES:
        raise ValueError("unexpected reference MP3 duration")
    rise = acoustic_rise(pcm)
    report = []
    for k, selection in enumerate(sections()):
        primary, n = scans(events,candidates,rise,selection)
        j = int(primary.argmax())
        if not np.isfinite(primary[j]):
            report.append(dict(accepted=False, reason="insufficient restart evidence"))
            continue
        neighborhood = np.abs(candidates - candidates[j])
        near = primary[neighborhood==1]
        distant = primary[neighborhood>=10]
        runner = float(primary[j]-near.max()) if len(near)==2 and np.isfinite(near).all() else None
        far = float(primary[j]-distant.max()) if np.isfinite(distant).any() else None
        idx = np.flatnonzero(selection)
        blocks = [rise[idx[s:s+100]] for s in range(0,len(idx),100)]
        maxima = []
        for draw in range(63):
            order = np.random.default_rng([20261222,draw,k]).permutation(len(blocks))
            shuffled = rise.copy()
            shuffled[idx] = np.concatenate([blocks[b] for b in order])
            maxima.append(float(scans(events,candidates,shuffled,selection)[0].max()))
        passed=bool((primary==primary[j]).sum()==1 and runner is not None and runner>=.5
                    and far is not None and far>=1 and primary[j]>max(maxima))
        report.append(dict(accepted=passed, candidate=int(candidates[j]), events=int(n[j]),
                           mean_rise_db=float(primary[j]), neighbor_advantage_db=runner,
                           distant_advantage_db=far, shuffled_maxima_db=maxima))
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--a1",type=Path,default=level.model.BASELINE)
    p.add_argument("--receiver",type=Path,default=ROOT/"work/dec01-iq/nov19-level/receiver")
    p.add_argument("--nov27",type=Path,default=ROOT/"work/dec01-iq/nov27-research")
    p.add_argument("--output",type=Path,default=HERE/"receipt.json")
    args=p.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        trials=[]
        for name, filename in level.DONORS:
            scratch=Path(temp)/name
            scratch.mkdir()
            trials.append(donor_control(name,filename,args.a1,scratch))
    transfer_report=transfer(args.nov27)
    projection=args.receiver/"transport/direct-slots.npz"
    if DIGEST(projection)!=nov19.PROJECTION_SHA:
        raise ValueError("unexpected Nov19 projection")
    coords=mode_presence(projection)
    events=restarts(coords)
    old=json.loads((PARENT/"alignment.json").read_text())
    nominated=set(old["best_offsets_by_section"].values())
    if len(nominated)!=1:
        raise ValueError("expected one previous nomination")
    nomination=nominated.pop()
    template=events-nomination
    inside=template[(template>=0)&(template<MP3_FRAMES)]
    counts=[int(s[inside].sum()) for s in sections()]
    controls_pass=all(t["passes"] for d in trials for t in d["trials"].values())
    result=None
    if controls_pass and min(counts)>=4:
        low,high=old["native_candidate_range"]
        mp3=ROOT/"examples/nov19/mothers-voice.mp3"
        if DIGEST(mp3)!=nov19.MP3_SHA:
            raise ValueError("unexpected historical MP3")
        result=on_air(mp3,events,np.arange(low,high+1,dtype=np.int64))
    accepted=bool(result and all(x["accepted"] for x in result) and result[0]["candidate"]==result[1]["candidate"])
    r=dict(control_shifts_frames=CONTROL_SHIFTS.tolist(),donor_controls=trials,known_timing_passes=controls_pass,
           nov27_transfer=transfer_report,nov19_native_restart_coordinates=events.tolist(),
           previously_nominated_unverified_origin=nomination,nov19_nominated_restart_counts_by_half=counts,
           nov19_acoustic_matching_performed=result is not None,nov19_acoustic_timing=result,accepted=accepted,
           native_coordinate_at_mp3_frame_zero=result[0]["candidate"] if accepted else None,
           hashes={str(f.relative_to(ROOT)):DIGEST(f) for f in (
               Path(__file__),HERE/"protocol.md",PARENT/"evaluate_nov19.py",PARENT/"alignment.json",
               ROOT/"work/evs_gcc_independent/EVS_cod",ROOT/"work/evs_gcc_independent/EVS_dec")})
    args.output.write_text(json.dumps(r,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
