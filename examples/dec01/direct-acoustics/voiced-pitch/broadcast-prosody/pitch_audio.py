"""Export sparse, individually supported spoken-pitch observations from one listening delivery."""
import json
from pathlib import Path
import wave

import numpy as np


def native_fields(radio):
    from evs_generic_pitch import generic_pitch_pairs
    report = json.loads((radio/"report.json").read_bytes())
    native = report["diversity"] if report.get("diversity",{}).get("status") == "combined" else report
    rows = []
    with np.load(radio/native["estimated_voiced_pitch"]["file"], allow_pickle=False) as source:
        coords = 20*source["ticks"].astype(np.int64) + source["slots"]
        f = source["estimated_pitch_hz"][:,3]
        rows.append((coords, f, np.ones(len(f), np.uint8), np.full(len(f), np.nan)))
    with np.load(radio/native["direct_slots"]["file"], allow_pickle=False) as p:
        ticks, words, known = p["ticks"].astype(np.int64), p["direct_octets"], p["direct_octet_mask"]
    with np.load(radio/native["direct_generic_pitch"]["file"], allow_pickle=False) as source:
        observed, slots = source["ticks"].astype(np.int64), source["slots"].astype(np.int64)
        indices = np.searchsorted(ticks, observed)
        if np.any(indices >= len(ticks)) or np.any(ticks[indices] != observed):
            raise ValueError("GENERIC observation is absent from the packet projection")
        pairs = generic_pitch_pairs(words[indices,slots], known[indices,slots])
        np.testing.assert_array_equal(pairs, source["lag_samples"])
        last = pairs[:,:,1]
        two_equal = np.isfinite(last).all(axis=1) & (last[:,0] == last[:,1])
        exact_one = np.isfinite(pairs).all(axis=2).sum(axis=1) == 1
        no_other = np.isnan(pairs).all(axis=2).sum(axis=1) == 1
        single = exact_one & no_other & known[indices,slots][:,[0,17,18,23]].all(axis=1)
        take = single | two_equal
        third = np.fmax(pairs[take,0,0], pairs[take,1,0])
        fourth = np.fmax(last[take,0], last[take,1])
        rows.append((20*observed[take]+slots[take], 12800/fourth, np.where(single[take],3,2).astype(np.uint8),12800/third))
    coord, hz, kind, preceding = (np.concatenate(c) for c in zip(*rows, strict=True))
    ix = np.argsort(coord)
    if np.any(np.diff(coord[ix]) <= 0) or not np.isfinite(hz).all():
        raise ValueError("Ambiguous native pitch evidence")
    return coord[ix], hz[ix], kind[ix], preceding[ix]


def select_file(fields, item):
    coords, pitch, kind, third = fields
    first = 20*item["first_native_tick"] + item["first_slot"]
    n = item["timeline_slots"]
    start, end = np.searchsorted(coords, [first, first+n])
    pos = coords[start:end]-first
    received = np.zeros(n, bool)
    for a, length in item["received_ranges"]:
        received[a:a+length] = True
    take = received[pos]
    where = pos[take]
    f, cls, previous = np.full(n, np.nan), np.zeros(n,np.uint8), np.full(n,np.nan)
    f[where], cls[where], previous[where] = pitch[start:end][take], kind[start:end][take], third[start:end][take]
    return first, f, cls, previous


def render_tone(path, pitch):
    finite = np.isfinite(pitch)
    stops = np.r_[0, np.flatnonzero(np.diff(finite)) + 1, len(pitch)]
    ramp = np.sin(np.linspace(0, np.pi/2, 96))**2
    with wave.open(str(path), "wb") as out:
        out.setparams((1, 2, 32000, 0, "NONE", "not compressed"))
        for a, b in zip(stops[:-1], stops[1:], strict=True):
            elapsed = 0.
            for start in range(a,b,256):
                end = min(b, start+256)
                n = (end-start)*640
                if not finite[start]:
                    out.writeframesraw(bytes(2*n))
                    continue
                f = np.repeat(pitch[start:end],640)
                total = np.cumsum(np.r_[elapsed, f[:-1]])
                elapsed = total[-1] + f[-1]
                x = 8192*np.sin(2*np.pi*total/32000)
                if start == a:
                    x[:96] *= ramp
                if end == b:
                    x[-96:] *= ramp[::-1]
                out.writeframesraw(np.rint(x).astype("<i2").tobytes())
