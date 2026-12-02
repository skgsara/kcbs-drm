"""Validate direct broadcast TCX observations against the historical Nov 27 programme trace."""
import argparse
from collections import Counter
import csv
import gzip
import json
from pathlib import Path
import re
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
NOV = ROOT / "examples/nov27"
sys.path.insert(0, str(NOV / "validation"))
from score_iq_projection import differences, read_programme, read_projection

sys.path.insert(0, str(HERE.parent))
from verify import build_trace, sha
from evs_direct_tcx import tcx_envelope_fields


def require(condition, description):
    if not condition:
        raise ValueError(description)


def trace_reference(work, compressed, trace_binary, expected):
    stream = work / "programme.192"
    stream.write_bytes(gzip.decompress(compressed.read_bytes()))
    require(sha(stream) == expected["g192_sha256"], "historical G.192 hash mismatch")
    if trace_binary is None:
        trace_binary = build_trace(ROOT / "work/ref/evs/src/c-code", work)
    stock_binary = ROOT / "work/evs_gcc_independent/EVS_dec"
    for label, binary in (("stock", stock_binary), ("trace", trace_binary)):
        pcm = work / (label + ".s16le")
        with (work / (label + ".log")).open("wb") as log:
            subprocess.run([binary, "-q", "-no_delay_cmp", "16", stream, pcm], check=True, stdout=log, stderr=log)
        require(sha(pcm) == expected["pcm_sha256"], f"{label}: 16 kHz historical PCM hash mismatch")
    log = (work / "trace.log").read_text(errors="replace")
    events = re.findall(r"TCXHDR (\d+) (\d+) (\d+) (\d+) (\d+) (\d+)", log)
    trace = {int(i): tuple(map(int, (pos, gain, noise, active))) for i,pos,gain,noise,allowed,active in events
             if allowed == "1" and pos in ("41", "42")}
    require(len(trace) == len(events), "invalid or duplicate TCX trace event")
    return trace, dict(g192_sha256=sha(stream), decoded_pcm_sha256=expected["pcm_sha256"],
                       stock_decoder_sha256=sha(stock_binary), trace_decoder_sha256=sha(trace_binary))


def comparisons(fields, parsed):
    pos, gain, noise, active = parsed
    result = {}
    for name, actual in (("gain_index", gain), ("noise_index", noise)):
        if name + "_low" in fields:
            lo, hi = fields[name + "_low"], fields[name + "_high"]
            result[name + "_in_bounds"] = lo <= actual <= hi
            result[name + "_equals_endpoint"] = actual in (lo, hi)
        if name + "_known_mask" in fields:
            result[name + "_masked_match"] = (actual & fields[name + "_known_mask"]) == fields[name + "_known_value"]
        if name in fields:
            result[name + "_exact"] = actual == fields[name]
    if "noise_filling_factor" in fields:
        result["noise_factor_exact"] = noise * .75 / 8 == fields["noise_filling_factor"]
    if "ltp_enabled" in fields:
        result["ltp_enable_exact"] = fields["ltp_enabled"] == active
    return result


def score_projection(values, known, reference_words, supplied, trace, rows):
    overlap = known.any(axis=1)
    tcx = known[:, 0] & (values[:, 0] >= 0xfc)
    scoring = tcx & supplied
    indices = np.flatnonzero(scoring)
    counts, failures, provenance, mode, layouts, switches = [Counter() for _ in range(6)]
    previous = Counter()
    with_erasure = np.cumsum(~supplied)
    first_flag = None
    for frame in indices:
        require(int(frame) in trace, f"published TCX word has no stock trace at frame {frame}")
        require(values[frame, 0] == reference_words[frame, 0], "mode mismatch")
        observation = tcx_envelope_fields(values[frame], known[frame])
        checks = comparisons(observation, trace[frame])
        for name, passed in checks.items():
            counts[name] += 1
            failures[name] += int(not passed)
        provenance[rows[frame]["source"]] += 1
        mode[f"{values[frame, 0]:02x}"] += 1
        layouts[str(trace[frame][0])] += 1
        if "ltp_enabled" in observation:
            switches[str(observation["ltp_enabled"])] += 1
            if first_flag is None:
                first_flag = int(frame)
        if frame > 0 and not supplied[frame-1]:
            previous["immediately_preceded_by_erasure"] += 1
        if frame > 0 and with_erasure[frame-1]:
            previous["any_earlier_erasure"] += 1
    return dict(received_slots=int(overlap.sum()), supplied_in_overlap=int((overlap & supplied).sum()),
                erasures_in_overlap=int((overlap & ~supplied).sum()), observed_tcx_slots=int(tcx.sum()),
                observed_tcx_without_reference_word=int((tcx & ~supplied).sum()), comparable_tcx=len(indices),
                modes=dict(mode), by_reference_source=dict(provenance), gain_start_bit=dict(layouts),
                reference_history=dict(previous), compared=dict(counts), mismatches=dict(failures),
                exact_ltp_value_counts=dict(switches)), first_flag


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--trace-decoder", type=Path, help="existing decoder from the adjacent authored control")
    args = p.parse_args()
    args.work.mkdir(parents=True, exist_ok=True)
    provenance_path = NOV / "validation/iq-projection-score.json"
    pin = json.loads(provenance_path.read_bytes())
    ledger, compressed = NOV / "frames.csv", NOV / "programme.192.gz"
    require(sha(ledger) == pin["ledger"]["sha256"] and sha(compressed) == pin["stream"]["sha256"],
            "released stream or frame ledger differs from prior IQ comparison")
    expected = json.loads((NOV / "replay.json").read_bytes())["streams"]["programme"]
    positions, reference_words, supplied = read_programme(ledger, compressed)
    with ledger.open(newline="") as f:
        rows = list(csv.DictReader(f))
    require(len(rows) == len(positions) == pin["ledger_slots"], "frame timeline length differs")
    trace, decoder = trace_reference(args.work, compressed, args.trace_decoder, expected)
    require(set(trace) == set(np.flatnonzero(supplied & (reference_words[:, 0] >= 0xfc))),
            "logged TCX events and supplied reference TCX words differ")
    projections, hashes, output = {}, {}, {}
    for khz in ("3205", "6140"):
        receiver = pin["receivers"][khz]
        path = ROOT / receiver["input"]["file"]
        require(receiver["service_id"] == "A00002" and sha(path) == receiver["input"]["sha256"],
                f"{khz}: mismatching projection identity")
        values, known, outside = read_projection(path, positions)
        require(outside == 0 and differences(values, reference_words, known & supplied[:, None]) == 0,
                f"{khz}: IQ/ledger alignment check failed")
        projections[khz] = values, known
        hashes[khz] = sha(path)
        output[khz], _ = score_projection(values, known, reference_words, supplied, trace, rows)
        require(output[khz]["supplied_in_overlap"] == receiver["published_supplied_slots_in_overlap"],
                f"{khz}: supplied overlap count differs")
    (a, ak), (b, bk) = projections.values()
    common = ak & bk
    require(int(common.sum())*8 == pin["cross_receiver_shared_bits"] and not differences(a, b, common),
            "cross-frequency projection shared bits differ")
    union, uk = np.where(ak, a, b), ak | bk
    output["union"], idx = score_projection(union, uk, reference_words, supplied, trace, rows)
    require(output["union"]["supplied_in_overlap"] == pin["union_in_ledger"]["published_supplied_slots_in_overlap"],
            "unexpected union overlap")
    require(all(not any(s["mismatches"].values()) for s in output.values()), "uncorrupted field disagrees")
    require(idx is not None and uk[idx, 6], "missing negative-control LTP flag")
    # Flip both direct overlap-dependent LTP bit positions in a scratch copy.
    # The derived LTP flag must remain determinate and disagree with the trace.
    original = tcx_envelope_fields(union[idx], uk[idx])
    changed = union[idx].copy()
    changed[6] ^= 0x18
    damaged = tcx_envelope_fields(changed, uk[idx])
    incorrect = [k for k, passed in comparisons(damaged, trace[idx]).items() if not passed]
    require("ltp_enable_exact" in incorrect, "corrupted direct bits went undetected")
    negative = dict(frame_0_based=idx,
                    coordinate={k:int(rows[idx][k]) for k in ("counter", "phase", "cycle", "position")},
                    word_octet_0_based=6, exclusive_or_mask_hex="18", stock_ltp_flag=trace[idx][3],
                    unmodified_flag=original["ltp_enabled"], modified_flag=damaged["ltp_enabled"],
                    failed_comparisons=incorrect)
    result = dict(capture=pin["capture"], service_id="A00002", ledger_sha256=sha(ledger),
                  compressed_sha256=sha(compressed), projections_sha256=hashes,
                  prior_comparison_sha256=sha(provenance_path), receiver_code_sha256=sha(ROOT / "scripts/evs_direct_tcx.py"),
                  scorer_sha256=sha(Path(__file__)), trace_builder_sha256=sha(HERE.parent/"verify.py"),
                  decoder=decoder, all_ledger_slots=len(rows), all_supplied_words=int(supplied.sum()),
                  all_historical_erasures=int((~supplied).sum()), all_reference_tcx_events=len(trace),
                  cross_frequency_common_direct_bits=int(common.sum()) * 8, comparisons=output, negative_control=negative)
    with (args.work / "result.json").open("x") as f:
        json.dump(result, f, indent=2)
        f.write("\n")


if __name__ == "__main__":
    main()
