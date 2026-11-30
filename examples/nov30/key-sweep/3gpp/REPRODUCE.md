# Reproduce the 3gpp family

Results and review corrections are in [../results.md](../results.md); receipts in [../receipts/3gpp/](../receipts/3gpp/).

```bash
cd "$(git rev-parse --show-toplevel)"; R=work/key-sweep/3gpp; S=examples/nov30/key-sweep/3gpp

# 1. Reference documents. They are already staged in $R/refs, with SHA-256 recorded in $R/kat.json:
#    ETSI TS 133401 v19.2.0, 135202/135203 v19.0.0 (etsi.org/deliver);
#    GSMA eea3eia3testdatav11.pdf, eea3eia3zucv16.pdf, snow3gspec.pdf, uea2uia2d1v21.pdf;
#    rfc-editor rfc3711/1321/3174/6234; ietf draft-sca-cfrg-sm3-02;
#    refs/transcribed/ = DPDK ddb3b0c4 test_cryptodev_snow3g_test_vectors.h and CryptoMobile 0857cbbf test/test_CM.py.
for f in $R/refs/*.pdf; do pdftotext -layout $f ${f%.pdf}.txt; done

# 2. Tables and build
python3 $S/gen_tables.py $R/refs $S/tables.h
gcc -O3 -march=native -fopenmp -shared -fPIC -o $R/libgpp.so $S/gpp.c
gcc -O3 -march=native -fopenmp -o $R/eea2_int32 $S/eea2_int32.c

# 3. KATs (each exits nonzero on failure)
python3 $S/kat.py $R/libgpp.so $R/refs $R/kat.json
python3 $S/refcheck.py $R/libgpp.so $R/refs $R/refcode $R/refcheck.json

# 4. Dictionary sweep (about 43 min) and integer-key scan (about 34 min)
nice -n 5 python3 $S/sweep.py $R/libgpp.so $R/kat.json $R --threads 2
nice -n 5 python3 $S/int32.py $R/eea2_int32 $R/libgpp.so $R/refs $R/int32.json --threads 2
```
