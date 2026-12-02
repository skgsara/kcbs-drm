"""Recount each signed-listening fingerprint match from native IQ word positions and integer XOR."""
import argparse
from hashlib import file_digest, sha256
import json
from pathlib import Path
import subprocess

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
FIELD = ROOT / "work/dec02-spectrum"
WORK = FIELD / "music-period-trajectory/pcm-fingerprints"
SOURCE_DIRS = {"3205": "expanded/nov27", "duet": "nov19-duet-reacquire"}
# All offsets are relative to the actual receiver's first native word in this file.
CUTS = {"nov27-whole": ("3205", 0, 1320), "nov19-duet": ("duet", 1000, 3000),
        "nov27-first": ("3205", 120, 720), "nov27-second": ("3205", 720, 1320)}
BYTE_ONES = np.array([i.bit_count() for i in range(256)], dtype=np.uint8)


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def read_checked(path, expected):
    if digest(path) != expected:
        raise ValueError(f"Wrong SHA-256 for {path}")
    return path


def byte_hash(values):
    return sha256(values.tobytes()).hexdigest()


def query_fingerprint(pcm):
    raw = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-threads", "1",
        "-f", "s16le", "-ar", "32000", "-ac", "1", "-i", "pipe:0", "-ar", "11025",
        "-f", "chromaprint", "-algorithm", "1", "-fp_format", "raw", "pipe:1"],
        input=pcm.astype("<i2").tobytes(), check=True, stdout=subprocess.PIPE).stdout
    return np.frombuffer(raw, dtype="<u4")


def direct_queries(recipe):
    audio, traces = {}, {}
    for label, directory in SOURCE_DIRS.items():
        folder = FIELD / "programme-listening" / directory
        report = json.loads((folder / "report.json").read_bytes())
        track, = report["music"]["files"]
        native = read_checked(folder / track["file"], track["sha256"])
        samples, rate = sf.read(native, dtype="int16")
        if rate != 32000 or samples.ndim != 1 or len(samples) != track["timeline_slots"] * 640:
            raise ValueError("Unexpected listening format or full word count")
        received = np.zeros(track["timeline_slots"], dtype=bool)
        for first, length in track["received_ranges"]:
            if first < 0 or length <= 0 or first+length > len(received) or received[first:first+length].any():
                raise ValueError("Invalid native reception interval")
            received[first:first+length] = True
        frames = samples.reshape(-1,640)
        if np.any(frames[~received]):
            raise ValueError("Found nonzero PCM inside a reception gap")
        audio[label] = (frames, received, 20*track["first_native_tick"] + track["first_slot"])
        traces[label] = dict(iq_sha256=report["iq_sha256"], wav_sha256=track["sha256"],
                            consumed_pairs=report["consumed_sample_pairs"])
    panels, recovered = {}, {}
    clock = recipe["clock"]
    with np.load(read_checked(WORK / "queries.npz", recipe["fingerprint_archive"]), allow_pickle=False) as sealed:
        for name,(label,lo,hi) in CUTS.items():
            frames, present, origin = audio[label]
            pcm = frames[lo:hi].ravel()
            np.testing.assert_array_equal(sealed["gap-"+name], ~present[lo:hi])
            if name == "nov19-duet":
                player = HERE.parent / "artist-diversity/broadcast-transfer/duet-native-20-60s.flac"
                clip, hz = sf.read(read_checked(player, recipe["duet"]), dtype="int16")
                if hz != 32000:
                    raise ValueError("Unexpected duet download sample rate")
                np.testing.assert_array_equal(pcm, clip)
            elif name == "nov27-whole" and traces[label]["wav_sha256"] != recipe["nov27"]:
                raise ValueError("The archived November 27 listening file differs")
            codes = query_fingerprint(pcm)
            np.testing.assert_array_equal(codes, sealed[name])
            counts = recipe["panels"][name]
            produced = (len(pcm)*clock["rate"]//32000-clock["delay_samples"])//clock["hop"]
            if (len(codes),len(pcm),byte_hash(codes)) != (counts["codes"],counts["samples"],counts["fingerprint_sha256"]) or len(codes)!=produced:
                raise ValueError("Fingerprint edge count, signed sample count or hash differs")
            panels[name] = codes
            recovered[name] = dict(first_native_word=origin+lo,exclusive_last_native_word=origin+hi,
                received_words=int(np.count_nonzero(present[lo:hi])),gap_words=int(np.count_nonzero(~present[lo:hi])),
                signed_samples=len(pcm),sha256_s16le=byte_hash(pcm.astype("<i2")),subfingerprints=len(codes),
                sha256_codes=byte_hash(codes))
    return panels, recovered, traces


def source_paths():
    base = FIELD / "music-period-trajectory"
    files = {f"track-{i:02d}":base / "album/audio" / f"track-{i:02d}.mp3" for i in range(2,19)}
    files["track-01"] = base / "performance/track01.flac"
    for name in ("170940","173139"):
        files[name] = FIELD / "nov19-received-period/reference" / (name+"-audio.wav")
    return files


def references(inventory, cache):
    if cache:
        with np.load(cache, allow_pickle=False) as source:
            codes = {name: source[name] for name in inventory}
    else:
        codes={}
        for name,path in source_paths().items():
            read_checked(path, inventory[name]["source_sha256"])
            raw = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-threads", "1", "-i",
                str(path), "-map", "0:a:0", "-ac", "1", "-ar", "11025", "-f", "chromaprint",
                "-algorithm", "1", "-fp_format", "raw", "pipe:1"], stdout=subprocess.PIPE, check=True).stdout
            codes[name] = np.frombuffer(raw, dtype="<u4")
    if set(codes) != set(inventory):
        raise ValueError("Incomplete catalogue")
    for name, ref in codes.items():
        pin = inventory[name]
        if (ref.ndim, ref.dtype, len(ref), byte_hash(ref)) != (1, np.dtype("<u4"), pin["codes"], pin["fingerprint_sha256"]):
            raise ValueError(f"Wrong reference fingerprints for {name}")
    return codes


def distances(q, ref):
    """Sum population counts over all query items for every valid catalogue start."""
    windows = np.lib.stride_tricks.sliding_window_view(ref, len(q))
    result = np.empty(len(windows),dtype=np.int32)
    for start in range(0,len(windows),128):
        xor = np.bitwise_xor(windows[start:start+128], q)
        if hasattr(np,"bitwise_count"):
            ones = np.bitwise_count(xor)
        else:
            ones = BYTE_ONES[xor.view(np.uint8)]
        result[start:start+len(xor)] = ones.sum(axis=1,dtype=np.int32)
    return result


def published_matches(q, sources, expected, step):
    all_distances = {name:distances(q,ref) for name,ref in sources.items() if len(ref) >= len(q)}
    peaks = sorted((int(v.min()), name, int(v.argmin())) for name,v in all_distances.items())
    target, at = expected["target"], expected["target_seconds"]
    target_errors = all_distances[target]
    off = round(at/step)
    chosen = int(target_errors[off])
    far = np.flatnonzero(np.abs(np.arange(len(target_errors))*step-at)>5)
    distant=int(far[np.argmin(target_errors[far])])
    totals = expected["iq"]
    for name,(n,w,i) in dict(best=peaks[0],nearest_expected=(chosen,target,off),
                best_incorrect_track=next(x for x in peaks if x[1]!=target),
                best_displaced_same_track=(int(target_errors[distant]),target,distant)).items():
        row=totals[name]
        if (n,w,i)!=(row["differing_bits"],row["track"],round(row["seconds"]/step)):
            raise ValueError(f"Published {name} Hamming result differs")
    better = sum(np.count_nonzero(v<chosen) for v in all_distances.values())
    n = sum(map(len,all_distances.values()))
    if n!=totals["placements"] or better!=totals["placements_strictly_better_than_expected"]:
        raise ValueError("Placement count or reference rank changed")
    return dict(placements=n, identical_best_placements=sum(int((v==peaks[0][0]).sum()) for v in all_distances.values()),
                best_track=peaks[0][1], best_index=peaks[0][2], best_bit_errors=peaks[0][0],
                exact_expected_index=off, expected_bit_errors=chosen,
                rank_at_expected_clock=int(better)+1, margin_to_wrong_track=next(v[0] for v in peaks if v[1]!=target)-chosen)


def shuffled(q, refs, expected, step, rng=None):
    length = round(2/step)
    blocks=[q[t:t+length] for t in range(0,len(q),length)]
    # The last block may be shorter. Sum its exact Hamming distances from the
    # position given by each permutation rather than padding its length.
    refs = {key: ref for key, ref in refs.items() if len(ref) >= len(q)}
    parts={key:[distances(b, ref) for b in blocks] for key,ref in refs.items()}
    if rng is None:
        rng = np.random.default_rng(20261202)
    minima=[]
    for _ in range(99):
        order=rng.permutation(len(blocks))
        best=32*len(q)+1
        for name, ref in refs.items():
            slots=len(ref)-len(q)+1
            if slots < 1:
                continue
            errs=np.zeros(slots,dtype=np.int32)
            offset=0
            for i in order:
                errs+=parts[name][i][offset:offset+slots]
                offset+=len(blocks[i])
            best=min(best,int(errs.min()))
        minima.append(best)
    if minima!=expected:
        raise ValueError("Incorrect published whole-catalogue shuffle minima")
    return minima


def run(cache, out):
    report=json.loads((HERE/"results.json").read_bytes())
    recipe=json.loads(read_checked(HERE/"queries.json",report["queries"]).read_bytes())
    panels, native, inputs=direct_queries(recipe)
    refs=references(report["references"],cache)
    checks={}
    for k,q in panels.items():
        expected=report["results"][k]
        checks[k]=published_matches(q,refs,expected,recipe["clock"]["step_seconds"])
        if "shuffled_best_differing_bits" in expected:
            minima=shuffled(q,refs,expected["shuffled_best_differing_bits"],recipe["clock"]["step_seconds"])
            checks[k]["identical_shuffled_minima"]=len(minima)
            checks[k]["best_shuffled_bit_errors"]=min(minima)
    receipt=dict(original_result_sha256=digest(HERE/"results.json"),original_queries_sha256=digest(HERE/"queries.json"),
                 verifier_sha256=digest(Path(__file__)),reference_count=len(refs),inputs=inputs,native_queries=native,
                 method="all placements counted by direct XOR and popcount",checks=checks)
    with out.open("x") as f:
        json.dump(receipt,f,indent=2,allow_nan=False)
        f.write("\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    parser.add_argument("--reference-codes",type=Path,help="optional NPZ of hash-checked catalogue fingerprints")
    args=parser.parse_args()
    run(args.reference_codes,args.output)
