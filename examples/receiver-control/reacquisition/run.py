"""Repeat native Dream acquisition over prespecified overlapping windows of one IQ."""
import argparse
from contextlib import redirect_stdout
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from direct_kcbs_text import kcbs_identity, scan_assembled_text
from evs_voiced_pitch_bounds import export_voiced_pitch
from extract_iq_channel import extract
from inspect_drm_signalling import inspect_file
from project_evs_group import save_packet_projection
from received_acoustic_fields import export_acoustic_fields
from received_innovation import export_innovation
from salvage_msc_packets import salvage

PINS = {
    "3205": ("39d8c862b82af3797531f4df53c374c220f89e6d95e8c1746000c445633959f0",
             "20c95c2ca9e58f127f6e7fa88dc38bafa9e06b16272ba2e9a7ed7a088f392b45",
             "0263e26df08493229d23d5febb8fa51272519a79709e261286572161dc716679",
             "e527c6f551f54b5fb2fb78c78eefbf37b1a192993f4797ae1077dea93c6d3fa0"),
    "6140": ("b89fe1a2e518064c59fbd8fa4c97a8f297337ab8ac49044879d7d6d3c7c6718b",
             "8ead27963d804f36cc3acfdaeba05e66daca7f94f83c3003e1794dd7f7cd6ea6",
             "eb48bc4aeb9130eec7a70eb295d386e7f7f31f661e80fdf760e0db501c866077",
             "b3dede7037ba6e5d72a596bd5c3f591af2e499552f52397d2d2bf1cdbef5d034"),
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n")


def run_window(iq, output, dream, profile, iterations, start_seconds=0, whole=False):
    traces = output / "signalling.bits"
    env = dict(os.environ, KCBS_DREAM=str(dream), KCBS_SIGNALLING_BITS=str(traces))
    args = ["--whole-file"] if whole else ["--start", str(start_seconds), "--seconds", "64"]
    cmd = [sys.executable, "-B", ROOT / "scripts/demod_iq_window.py", iq, output, *args,
           "--reception-profile", profile, "--mlc-iterations", str(iterations)]
    with (output.parent / (output.name + ".log")).open("wb") as log:
        subprocess.run(cmd, env=env, check=True, stdout=log, stderr=subprocess.STDOUT)
    manifest = json.loads((output / "manifest.json").read_bytes())
    frames, rate = sf.info(iq).frames, sf.info(iq).samplerate
    start = start_seconds*rate
    count = frames if whole else min(64*rate, frames-start)
    if (manifest["returncode"] != 0 or manifest["start_sample"] != start
            or manifest["sample_count"] != count or manifest["source_frames"] != frames
            or manifest["dream_input_frames_48k"] != (count*48000+rate-1)//rate
            or b"Reached end of input in offline mode." not in (output/"dream.log").read_bytes()):
        raise ValueError(f"incomplete receiver pass: {output}")
    msc = output / "msc.bin"
    sig = inspect_file(traces) if traces.is_file() else {}
    services = sig.get("fac_services", [])
    return dict(profile=profile, mlc_iterations=iterations, start_seconds=start_seconds,
                centered_samples=[start, start+count], msc_sha256=digest(msc) if msc.exists() else None,
                signalling_sha256=digest(traces) if traces.exists() else None, services=services,
                identity_accepted=kcbs_identity(services), received_msc_bytes=msc.stat().st_size if msc.exists() else 0)


def collect(dumps, target):
    target.mkdir()
    transport = target / "transport"
    with (target / "transport.log").open("w") as log, redirect_stdout(log):
        salvage(list(dumps), transport, transport_only=True, save_packets=True)
    proj = transport / "direct-slots.npz"
    direct = save_packet_projection(transport / "packets.npz", proj)
    acoustic = export_acoustic_fields(proj, transport / "acoustic-fields.csv")
    pulse = export_innovation(proj, transport / "direct-innovation.npz")
    pitch = export_voiced_pitch(proj, transport / "voiced-pitch-bounds.npz")
    text = scan_assembled_text(transport, dumps)
    with np.load(transport / "packets.npz", allow_pickle=False) as z:
        packets = int(z["packet_ok"].sum())
    r = json.loads((transport / "report.json").read_bytes())
    if r["text_candidates_evaluated"] or r["candidate_key_groups"] or r["verified_text_key_groups"]:
        raise ValueError("unexpected nontransport path")
    return dict(packets=packets, crc_good_data_units=r["crc_good_data_units"],
                complete_groups=r["salvaged_complete_groups"], conflicting_units=r["conflicting_data_units"],
                crc_failed_units=r["reassembly_crc_failures"], direct_bits=direct["confirmed_direct_bits"],
                slots_with_direct_bits=direct["slots_with_direct_bits"], observed_modes=direct["observed_mode_octets"],
                acoustic_rows=acoustic["slots_with_fields"], acoustic_by_field=acoustic["by_field"],
                signed_tracks=pulse["known_tracks"], partial_signed_samples=pulse["partial_nonzero_samples"],
                voiced_bounded_subframes=pitch["bounded_subframes"], voiced_exact_changes=pitch["exact_changes"],
                literal_text_blocks_checked=text["blocks_checked"], literal_text_records=len(text["records"]),
                content_sha256={n:digest(transport/n) for n in ("packets.npz", "data_units.npz", "groups.npz",
                               "direct-slots.npz", "acoustic-fields.csv", "direct-innovation.npz", "voiced-pitch-bounds.npz")})


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("frequency", choices=tuple(PINS))
    p.add_argument("baseline", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--source", type=Path)
    p.add_argument("--dream", type=Path, default=ROOT/"work/dream-clear-control/dream")
    args = p.parse_args()
    run = args.output.resolve()
    run.mkdir(parents=True, exist_ok=False)
    baseline = args.baseline.resolve()
    report = json.loads((baseline / "report.json").read_bytes())
    source = (args.source or Path(report["source"])).resolve()
    dream = args.dream.resolve()
    expected = PINS[args.frequency]
    if digest(source) != expected[0] or digest(dream) != "3f24768b2a3075ad8cd4be6ada18dadaf695f69ffbb90b6fd38a175459471a82":
        raise ValueError("IQ or native executable hash differs")
    proto = HERE / "protocol.md"
    if digest(proto) != (HERE/"protocol.sha256").read_text().split()[0]:
        raise ValueError("registered schedule changed")
    source_info = sf.info(source)
    iq = source
    if source_info.samplerate != 12000:
        iq = run / "centered.wav"
        meta = extract(source, iq, 0)
        write(run / "channel.json", meta)
    baseline_dumps = {}
    for item, pin in zip(report["diversity"]["passes"], expected[1:], strict=True):
        d = baseline / item["directory"] / "rf"
        signals = inspect_file(d / "signalling.bits")["fac_services"]
        if not kcbs_identity(signals) or signals != item["services"] or digest(d / "msc.bin") != pin:
            raise ValueError("baseline service or native bytes differ")
        baseline_dumps[d / "msc.bin"] = signals
    nominal = run_window(iq, run/"nominal", dream, "wiener", 1, whole=True)
    if (not nominal["identity_accepted"] or nominal["msc_sha256"] != expected[1]
            or nominal["signalling_sha256"] != digest(baseline/"rf/signalling.bits")):
        raise ValueError("no-restart control differs")
    out = dict(frequency_khz=int(args.frequency), iq_sha256=expected[0], dream_sha256=digest(dream),
               iq_name=source.name, source_sample_rate_hz=source_info.samplerate,
               source_samples=source_info.frames, baseline_msc_sha256=expected[1:], protocol_sha256=digest(proto),
               nominal_control=nominal, windows=[], assemblies={})
    out["assemblies"]["baseline"] = collect(baseline_dumps, run/"baseline")
    dumps = baseline_dumps.copy()
    for profile, iterations, stage in (("wiener", 1, "plus_wiener"), ("linear-time", 2, "combined")):
        start = 0
        while start*source_info.samplerate < source_info.frames:
            path = run/f"{profile}-{start:03d}"
            result = run_window(iq, path, dream, profile, iterations, start)
            end = min((start+64)*source_info.samplerate, source_info.frames)
            result["original_samples"] = [start*source_info.samplerate, end]
            if result["identity_accepted"] and result["received_msc_bytes"]:
                dumps[path/"msc.bin"] = result["services"]
            out["windows"].append(result)
            if end == source_info.frames:
                break
            start += 56
        out["assemblies"][stage] = collect(dumps, run/stage)
        print(args.frequency, stage, {k:out["assemblies"][stage][k] for k in
              ("packets", "crc_good_data_units", "complete_groups", "direct_bits", "literal_text_records")}, flush=True)
        write(run / "result.json", out)
    if digest(source) != expected[0]:
        raise ValueError("source changed during pass")


if __name__ == "__main__":
    main()
