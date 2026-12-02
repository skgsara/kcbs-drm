"""Test a fixed within-symbol frequency correction against nominal and inverted controls."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "wide"))
from native import BASE, arm, checked_snapshot, confirmed, correction, derotate, extract, new_snapshot, read, save, sha, stats

PROFILES = (("wiener", 1), ("linear-time", 2))


def direct_changes(before, after):
    with np.load(before / "direct-slots.npz") as old, np.load(after / "direct-slots.npz") as new:
        index = np.searchsorted(new["ticks"], old["ticks"])
        assert np.array_equal(new["ticks"][index], old["ticks"])
        previous, current = old["direct_octet_mask"], new["direct_octet_mask"]
        assert not np.any(previous & ~current[index])
        assert np.array_equal(old["direct_octets"][previous], new["direct_octets"][index][previous])
        def words(ticks, mask):
            row, column = np.nonzero(mask.sum(axis=2) == 22)
            return set(map(int, 20 * ticks[row] + column))
        a = words(old["ticks"], previous)
        b = words(new["ticks"], current)
        assert a <= b
        return dict(prior_octets=int(previous.sum()), added_octets=int(current.sum()-previous.sum()),
                    extra_words=sorted(b-a))


def run(temp):
    radio = BASE / "narrow-runtime/original-6140/radio"
    report = read(radio / "report.json")
    study = read(HERE / "broadcast.json")
    assert not study["qualifies"]
    ppm = study["halves"]["early"]["pilot_ppm"]
    assert ppm == -450.9449578418349
    source = Path(report["source"])
    assert sha(source) == study["iq"]
    fade = report["diversity"]["fade_recovery"]
    channel, centered = temp / "channel.wav", temp / "nominal.wav"
    extract(source, channel, 0.)
    derotate(channel, centered, fade["subtracted_carrier_offset_hz"])
    assert sha(centered) == fade["centered_iq_sha256"]
    data, rate = sf.read(centered, dtype="int16", always_2d=True)
    out = dict(source=sha(source), centered=sha(centered), protocol=sha(HERE / "pilot-native.md"),
               code=sha(Path(__file__)), dream=sha(Path(report["dream"])), arms={})
    names = ("nominal", "measured", "opposite")
    for key, scale in zip(names, (0., ppm, -ppm), strict=True):
        scaled, ratio, clipped = correction(data, scale)
        dest = temp / (key + ".wav")
        if key == "nominal":
            assert np.array_equal(data, scaled)
        else:
            sf.write(dest, scaled, rate, subtype="PCM_16")
        out["arms"][key] = dict(ppm=scale, ratio=[ratio.numerator,ratio.denominator],
                                clipped=clipped,frames=len(scaled),iq_sha256=sha(dest),profiles={})
    del data, scaled
    dream = Path(report["dream"])
    with ThreadPoolExecutor(max_workers=3) as exe:
        jobs = {(key,profile):exe.submit(arm,temp/(key+".wav"),temp/(key+"-"+profile),dream,profile,it)
                for key in names for profile,it in PROFILES}
        paths = defaultdict(list)
        for (key, profile), job in jobs.items():
            path, result = job.result()
            paths[key].append(path)
            out["arms"][key]["profiles"][profile] = result
            print(key,profile,result["crc_valid_packets"],flush=True)
    nominal = {p["profile"]:confirmed(radio/p["directory"]) for p in fade["passes"]}
    for profile, result in out["arms"]["nominal"]["profiles"].items():
        path = nominal[profile]
        assert sha(path)==result["msc_sha256"] and sha(path.with_name("signalling.bits"))==result["fac_sha256"]
    before = radio/"diversity/transport"
    cache = {}
    old = checked_snapshot(before, cache)
    out["baseline"] = stats(before,old)
    prior_paths = sorted({Path(p) for values in read(before/"provenance.json").values() for p,idx in values})
    for key in names[1:]:
        target = temp/(key+"-union")
        out["arms"][key]["combined"] = new_snapshot(target,prior_paths+paths[key],old,cache)
        after = target/"transport"
        out["arms"][key]["direct"] = direct_changes(before,after)
        now = checked_snapshot(after,cache)
        new_packets = sorted(now.packets.keys()-old.packets.keys())
        new_units = sorted(now.units.keys()-old.units.keys())
        donors = {}
        for (profile, it), p in zip(PROFILES,paths[key],strict=True):
            coordinates = [(t,q) for t,q in new_packets if str(p) in now.witnesses[t,q]]
            donors[profile] = coordinates
            if any(t in new_units for t,q in coordinates):
                _, check = arm(temp/(key+".wav"),temp/(key+"-"+profile+"-again"),dream,profile,it)
                assert check == out["arms"][key]["profiles"][profile]
                out["arms"][key]["profiles"][profile]["repeat_matches"]=True
        assert set(new_packets)=={(t,q) for values in donors.values() for t,q in values}
        out["arms"][key].update(new_packets_by_profile=donors,new_units=new_units)
    return out


if __name__ == "__main__":
    with TemporaryDirectory(prefix="6140-pilot-",dir=os.environ.get("TMPDIR")) as scratch:
        save(HERE/"pilot-native.json",run(Path(scratch)))
