# Reproduce the block family

Results and review corrections are in [../results.md](../results.md); receipts in [../receipts/block/](../receipts/block/).

```bash
cd "$(git rev-parse --show-toplevel)"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
bash examples/nov30/key-sweep/block/fetch_kat_sources.sh work/key-sweep/block/kat-src   # untrusted vector sources; checksums in work/key-sweep/block/kat-src.sha256
python3 -I examples/nov30/key-sweep/block/extract_tables.py work/key-sweep/block/kat-src /tmp/tables_check.py && diff /tmp/tables_check.py examples/nov30/key-sweep/block/tables.py
gcc -O3 -maes -msse4.1 -pthread examples/nov30/key-sweep/block/numsweep.c -o work/key-sweep/block/numsweep
nice -n 5 python3 examples/nov30/key-sweep/block/kat.py          # builds work/key-sweep/block/blockc.so; writes kat.json, must print FAILED: []
nice -n 5 python3 examples/nov30/key-sweep/block/sweep_block.py controls
nice -n 5 python3 examples/nov30/key-sweep/block/sweep_block.py dict16    # ~10 min on a loaded box
nice -n 5 python3 examples/nov30/key-sweep/block/sweep_block.py dict8     # ~21 min
nice -n 5 python3 examples/nov30/key-sweep/block/sweep_block.py keyfc
nice -n 5 python3 examples/nov30/key-sweep/block/sweep_hash.py controls
nice -n 5 python3 examples/nov30/key-sweep/block/sweep_hash.py hash
nice -n 5 python3 examples/nov30/key-sweep/block/sweep_hash.py hmac
nice -n 5 python3 examples/nov30/key-sweep/block/sweep_hash.py rc4
nice -n 5 python3 examples/nov30/key-sweep/block/sweep_trailer.py controls
nice -n 5 python3 examples/nov30/key-sweep/block/sweep_trailer.py run     # ~10 min
python3 examples/nov30/key-sweep/block/sweep_numeric.py aes 1 8 1
python3 examples/nov30/key-sweep/block/sweep_numeric.py sm4 1 8 1
python3 examples/nov30/key-sweep/block/sweep_numeric.py aes 9 10 1        # ~27 min single thread
python3 examples/nov30/key-sweep/block/sweep_numeric.py aes 9 9 2 work/key-sweep/block/control_numeric_aes_9_planted.json 830165927
python3 examples/nov30/key-sweep/block/report.py                          # writes work/key-sweep/block/report.json
(Run at most two of these at once.)
```
