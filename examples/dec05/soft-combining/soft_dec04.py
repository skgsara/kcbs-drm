#!/usr/bin/env python3
"""Soft combining across the two December-4 receivers: the measurement frozen in PLAN.md (development; decides nothing).

    work/venv311/bin/python examples/dec05/soft-combining/soft_dec04.py validate-nov28
    work/venv311/bin/python examples/dec05/soft-combining/soft_dec04.py sanity
    work/venv311/bin/python examples/dec05/soft-combining/soft_dec04.py run        # the four pairs, both runs
    work/venv311/bin/python examples/dec05/soft-combining/soft_dec04.py aggregate  # tables, bootstrap, kill statement
    work/venv311/bin/python examples/dec05/soft-combining/soft_dec04.py crosscheck # plain-set recomputation of the pooled counts
    work/venv311/bin/python examples/dec05/soft-combining/soft_dec04.py supplement-iterations  # not in PLAN.md
    work/venv311/bin/python examples/dec05/soft-combining/soft_dec04.py alignment-control      # whole-alignment negative control
    work/venv311/bin/python examples/dec05/soft-combining/soft_dec04.py a1-evidence            # evidence for A1 other than leave-one-out

The frozen pieces are composed, never edited: drm_diversity.read_site / map_blocks / soft_candidates / resolve_row,
drm_row_alignment.witnessed_pairs, drm_msc_cells.combine / decode and the repo's ordinary parser
salvage_msc_packets.salvage (it assigns the counter and phase of every unit). drm_diversity.compare() computes its
pair list internally, so `build_output` is the compare-like function that takes an explicit pair list.
Heavy outputs (combined MSC dumps, transports) go to work/soft-out/, small result files to results/.
"""
import argparse
from collections import Counter
import contextlib
import datetime as dt
import io
import json
import math
from pathlib import Path
import shutil
import struct
import sys

import numpy as np

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import drm_diversity as dd  # noqa: E402
import drm_msc_cells as mc  # noqa: E402
from drm_msc_cells import Block  # noqa: E402
import drm_row_alignment as ra  # noqa: E402
import salvage_msc_packets as sv  # noqa: E402
import tail_fill_audit as tf  # noqa: E402

C_REF, T_REF, GROUP_S = 44_000_000, 1795934381.232, 1.2   # counter clock, analyse_probe.py
WINDOW = (2.0, 5.0)           # PLAN.md: a group is both-covered if both recordings contain [T(c)+2.0, T(c)+5.0]
FRAME_S = 0.4                 # one native row = one 400 ms DRM frame
BLOCK_S = 60.0                # bootstrap cluster length
RESAMPLES, SEED = 2000, 20261205
KILL_RATIO = 0.10
PACKET_SLOTS = 4
# Upper bound per attempt: a wrong candidate can be accepted only through the packet slots it adds (at most four per
# row), each of which must pass its packet CRC16 and then the whole-DU CRC16: at most 2^-32 per slot.
FALSE_ACCEPT = PACKET_SLOTS * 2.0 ** -32
SHIFTS = {"block_minus1": (-1, 0), "block_plus1": (1, 0), "cell_minus1": (0, -1), "cell_plus1": (0, 1)}
LISTS = ("A0", "A01")         # A0 = published witnessed pairs; A01 = A0 plus the A1 interval fill

WORK = ROOT / "work"
IQ_RECEIPTS = WORK / "dec04-pack" / "iq-receipts"
OBSERVED = WORK / "soft"
FULL = WORK / "reflabel" / "keyed"
OUT = WORK / "soft-out"
RESULTS = HERE / "results"
DECODER = WORK / "fusion-decoder" / "decoder"
NOV28 = WORK / "obs-replay-nov28"
NOV28_FUSION = ROOT / "examples/nov28/same-6140-1232/diversity/fusion"
NOV28_ROWS = ROOT / "examples/nov28/same-6140-1232/diversity/alignment/row-pairs.json"

JL = ("jl1edu-6140-20261204T220059Z", "jl1edu-6140-20261204T222105Z")
EDO = ("edo-6140-20261204T214752Z", "edo-6140-20261204T220757Z", "edo-6140-20261204T222802Z")
PAIRS = {"p1": (JL[0], EDO[0]), "p2": (JL[0], EDO[1]), "p3": (JL[1], EDO[1]), "p4": (JL[1], EDO[2])}


# ---------------------------------------------------------------- counter clock and both-covered counters

def counter_time(c):
    """Start (epoch seconds) of group `c` on the counter clock."""
    return T_REF + (c - C_REF) * GROUP_S


def receipt_span(receipt):
    """(start, end) epoch seconds of a recording: receipt start + sample pairs / sample rate."""
    start = dt.datetime.fromisoformat(receipt["started_utc"]).timestamp()
    return start, start + receipt["sample_pairs"] / receipt["sample_rate_hz"]


def covered_counters(spans, window=WINDOW):
    """Counters whose [T(c)+window[0], T(c)+window[1]] lies inside every span (closed intervals)."""
    lo, hi = max(s for s, _ in spans), min(e for _, e in spans)
    if hi - lo < window[1] - window[0]:
        return []
    first = math.floor(C_REF + (lo - window[0] - T_REF) / GROUP_S) - 2
    last = math.ceil(C_REF + (hi - window[1] - T_REF) / GROUP_S) + 2
    return [c for c in range(first, last + 1)
            if all(s <= counter_time(c) + window[0] and counter_time(c) + window[1] <= e for s, e in spans)]


# ---------------------------------------------------------------- A1 alignment

def a1_pairs(a0):
    """Fill the rows strictly between consecutive A0 anchors at constant offset.

    Only when i2 - i1 == j2 - j1 (both receivers emitted one row per frame in between). A span that does not match
    is rejected; nothing is extrapolated before the first or after the last anchor. Returns (extra, stats).
    """
    anchors = sorted(a0)
    extra = []
    stats = Counter(anchors=len(anchors), intervals=max(len(anchors) - 1, 0), adjacent=0, filled=0, rejected=0,
                    rejected_gap_rows=0)
    for (i1, j1), (i2, j2) in zip(anchors, anchors[1:]):
        di, dj = i2 - i1, j2 - j1
        if di != dj:
            stats["rejected"] += 1
            stats["rejected_gap_rows"] += max(di - 1, 0)
        elif di <= 1:
            stats["adjacent"] += 1
        else:
            stats["filled"] += 1
            extra.extend((i1 + k, j1 + k) for k in range(1, di))
    stats["extra_rows"] = len(extra)
    return extra, dict(stats)


def leave_one_out(a0):
    """Remove each interior anchor, predict it from its two neighbours, count hits.

    A prediction exists only when the neighbours' spans match (i3 - i1 == j3 - j1); it is j1 + (i2 - i1).
    """
    anchors = sorted(a0)
    interior = max(len(anchors) - 2, 0)
    predictable = hits = 0
    for (i1, j1), (i2, j2), (i3, j3) in zip(anchors, anchors[1:], anchors[2:]):
        if i3 - i1 != j3 - j1:
            continue
        predictable += 1
        hits += int(j1 + (i2 - i1) == j2)
    return dict(interior=interior, predictable=predictable, hits=hits, misses=predictable - hits,
                unpredictable=interior - predictable, hit_rate=hits / predictable if predictable else None)


# ---------------------------------------------------------------- unit sets (counter, phase) -> 716 bytes

def load_units(path):
    z = np.load(path)
    return {(int(c), int(p)): bytes(d) for c, p, d in zip(z["counters"], z["phases"], z["du"])}


def restrict(units, covered):
    return {k: v for k, v in units.items() if k[0] in covered}


def union_units(*sets):
    """Union by (counter, phase); on a coordinate that carries different bytes the first set wins and it is listed."""
    result, conflicts = {}, []
    for units in sets:
        for key, du in units.items():
            if key not in result:
                result[key] = du
            elif result[key] != du:
                conflicts.append(key)
    return result, sorted(set(conflicts))


def complete_groups(units):
    counters = {c for c, _ in units}
    return {c for c in counters if all((c, p) in units for p in range(3))}


def gained(base, other):
    """Coordinates of `other` absent from `base`, and coordinates present in both with different bytes."""
    new = sorted(k for k in other if k not in base)
    conflict = sorted(k for k in other if k in base and base[k] != other[k])
    return new, conflict


def unmerged_conflicts(base, runs):
    """Coordinates where each run's own unit set carries other bytes than `base`, compared BEFORE any union.

    `union_units(base, run)` lets `base` win, so a conflict counted after it ("gained(base, merged)") is 0 by
    construction. Returns ({run: coordinates}, sorted union of those coordinates).
    """
    per_run = {name: gained(base, units)[1] for name, units in runs.items()}
    return per_run, sorted(set().union(*per_run.values()))


def block_id(counter):
    return int(math.floor(counter_time(counter) / BLOCK_S))


def block_sums(base, new_keys):
    """{60 s block: [units in base, units gained]} for a unit set and a list of gained coordinates."""
    sums = {}
    for c, _ in base:
        sums.setdefault(block_id(c), [0, 0])[0] += 1
    for c, _ in new_keys:
        sums.setdefault(block_id(c), [0, 0])[1] += 1
    return sums


def merge_block_sums(*parts):
    total = {}
    for part in parts:
        for b, (den, num) in part.items():
            slot = total.setdefault(b, [0, 0])
            slot[0] += den
            slot[1] += num
    return total


def ratio(num, den):
    return num / den if den else None


def bootstrap_ratio(sums, resamples=RESAMPLES, seed=SEED):
    """Cluster bootstrap over blocks: resample blocks with replacement, ratio of block sums, 95 % percentile interval."""
    arr = np.asarray([sums[b] for b in sorted(sums)], dtype=float).reshape(-1, 2)
    n = len(arr)
    if n == 0 or arr[:, 0].sum() == 0:
        return dict(point=None, lo=None, hi=None, blocks=n, resamples=resamples, seed=seed, usable=0)
    point = arr[:, 1].sum() / arr[:, 0].sum()
    idx = np.random.default_rng(seed).integers(0, n, size=(resamples, n))
    den, num = arr[idx, 0].sum(axis=1), arr[idx, 1].sum(axis=1)
    ok = den > 0
    values = num[ok] / den[ok]
    lo, hi = np.percentile(values, [2.5, 97.5])
    return dict(point=float(point), lo=float(lo), hi=float(hi), blocks=n, resamples=resamples, seed=seed,
                usable=int(ok.sum()))


def kill_statement(point, lo, hi, threshold=KILL_RATIO):
    if point is None:
        return "not measurable (no both-covered units in the baseline)"
    met = point < threshold
    text = (f"gain over the union {point * 100:+.2f}% (95% block-bootstrap interval {lo * 100:+.2f}% to {hi * 100:+.2f}%): "
            f"{'below' if met else 'at or above'} the pre-registered +{threshold * 100:.0f}%, so the kill condition is "
            f"{'MET (soft combining dropped as a coverage lever)' if met else 'NOT met (soft combining survives)'}")
    if met and hi >= threshold:
        text += "; the interval reaches the bar"
    if not met and lo < threshold:
        text += "; the interval reaches below the bar"
    return text


# ---------------------------------------------------------------- the compare-like driver on an explicit pair list

class Site:
    """One receiver's observer trace: native rows, soft blocks and the row -> block binding of map_blocks."""

    def __init__(self, path):
        self.path = Path(path)
        self.rows, self.blocks, self.meta = dd.read_site(self.path)
        self.bound = dd.map_blocks(self.rows, self.blocks)
        self.meta["uniquely_bound_blocks"] = len(self.bound)


def untested(left_row, right_row):
    """Reason a row pair is excluded from soft decoding by the frozen integrity barrier (else None)."""
    return (dd.integrity_barrier(left_row, ra.valid_packets(left_row))
            or dd.integrity_barrier(right_row, ra.valid_packets(right_row)))


def tested_pairs(left_rows, right_rows, pairs):
    return [(li, ri) for li, ri in pairs if not untested(left_rows[li], right_rows[ri])]


def shifted_candidates(pairs, left, right, decoder, block_shift=0, cell_shift=0):
    """drm_diversity.soft_candidates with the peer taken `block_shift` blocks away and `cell_shift` cells away.

    Statement-for-statement the frozen function; only the peer lookup (ri + block_shift) and the cell shift passed to
    combine differ. With both shifts 0 it must equal soft_candidates (checked in every run).
    """
    result, failures = {}, {}
    for start in range(0, len(pairs), 16):
        batch = []
        for li, ri in pairs[start:start + 16]:
            a, b = left.get(li), right.get(ri + block_shift)
            if a is None or b is None:
                failures[li] = "no_unique_native_to_soft_binding"
                continue
            reason = dd.unsupported(a) or dd.unsupported(b)
            if reason or a.geometry() != b.geometry():
                failures[li] = reason or "incompatible_cell_geometry"
                continue
            batch.append((li, a, b))
        baseline = [(block, block.cells) for _, a, b in batch for block in (a, b)]
        original = iter(mc.decode(decoder, baseline))
        jobs, indices = [], []
        for li, a, b in batch:
            lbits, rbits = next(original), next(original)
            if lbits != a.hard or rbits != b.hard:
                failures[li] = "standalone_hard_decision_mismatch"
                continue
            try:
                with np.errstate(over="raise", invalid="raise", divide="raise"):
                    cells = mc.combine(a, b, cell_shift)
            except (OverflowError, FloatingPointError):
                failures[li] = "unrepresentable_cell_weights"
                continue
            jobs.append((a, cells))
            indices.append(li)
        for li, bits in zip(indices, mc.decode(decoder, jobs), strict=True):
            result[li] = bits[:728]
    return result, failures


def build_output(left_rows, right_rows, pairs, candidates):
    """Left-chronology rows after resolve_row on every listed pair (candidates None = hard pool only).

    Raises if any CRC-valid left packet is lost or altered, as drm_diversity.compare does.
    """
    output = list(left_rows)
    ledger = []
    for li, ri in pairs:
        row, entry = dd.resolve_row(left_rows[li], right_rows[ri], None if candidates is None else candidates.get(li))
        output[li] = row
        entry.update(left_row=li, right_row=ri)
        ledger.append(entry)
    for original, row in zip(left_rows, output, strict=True):
        prior, final = ra.valid_packets(original), ra.valid_packets(row)
        if any(final.get(q) != packet for q, packet in prior.items()):
            raise ValueError("an existing CRC-valid left packet was lost or altered")
    return output, ledger


def dump_bytes(rows):
    return b"".join(struct.pack("<I", len(row)) + row for row in rows)


def salvage_dump(rows, directory):
    """Write the rows as an MSC dump and run the repo's ordinary parser; returns (units, report)."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    shutil.rmtree(directory / "transport", ignore_errors=True)   # our own work output; salvage wants a fresh directory
    (directory / "msc.bin").write_bytes(dump_bytes(rows))
    with contextlib.redirect_stdout(io.StringIO()):
        sv.salvage([str(directory / "msc.bin")], directory / "transport", transport_only=True)
    return (load_units(directory / "transport" / "data_units.npz"),
            json.loads((directory / "transport" / "report.json").read_text()))


GRADE_KEYS = ("rows", "left_packets", "right_packets", "union_packets", "combined_packets", "matching_packets",
              "added_packets", "lost_packets", "conflicting_packets", "left_dus", "right_dus", "union_dus",
              "combined_dus", "matching_dus", "added_dus", "lost_dus", "conflicting_dus")


def grade_row(left, right, candidate):
    """The 12:32 grading of fusion/combine.py: a candidate against the union of the two receivers' valid packets."""
    a, b, out = ra.valid_packets(left), ra.valid_packets(right), ra.valid_packets(candidate)
    if any(a[q] != b[q] for q in a.keys() & b.keys()):
        raise ValueError("two accepted physical packets disagree at a reference coordinate")
    union = {**a, **b}
    counts = Counter(rows=1, left_packets=len(a), right_packets=len(b), union_packets=len(union),
                     combined_packets=len(out))
    for q in range(4):
        if q in union and q in out:
            counts["matching_packets" if union[q] == out[q] else "conflicting_packets"] += 1
        elif q in out:
            counts["added_packets"] += 1
        elif q in union:
            counts["lost_packets"] += 1
    ref, new = dd.data_unit(union), dd.data_unit(out)
    counts.update(left_dus=int(dd.data_unit(a) is not None), right_dus=int(dd.data_unit(b) is not None),
                  union_dus=int(ref is not None), combined_dus=int(new is not None))
    if ref and new:
        counts["matching_dus" if ref == new else "conflicting_dus"] += 1
    elif new:
        counts["added_dus"] += 1
    elif ref:
        counts["lost_dus"] += 1
    return counts


def row_table(left_rows, right_rows, pairs, hard_rows, soft_rows, candidates):
    """Packets and complete DUs of the paired rows: left, right, hard pool (U2), soft candidate, soft output."""
    table = Counter(rows=len(pairs))
    for li, ri in pairs:
        a, b = ra.valid_packets(left_rows[li]), ra.valid_packets(right_rows[ri])
        table["both_receivers_decoded_a_packet"] += int(bool(a) and bool(b))
        table["only_one_receiver_decoded_a_packet"] += int(bool(a) != bool(b))
        table["neither_receiver_decoded_a_packet"] += int(not a and not b)
        for name, row in (("left", left_rows[li]), ("right", right_rows[ri]), ("hard_pool", hard_rows[li]),
                          ("soft_output", soft_rows[li])):
            packets = ra.valid_packets(row)
            table[f"{name}_packets"] += len(packets)
            table[f"{name}_dus"] += int(dd.data_unit(packets) is not None)
        cand = candidates.get(li)
        if cand is not None:
            packets = ra.valid_packets(cand)
            table["soft_candidate_rows"] += 1
            table["soft_candidate_packets"] += len(packets)
            table["soft_candidate_dus"] += int(dd.data_unit(packets) is not None)
    return dict(table)


# ---------------------------------------------------------------- Nov-28 validation of the driver

def nov28_published():
    return json.loads((NOV28_FUSION / "metrics.json").read_text())["variants"]


def validate_nov28(decoder=DECODER, observer=NOV28):
    left, right = Site(observer / "edogawa"), Site(observer / "yokohama")
    pairs, alignment = ra.witnessed_pairs(left.rows, right.rows)
    published = json.loads(NOV28_ROWS.read_text())
    cohort = {(p["edogawa_row"], p["yokohama_row"]): p["cohort"] for p in published}
    same_pairs = set(pairs) == set(cohort)
    report = dict(edogawa=dict(native_rows=len(left.rows), bound_blocks=len(left.bound)),
                  yokohama=dict(native_rows=len(right.rows), bound_blocks=len(right.bound)),
                  witnessed_pairs=len(pairs), published_row_map_pairs=len(cohort), pair_set_equals_published=same_pairs,
                  a0_alignment_stats={k: v for k, v in alignment.items() if k != "rejections"})
    extra, a1 = a1_pairs(pairs)
    report["a1_on_nov28"] = dict(a1, leave_one_out=leave_one_out(pairs))
    names = {"left_packets": "edogawa_packets", "right_packets": "yokohama_packets", "left_dus": "edogawa_dus",
             "right_dus": "yokohama_dus"}
    variants, all_equal = {}, same_pairs
    tested = tested_pairs(left.rows, right.rows, pairs)
    report["pairs_excluded_by_integrity_barrier"] = len(pairs) - len(tested)
    frozen_result, frozen_failures = dd.soft_candidates(tested, left.bound, right.bound, decoder)
    own_result, own_failures = shifted_candidates(tested, left.bound, right.bound, decoder)
    report["shifted_candidates_equals_frozen_soft_candidates"] = (frozen_result == own_result
                                                                  and frozen_failures == own_failures)
    published_variants = nov28_published()
    for label, (block_shift, cell_shift) in dict(aligned=(0, 0), **SHIFTS).items():
        candidates, failures = (frozen_result, frozen_failures) if label == "aligned" else shifted_candidates(
            tested, left.bound, right.bound, decoder, block_shift, cell_shift)
        cohorts = {c: Counter(dict.fromkeys(GRADE_KEYS, 0)) for c in ("calibration", "guard", "evaluation")}
        for li, ri in pairs:
            if li in candidates:
                cohorts[cohort[li, ri]].update(grade_row(left.rows[li], right.rows[ri], candidates[li]))
        mine = {c: {names.get(k, k): v for k, v in d.items()} for c, d in cohorts.items()}
        theirs = published_variants[label]["by_cohort"]
        equal = all(mine[c][k] == theirs[c][k] for c in mine for k in theirs[c])
        all_equal &= equal
        variants[label] = dict(equals_published=equal, skipped=len(pairs) - len(candidates),
                               published_skipped=published_variants[label]["skipped"],
                               skip_reasons=dict(Counter(failures.values())),
                               evaluation=mine["evaluation"], published_evaluation=theirs["evaluation"],
                               calibration=mine["calibration"], guard=mine["guard"])
    report["variants"] = variants
    report["every_variant_equals_published_metrics_json"] = all_equal
    # End to end through the ordinary parser: both chronologies, A0 only, aligned soft candidates.
    runs = {}
    for tag, (a, b) in {"left-edogawa": (left, right), "left-yokohama": (right, left)}.items():
        prs, _ = ra.witnessed_pairs(a.rows, b.rows)
        cand, _ = dd.soft_candidates(tested_pairs(a.rows, b.rows, prs), a.bound, b.bound, decoder)
        hard_rows, _ = build_output(a.rows, b.rows, prs, None)
        soft_rows, ledger = build_output(a.rows, b.rows, prs, cand)
        cold, _ = salvage_dump(a.rows, OUT / "nov28" / tag / "cold")
        hard, _ = salvage_dump(hard_rows, OUT / "nov28" / tag / "hard-A0")
        soft, soft_report = salvage_dump(soft_rows, OUT / "nov28" / tag / "soft-A0")
        gained_soft = sorted(set(soft) - set(hard))
        gain_rows = [(e["left_row"], e["right_row"], e["soft_added"]) for e in ledger if e["status"] == "soft_gain"]
        gain_dus = [dd.data_unit(ra.valid_packets(soft_rows[li])) for li, _, _ in gain_rows]
        runs[tag] = dict(
            pairs=len(prs), rows_changed=sum(x != y for x, y in zip(a.rows, soft_rows)), soft_gain_rows=gain_rows,
            soft_gain_units_with_an_assigned_coordinate=[[list(k) for k, du in soft.items() if du == g] for g in gain_dus],
            cold_units=len(cold), hard_pool_units=len(hard), soft_units=len(soft),
            complete_groups=dict(cold=len(complete_groups(cold)), hard_pool=len(complete_groups(hard)),
                                 soft=len(complete_groups(soft))),
            units_gained_over_cold=len(set(soft) - set(cold)), units_gained_over_hard_pool=[list(k) for k in gained_soft],
            salvage_conflicts=soft_report["conflicting_data_units"])
    report["parser_end_to_end"] = runs
    report["note"] = ("grade = fusion/combine.py's grade() on the witnessed pairs of drm_row_alignment (cohorts from the "
                      "published row-pairs.json). equals_published compares every counted field of the 73-pair evaluation "
                      "and of the calibration and guard cohorts with fusion/metrics.json.")
    return report


# ---------------------------------------------------------------- sanity: cold observer dump vs full transport (U1c vs U1)

def sanity():
    report = {}
    for name in JL + EDO:
        observed, full = OBSERVED / name / "msc.bin", FULL / name / "rx"
        cold, cold_report = salvage_dump(ra.parse_msc(observed.read_bytes()), OUT / "cold" / name)
        units = load_units(full / "transport" / "data_units.npz")
        receipt = json.loads((IQ_RECEIPTS / f"{name}.wav.json").read_text())
        report[name] = dict(
            observer_msc_sha256=dd.digest(observed.read_bytes()),
            full_receiver_msc_sha256=dd.digest((full / "rf" / "msc.bin").read_bytes()),
            msc_identical=observed.read_bytes() == (full / "rf" / "msc.bin").read_bytes(),
            full_receiver_profile=json.loads((full / "rf" / "manifest.json").read_text()).get("reception_profile"),
            full_receiver_mlciter=json.loads((full / "rf" / "manifest.json").read_text()).get("mlc_iterations"),
            sample_pairs=receipt["sample_pairs"],
            cold_units=len(cold), full_units=len(units),
            cold_coordinates_subset_of_full=set(cold) <= set(units),
            cold_not_in_full=len(set(cold) - set(units)), full_not_in_cold=len(set(units) - set(cold)),
            coordinates_with_different_bytes=sum(units[k] != cold[k] for k in set(cold) & set(units)),
            cold_complete_groups=len(complete_groups(cold)), full_complete_groups=len(complete_groups(units)))
    report["every_recording_cold_equals_full"] = all(
        r["msc_identical"] and r["cold_not_in_full"] == 0 and r["full_not_in_cold"] == 0
        and r["coordinates_with_different_bytes"] == 0 for r in report.values())
    return report


# ---------------------------------------------------------------- the four pairs

def pair_geometry(receipts):
    """Both-covered counters of each pair from the receipts and the counter clock."""
    spans = {n: receipt_span(receipts[n]) for n in JL + EDO}
    covered = {pid: covered_counters([spans[a], spans[b]]) for pid, (a, b) in PAIRS.items()}
    return spans, covered


def load_receipts():
    return {n: json.loads((IQ_RECEIPTS / f"{n}.wav.json").read_text()) for n in JL + EDO}


def run_direction(tag, left, right, decoder, directory, covered):
    """One pair, one chronology (`left` is the reference): everything up to the unit sets; returns the run record."""
    a0, alignment = ra.witnessed_pairs(left.rows, right.rows)
    extra, a1 = a1_pairs(a0)
    a01 = sorted(a0 + extra)
    assert len(set(li for li, _ in a01)) == len(a01) and len(set(ri for _, ri in a01)) == len(a01)
    rec = dict(tag=tag, left=left.meta, right=right.meta,
               alignment=dict(a0_pairs=len(a0), a1_extra_rows=len(extra), a1=a1, leave_one_out=leave_one_out(a0),
                              stats={k: v for k, v in alignment.items() if k not in ("rejections", "left", "right")}),
               lists={})
    base_cold = salvage_dump(left.rows, directory / "cold")[0]
    rec["cold_units_all"] = len(base_cold)
    for name, pairs in (("A0", a0), ("A01", a01)):
        tested = tested_pairs(left.rows, right.rows, pairs)
        cand, fail = dd.soft_candidates(tested, left.bound, right.bound, decoder)
        again, again_fail = shifted_candidates(tested, left.bound, right.bound, decoder)
        assert cand == again and fail == again_fail, "shifted_candidates(0, 0) differs from the frozen soft_candidates"
        hard_rows, hard_ledger = build_output(left.rows, right.rows, pairs, None)
        soft_rows, soft_ledger = build_output(left.rows, right.rows, pairs, cand)
        hard_units, _ = salvage_dump(hard_rows, directory / name / "hard")
        soft_units, soft_report = salvage_dump(soft_rows, directory / name / "soft")
        gains = [(e["left_row"], e["right_row"], e["soft_added"],
                  dd.digest(dd.data_unit(ra.valid_packets(soft_rows[e["left_row"]]))))
                 for e in soft_ledger if e["status"] == "soft_gain"]
        item = dict(pairs=len(pairs), tested=len(tested), row_table=row_table(left.rows, right.rows, pairs, hard_rows,
                                                                              soft_rows, cand),
                    statuses=dict(Counter(e["status"] for e in soft_ledger)),
                    hard_statuses=dict(Counter(e["status"] for e in hard_ledger)),
                    skip_reasons=dict(Counter(fail.values())), soft_decoded_rows=len(cand),
                    soft_gain_rows=gains, soft_dump_sha256=dd.digest(dump_bytes(soft_rows)),
                    hard_dump_sha256=dd.digest(dump_bytes(hard_rows)),
                    soft_conflicts=soft_report["conflicting_data_units"], controls={})
        # A1-only rows (not an A0 pair) summarised separately: where cells are the only second opinion.
        if name == "A01":
            a1_set = set(extra)
            item["a1_rows"] = row_table(left.rows, right.rows, extra, hard_rows, soft_rows, cand)
            item["a1_soft_gain_rows"] = [g for g in gains if (g[0], g[1]) in a1_set]
        for label, (block_shift, cell_shift) in SHIFTS.items():
            ccand, cfail = shifted_candidates(tested, left.bound, right.bound, decoder, block_shift, cell_shift)
            rows, ledger = build_output(left.rows, right.rows, pairs, ccand)
            control = dict(attempts=len(ccand), skip_reasons=dict(Counter(cfail.values())),
                           valid_candidate_rows=sum(dd.data_unit(ra.valid_packets(c)) is not None
                                                    for c in ccand.values()),
                           soft_gain_rows=[(e["left_row"], e["right_row"], e["soft_added"]) for e in ledger
                                           if e["status"] == "soft_gain"],
                           identical_to_hard_pool_dump=rows == hard_rows)
            if rows != hard_rows:
                salvage_dump(rows, directory / name / f"control-{label}")
            item["controls"][label] = control
        rec["lists"][name] = item
        rec["lists"][name]["attempts"] = len(cand)
    (directory / "run.json").write_text(json.dumps(rec, indent=1, default=str))
    return rec


def run_all(decoder, only=None):
    receipts = load_receipts()
    spans, covered = pair_geometry(receipts)
    sites = {}

    def site(name):
        if name not in sites:
            sites[name] = Site(OBSERVED / name)
        return sites[name]

    for pid, (jl, edo) in PAIRS.items():
        if only and pid not in only:
            continue
        print(f"[{pid}] {jl} x {edo}: {len(covered[pid])} both-covered counters", file=sys.stderr, flush=True)
        for tag, a, b in (("left-jl", jl, edo), ("left-edo", edo, jl)):
            directory = OUT / pid / tag
            if (directory / "run.json").exists():
                print(f"[{pid}] {tag}: run.json exists, skipped", file=sys.stderr, flush=True)
                continue
            run_direction(tag, site(a), site(b), decoder, directory, set(covered[pid]))
            print(f"[{pid}] {tag} done", file=sys.stderr, flush=True)
        for name in list(sites):
            if all(name not in PAIRS[q] for q in list(PAIRS)[list(PAIRS).index(pid) + 1:]):
                del sites[name]


# ---------------------------------------------------------------- aggregation

def raw_du_bytes(rows):
    """Bytes of every complete CRC-valid data unit in a list of native rows, whether or not it has a coordinate."""
    found = (dd.data_unit(ra.valid_packets(row)) for row in rows)
    return {du for du in found if du is not None}


def pair_tables(pid, covered, listname):
    """Unit and group counts of one pair for one pair list, both chronologies, against U1."""
    jl, edo = PAIRS[pid]
    cov = set(covered)
    runs = {tag: OUT / pid / tag for tag in ("left-jl", "left-edo")}
    # whole transports first (the byte sets of the controls use them unrestricted), then restricted to both-covered
    full_all = {n: load_units(FULL / n / "rx" / "transport" / "data_units.npz") for n in (jl, edo)}
    cold_all = {n: load_units(OUT / "cold" / n / "transport" / "data_units.npz") for n in (jl, edo)}
    hard_all = {t: load_units(d / listname / "hard" / "transport" / "data_units.npz") for t, d in runs.items()}
    soft_all = {t: load_units(d / listname / "soft" / "transport" / "data_units.npz") for t, d in runs.items()}
    full, cold = ({n: restrict(u, cov) for n, u in m.items()} for m in (full_all, cold_all))
    hard, soft = ({t: restrict(u, cov) for t, u in m.items()} for m in (hard_all, soft_all))
    u1, u1_conflicts = union_units(full[jl], full[edo])
    u1c, u1c_conflicts = union_units(cold[jl], cold[edo])
    u2_alone, _ = union_units(*hard.values())
    u2, u2_conflicts = union_units(u1, *hard.values())
    soft_set, soft_conflicts = union_units(u1, *soft.values())
    new_over_u1, _ = gained(u1, soft_set)       # the conflict half of gained(u1, soft_set) is 0 by construction (U1 wins)
    soft_vs_u1, soft_vs_u1_union = unmerged_conflicts(u1, soft)
    new_over_u2, _ = gained(u2, soft_set)
    new_hard_over_u1, _ = gained(u1, u2)
    new_over_u1c, _ = gained(u1c, soft_set)
    soft_only = sorted(set(new_over_u1) - set(new_hard_over_u1))        # gained over U1 and not given by the hard pool
    # Content that no receiver holds as a complete CRC-valid row of its own cold pass, nor the hard pool as one:
    # a gained unit outside this set only received a coordinate (its bytes were already there, unassigned).
    raw = raw_du_bytes(ra.parse_msc((OBSERVED / jl / "msc.bin").read_bytes())) \
        | raw_du_bytes(ra.parse_msc((OBSERVED / edo / "msc.bin").read_bytes()))
    raw_hard = {du for d in runs.values() for du in raw_du_bytes(ra.parse_msc((d / listname / "hard" / "msc.bin").read_bytes()))}
    fresh = sorted(k for k in new_over_u1 if soft_set[k] not in raw)
    soft_only_fresh = sorted(k for k in soft_only if soft_set[k] not in raw and soft_set[k] not in raw_hard)
    per_run = {}
    for t in runs:
        s, _ = union_units(u1, soft[t])
        h, _ = union_units(u1, hard[t])
        new, _ = gained(u1, s)
        per_run[t] = dict(soft_units=len(s), soft_gained_over_u1=len(new), soft_conflicts_with_u1=len(soft_vs_u1[t]),
                          hard_pool_units=len(h), hard_pool_gained_over_u1=len(gained(u1, h)[0]),
                          soft_gained_over_hard_pool=len(gained(h, s)[0]))
    own_bytes = {du for m in (full_all, cold_all) for u in m.values() for du in u.values()}
    u1_bytes = set(u1.values())
    elsewhere = [k for k in new_over_u1 if soft_set[k] in u1_bytes]     # a displaced copy, not new content
    u1_groups, soft_groups = complete_groups(u1), complete_groups(soft_set)
    result = dict(
        both_covered_counters=len(cov),
        units=dict(u1=len(u1), u1c=len(u1c), u2_alone=len(u2_alone), u2=len(u2), soft=len(soft_set)),
        groups=dict(u1=len(u1_groups), u1c=len(complete_groups(u1c)), u2=len(complete_groups(u2)), soft=len(soft_groups)),
        per_receiver_units={n: len(full[n]) for n in (jl, edo)},
        per_receiver_groups={n: len(complete_groups(full[n])) for n in (jl, edo)},
        gained_over_u1=len(new_over_u1), gained_over_u1c=len(new_over_u1c), gained_over_u2=len(new_over_u2),
        hard_pool_gained_over_u1=len(new_hard_over_u1), soft_only_over_u1_and_u2=len(soft_only),
        gained_over_u1_with_bytes_new_to_both_cold_dumps=len(fresh),
        soft_only_with_bytes_new_to_both_cold_dumps_and_hard_pool=len(soft_only_fresh),
        groups_gained_over_u1=len(soft_groups - u1_groups), groups_gained_over_u2=len(soft_groups - complete_groups(u2)),
        conflicts=dict(u1_between_receivers=len(u1_conflicts), u1c_between_receivers=len(u1c_conflicts),
                       u2_vs_u1_or_between_runs=len(u2_conflicts), soft_vs_u1_or_between_runs=len(soft_conflicts),
                       soft_coordinate_carrying_other_bytes_than_u1=len(soft_vs_u1_union)),
        gained_bytes_already_at_another_u1_coordinate=len(elsewhere),
        gained_units_whose_bytes_are_in_either_receivers_own_data=sum(soft_set[k] in own_bytes for k in new_over_u1),
        per_run=per_run,
        ratio_over_u1=ratio(len(new_over_u1), len(u1)), ratio_over_u1c=ratio(len(new_over_u1c), len(u1c)),
        ratio_over_u2=ratio(len(new_over_u2), len(u2)),
        ratio_hard_pool_over_u1=ratio(len(new_hard_over_u1), len(u1)),
        ratio_soft_only_over_u1=ratio(len(soft_only), len(u1)),
        ratio_soft_only_fresh_over_u1=ratio(len(soft_only_fresh), len(u1)),
        ratio_groups_over_u1=ratio(len(soft_groups) - len(u1_groups), len(u1_groups)),
        gained_coordinates=[list(k) for k in new_over_u1], soft_only_coordinates=[list(k) for k in soft_only],
        soft_only_fresh_coordinates=[list(k) for k in soft_only_fresh])
    sums = dict(headline=block_sums(u1, new_over_u1), soft_only=block_sums(u1, soft_only),
                hard_pool=block_sums(u1, new_hard_over_u1), soft_only_fresh=block_sums(u1, soft_only_fresh))
    ctx = dict(u1=u1, hard=hard, covered=cov, own_bytes=own_bytes,
               hard_bytes={du for u in hard_all.values() for du in u.values()},
               hard_coordinates={k for u in hard.values() for k in u},
               soft_digests={t: {dd.digest(du) for du in u.values()} for t, u in soft_all.items()})
    return result, sums, ctx


def control_tables(pid, listname, ctx):
    """Soft-gained units of each shifted-peer control.

    A unit counts only if its bytes are absent from both receivers' own transports (full and cold) and from the
    hard-pool dump of the same list, so a displaced copy of existing content and the shift-invariant hard-pool units
    are not credited. A control dump identical to the hard-pool dump holds no soft unit and is not salvaged.
    """
    out = {}
    known = ctx["own_bytes"] | ctx["hard_bytes"]
    for label in SHIFTS:
        units = {}
        for tag in ("left-jl", "left-edo"):
            path = OUT / pid / tag / listname / f"control-{label}" / "transport" / "data_units.npz"
            if path.exists():
                for k, du in restrict(load_units(path), ctx["covered"]).items():
                    units.setdefault(k, du)
        new_bytes = sorted(k for k, du in units.items() if du not in known)
        new_coordinate = sorted(k for k in units if k not in ctx["u1"] and k not in ctx["hard_coordinates"])
        out[label] = dict(units_with_new_bytes=len(new_bytes), units_new_coordinate=len(new_coordinate),
                          coordinates=[list(k) for k in new_bytes])
    return out


def sum_dicts(dicts):
    total = Counter()
    for d in dicts:
        total.update(d)
    return dict(total)


def run_record(pid, tag):
    return json.loads((OUT / pid / tag / "run.json").read_text())


def pair_report(pid, covered, listname):
    """Everything one pair contributes to one pair list (units, groups, controls, rows, skip reasons)."""
    tables, sums, ctx = pair_tables(pid, covered, listname)
    boot = {key: bootstrap_ratio(value) for key, value in sums.items()}
    tables["bootstrap"] = boot["headline"]
    tables["bootstrap_soft_only"] = boot["soft_only"]
    tables["bootstrap_hard_pool"] = boot["hard_pool"]
    tables["bootstrap_soft_only_fresh"] = boot["soft_only_fresh"]
    tables["kill_statement"] = kill_statement(boot["headline"]["point"], boot["headline"]["lo"], boot["headline"]["hi"])
    runs = {t: run_record(pid, t) for t in ("left-jl", "left-edo")}
    lists = {t: r["lists"][listname] for t, r in runs.items()}
    tables["rows"] = {t: dict(l["row_table"], native_rows_left=runs[t]["left"]["native_rows"],
                              native_rows_right=runs[t]["right"]["native_rows"], pairs=l["pairs"], tested=l["tested"])
                      for t, l in lists.items()}
    tables["skip_reasons"] = {t: l["skip_reasons"] for t, l in lists.items()}
    tables["row_statuses"] = {t: l["statuses"] for t, l in lists.items()}
    tables["soft_decoded_rows"] = {t: l["soft_decoded_rows"] for t, l in lists.items()}
    tables["row_level_soft_gain_rows"] = {t: len(l["soft_gain_rows"]) for t, l in lists.items()}
    tables["row_level_soft_gain_detail"] = {t: l["soft_gain_rows"] for t, l in lists.items()}
    tables["row_level_soft_gain_rows_with_assigned_coordinate"] = {
        t: sum(g[3] in ctx["soft_digests"][t] for g in l["soft_gain_rows"]) for t, l in lists.items()}
    tables["a1_rows"] = {t: l.get("a1_rows") for t, l in lists.items()}
    tables["a1_row_level_soft_gain_rows"] = {t: len(l.get("a1_soft_gain_rows", [])) for t, l in lists.items()}
    tables["attempts"] = sum(l["attempts"] for l in lists.values())
    ctl = control_tables(pid, listname, ctx)
    for label in SHIFTS:
        cs = [l["controls"][label] for l in lists.values()]
        ctl[label].update(attempts=sum(c["attempts"] for c in cs), soft_gain_rows=sum(len(c["soft_gain_rows"]) for c in cs),
                          valid_candidate_rows=sum(c["valid_candidate_rows"] for c in cs),
                          identical_to_hard_pool_dump=[c["identical_to_hard_pool_dump"] for c in cs],
                          skip_reasons=sum_dicts(c["skip_reasons"] for c in cs))
    tables["controls"] = ctl
    return tables, sums


def aggregate(out_dir=RESULTS):
    out_dir.mkdir(exist_ok=True)
    spans, covered = pair_geometry(load_receipts())
    sets = [set(c) for c in covered.values()]
    assert all(not (a & b) for i, a in enumerate(sets) for b in sets[i + 1:]), "two pairs share a counter"

    def utc(t):
        return dt.datetime.fromtimestamp(t, dt.timezone.utc).isoformat()

    headline = dict(
        spans_utc={n: [utc(s), utc(e)] for n, (s, e) in spans.items()},
        pairs={pid: dict(recordings=PAIRS[pid], both_covered_counters=len(c), first_counter=min(c), last_counter=max(c),
                         both_covered_airtime_s=round(len(c) * GROUP_S, 1), first_utc=utc(counter_time(min(c)) + WINDOW[0]),
                         last_utc=utc(counter_time(max(c)) + WINDOW[1])) for pid, c in covered.items()},
        lists={})
    for listname in LISTS:
        per_pair, sums = {}, {}
        for pid in PAIRS:
            per_pair[pid], sums[pid] = pair_report(pid, covered[pid], listname)
        keys = ("gained_over_u1", "gained_over_u1c", "gained_over_u2", "hard_pool_gained_over_u1", "soft_only_over_u1_and_u2",
                "groups_gained_over_u1", "groups_gained_over_u2", "attempts", "gained_bytes_already_at_another_u1_coordinate",
                "gained_units_whose_bytes_are_in_either_receivers_own_data", "both_covered_counters",
                "gained_over_u1_with_bytes_new_to_both_cold_dumps", "soft_only_with_bytes_new_to_both_cold_dumps_and_hard_pool")
        pooled = {k: sum(per_pair[p][k] for p in per_pair) for k in keys}
        pooled["units"] = sum_dicts(per_pair[p]["units"] for p in per_pair)
        pooled["groups"] = sum_dicts(per_pair[p]["groups"] for p in per_pair)
        pooled["conflicts"] = sum_dicts(per_pair[p]["conflicts"] for p in per_pair)
        pooled["per_run"] = {t: sum_dicts(per_pair[p]["per_run"][t] for p in per_pair) for t in ("left-jl", "left-edo")}
        pooled["ratio_over_u1"] = ratio(pooled["gained_over_u1"], pooled["units"]["u1"])
        pooled["ratio_over_u1c"] = ratio(pooled["gained_over_u1c"], pooled["units"]["u1c"])
        pooled["ratio_over_u2"] = ratio(pooled["gained_over_u2"], pooled["units"]["u2"])
        pooled["ratio_hard_pool_over_u1"] = ratio(pooled["hard_pool_gained_over_u1"], pooled["units"]["u1"])
        pooled["ratio_soft_only_over_u1"] = ratio(pooled["soft_only_over_u1_and_u2"], pooled["units"]["u1"])
        pooled["ratio_groups_over_u1"] = ratio(pooled["groups_gained_over_u1"], pooled["groups"]["u1"])
        pooled["ratio_soft_only_fresh_over_u1"] = ratio(pooled["soft_only_with_bytes_new_to_both_cold_dumps_and_hard_pool"],
                                                       pooled["units"]["u1"])
        for key, source in (("bootstrap", "headline"), ("bootstrap_soft_only", "soft_only"),
                            ("bootstrap_hard_pool", "hard_pool"), ("bootstrap_soft_only_fresh", "soft_only_fresh")):
            pooled[key] = bootstrap_ratio(merge_block_sums(*(sums[p][source] for p in sums)))
        pooled["kill_statement"] = kill_statement(pooled["bootstrap"]["point"], pooled["bootstrap"]["lo"],
                                                  pooled["bootstrap"]["hi"])
        pooled["kill_statement_soft_only"] = kill_statement(
            pooled["bootstrap_soft_only"]["point"], pooled["bootstrap_soft_only"]["lo"], pooled["bootstrap_soft_only"]["hi"])
        pooled["kill_condition_met"] = pooled["ratio_over_u1"] < KILL_RATIO
        pooled["kill_condition_met_soft_only"] = pooled["ratio_soft_only_over_u1"] < KILL_RATIO
        pooled["false_accept"] = dict(attempts=pooled["attempts"], packet_slots=PACKET_SLOTS,
                                      probability_per_attempt=FALSE_ACCEPT,
                                      expected_false_accepts=pooled["attempts"] * FALSE_ACCEPT)
        pooled["controls"] = {label: {k: sum(per_pair[p]["controls"][label][k] for p in per_pair)
                                      for k in ("units_with_new_bytes", "units_new_coordinate", "attempts", "soft_gain_rows",
                                                "valid_candidate_rows")} for label in SHIFTS}
        pooled["controls_attempts_total"] = sum(c["attempts"] for c in pooled["controls"].values())
        pooled["controls_expected_false_accepts"] = pooled["controls_attempts_total"] * FALSE_ACCEPT
        pooled["rows"] = {t: sum_dicts(per_pair[p]["rows"][t] for p in per_pair) for t in ("left-jl", "left-edo")}
        pooled["skip_reasons"] = {t: sum_dicts(per_pair[p]["skip_reasons"][t] for p in per_pair) for t in ("left-jl", "left-edo")}
        headline["lists"][listname] = dict(pooled=pooled, pairs=per_pair)
        for pid, tables in per_pair.items():
            (out_dir / f"pair-{pid}-{listname}.json").write_text(json.dumps(tables, indent=1, default=str) + "\n")
    # A1 validation (leave-one-out, extra rows, airtime) for both chronologies of every pair
    a1 = {}
    for pid in PAIRS:
        a1[pid] = {}
        airtime = len(covered[pid]) * GROUP_S
        for tag in ("left-jl", "left-edo"):
            al = run_record(pid, tag)["alignment"]
            a1[pid][tag] = dict(al, a1_extra_airtime_s=round(al["a1_extra_rows"] * FRAME_S, 1),
                                both_covered_airtime_s=round(airtime, 1),
                                a1_extra_share_of_both_covered_airtime=al["a1_extra_rows"] * FRAME_S / airtime)
    total = {tag: dict(interior=sum(a1[p][tag]["leave_one_out"]["interior"] for p in a1),
                       predictable=sum(a1[p][tag]["leave_one_out"]["predictable"] for p in a1),
                       hits=sum(a1[p][tag]["leave_one_out"]["hits"] for p in a1),
                       a0_pairs=sum(a1[p][tag]["a0_pairs"] for p in a1),
                       a1_extra_rows=sum(a1[p][tag]["a1_extra_rows"] for p in a1)) for tag in ("left-jl", "left-edo")}
    airtime = sum(len(c) for c in covered.values()) * GROUP_S
    for tag, t in total.items():
        t["hit_rate"] = ratio(t["hits"], t["predictable"])
        t["a1_extra_share_of_both_covered_airtime"] = t["a1_extra_rows"] * FRAME_S / airtime
    (out_dir / "alignment.json").write_text(json.dumps(dict(pairs=a1, pooled=total, both_covered_airtime_s=airtime), indent=1) + "\n")
    lean = json.loads(json.dumps(headline, default=str))
    for listname in lean["lists"]:
        for tables in lean["lists"][listname]["pairs"].values():
            for key in ("gained_coordinates", "soft_only_coordinates", "soft_only_fresh_coordinates",
                        "row_level_soft_gain_detail"):
                tables.pop(key, None)
            for c in tables["controls"].values():
                c.pop("coordinates", None)
    (out_dir / "headline.json").write_text(json.dumps(lean, indent=1) + "\n")
    return headline


def with_iterations(block, iterations):
    header = list(block.header)
    header[11] = iterations
    return Block(tuple(header), block.cells, block.hard)


def single_receiver_gain_rows(pairs, left, right, decoder, side, iterations):
    """Rows on which ONE receiver's own cells, decoded with `iterations` MLC iterations, complete a unit.

    Supplementary (not in PLAN.md): the same acceptance rule as the soft candidate (resolve_row against the hard
    union), but the candidate is a single receiver's cells decoded again with more iterations. Returns
    (rows that gain, rows decoded, rows whose k-iteration bits differ from the receiver's own hard bits).
    """
    site = left if side == "left" else right
    jobs, keys = [], []
    for li, ri in pairs:
        block = site.bound.get(li if side == "left" else ri)
        if block is None or dd.unsupported(block):
            continue
        jobs.append((with_iterations(block, iterations), block.cells))
        keys.append((li, ri, block))
    gained, changed = set(), 0
    for (li, ri, block), bits in zip(keys, mc.decode(decoder, jobs), strict=True):
        changed += int(bits != block.hard)
        _, entry = dd.resolve_row(left.rows[li], right.rows[ri], bits[:728])
        if entry["status"] == "soft_gain":
            gained.add((li, ri))
    return gained, len(keys), changed


def supplement_iterations(decoder, iterations=(1, 2, 4)):
    """Does one receiver with more MLC iterations already recover the rows that cell combining recovers?"""
    report = dict(note="SUPPLEMENTARY, not part of PLAN.md or the kill: the A0+A1 pair list, JL1EDU as the reference "
                       "chronology; a row 'gains' when resolve_row accepts the candidate and the unit CRC completes it.",
                  pairs={}, pooled={})
    totals = Counter()
    for pid, (jl, edo) in PAIRS.items():
        left, right = Site(OBSERVED / jl), Site(OBSERVED / edo)
        a0, _ = ra.witnessed_pairs(left.rows, right.rows)
        pairs = tested_pairs(left.rows, right.rows, sorted(a0 + a1_pairs(a0)[0]))
        record = json.loads((OUT / pid / "left-jl" / "run.json").read_text())["lists"]["A01"]
        both = {(g[0], g[1]) for g in record["soft_gain_rows"]}
        item = dict(pairs=len(pairs), two_receiver_soft_gain_rows=len(both),
                    native_iterations_in_trace=dict(Counter(b.header[11] for b in left.blocks)))
        for k in iterations:
            gl, n, changed_l = single_receiver_gain_rows(pairs, left, right, decoder, "left", k)
            gr, _, changed_r = single_receiver_gain_rows(pairs, left, right, decoder, "right", k)
            either = gl | gr
            item[f"iterations_{k}"] = dict(
                rows_decoded=n, bits_differ_from_native_left=changed_l, bits_differ_from_native_right=changed_r,
                gain_rows_left_alone=len(gl), gain_rows_right_alone=len(gr), gain_rows_either=len(either),
                gain_rows_both_receivers_combined=len(both), combined_rows_also_recovered_by_one_receiver=len(both & either),
                combined_rows_not_recovered_by_either_alone=len(both - either), single_receiver_rows_not_in_combined=len(either - both))
            for key, value in item[f"iterations_{k}"].items():
                totals[(k, key)] += value
        report["pairs"][pid] = item
    report["pooled"] = {f"iterations_{k}": {key: totals[(k, key)] for kk, key in list(totals) if kk == k}
                        for k in iterations}
    return report


def crosscheck_counts(u1, soft_runs, hard_runs):
    """One pair's pooled counts by plain set arithmetic, without the helpers above.

    `soft_runs` / `hard_runs` map each chronology to its own unit set (already restricted to both-covered counters).
    The chronologies are compared with U1 one at a time and with each other, never merged first: merging by
    `dict.update` would let the second chronology overwrite the bytes of the first and hide a disagreement.
    """
    soft_keys = set(u1).union(*soft_runs.values())
    hard_keys = set(u1).union(*hard_runs.values())
    runs = list(soft_runs.values())
    return Counter(
        covered_units_u1=len(u1), soft=len(soft_keys), gained_over_u1=len(soft_keys - set(u1)),
        gained_over_u2=len(soft_keys - hard_keys),
        byte_disagreements_with_u1=sum(u1[k] != units[k] for units in runs for k in set(u1) & set(units)),
        byte_disagreements_between_chronologies=sum(a[k] != b[k] for i, a in enumerate(runs) for b in runs[i + 1:]
                                                    for k in set(a) & set(b)),
        complete_groups_u1=len({c for c, _ in u1 if all((c, q) in u1 for q in range(3))}),
        complete_groups_soft=len({c for c, _ in soft_keys if all((c, q) in soft_keys for q in range(3))}))


CROSSCHECK_SCOPE = ("aggregation arithmetic and the both-covered window only: it re-reads the salvage outputs of the "
                    "runs and recomputes the pooled counts; it does not re-run or re-check the combine, resolve_row or "
                    "salvage pipeline that produced those outputs")


def crosscheck():
    """Recompute the pooled unit counts with plain set arithmetic straight from the files, without the helpers above.

    Both-covered is re-derived per unit from the receipts (no covered_counters); SOFT, U2 and U1 are plain sets of
    coordinates read from the salvage outputs; the result must equal results/headline.json exactly. Scope: see
    CROSSCHECK_SCOPE (it is a check of the aggregation, not of the soft-combining pipeline).
    """
    receipts = load_receipts()
    headline = json.loads((RESULTS / "headline.json").read_text())
    out = dict(scope=CROSSCHECK_SCOPE)
    for listname in LISTS:
        total = Counter()
        for pid, (jl, edo) in PAIRS.items():
            spans = [receipt_span(receipts[jl]), receipt_span(receipts[edo])]

            def inside(key):
                t = T_REF + (key[0] - C_REF) * 1.2
                return all(t + 2.0 >= a and t + 5.0 <= b for a, b in spans)

            def coordinates(path):
                z = np.load(path)
                return {(int(c), int(p)): bytes(d) for c, p, d in zip(z["counters"], z["phases"], z["du"])
                        if inside((int(c), int(p)))}

            u1 = {**coordinates(FULL / jl / "rx/transport/data_units.npz"), **coordinates(FULL / edo / "rx/transport/data_units.npz")}
            runs = {tag: OUT / pid / tag / listname for tag in ("left-jl", "left-edo")}
            soft = {tag: coordinates(d / "soft/transport/data_units.npz") for tag, d in runs.items()}
            hard = {tag: coordinates(d / "hard/transport/data_units.npz") for tag, d in runs.items()}
            total.update(crosscheck_counts(u1, soft, hard))
        pooled = headline["lists"][listname]["pooled"]
        expected = dict(covered_units_u1=pooled["units"]["u1"], soft=pooled["units"]["soft"],
                        gained_over_u1=pooled["gained_over_u1"], gained_over_u2=pooled["gained_over_u2"],
                        byte_disagreements_with_u1=0, byte_disagreements_between_chronologies=0,
                        complete_groups_u1=pooled["groups"]["u1"], complete_groups_soft=pooled["groups"]["soft"])
        out[listname] = dict(recomputed=dict(total), headline_json=expected, equal=dict(total) == expected)
    out["all_equal"] = all(v["equal"] for k, v in out.items() if k in LISTS)
    return out


# ---------------------------------------------------------------- whole-alignment negative control

NORMAL_STATUSES = ("hard_pool", "soft_gain", "unconfirmed_soft_packets")   # resolve_row outcomes without a refusal
CONTROL_MODES = ("true", "random_peer", "offset_plus1")
BROKEN_MODES = ("random_peer", "offset_plus1")
CONTROL_SUBDIR = "alignment-control"
SWEEP_SEEDS = 20              # extra random-peer draws (hard pool only) beside the committed one


def random_peer_pairs(pairs, peer_rows, seed):
    """Every pair keeps its left row; its peer row becomes a random row of `peer_rows` other than the true partner."""
    rows = sorted(peer_rows)
    if len(rows) < 2:
        raise ValueError("need at least two peer rows to pick a wrong one")
    rng = np.random.default_rng(seed)
    result = []
    for li, ri in pairs:
        pick = ri
        while pick == ri:
            pick = rows[int(rng.integers(len(rows)))]
        result.append((li, pick))
    return result


def offset_pairs(pairs, offset, n_peer_rows):
    """The whole alignment shifted by `offset` peer rows; pairs that fall off the peer dump are dropped."""
    return [(li, ri + offset) for li, ri in pairs if 0 <= ri + offset < n_peer_rows]


def alignment_variants(pairs, peer_rows, n_peer_rows, seed):
    """The true pair list and the two deliberately broken ones, as {mode: pair list}."""
    return dict(true=list(pairs), random_peer=random_peer_pairs(pairs, peer_rows, seed),
                offset_plus1=offset_pairs(pairs, 1, n_peer_rows))


def control_outputs(left_rows, right_rows, pairs, candidates, directory, names=("hard", "soft")):
    """Hard-pool and soft dumps of one pair list, built and parsed exactly as in the headline run.

    Returns {"hard" | "soft": (units, summary)} for `names`. The summary has the resolve_row status counts,
    `refused_rows` (every row whose status is outside NORMAL_STATUSES: a packet conflict, a failed union CRC, an
    integrity barrier: the conflict counter of the frozen row rule) and the parser's own count of conflicting units.
    """
    result = {}
    for name, cand in (("hard", None), ("soft", candidates)):
        if name not in names:
            continue
        rows, ledger = build_output(left_rows, right_rows, pairs, cand)
        units, report = salvage_dump(rows, Path(directory) / name)
        statuses = Counter(e["status"] for e in ledger)
        result[name] = (units, dict(
            statuses=dict(statuses), refused_rows=sum(n for st, n in statuses.items() if st not in NORMAL_STATUSES),
            parser_conflicts=len(report["conflicting_data_units"]),
            rows_changed_vs_left=sum(a != b for a, b in zip(left_rows, rows)), dump_sha256=dd.digest(dump_bytes(rows))))
    return result


def credit_over_u1(u1, run_units, own_bytes=frozenset()):
    """What the headline credits on one pair: the coordinates of U1 + the runs that U1 lacks.

    `run_units` are the chronologies' unit sets already restricted to both-covered counters. `conflicts` come from the
    union itself (U1 first, then each run), so a run that disagrees with U1 or with the other run is counted;
    `credited_with_new_bytes` leaves out units whose bytes are already in `own_bytes`; `coordinates` lists the credited
    units as [counter, phase, bytes_already_in_own_bytes].
    """
    merged, conflicts = union_units(u1, *run_units)
    new, _ = gained(u1, merged)
    return dict(credited=len(new), credited_with_new_bytes=sum(merged[k] not in own_bytes for k in new),
                conflicts=len(conflicts), coordinates=[[*k, merged[k] in own_bytes] for k in new])


def alignment_control(decoder, only=None):
    """Break the row alignment on purpose and push it through the whole headline pipeline (A0 + A1 list).

    Modes: `true` (the real list: must reproduce the headline and the run dumps), `random_peer` (every left row paired
    with a random other peer row that has a bound soft block; fixed seed per pair and chronology) and `offset_plus1`
    (every peer row + 1). The same pair list feeds the hard pool and the soft path; both dumps go through the repo's
    parser, are restricted to both-covered counters, united with U1 and counted as the headline counts them.
    """
    receipts = load_receipts()
    _, covered = pair_geometry(receipts)
    published = json.loads((RESULTS / "headline.json").read_text())["lists"]["A01"]["pooled"]
    report = dict(
        note=("NEGATIVE CONTROL, not part of PLAN.md: the A0 + A1 pair list with the peer row replaced by a random row, or "
              "shifted by one row, for the hard pool and the soft path together. Credit = coordinates on both-covered "
              "counters that U1 lacks, counted as in headline.json. refused_rows = rows resolve_row refused to pool "
              "(packet conflict, failed union CRC, integrity barrier)."),
        seed=SEED, modes=list(CONTROL_MODES), pairs={}, pooled={}, checks={})
    pooled = {m: Counter() for m in CONTROL_MODES}
    statuses = {m: {"hard": Counter(), "soft": Counter()} for m in CONTROL_MODES}
    sweep = [Counter() for _ in range(SWEEP_SEEDS)]
    dumps_equal_run_json = []
    for pi, (pid, (jl, edo)) in enumerate(PAIRS.items(), start=1):
        if only and pid not in only:
            continue
        cov = set(covered[pid])
        full_all = {n: load_units(FULL / n / "rx" / "transport" / "data_units.npz") for n in (jl, edo)}
        cold_all = {n: load_units(OUT / "cold" / n / "transport" / "data_units.npz") for n in (jl, edo)}
        own_bytes = {du for m in (full_all, cold_all) for u in m.values() for du in u.values()}
        u1, _ = union_units(*(restrict(full_all[n], cov) for n in (jl, edo)))
        sites = {n: Site(OBSERVED / n) for n in (jl, edo)}
        units_by_mode = {m: {"hard": [], "soft": []} for m in CONTROL_MODES}
        per_chronology = {m: {} for m in CONTROL_MODES}
        sweep_units = [[] for _ in range(SWEEP_SEEDS)]
        sweep_refused = [0] * SWEEP_SEEDS
        for ci, (tag, a, b) in enumerate((("left-jl", jl, edo), ("left-edo", edo, jl))):
            left, right = sites[a], sites[b]
            a0, _ = ra.witnessed_pairs(left.rows, right.rows)
            a01 = sorted(a0 + a1_pairs(a0)[0])
            variants = alignment_variants(a01, right.bound, len(right.rows), [SEED, pi, ci])
            recorded = run_record(pid, tag)["lists"]["A01"]
            for mode in CONTROL_MODES:
                pairs = variants[mode]
                tested = tested_pairs(left.rows, right.rows, pairs)
                cand, fail = dd.soft_candidates(tested, left.bound, right.bound, decoder)
                outputs = control_outputs(left.rows, right.rows, pairs, cand, OUT / CONTROL_SUBDIR / pid / tag / mode)
                valid = [dd.data_unit(ra.valid_packets(c)) for c in cand.values()]
                record = dict(pairs=len(pairs), tested=len(tested), soft_decoded_rows=len(cand),
                              skip_reasons=dict(Counter(fail.values())),
                              valid_candidate_rows=sum(du is not None for du in valid),
                              valid_candidate_rows_with_bytes_in_no_receiver=sum(du is not None and du not in own_bytes
                                                                                 for du in valid))
                for name, (units, summary) in outputs.items():
                    units = restrict(units, cov)
                    units_by_mode[mode][name].append(units)
                    record[name] = dict(summary, left_units_lost=sum(k not in units for k in restrict(full_all[a], cov)))
                    statuses[mode][name].update(summary["statuses"])
                if mode == "true":
                    dumps_equal_run_json.append(dict(
                        pair=pid, chronology=tag,
                        hard=record["hard"]["dump_sha256"] == recorded["hard_dump_sha256"],
                        soft=record["soft"]["dump_sha256"] == recorded["soft_dump_sha256"]))
                per_chronology[mode][tag] = record
                print(f"[{pid}] {tag} {mode}: {len(pairs)} pairs, {len(cand)} soft decodes", file=sys.stderr, flush=True)
            for n in range(SWEEP_SEEDS):         # more random draws, hard pool only (no decoder needed)
                drawn = random_peer_pairs(a01, right.bound, [SEED, pi, ci, 1 + n])
                units, summary = control_outputs(left.rows, right.rows, drawn, None, OUT / CONTROL_SUBDIR / pid / tag / "sweep",
                                                 names=("hard",))["hard"]
                sweep_units[n].append(restrict(units, cov))
                sweep_refused[n] += summary["refused_rows"]
        for mode in CONTROL_MODES:
            hard = credit_over_u1(u1, units_by_mode[mode]["hard"], own_bytes)
            soft = credit_over_u1(u1, units_by_mode[mode]["soft"], own_bytes)
            item = dict(credited_hard_pool=hard["credited"], credited_soft=soft["credited"],
                        credited_soft_with_new_bytes=soft["credited_with_new_bytes"],
                        coordinate_conflicts_hard_pool=hard["conflicts"], coordinate_conflicts_soft=soft["conflicts"],
                        chronologies=per_chronology[mode])
            if mode in BROKEN_MODES:
                item["credited_soft_coordinates_counter_phase_bytes_already_in_a_receiver"] = soft["coordinates"]
            report["pairs"].setdefault(pid, {})[mode] = item
            counts = pooled[mode]
            counts.update(credited_hard_pool=hard["credited"], credited_soft=soft["credited"],
                          credited_soft_with_new_bytes=soft["credited_with_new_bytes"],
                          coordinate_conflicts_hard_pool=hard["conflicts"], coordinate_conflicts_soft=soft["conflicts"])
            for rec in per_chronology[mode].values():
                counts.update(pairs=rec["pairs"], tested=rec["tested"], soft_decoded_rows=rec["soft_decoded_rows"],
                              valid_candidate_rows=rec["valid_candidate_rows"],
                              valid_candidate_rows_with_bytes_in_no_receiver=rec["valid_candidate_rows_with_bytes_in_no_receiver"])
                for name in ("hard", "soft"):
                    counts.update({f"refused_rows_{name}": rec[name]["refused_rows"],
                                   f"parser_conflicts_{name}": rec[name]["parser_conflicts"],
                                   f"left_units_lost_{name}": rec[name]["left_units_lost"]})
            if mode == CONTROL_MODES[-1]:
                for n in range(SWEEP_SEEDS):
                    credit = credit_over_u1(u1, sweep_units[n], own_bytes)
                    sweep[n].update(credited_hard_pool=credit["credited"], credited_with_new_bytes=credit["credited_with_new_bytes"],
                                    coordinate_conflicts=credit["conflicts"], refused_rows=sweep_refused[n])
    for mode in CONTROL_MODES:
        report["pooled"][mode] = dict(pooled[mode], resolve_row_statuses={n: dict(c) for n, c in statuses[mode].items()})
    report["random_peer_seed_sweep"] = dict(
        note=("random_peer redrawn with SWEEP_SEEDS further seeds ([seed, pair, chronology, n]), hard pool only: the soft "
              "path is not decoded here (it adds nothing over the hard pool under the committed random_peer draw)."),
        seeds=SWEEP_SEEDS, per_seed=[dict(c) for c in sweep],
        max_credited_hard_pool=max((c["credited_hard_pool"] for c in sweep), default=0),
        max_credited_with_new_bytes=max((c["credited_with_new_bytes"] for c in sweep), default=0),
        seeds_crediting_zero=sum(c["credited_hard_pool"] == 0 for c in sweep),
        min_refused_rows=min((c["refused_rows"] for c in sweep), default=0))
    broken = [report["pooled"][m] for m in BROKEN_MODES]
    full_run = not only
    report["checks"] = dict(
        all_pairs_run=full_run,
        true_list_reproduces_headline=(full_run and report["pooled"]["true"]["credited_soft"] == published["gained_over_u1"]
                                       and report["pooled"]["true"]["credited_hard_pool"] == published["hard_pool_gained_over_u1"]),
        true_list_dumps_equal_run_json=dict(all=all(d["hard"] and d["soft"] for d in dumps_equal_run_json),
                                            detail=dumps_equal_run_json),
        true_list_refused_rows=report["pooled"]["true"]["refused_rows_hard"] + report["pooled"]["true"]["refused_rows_soft"],
        broken_lists_credit_zero_units=all(b["credited_hard_pool"] == 0 and b["credited_soft"] == 0
                                           and b["credited_soft_with_new_bytes"] == 0 for b in broken),
        broken_lists_credited_soft_units={m: report["pooled"][m]["credited_soft"] for m in BROKEN_MODES},
        broken_lists_credited_soft_units_with_new_bytes={m: report["pooled"][m]["credited_soft_with_new_bytes"]
                                                         for m in BROKEN_MODES},
        true_list_credited_soft_units=report["pooled"]["true"]["credited_soft"],
        broken_lists_trip_the_conflict_counter=all(b["refused_rows_hard"] > 0 and b["refused_rows_soft"] > 0 for b in broken),
        random_peer_loses_units_or_conflicts=(report["pooled"]["random_peer"]["left_units_lost_soft"]
                                              + report["pooled"]["random_peer"]["parser_conflicts_soft"]
                                              + report["pooled"]["random_peer"]["coordinate_conflicts_soft"]) > 0)
    return report


# ---------------------------------------------------------------- evidence for A1 other than the leave-one-out

def phase_row_classes(rows):
    """(phase - row index) mod 3 over the rows with a valid packet 0, which carries the DU phase (byte 1, high nibble).

    Returns (summary, most common class). One class and no change point means the receiver emitted exactly one row per
    frame for as long as the packet-0 rows reach (a dropped or inserted row would change the class, unless it is a
    multiple of three rows).
    """
    seq = []
    for i, row in enumerate(rows):
        packet = ra.valid_packets(row).get(0)
        if packet is not None:
            phase = packet[2] >> 4
            seq.append((i, phase, (phase - i) % 3))
    classes = Counter(c for _, _, c in seq)
    changes = [seq[t][0] for t in range(1, len(seq)) if seq[t][2] != seq[t - 1][2]]
    summary = dict(rows_with_valid_packet0=len(seq), classes={str(k): v for k, v in sorted(classes.items())},
                   phase_values={str(k): v for k, v in sorted(Counter(p for _, p, _ in seq).items())},
                   change_points=len(changes), first_change_rows=changes[:10])
    return summary, (classes.most_common(1)[0][0] if classes else None)


def provenance_constants(provenance):
    """3 * counter + phase - row over every provenance entry of a salvage run (key "counter,phase,ordinal" -> [[dump, row]]).

    One value means the parser's absolute frame number advances by exactly one per row everywhere: no row was dropped or
    inserted anywhere in the recording (a stronger statement than the mod-3 one). Returns (summary, most common value).
    """
    values, phase0 = Counter(), Counter()
    for key, entries in provenance.items():
        counter, phase, _ = map(int, key.split(","))
        for _, row in entries:
            values[3 * counter + phase - row] += 1
            if phase == 0:
                phase0[3 * counter - row] += 1
    summary = dict(entries=sum(values.values()), distinct_values=len(values),
                   most_common={str(k): v for k, v in values.most_common(5)},
                   phase0_entries=sum(phase0.values()), phase0_distinct_values=len(phase0))
    return summary, (values.most_common(1)[0][0] if values else None)


def anchor_gaps(a0):
    """Row gaps (left rows) between consecutive A0 anchors: A1 can fill a row only once the next anchor has arrived."""
    anchors = sorted(a0)
    return [i2 - i1 for (i1, _), (i2, _) in zip(anchors, anchors[1:])]


def a1_row_evidence(left_rows, right_rows, extra):
    """What the hard decisions say about the A1 rows themselves: is there any direct packet check of the pairing?"""
    counts = Counter(rows=len(extra))
    for i, j in extra:
        a, b = ra.valid_packets(left_rows[i]), ra.valid_packets(right_rows[j])
        same = a.keys() & b.keys()
        counts["rows_with_a_valid_packet_at_both_receivers"] += int(bool(a) and bool(b))
        counts["rows_with_the_same_ordinal_valid_at_both_receivers"] += int(bool(same))
        counts["same_ordinal_bytes_equal"] += int(bool(same) and all(a[q] == b[q] for q in same))
        counts["same_ordinal_bytes_differ"] += int(any(a[q] != b[q] for q in same))
    return dict(counts)


def tail_fill_unique(units, counters):
    """(complete groups whose 3 x 16 tail bytes have exactly one fill candidate, complete groups tested)."""
    unique = tested = 0
    for c in counters:
        if all((c, q) in units for q in range(3)):
            tails = np.array([list(units[c, q][698:714]) for q in range(3)], dtype=np.uint8)
            tested += 1
            unique += len(tf.fill_candidates(tails)) == 1
    return unique, tested


def shuffled_tail_fill_unique(units, counters, seed):
    """Negative control: phase 0 of group c with phases 1 and 2 taken from two other, different groups of `counters`."""
    counters = sorted(counters)
    rng = np.random.default_rng(seed)
    mixed = {}
    for n, c in enumerate(counters):
        others = counters[:n] + counters[n + 1:]
        if len(others) < 2:
            continue
        c1, c2 = (others[int(i)] for i in rng.choice(len(others), 2, replace=False))
        mixed.update({(c, 0): units[c, 0], (c, 1): units[c1, 1], (c, 2): units[c2, 2]})
    return tail_fill_unique(mixed, counters)


def a1_evidence():
    """Evidence for the A1 pairing that does not go through the leave-one-out (which is tautological: one offset per pair)."""
    _, covered = pair_geometry(load_receipts())
    rows = {n: ra.parse_msc((OBSERVED / n / "msc.bin").read_bytes()) for n in JL + EDO}
    phase, constant, recordings = {}, {}, {}
    for n in JL + EDO:
        summary, phase[n] = phase_row_classes(rows[n])
        provenance, constant[n] = provenance_constants(json.loads((OUT / "cold" / n / "transport" / "provenance.json").read_text()))
        recordings[n] = dict(phase_minus_row_mod_3=summary, salvage_provenance_3c_plus_phase_minus_row=provenance)
    report = dict(
        note=("Evidence for A1 other than the leave-one-out. phase_minus_row_mod_3: per recording, the (phase - row) mod 3 "
              "class of every row with a valid packet 0. salvage_provenance: 3 * counter + phase - row over every provenance "
              "entry of the cold salvage. tail_fill: share of complete groups whose 48 tail bytes have exactly one "
              "tail_fill_audit.fill_candidates hit (an independent content check of assembled groups)."),
        recordings=recordings, pairs={}, tail_fill={})
    for pid, (jl, edo) in PAIRS.items():
        a0, _ = ra.witnessed_pairs(rows[jl], rows[edo])
        extra, _ = a1_pairs(a0)
        offsets = Counter(j - i for i, j in a0)
        gaps = anchor_gaps(a0)
        item = dict(a0_offsets={str(k): v for k, v in offsets.items()},
                    row_offset_from_phase_class=(phase[jl] - phase[edo]) % 3,
                    a0_offset_mod_3=next(iter(offsets)) % 3 if len(offsets) == 1 else None,
                    row_offset_from_counter_constants=constant[jl] - constant[edo],
                    counter_constants_equal_a0_offset=len(offsets) == 1 and constant[jl] - constant[edo] in offsets,
                    max_anchor_gap_rows=max(gaps, default=0), max_anchor_gap_s=max(gaps, default=0) * FRAME_S,
                    a1_rows=a1_row_evidence(rows[jl], rows[edo], extra))
        item["phase_class_consistent_with_a0_offset"] = item["row_offset_from_phase_class"] == item["a0_offset_mod_3"]
        report["pairs"][pid] = item
    report["max_anchor_gap_rows_over_pairs"] = max(p["max_anchor_gap_rows"] for p in report["pairs"].values())
    report["max_anchor_gap_s_over_pairs"] = report["max_anchor_gap_rows_over_pairs"] * FRAME_S
    report["all_recordings_one_phase_class_and_no_change_point"] = all(
        len(r["phase_minus_row_mod_3"]["classes"]) == 1 and r["phase_minus_row_mod_3"]["change_points"] == 0
        for r in recordings.values())
    report["all_recordings_one_counter_constant"] = all(r["salvage_provenance_3c_plus_phase_minus_row"]["distinct_values"] == 1
                                                         for r in recordings.values())
    for listname in LISTS:
        total = Counter()
        for pi, (pid, (jl, edo)) in enumerate(PAIRS.items(), start=1):
            cov = set(covered[pid])
            u1, _ = union_units(*(restrict(load_units(FULL / n / "rx" / "transport" / "data_units.npz"), cov) for n in (jl, edo)))
            soft, _ = union_units(u1, *(restrict(load_units(OUT / pid / tag / listname / "soft" / "transport" / "data_units.npz"), cov)
                                        for tag in ("left-jl", "left-edo")))
            old = complete_groups(u1)
            new = sorted(complete_groups(soft) - old)
            u1_unique, u1_n = tail_fill_unique(u1, sorted(old))
            new_unique, new_n = tail_fill_unique(soft, new)
            neg_unique, neg_n = shuffled_tail_fill_unique(soft, new, [SEED, pi])
            total.update(u1_unique=u1_unique, u1_groups=u1_n, new_unique=new_unique, new_groups=new_n,
                         shuffled_unique=neg_unique, shuffled_groups=neg_n)
        report["tail_fill"][listname] = dict(total, u1_rate=ratio(total["u1_unique"], total["u1_groups"]),
                                             new_rate=ratio(total["new_unique"], total["new_groups"]),
                                             shuffled_rate=ratio(total["shuffled_unique"], total["shuffled_groups"]))
    return report


def jsonable(obj):
    return json.loads(json.dumps(obj, default=str))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("validate-nov28", "sanity", "run", "aggregate", "crosscheck",
                                                  "supplement-iterations", "alignment-control", "a1-evidence"))
    parser.add_argument("--decoder", type=Path, default=DECODER)
    parser.add_argument("--only", nargs="*", help="pair ids (p1..p4) for `run` and `alignment-control`")
    args = parser.parse_args()
    RESULTS.mkdir(exist_ok=True)
    if args.command == "validate-nov28":
        report = validate_nov28(args.decoder.resolve())
        (RESULTS / "validation-nov28.json").write_text(json.dumps(jsonable(report), indent=1) + "\n")
        print(json.dumps({k: report[k] for k in ("pair_set_equals_published", "shifted_candidates_equals_frozen_soft_candidates",
                                                  "every_variant_equals_published_metrics_json")}))
    elif args.command == "sanity":
        report = sanity()
        (RESULTS / "sanity-u1c-vs-u1.json").write_text(json.dumps(jsonable(report), indent=1) + "\n")
        print(json.dumps({n: (r["cold_units"], r["full_units"], r["msc_identical"]) for n, r in report.items()
                          if isinstance(r, dict)}))
    elif args.command == "crosscheck":
        report = crosscheck()
        (RESULTS / "crosscheck.json").write_text(json.dumps(jsonable(report), indent=1) + "\n")
        print(json.dumps(report["all_equal"]), json.dumps({k: report[k]["recomputed"] for k in LISTS}))
    elif args.command == "supplement-iterations":
        report = supplement_iterations(args.decoder.resolve())
        (RESULTS / "supplement-mlc-iterations.json").write_text(json.dumps(jsonable(report), indent=1) + "\n")
        print(json.dumps(report["pooled"]))
    elif args.command == "alignment-control":
        report = alignment_control(args.decoder.resolve(), set(args.only) if args.only else None)
        target = OUT / "alignment-control-partial.json" if args.only else RESULTS / "alignment-negative-control.json"
        target.parent.mkdir(parents=True, exist_ok=True)       # a partial run (--only) never replaces the committed result
        target.write_text(json.dumps(jsonable(report), indent=1) + "\n")
        print(json.dumps(report["checks"]["broken_lists_credit_zero_units"]), json.dumps(report["checks"]))
    elif args.command == "a1-evidence":
        report = a1_evidence()
        (RESULTS / "a1-evidence.json").write_text(json.dumps(jsonable(report), indent=1) + "\n")
        print(json.dumps(report["tail_fill"]))
    elif args.command == "run":
        run_all(args.decoder.resolve(), set(args.only) if args.only else None)
    else:
        aggregate()


if __name__ == "__main__":
    main()
