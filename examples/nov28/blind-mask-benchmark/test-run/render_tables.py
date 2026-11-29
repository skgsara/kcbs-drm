#!/usr/bin/env python3
"""Render the sealed TEST report tables from report.json.

Reads only the aggregate run report (no truth, no predictions) and prints
markdown tables. Usage:

    python3 render_tables.py [report.json] > tables.md
"""
import json
import sys
from pathlib import Path

PATH = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("report.json")
R = json.loads(PATH.read_text())
RES = R["results"]

METHODS = ["params", "learned-disc", "rule-prior", "acoustic", "ModePrior", "uniform"]
CLAIM_METHODS = ["params", "learned-disc", "rule-prior", "acoustic"]
CAPTURES = [k for k in R["rows"] if k.startswith("capture:")]
ROLEJ = [k for k in R["rows"] if k.startswith("role_j:")]
OTHER_ROWS = ["strict", "copy_contradicted_excluded", "audited_label",
              "stratum:0x5x", "stratum:other", "acoustic_subsample", "acoustic_completed"]


def f(x, n=3):
    return "—" if x is None else f"{x:.{n}f}"


def ci(v, n=3):
    return "—" if not v or v[0] is None else f"[{v[0]:.{n}f}, {v[1]:.{n}f}]"


def cnt(u):
    if u["called"] == 0:
        return "0/0"
    return f"{u['called']:,}/{int(u['correct']):,}"


def readout_row(m):
    return "acoustic_completed" if m == "acoustic" else "pooled"


def primary_table():
    out = ["| method | readout row | items | top-1 [95% CI] | log2 loss [95% CI] | Δlog2 vs ModePrior [95% CI] "
           "| bits @T995 called/correct | precision (CP95 lower) | bits/group [95% CI] "
           "| bytes @T995 called/correct | precision (CP95 lower) |",
           "|---|---|---|---|---|---|---|---|---|---|---|"]
    for m in METHODS:
        row = readout_row(m)
        x = RES[m]["rows"][row]
        b = x["bootstrap95"]
        bits, byts = x["0.995"]["bits"], x["0.995"]["bytes"]
        vs = RES[m]["vs_modeprior"].get(row) if m != "ModePrior" else None
        vs_s = "—" if not vs else f"{vs['diff_log2']:+.3f} {ci(vs['diff_ci95'])}"
        out.append(
            f"| {m} | {row} | {x['items']:,} | {f(x['top1'])} {ci(b['top1'])} | {f(x['mean_log2_loss'])} {ci(b['log2'])} "
            f"| {vs_s} | {cnt(bits)} | {f(bits['precision'], 4)} ({f(bits['cp95_lower'], 4)}) "
            f"| {f(bits['bits_per_group'], 2)} {ci(b['bits_per_group@0.995'], 2)} "
            f"| {cnt(byts)} | {f(byts['precision'], 4)} ({f(byts['cp95_lower'], 4)}) |")
    return "\n".join(out)


def secondary_table():
    out = ["| method | readout row | bits @T98 called/correct | precision (CP95 lower) | bits/group "
           "| bytes @T98 called/correct | precision (CP95 lower) |",
           "|---|---|---|---|---|---|---|"]
    for m in METHODS:
        row = readout_row(m)
        x = RES[m]["rows"][row]
        bits, byts = x["0.98"]["bits"], x["0.98"]["bytes"]
        out.append(f"| {m} | {row} | {cnt(bits)} | {f(bits['precision'], 4)} ({f(bits['cp95_lower'], 4)}) "
                   f"| {f(bits['bits_per_group'], 2)} | {cnt(byts)} | {f(byts['precision'], 4)} ({f(byts['cp95_lower'], 4)}) |")
    return "\n".join(out)


def decisions_table():
    d = R["decisions"]
    out = ["| method | row | unit | called | correct | precision | CP95 lower | verdict | claim |",
           "|---|---|---|---|---|---|---|---|---|"]
    for m, v in d["methods"].items():
        for unit in ("bits", "bytes"):
            u = v[unit]
            out.append(f"| {m} | {v['row']} | {unit} | {u['called']:,} | {int(u['correct']):,} | {f(u['precision'], 4)} "
                       f"| {f(u['cp95_lower'], 4)} | {u['verdict']} | {u['claim']} |")
    p = d["params_top1"]
    out.append(f"| params | pooled | top-1 | — | — | {f(p['value'], 4)} | — | {p['verdict']} | {p['claim']} |")
    return "\n".join(out)


def leakage_table():
    out = ["| method | control | items predicted | top-1 on predicted | top-1 over all 9,015 (missing = 1/256) | flag (> 0.05) |",
           "|---|---|---|---|---|---|"]
    for m, v in R["decisions"]["leakage"].items():
        for c, cv in v["controls"].items():
            x = RES[c]
            out.append(f"| {m} | {c} | {x['provided']:,} | {f(cv['top1_on_provided'], 4)} | {f(x['top1'], 4)} "
                       f"| {'suspect' if cv['suspect'] else 'no'} |")
    return "\n".join(out)


def by_row_table(rows, label):
    out = [f"| {label} | items | " + " | ".join(f"{m} top-1" for m in METHODS[:4]) + " | ModePrior top-1 "
           "| params bits/group @T995 (prec.) | params bytes @T995 | params Δlog2 vs ModePrior |",
           "|---|---|" + "---|" * 4 + "---|---|---|---|"]
    for row in rows:
        p = RES["params"]["rows"][row]
        bits, byts = p["0.995"]["bits"], p["0.995"]["bytes"]
        vs = RES["params"]["vs_modeprior"][row]
        cells = []
        for m in METHODS[:4] + ["ModePrior"]:
            x = RES[m]["rows"][row]
            if m == "acoustic" and x["missing"]:
                cells.append(f"({f(x['top1_on_provided'])} on {x['provided']:,})" if x["provided"] else "—")
            else:
                cells.append(f(x["top1"]))
        out.append(f"| {row.split(':', 1)[-1]} | {p['items']:,} | " + " | ".join(cells)
                   + f" | {f(bits['bits_per_group'], 2)} ({f(bits['precision'], 4)}) | {cnt(byts)} "
                   f"| {vs['diff_log2']:+.3f} |")
    return "\n".join(out)


def audit_table():
    out = ["| capture | period declared / estimated (matches) | data units | labelled groups | confirmed "
           "| no informative block | unconfirmed (no witness) | contradicted |",
           "|---|---|---|---|---|---|---|---|"]
    for c, a in R["audit"].items():
        k = a["counts"]
        pe = a["period_estimated"]
        out.append(f"| {c} | {a['period_declared']} / {pe['period']} ({pe['matches']}) | {a['data_units']:,} "
                   f"| {a['labelled']} | {k.get('confirmed', 0)} | {k.get('no_informative_block', 0)} "
                   f"| {k.get('unconfirmed_no_witness', 0)} | {len(a['contradicted'])} |")
    return "\n".join(out)


def hashes_table():
    out = ["| file | SHA-256 |", "|---|---|"]
    out.append(f"| plan.json | `{R['plan_sha256']}` |")
    out.append(f"| truth `{R['truth']['path']}` | `{R['truth']['sha256']}` |")
    out.append(f"| evaluator `{R['evaluator']['path']}` | `{R['evaluator']['sha256']}` |")
    out.append(f"| driver `{R['driver']['path']}` | `{R['driver']['sha256']}` |")
    for m, x in RES.items():
        out.append(f"| predictions `{x['predictions']}` ({m}) | `{x['predictions_sha256']}` |")
    return "\n".join(out)


SECTIONS = [
    ("Decision lines (T(·, 0.995), primary readout)", decisions_table),
    ("Primary numbers (T(·, 0.995))", primary_table),
    ("Secondary numbers (T(·, 0.98))", secondary_table),
    ("Leakage controls", leakage_table),
    ("Per capture", lambda: by_row_table(CAPTURES, "capture")),
    ("Per (role, j)", lambda: by_row_table(ROLEJ, "role, j")),
    ("Other rows", lambda: by_row_table(OTHER_ROWS, "row")),
    ("Audited-label check", audit_table),
    ("Hashes", hashes_table),
]

if __name__ == "__main__":
    print(f"<!-- generated by render_tables.py from report.json (status {R['status']}, created {R['created']}) -->")
    for title, fn in SECTIONS:
        print(f"\n### {title}\n")
        print(fn())
