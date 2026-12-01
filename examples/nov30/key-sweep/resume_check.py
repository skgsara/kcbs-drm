"""Checks before resuming the seed scan in a fresh container (2026-11-30 resume).

    python resume_check.py OUT.json [--threads 1]

1. The rebuilt corpus has the registered SHA-256, and `targets()` equals the committed receipts/seedscan/targets.json.
2. `seedscan --selftest` passes selftest.py (0 mismatches).
3. For every generator, `plant()` gives the committed plant (finished generators), and seedscan finds the planted key
   (all 16 bytes, planted seed, extraction and offset) in a 2^20-seed window around the planted seed, with the same
   real targets as the full run. The window's time gives a rough estimate of the full 2^32 run.
"""
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_seedscan as rs  # noqa: E402

CORPUS_SHA = 'dc96366119f4d9cf9edc5cc18d92953c172511388df6e4a596b2a175ad5934bf'
W = 1 << 20


def main(out, threads):
    rec = HERE / 'receipts/seedscan'
    corpus_sha = hashlib.sha256((rs.ROOT / 'work/key-sweep/corpus.npz').read_bytes()).hexdigest()
    real = rs.targets()
    st = subprocess.run([sys.executable, str(HERE / 'selftest.py'), str(rs.BIN)], capture_output=True, text=True)
    rows = []
    for g in rs.GENS:
        p = rs.plant(g)
        prior = rec / f'{g}.json'
        lo = max(0, p['seed'] - W // 2)
        hi = min(1 << 32, lo + W)
        t0 = time.time()
        r = subprocess.run([str(rs.BIN), g, str(threads), str(lo), str(hi), p['hex']] + [t['hex'] for t in real],
                           capture_output=True, text=True, check=True)
        dt = time.time() - t0
        hits = [line.split() for line in r.stdout.splitlines() if line.strip()]
        found = any(h[4] == '0' and int(h[5]) == 16 and int(h[3]) == p['seed'] and h[1] == p['extraction']
                    and int(h[2]) == p['offset'] for h in hits)
        real_hits = [h for h in hits if h[4] != '0']
        rows.append(dict(generator=g, planted=p,
                         plant_equals_committed=json.loads(prior.read_text())['planted'] == p if prior.exists() else None,
                         window=[lo, hi], planted_found=found, planted_lines=sum(h[4] == '0' for h in hits),
                         real_candidates=len(real_hits), longest_real_match=max((int(h[5]) for h in real_hits), default=0),
                         full_real_matches=[h for h in real_hits if int(h[5]) == 16],
                         window_seconds=round(dt, 2), threads=threads,
                         est_full_hours_3_threads=round(dt * threads / 3 * (1 << 32) / W / 3600, 2)))
        print(g, 'planted_found', found, flush=True)
    result = dict(corpus_sha256=corpus_sha, corpus_sha_matches_protocol=corpus_sha == CORPUS_SHA,
                  targets_equal_committed=real == json.loads((rec / 'targets.json').read_text()),
                  seedscan_sha256=hashlib.sha256(rs.BIN.read_bytes()).hexdigest(),
                  seedscan_c_sha256=hashlib.sha256((HERE / 'seedscan.c').read_bytes()).hexdigest(),
                  selftest_returncode=st.returncode, selftest_last_line=st.stdout.strip().splitlines()[-1],
                  window_seeds=W, generators=rows,
                  all_planted_found=all(r['planted_found'] for r in rows),
                  committed_plants_reproduced=all(r['plant_equals_committed'] is not False for r in rows))
    Path(out).write_text(json.dumps(result, indent=1))
    print(json.dumps({k: v for k, v in result.items() if k != 'generators'}, indent=1))
    sys.exit(0 if result['all_planted_found'] and result['corpus_sha_matches_protocol'] and result['targets_equal_committed']
             and st.returncode == 0 and result['committed_plants_reproduced'] else 1)


if __name__ == '__main__':
    main(sys.argv[1], int(sys.argv[sys.argv.index('--threads') + 1]) if '--threads' in sys.argv else 1)
