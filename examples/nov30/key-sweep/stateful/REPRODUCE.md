# Reproduce the stateful family

Results and review corrections are in [../results.md](../results.md); receipts in [../receipts/stateful/](../receipts/stateful/).

```bash
cd "$(git rev-parse --show-toplevel)"
bash examples/nov30/key-sweep/stateful/fetch_kat_sources.sh
S=examples/nov30/key-sweep/stateful; W=work/key-sweep/stateful
gcc -O3 -march=native -pthread $S/tscan.c -o $W/tscan
gcc -O3 -march=native $S/mtsolve.c -o $W/mtsolve
g++ -O2 $S/stdref.cpp -o $W/stdref
javac -d $W/jkat $S/JavaRandomKat.java
cd $S
python3 kat.py                                   # 16 KATs -> work/key-sweep/stateful/kat.json
python3 tseed.py run --threads 1                 # 50 time-seed runs (~35 min on a loaded box)
python3 tseed.py negative && python3 tseed.py summary
python3 mt.py solve                              # 290 GF(2) layouts, real keys (~22 min)
python3 mt.py controls --only mt32_ & python3 mt.py controls --only mt64_   # planted + deranged; resumable, can be split
python3 mt.py direct && python3 mt.py summary
python3 lcg.py && python3 lcg.py negatives 10
python3 report.py                                # -> work/key-sweep/stateful/report.json
```
