"""Run the frozen excitation-to-PCM shape comparison on the named open sources."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy.signal.windows import hann

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
sys.path[:0] = [str(ROOT / "scripts"), str(HERE.parents[1])]
from evs_direct_gsc_envelope import BAND_EDGES_HZ, gsc_envelope
from score import SOURCES, create_stream

PROTOCOL_SHA = "6ab2877e531727580c1ad495c3289b36a0ae2c0dcc8a8a867abf242af9e36be6"
MASK = np.arange(33) % 3 != 1
WINDOW = hann(640, sym=False)
FREQS = np.fft.rfftfreq(640, 1/32000)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def intervals(slots):
    if not len(slots):
        return np.array([], int), np.array([], int), []
    if np.any(np.diff(slots) <= 0):
        raise ValueError("expected monotonically increasing distinct slot coordinates")
    runs = np.split(slots, np.flatnonzero(np.diff(slots) > 1) + 1)
    gaps = np.array([b[0]-a[-1]-1 for a,b in zip(runs, runs[1:])], dtype=int)
    return np.array([len(r) for r in runs]), gaps, [(int(r[0]), int(r[-1])) for r in runs]


def lengths(values):
    if not len(values):
        return dict(count=0)
    return dict(count=len(values), total_frames=int(sum(values)), minimum=int(min(values)),
                median=float(np.median(values)), maximum=int(max(values)))


def coverage(slots):
    runs, gaps, bounds = intervals(slots)
    return dict(observed_frames=len(slots), observed_seconds=.02*len(slots),
                runs=lengths(runs), interior_gaps=lengths(gaps),
                longest_run_inclusive=bounds[np.argmax(runs)] if len(runs) else None)


def score_one(name, words, pcm):
    if words.dtype != np.uint8 or words.shape != (len(words),33) or pcm.shape != (len(words)*640,):
        raise ValueError(f"{name}: input shapes do not represent a stock 32 kHz timeline")
    relative, _ = gsc_envelope(words, np.broadcast_to(MASK, words.shape))
    slots = np.flatnonzero(np.isfinite(relative[:,:8]).all(axis=1))
    silent_shape = np.empty((0,4))
    if len(slots) < 2:
        return slots, silent_shape
    x = 20 * relative[slots,:8].astype(float)
    wave = pcm.reshape(-1,640)[slots] / 32768.0
    power = (np.abs(np.fft.rfft(wave * WINDOW)) / WINDOW.sum())**2
    bands = [power[:, (FREQS >= a) & (FREQS < b)].mean(axis=1)
             for a,b in zip(BAND_EDGES_HZ[:8],BAND_EDGES_HZ[1:9])]
    y = 10*np.log10(np.maximum(np.stack(bands,axis=1), 1e-12))
    x -= x.mean(axis=1,keepdims=True)
    y -= y.mean(axis=1,keepdims=True)
    vx,vy = np.linalg.norm(x,axis=1),np.linalg.norm(y,axis=1)
    use = (vx > 0) & (vy > 0)
    x,y,vx,vy = (z[use] for z in (x,y,vx,vy))
    if len(x) < 2:
        return slots, silent_shape

    def measure(order):
        rho = np.sum(x[order]*y,axis=1) / (vx[order]*vy)
        error = np.sqrt(np.mean((x[order]-y)**2,axis=1))
        return np.column_stack((rho,error))

    observed = measure(np.arange(len(x)))
    seed = int.from_bytes(sha256(("gsc-pcm-v1/"+name).encode()).digest()[:8], "big")
    rng = np.random.default_rng(seed)
    baseline = np.zeros_like(observed)
    for _ in range(31):
        cycle = rng.permutation(len(x))
        order = np.empty_like(cycle)
        order[cycle] = np.roll(cycle, 1)
        baseline += measure(order)
    return slots, np.column_stack((observed,baseline/31))


def summarize(collected):
    runs, gaps, metrics = [], [], []
    source_frames, available = 0,0
    for frame_count,slots,comparisons in collected:
        source_frames += frame_count
        a,b,_ = intervals(slots)
        runs.extend(a)
        gaps.extend(b)
        available += len(slots)
        if len(comparisons):
            metrics.append(comparisons)
    out = dict(recordings=len(collected), recordings_with_paired_score=len(metrics),
               source_frames=source_frames, observed_frames=available, observed_seconds=.02*available,
               runs=lengths(runs), interior_gaps=lengths(gaps), paired_frames=0)
    if metrics:
        rows = np.concatenate(metrics)
        out["paired_frames"] = len(rows)
        for label,i,j in [("within_frame_band_r",0,2),("shape_rmse_db",1,3)]:
            aligned,control = rows[:,i],rows[:,j]
            out[label] = dict(aligned_mean=float(aligned.mean()),control_mean=float(control.mean()),
                              aligned_median=float(np.median(aligned)),control_median=float(np.median(control)),
                              paired_mean_difference=float((aligned-control).mean()))
    return out


def score_a1(baseline, binaries):
    rows, sources = [], {}
    for name, filename, seconds in SOURCES:
        ref = json.loads((baseline/(name+".json")).read_bytes())
        source = baseline/"sources"/name/filename
        if digest(source) != ref["input_sha256"]:
            raise ValueError("A1 source differs from the previous replay")
        with TemporaryDirectory() as temp:
            temp = Path(temp)
            stream = create_stream(source, seconds, binaries/"EVS_cod", temp)
            if digest(stream) != ref["encoder_stream_sha256"]:
                raise ValueError("A1 stream differs from the previous replay")
            output = temp/"ref.pcm"
            subprocess.run([binaries/"EVS_dec","-q","32",stream,output],check=True,capture_output=True)
            native = np.fromfile(stream,"<u2").reshape(-1,266)
            if not np.all(native[:,0]==0x6b21) or not np.all(native[:,1]==264):
                raise ValueError("A1 stream has an unsupported word")
            words = np.zeros((len(native),33),np.uint8)
            words[:,MASK] = np.packbits(native[:,2:][:,np.repeat(MASK,8)]==0x81,axis=1)
            slots,values = score_one(name, words, np.fromfile(output,"<i2"))
            entry=(len(words),slots,values)
            rows.append(entry)
            sources[name] = dict(**summarize([entry]), accepted_stream_sha256=digest(stream))
    return dict(**summarize(rows),sources=sources)


def score_manifest(path,expected):
    if digest(path) != digest(expected):
        raise ValueError("extra training manifest differs from published receipt")
    rows = []
    for entry in json.loads(path.read_bytes())["sources"]:
        npz = path.parent/entry["npz"]
        if digest(npz)!=entry["sha256"]:
            raise ValueError(f"changed training archive: {npz}")
        with np.load(npz,allow_pickle=False) as data:
            slots,values = score_one(entry["id"],data["direct_octets"],data["pcm"])
        rows.append((entry["frames"], slots, values))
    return dict(**summarize(rows),manifest_sha256=digest(path))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    base = ROOT/"work/dec01-iq"
    parser.add_argument("output",type=Path)
    parser.add_argument("--baseline",type=Path,default=base/"a1-baseline")
    parser.add_argument("--binaries",type=Path,default=ROOT/"work/evs_gcc_independent")
    parser.add_argument("--extra",type=Path,default=base/"speech-generalization/extra/manifest.json")
    parser.add_argument("--fleurs",type=Path,default=base/"speech-generalization/fleurs/training/manifest.json")
    parser.add_argument("--rf",type=Path,default=base/"gsc-receiver-6140/diversity/transport/direct-gsc-envelope.npz")
    args = parser.parse_args()
    if digest(HERE/"protocol.md") != PROTOCOL_SHA:
        raise ValueError("protocol hash changed")
    report = dict(protocol_sha256=PROTOCOL_SHA, band_edges_hz=BAND_EDGES_HZ[:9].tolist())
    report["a1_speech"] = score_a1(args.baseline,args.binaries)
    extra = HERE.parents[1]/"speech-generalization"
    report["ravdess"] = score_manifest(args.extra,extra/"training-manifest.json")
    report["fleurs"] = score_manifest(args.fleurs,extra/"korean-training-manifest.json")
    with np.load(args.rf,allow_pickle=False) as z:
        usable = z["relative_mask"][:,:8].all(axis=1)
        slot = 20*z["ticks"][usable].astype(np.int64)+z["slots"][usable]
    report["rf_6140"] = dict(**coverage(slot),slot_coordinate="20 * tick + zero-based slot in data unit",
                             envelope_sha256=digest(args.rf))
    args.output.write_text(json.dumps(report,indent=2)+"\n")


if __name__ == "__main__":
    main()
