"""Measure the three DRM frequency pilots and compare CRC-witnessed receiver coordinates."""
import argparse
from hashlib import file_digest
import json
from pathlib import Path
import sys

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE.parents[1] / "reacquisition"))
from check import checked_crc, checked_snapshot

PILOTS = np.array([750., 2250., 3000.])


def digest(path):
    with path.open("rb") as handle:
        return file_digest(handle, "sha256").hexdigest()


def pilots(path, rotate_hz):
    x, rate = sf.read(path)
    if rate != 48000 or x.shape[1] != 2:
        raise ValueError("unexpected conversion")
    n = 2 * rate
    t = np.arange(n) / rate
    window = np.hanning(n) * np.exp(2j * np.pi * rotate_hz * t)
    df, nfft = .25, 4 * rate
    offsets, levels = [], []
    for a in range(0, len(x) - n + 1, n):
        chunk = x[a:a+n]
        p = np.abs(np.fft.fft((chunk[:, 0] + 1j * chunk[:, 1]) * window, nfft))**2
        off, snr = [], []
        for f in PILOTS:
            target = round((f - 13 + rotate_hz) / df)
            i = int(np.argmax(p[target-8:target+9])) + target - 8
            h = np.log(np.maximum(np.finfo(float).tiny, p[i-1:i+2]))
            if h[0] <= h[1] >= h[2]:
                frac = .5 * (h[0] - h[2]) / (h[0] - 2*h[1] + h[2])
            else:
                frac = 0.
            off.append(float((i + frac) * df - f))
            local = np.r_[p[target-200:target-20], p[target+21:target+201]]
            snr.append(float(10*np.log10(p[i] / np.median(local))))
        offsets.append(off)
        levels.append(snr)
    off = np.asarray(offsets)
    common = np.median(off, axis=1)
    centered = PILOTS - PILOTS.mean()
    ppm = 1e6 * (off @ centered) / (centered @ centered)
    return dict(windows=len(off), input_samples=len(x), rotation_hz=rotate_hz,
                median_pilot_offsets_hz=np.median(off, axis=0).tolist(),
                median_peak_to_local_median_db=np.median(levels, axis=0).tolist(),
                median_common_offset_hz=float(np.median(common)),
                common_offset_mad_hz=float(np.median(np.abs(common-np.median(common)))),
                half_median_common_offsets_hz=[float(np.median(chunk)) for chunk in np.array_split(common, 2)],
                median_slope_ppm=float(np.median(ppm)), slope_mad_ppm=float(np.median(np.abs(ppm-np.median(ppm)))),
                half_median_slope_ppm=[float(np.median(chunk)) for chunk in np.array_split(ppm, 2)])


def compare(old, new):
    result = {}
    for name in ("packets", "units", "groups"):
        a, b = getattr(old, name), getattr(new, name)
        common = a.keys() & b.keys()
        conflicts = len([k for k in common if a[k] != b[k]])
        if conflicts:
            raise ValueError("Conflicting accepted coordinates")
        result[name] = dict(baseline=len(a), corrected_alone=len(b), shared=len(common),
                            gained=len(b.keys()-a.keys()), absent_in_corrected=len(a.keys()-b.keys()),
                            coordinate_union=len(a.keys()|b.keys()), conflicts=conflicts)
    packets = old.packets | new.packets
    ticks = sorted({tick for tick, _ in packets})
    units = {tick: b"".join(packets[tick, q] for q in range(4))
             for tick in ticks if all((tick, q) in packets for q in range(4))}
    if not all(checked_crc(payload) for payload in units.values()):
        raise ValueError("Cross-pass data-unit CRC failed")
    groups = {tick // 3 for tick in units if tick % 3 == 0 and tick + 1 in units and tick + 2 in units}
    result["reassembled_union"] = dict(packets=len(packets), units=len(units), groups=len(groups),
                                       newly_completed_across_snapshots=len(units.keys() - (old.units.keys() | new.units.keys())),
                                       newly_completed_groups_across_snapshots=len(groups - (old.groups.keys() | new.groups.keys())))
    return result


def run(corrected_root):
    work = ROOT / "work/dec02-spectrum/short-reacquisition"
    result = {}
    for name in ("170052","170940"):
        prior = work / "first" / name
        corrected = corrected_root / name
        data = json.loads((corrected/"report.json").read_bytes())
        if data["channel_offset_hz"] != -13 or set(s["service_id"] for s in data["services"]) != {"A00002"}:
            raise ValueError("Incorrect native offset or station identity")
        cache = {}
        a = checked_snapshot(prior / "base/transport", cache)
        b = checked_snapshot(corrected / "diversity/transport", cache)
        c = checked_snapshot(prior / "combined/transport", cache)
        conversion = prior / "centered-48k.wav"
        result[name] = dict(iq_sha256=digest(Path(data["source"])), centered_sha256=digest(conversion),
                            corrected_report_sha256=digest(corrected/"report.json"),
                            pilots_raw=pilots(conversion, 0.), pilots_matched_translation=pilots(conversion, 13.),
                            versus_nominal=compare(a,b), versus_restart_union=compare(c,b))
    return dict(protocol_sha256=digest(HERE/"protocol.md"), results=result)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("--corrected-root", type=Path,
                   default=ROOT / "work/dec02-spectrum/short-reacquisition/compensation")
    args = p.parse_args()
    result = run(args.corrected_root)
    with args.out.open("x") as out:
        out.write(json.dumps(result, indent=2)+"\n")
