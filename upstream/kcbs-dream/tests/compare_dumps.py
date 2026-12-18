# SPDX-License-Identifier: GPL-2.0-or-later
"""Compare offline Dream demodulation of 2026-03-16 I/Q WAVs against unmodified dumps."""

import hashlib
import json
import os
import struct
import subprocess
import sys
import zlib


def run_cmd(args, stdin_path=None, stdout_path=None, timeout=180.0):
    fin = open(stdin_path, "rb") if stdin_path else None
    fout = open(stdout_path, "wb") if stdout_path else subprocess.PIPE
    try:
        res = subprocess.run(
            args,
            stdin=fin,
            stdout=fout,
            stderr=subprocess.PIPE,
            timeout=timeout,
        )
    finally:
        if fin:
            fin.close()
        if fout and fout is not subprocess.PIPE:
            fout.close()
    return res


def read_last_json_line(path):
    last = None
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            s = line.strip()
            if s:
                last = json.loads(s)
    if last is None:
        raise AssertionError(f"empty jsonl: {path}")
    return last


def read_all_json_lines(path):
    out = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            s = line.strip()
            if s:
                out.append(json.loads(s))
    return out


def parse_kcbx(path):
    with open(path, "rb") as f:
        raw = f.read()
    off = 0
    counts = {}
    groups = []
    services = []
    ends = []
    while off + 32 <= len(raw):
        magic = raw[off:off + 4]
        if magic != b"KCBX":
            raise AssertionError(f"{path}: bad KCBX magic {magic!r} at {off}")
        kind = raw[off + 5]
        hdr_bytes, pay_bytes = struct.unpack("<HI", raw[off + 6:off + 12])
        frame = bytearray(raw[off:off + hdr_bytes + pay_bytes])
        got_crc = struct.unpack("<I", frame[28:32])[0]
        frame[28:32] = b"\x00\x00\x00\x00"
        if (zlib.crc32(frame) & 0xffffffff) != got_crc:
            raise AssertionError(f"{path}: bad KCBX CRC at {off}")
        counts[kind] = counts.get(kind, 0) + 1
        pay = raw[off + hdr_bytes:off + hdr_bytes + pay_bytes]
        if kind == 3:  # SERVICE
            if len(pay) < 22:
                raise AssertionError(f"{path}: truncated KCBX SERVICE payload ({len(pay)} bytes)")
            sid, short_id, pkt_mode, dui, pkt_id, app_domain, _res, pkt_len, sla, slb, app_len = struct.unpack(
                "<IBBBBBBHIIH", pay[:22]
            )
            if len(pay) < 22 + app_len:
                raise AssertionError(f"{path}: truncated KCBX SERVICE app_data ({len(pay)} < {22 + app_len})")
            app_data = pay[22:22 + app_len]
            lbl = pay[22 + app_len:].decode("utf-8", errors="replace")
            services.append({
                "service_id": f"{sid:06X}",
                "kcbs2": (pkt_mode == 1 and dui == 1 and pkt_id == 0 and app_domain == 1 and pkt_len == 179
                          and (sla + slb) == 728 and app_len >= 2 and app_data[:2] == b"\x00\x00"),
                "label": lbl,
            })
        elif kind == 5:  # END
            ends.append(pay[0] if pay else None)
        elif kind == 6:  # GROUP
            counter, gflags = struct.unpack("<II", pay[:8])
            groups.append({"counter": counter, "group_flags": gflags, "complete": bool(gflags & 1)})
        off += hdr_bytes + pay_bytes
    if off != len(raw):
        raise AssertionError(f"{path}: trailing bytes {len(raw) - off}")
    return {"counts": counts, "services": services, "ends": ends, "groups": groups}


def replay_dump(kcbsd_bin, dump_paths, out_dir, tag):
    res_path = os.path.join(out_dir, f"replay_{tag}.result.json")
    st_path = os.path.join(out_dir, f"replay_{tag}.status.jsonl")
    g192_path = os.path.join(out_dir, f"replay_{tag}.g192")
    args = [kcbsd_bin]
    for p in dump_paths:
        args.extend(["--dump", p])
    args.extend(["--result", res_path, "--status-file", st_path, "--g192", g192_path, "--overwrite"])
    res = run_cmd(args)
    if res.returncode != 0:
        raise AssertionError(f"kcbsd replay failed ({tag}): {res.stderr.decode('utf-8', 'replace')}")
    with open(res_path, "r", encoding="utf-8") as f:
        result = json.load(f)
    status = read_last_json_line(st_path)
    return {"result": result, "status": status, "g192": g192_path}


def summarize_replay(r):
    rep = r["result"]["report"]
    kc = r["status"]["kcbs"]
    cnt = kc["counters"]
    units = {(u["counter"], u["phase"]): u["du_sha256"] for u in r["result"]["units"]}
    rows = {(row["counter"], row["phase"]): (row["ok"], row["bodies_sha256"]) for row in r["result"]["packet_rows"]}
    unit_counters = sorted({c for c, _ in units})
    row_counters = sorted({c for c, _ in rows})
    # Identify complete counters directly from row masks (phases 0,1,2 all present as units -> ok==15)
    complete_counters = sorted(
        c for c in unit_counters
        if all((c, ph) in units for ph in (0, 1, 2))
    )
    return {
        "records_read": rep["records_read"],
        "records_assigned": rep["records_assigned"],
        "packets_good": cnt["packets_good"],
        "packets_bad": cnt["packets_bad"],
        "bad_unit_crc": rep["rejected"]["bad_unit_crc"],
        "unexpected_header": rep["rejected"]["unexpected_header"],
        "units_count": rep["units"],
        "packet_rows_count": rep["packet_rows"],
        "complete_groups": rep["complete_groups"],
        "baseline_groups": rep["baseline_groups"],
        "extra_groups": rep["extra_groups"],
        "missing_baseline": rep["missing_baseline"],
        "conflicts": rep["conflicts"],
        "words": kc["words"],
        "digests": r["result"]["digests"],
        "units": units,
        "rows": rows,
        "row_counters": row_counters,
        "complete_counters": complete_counters,
    }


def compare_pair(name, orig_s, demod_s):
    o_c = orig_s["row_counters"]
    d_c = demod_s["row_counters"]
    c_lo = max(o_c[0], d_c[0]) if (o_c and d_c) else None
    c_hi = min(o_c[-1], d_c[-1]) if (o_c and d_c) else None

    o_unit_in_range = {k: v for k, v in orig_s["units"].items() if c_lo is not None and c_lo <= k[0] <= c_hi}
    d_unit_in_range = {k: v for k, v in demod_s["units"].items() if c_lo is not None and c_lo <= k[0] <= c_hi}

    common_unit_keys = set(o_unit_in_range) & set(d_unit_in_range)
    unit_sha_matches = sum(1 for k in common_unit_keys if o_unit_in_range[k] == d_unit_in_range[k])
    unit_sha_diffs = sorted(k for k in common_unit_keys if o_unit_in_range[k] != d_unit_in_range[k])

    o_rows_in_range = {k: v for k, v in orig_s["rows"].items() if c_lo is not None and c_lo <= k[0] <= c_hi}
    d_rows_in_range = {k: v for k, v in demod_s["rows"].items() if c_lo is not None and c_lo <= k[0] <= c_hi}
    common_row_keys = set(o_rows_in_range) & set(d_rows_in_range)
    body_matches = 0
    body_mismatches = 0
    orig_only_bodies = 0
    demod_only_bodies = 0
    for k in common_row_keys:
        _, ob = o_rows_in_range[k]
        _, db = d_rows_in_range[k]
        for i in range(4):
            if ob[i] is not None and db[i] is not None:
                if ob[i] == db[i]:
                    body_matches += 1
                else:
                    body_mismatches += 1
            elif ob[i] is not None:
                orig_only_bodies += 1
            elif db[i] is not None:
                demod_only_bodies += 1

    o_comp_in_range = {c for c in orig_s["complete_counters"] if c_lo is not None and c_lo <= c <= c_hi}
    d_comp_in_range = {c for c in demod_s["complete_counters"] if c_lo is not None and c_lo <= c <= c_hi}

    acq_offset_counters = (d_c[0] - o_c[0]) if (o_c and d_c) else None
    tail_diff_counters = (o_c[-1] - d_c[-1]) if (o_c and d_c) else None

    return {
        "name": name,
        "orig": {k: orig_s[k] for k in (
            "records_read", "records_assigned", "packets_good", "packets_bad",
            "bad_unit_crc", "unexpected_header", "units_count", "packet_rows_count",
            "complete_groups", "baseline_groups", "extra_groups", "words",
        )} | {"counter_min": o_c[0] if o_c else None, "counter_max": o_c[-1] if o_c else None},
        "demod": {k: demod_s[k] for k in (
            "records_read", "records_assigned", "packets_good", "packets_bad",
            "bad_unit_crc", "unexpected_header", "units_count", "packet_rows_count",
            "complete_groups", "baseline_groups", "extra_groups", "words",
        )} | {"counter_min": d_c[0] if d_c else None, "counter_max": d_c[-1] if d_c else None},
        "common_range": [c_lo, c_hi],
        "acquisition_offset_counters": acq_offset_counters,
        "tail_end_offset_counters": tail_diff_counters,
        "units_in_range_orig": len(o_unit_in_range),
        "units_in_range_demod": len(d_unit_in_range),
        "units_common": len(common_unit_keys),
        "units_sha_matches": unit_sha_matches,
        "units_sha_mismatches": unit_sha_diffs,
        "units_orig_only_in_range": sorted(set(o_unit_in_range) - set(d_unit_in_range)),
        "units_demod_only_in_range": sorted(set(d_unit_in_range) - set(o_unit_in_range)),
        "complete_in_range_orig": len(o_comp_in_range),
        "complete_in_range_demod": len(d_comp_in_range),
        "complete_both_in_range": len(o_comp_in_range & d_comp_in_range),
        "complete_orig_only_in_range": sorted(o_comp_in_range - d_comp_in_range),
        "complete_demod_only_in_range": sorted(d_comp_in_range - o_comp_in_range),
        "body_matches_common_rows": body_matches,
        "body_mismatches_common_rows": body_mismatches,
        "body_orig_only_common_rows": orig_only_bodies,
        "body_demod_only_common_rows": demod_only_bodies,
    }


def run_live_receiver(recv_bin, raw_iq_path, out_dir, tag):
    st_path = os.path.join(out_dir, f"live_{tag}.status.jsonl")
    kcbx_path = os.path.join(out_dir, f"live_{tag}.kcbx")
    g192_path = os.path.join(out_dir, f"live_{tag}.g192")
    mime_path = os.path.join(out_dir, f"live_{tag}.mime")
    sil_path = os.path.join(out_dir, f"live_{tag}.silence.raw")
    args = [
        recv_bin, "-c", "6", "--sigsrate", "48000", "--audsrate", "48000", "-I", "-", "-O", "-",
        "--status-file", st_path, "--kcbx-out", kcbx_path, "--g192", g192_path, "--mime", mime_path,
        "--overwrite",
    ]
    res = run_cmd(args, stdin_path=raw_iq_path, stdout_path=sil_path, timeout=240.0)
    if res.returncode != 0:
        raise AssertionError(f"kcbs-receiver failed ({tag}): {res.stderr.decode('utf-8', 'replace')}")
    in_size = os.path.getsize(raw_iq_path)
    out_size = os.path.getsize(sil_path)
    if out_size != (in_size // 4) * 4:
        raise AssertionError(f"live {tag}: expected {in_size} silent bytes, got {out_size}")
    # Verify silent output bytes are all zero in streaming chunks
    h = hashlib.sha256()
    with open(sil_path, "rb") as f:
        while True:
            b = f.read(65536)
            if not b:
                break
            if b != b"\x00" * len(b):
                raise AssertionError(f"live {tag}: non-zero stdout audio byte")
            h.update(b)
    os.remove(sil_path)

    st_lines = read_all_json_lines(st_path)
    last_st = st_lines[-1]
    kcbx_info = parse_kcbx(kcbx_path)
    # Count distinct complete GROUP counters from KCBX stream (live horizon finality)
    complete_group_counters = sorted({g["counter"] for g in kcbx_info["groups"] if g["complete"]})
    all_group_counters = [g["counter"] for g in kcbx_info["groups"]]
    return {
        "stderr": res.stderr.decode("utf-8", "replace").strip(),
        "status_lines": len(st_lines),
        "final_service": last_st["kcbs"]["service"],
        "final_counters": last_st["kcbs"]["counters"],
        "final_words": last_st["kcbs"]["words"],
        "final_sources": last_st["kcbs"]["sources"],
        "final_mode": last_st.get("mode"),
        "final_coding": last_st.get("coding"),
        "final_service_list": last_st.get("service_list"),
        "kcbx_record_counts": kcbx_info["counts"],
        "kcbx_services": kcbx_info["services"],
        "kcbx_ends": kcbx_info["ends"],
        "kcbx_groups_total": len(all_group_counters),
        "kcbx_complete_groups_unique": len(complete_group_counters),
        "kcbx_counter_range": [min(all_group_counters), max(all_group_counters)] if all_group_counters else None,
        "silence_bytes": out_size,
        "silence_sha256": h.hexdigest(),
    }


def main():
    if len(sys.argv) != 4:
        print(f"Usage: {sys.argv[0]} <build_dir> <repo_root> <work_dir>", file=sys.stderr)
        return 2
    build_dir, repo_root, work_dir = sys.argv[1], sys.argv[2], sys.argv[3]
    kcbsd_bin = os.path.join(build_dir, "kcbsd")
    recv_bin = os.path.join(build_dir, "kcbs-receiver")
    dump_msc_bin = os.path.join(work_dir, "dump_msc")

    cases = [
        {
            "tag": "194943",
            "iq": os.path.join(work_dir, "iq_194943.raw"),
            "dumps": [os.path.join(repo_root, "dumps", "hl5ntr.ddns.net_2026-03-16T19_49_43Z_3205.000__c000.msc.bin")],
        },
        {
            "tag": "195114",
            "iq": os.path.join(work_dir, "iq_195114.raw"),
            "dumps": [os.path.join(repo_root, "dumps", "hl5ntr.ddns.net_2026-03-16T19_51_14Z_3205.000__c000.msc.bin")],
        },
        {
            "tag": "195342",
            "iq": os.path.join(work_dir, "iq_195342.raw"),
            "dumps": [
                os.path.join(repo_root, "dumps", f"hl5ntr.ddns.net_2026-03-16T19_53_42Z_3205.000__c{idx:03d}.msc.bin")
                for idx in range(4)
            ],
        },
    ]

    summary = {}
    for c in cases:
        tag = c["tag"]
        demod_msc = os.path.join(work_dir, f"demod_{tag}.msc.bin")
        demod_log = os.path.join(work_dir, f"demod_{tag}.log.jsonl")

        dres = run_cmd([dump_msc_bin, c["iq"], demod_msc, demod_log], timeout=240.0)
        if dres.returncode != 0:
            raise AssertionError(f"dump_msc failed ({tag}): {dres.stderr.decode('utf-8', 'replace')}")
        demod_log_events = read_all_json_lines(demod_log)
        demod_replay = summarize_replay(replay_dump(kcbsd_bin, [demod_msc], work_dir, f"demod_{tag}"))

        comparisons = []
        if len(c["dumps"]) == 1:
            orig_replay = summarize_replay(replay_dump(kcbsd_bin, c["dumps"], work_dir, f"orig_{tag}"))
            comparisons.append(compare_pair(os.path.basename(c["dumps"][0]), orig_replay, demod_replay))
        else:
            for idx, dp in enumerate(c["dumps"]):
                orig_one = summarize_replay(replay_dump(kcbsd_bin, [dp], work_dir, f"orig_{tag}_c{idx:03d}"))
                comparisons.append(compare_pair(os.path.basename(dp), orig_one, demod_replay))
            orig_pooled = summarize_replay(replay_dump(kcbsd_bin, c["dumps"], work_dir, f"orig_{tag}_pooled"))
            comparisons.append(compare_pair(f"{tag}_pooled_c000_c003", orig_pooled, demod_replay))

        live = run_live_receiver(recv_bin, c["iq"], work_dir, tag)
        summary[tag] = {
            "dump_msc_stderr": dres.stderr.decode("utf-8", "replace").strip(),
            "demod_log_msc_events": sum(1 for e in demod_log_events if e["event"] == "msc"),
            "demod_log_sync_losses": sum(1 for e in demod_log_events if e["event"] == "sync_loss"),
            "demod_log_service_events": [e for e in demod_log_events if e["event"] == "service"],
            "demod_at_flush": {
                k: demod_replay[k] for k in (
                    "records_read", "records_assigned", "packets_good", "packets_bad",
                    "bad_unit_crc", "unexpected_header", "units_count", "packet_rows_count",
                    "complete_groups", "baseline_groups", "extra_groups", "words",
                )
            },
            "comparisons_vs_orig_at_flush": comparisons,
            "live_kcbs_receiver_horizon": live,
        }

    out_json = os.path.join(work_dir, "compare_summary.json")
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
