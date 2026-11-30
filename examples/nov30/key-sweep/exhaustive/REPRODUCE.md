# Reproduce the exhaustive family

Results and review corrections are in [../results.md](../results.md); receipts in [../receipts/exhaustive/](../receipts/exhaustive/).

Steps:
1. `cd "$(git rev-parse --show-toplevel)"`
2. `python3 -I examples/nov30/key-sweep/exhaustive/gen_sbox.py work/key-sweep/exhaustive/kat-src/draft-ribose-cfrg-sm4-10.txt work/key-sweep/exhaustive/sm4_sbox.h`
3. `gcc -O3 -march=native -pthread -I work/key-sweep/exhaustive examples/nov30/key-sweep/exhaustive/exh.c -o work/key-sweep/exhaustive/exh`
4. `cd examples/nov30/key-sweep/exhaustive && python3 kat.py`
5. Controls: `python3 sweep.py control aes o0` and `python3 sweep.py control sm4 o0`
6. Smoke runs: `python3 sweep.py smoke aes r4` and `python3 sweep.py smoke sm4 hexl2`
7. Reverse-role smoke: `python3 reverse.py --rows 30`
8. Full family (sequential, 2 threads, nice 5): `bash driver.sh work/key-sweep/exhaustive/steps.txt work/key-sweep/exhaustive/driver.log`. This runs, in order: control and run for aes on o0, o12, r4, o4, o8, hexl, hexu, hexl2, hexu2; then `reverse.py` (queued right after aes o0); then sm4 on o0, o12, r4, hexl, hexu, o4, o8, hexl2, hexu2. Individual steps can be run as `python3 sweep.py run aes o0`.
9. Aggregate: `python3 report.py`, which writes work/key-sweep/exhaustive/summary.json.

Note: the driver is probably still running in the background (started 2026-11-30 03:53 UTC with nohup). Stop it with `pkill -f exhaustive/driver.sh; pkill -f 'exh run'`. To pick up results, re-run `report.py` after it finishes. Completed steps are listed in steps.txt.done.
