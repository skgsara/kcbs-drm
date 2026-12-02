"""Verify the newly received, previously silent portion of the full November 27 output."""
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.io import wavfile

from long_check import HERE, native
from check import has_coordinate_witness, parse_row
from drm_row_alignment import read_msc
from project_evs_group import DIRECT_COLUMNS, WORD_OFFSETS
from received_evs_packets import PACKET_BYTES, read_packet_snapshot

PROTOCOL = "04b48e235d0db5aa95f2493e928fa7161de20a14b8c8ef944d5da9bcdc7f5941"
HOP = 640
CONTEXT = 100


def timeline(directory):
    report = native.read(directory / "report.json")
    source = report["iq_sha256"]
    files = report["music"]["files"]
    ranges = []
    received = []
    for item in files:
        first = 20 * item["first_native_tick"] + item["first_slot"]
        ranges.append((first, first + item["timeline_slots"], item))
        for start, length in item["received_ranges"]:
            received.append(first + start + np.arange(length))
    return source, ranges, np.concatenate(received)


def excerpt(root, ranges, start, stop):
    first, _, item = next(x for x in ranges if x[0] <= start and x[1] >= stop)
    path = root / item["file"]
    if native.digest(path) != item["sha256"]:
        raise ValueError("Registered listening WAV changed")
    fs, audio = wavfile.read(path, mmap=True)
    if fs != 32000 or audio.dtype != np.int16 or audio.ndim != 1:
        raise ValueError("Expected signed mono PCM on the native 640-sample grid")
    return np.array(audio[(start-first)*HOP:(stop-first)*HOP]), item["sha256"]


def gap_wires(original, centered, words):
    """Identify the newly accepted wire packets carrying the missing direct octets."""
    sub = Path("radio/diversity/transport")
    ticks, _, old_flags = read_packet_snapshot(original / sub / "packets.npz")
    known = dict(zip(map(int,ticks),old_flags,strict=True))
    ticks, bodies, flags = read_packet_snapshot(centered / sub / "packets.npz")
    position = {int(tick): i for i,tick in enumerate(ticks)}
    ledger = native.read(centered / sub / "provenance.json")
    additions = {}
    for word in words:
        tick, slot = divmod(int(word),20)
        old = known.get(tick)
        new = position[tick]
        owners = WORD_OFFSETS[slot,DIRECT_COLUMNS] // PACKET_BYTES
        needed = {int(q) for q in owners if old is None or not old[q]}
        if not needed or not flags[new,owners].all():
            raise ValueError("Gap word needs at least one new packet and all 22 direct octets")
        for q in needed:
            key = tick,q
            additions[key] = additions.get(key,0) + int(np.count_nonzero(owners==q))
    cache = {}
    rows = []
    for (tick,q), count in sorted(additions.items()):
        counter, phase = divmod(tick,3)
        expected = bodies[position[tick],q*PACKET_BYTES:(q+1)*PACKET_BYTES].tobytes()
        witnesses = []
        for name, index in ledger[f"{counter},{phase},{q}"]:
            path = Path(name)
            if path not in cache:
                cache[path] = [parse_row(raw) for raw in read_msc(path)]
            source = cache[path]
            if (not has_coordinate_witness(source,index,counter,phase) or
                    source[index][0].get(q)!=expected):
                raise ValueError("Native MSC wire failed coordinate, CRC or payload check")
            witnesses.append(dict(file=str(path.relative_to(centered.resolve())),row=index))
        if not witnesses:
            raise ValueError("Missing native MSC witness for a newly received packet")
        rows.append(dict(counter=counter,phase=phase,packet=q,new_direct_octets=count,witnesses=witnesses))
    return rows


def run(folder, output):
    if native.digest(HERE / "long-gap-protocol.md") != PROTOCOL:
        raise ValueError("Changed gap selection rule")
    original = folder / "nov27-long"
    centered = folder / "nov27-centered"
    s1, f1, a = timeline(original)
    s2, f2, b = timeline(centered)
    if s1 != s2 or not np.isin(a,b).all():
        raise ValueError("Sources or previously supported native words differ")
    added = np.setdiff1d(b,a)
    groups = np.split(added, np.flatnonzero(np.diff(added) != 1)+1) if len(added) else []
    retained = set(a)
    eligible = [g for g in groups if all(int(g[0])-i in retained and int(g[-1])+i in retained
                                          for i in range(1,CONTEXT+1))]
    data = dict(protocol=PROTOCOL,reader=native.digest(Path(__file__)),iq_sha256=s1,
                newly_received_words=len(added),new_runs=len(groups),bracketed_with_full_context=len(eligible))
    if eligible:
        g = max(eligible,key=lambda x:(len(x),-int(x[0])))
        start, stop = int(g[0])-CONTEXT, int(g[-1])+CONTEXT+1
        old, h1 = excerpt(original,f1,start,stop)
        new, h2 = excerpt(centered,f2,start,stop)
        gap = slice(CONTEXT*HOP, (CONTEXT+len(g))*HOP)
        if old[gap].any() or not new[gap].any() or len(new)!=(stop-start)*HOP:
            raise ValueError("Missing prior gap, newly received signal, or correct listening duration")
        data.update(first_new_native_word=int(g[0]),last_new_native_word=int(g[-1]),new_words=len(g),
                    new_seconds=len(g)/50,first_excerpt_word=start,last_excerpt_word=stop-1,
                    old_wav_sha256=h1,new_wav_sha256=h2,old_gap_nonzero_samples=0,
                    new_gap_nonzero_samples=int(np.count_nonzero(new[gap])),new_gap_samples=len(new[gap]),
                    gap_signed_pcm_sha256=sha256(new[gap].astype("<i2").tobytes()).hexdigest())
        data["new_wire_packets"]=gap_wires(original,centered,g)
        if len(g)>=50:
            path=output/"nov27-restored-gap.flac"
            sf.write(path,new,32000,subtype="PCM_16")
            check,Fs=sf.read(path,dtype="int16")
            if Fs!=32000:
                raise ValueError("Lossless excerpt sample clock changed")
            np.testing.assert_array_equal(check,new)
            data.update(lossless_file=path.name,lossless_sha256=native.digest(path))
    (output/"long-gap.json").write_text(json.dumps(data,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path);p.add_argument("output",type=Path)
    args=p.parse_args()
    run(args.folder,args.output)
