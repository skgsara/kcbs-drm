"""Decoy negative control for the seed scan (added at the 2026-11-30 resume, after review finding F3).

    python decoy_check.py OUT.json [--threads 1] [--window-log2 25] [--logs DIR] [--gens g1,g2]

The protocol's counter-derangement negative does not apply to the seed scan, which never reads counters. Instead,
for each generator this runs seedscan twice over the same 2^25-seed window: once with the nine real targets and once
with 12 decoy targets (SHA-256 of 'seedscan-decoy-i', first 16 bytes; no relation to the corpus). If the real keys
are not PRNG output, they should collect 4- and 5-byte prefix candidates at the same rate as the decoys, and no
decoy may reach 16 bytes.

With --logs (the full-run hit logs, GEN.txt or GEN.txt.gz), every real-target line inside the window must also be in
the full run's log, and the full log must have no extra line in the window: a consistency check on the full runs.
"""
import hashlib
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_seedscan as rs  # noqa: E402

DECOYS = [hashlib.sha256(f'seedscan-decoy-{i}'.encode()).digest()[:16].hex() for i in range(12)]


def scan(g, lo, hi, targets, threads):
    r = subprocess.run(['nice', '-n', '19', str(rs.BIN), g, str(threads), str(lo), str(hi)] + targets,
                       capture_output=True, text=True, check=True)
    assert f'done {g} {lo}..{hi}' in r.stderr, r.stderr
    return [line.split() for line in r.stdout.splitlines() if line.strip()]


def main(out, threads, w, logs, gens):
    real = [t['hex'] for t in json.loads((HERE / 'receipts/seedscan/targets.json').read_text())]
    rows = []
    for g in gens:
        lo = int.from_bytes(hashlib.sha256(f'seedscan-decoy-window-{g}'.encode()).digest()[:4], 'little') % ((1 << 32) - w)
        hi = lo + w
        rl = scan(g, lo, hi, real, threads)   # target index i = real target i+1 of the full run
        dl = scan(g, lo, hi, DECOYS, threads)
        row = dict(generator=g, window=[lo, hi],
                   real_lines=len(rl), real_per_target=round(len(rl) / len(real), 2),
                   real_lengths=dict(sorted(Counter(int(h[5]) for h in rl).items())),
                   real_by_target=[sum(int(h[4]) == i for h in rl) for i in range(len(real))],
                   decoy_lines=len(dl), decoy_per_target=round(len(dl) / len(DECOYS), 2),
                   decoy_lengths=dict(sorted(Counter(int(h[5]) for h in dl).items())),
                   decoy_by_target=[sum(int(h[4]) == i for h in dl) for i in range(len(DECOYS))],
                   decoy_full_matches=[h for h in dl if int(h[5]) == 16])
        if logs is not None:
            full = rs.read_hits(Path(logs), g)
            if full is None:
                row['full_log_consistent'] = None  # one of the five generators whose hit log was not kept
            else:
                a = sorted((h[1], h[2], h[3], str(int(h[4]) + 1), h[5]) for h in rl)
                b = sorted((h[1], h[2], h[3], h[4], h[5]) for h in full if h[4] != '0' and lo <= int(h[3]) < hi)
                row['full_log_consistent'] = a == b
        rows.append(row)
        print(g, row['real_per_target'], row['decoy_per_target'], row.get('full_log_consistent'), flush=True)
    tr = [sum(r['real_by_target'][i] for r in rows) for i in range(len(real))]
    td = [sum(r['decoy_by_target'][i] for r in rows) for i in range(len(DECOYS))]
    lens_r, lens_d = Counter(), Counter()
    for r in rows:
        lens_r.update({int(k): v for k, v in r['real_lengths'].items()})
        lens_d.update({int(k): v for k, v in r['decoy_lengths'].items()})
    result = dict(seedscan_sha256=hashlib.sha256(rs.BIN.read_bytes()).hexdigest(), window_seeds=w, threads=threads,
                  decoys=DECOYS, generators=rows,
                  real_target_totals=tr, decoy_target_totals=td,
                  real_per_target_mean=round(sum(tr) / len(tr), 2), decoy_per_target_mean=round(sum(td) / len(td), 2),
                  decoy_total_range=[min(td), max(td)],
                  real_totals_inside_decoy_range=sum(min(td) <= x <= max(td) for x in tr),
                  real_lengths=dict(sorted(lens_r.items())), decoy_lengths=dict(sorted(lens_d.items())),
                  decoy_full_matches=sum(len(r['decoy_full_matches']) for r in rows),
                  full_logs_consistent=all(r.get('full_log_consistent') is not False for r in rows))
    Path(out).write_text(json.dumps(result, indent=1))
    print(json.dumps({k: v for k, v in result.items() if k not in ('generators', 'decoys')}, indent=1))
    sys.exit(0 if result['decoy_full_matches'] == 0 and result['full_logs_consistent'] else 1)


if __name__ == '__main__':
    a = sys.argv
    main(a[1], int(a[a.index('--threads') + 1]) if '--threads' in a else 1,
         1 << (int(a[a.index('--window-log2') + 1]) if '--window-log2' in a else 25),
         a[a.index('--logs') + 1] if '--logs' in a else None,
         a[a.index('--gens') + 1].split(',') if '--gens' in a else rs.GENS)
