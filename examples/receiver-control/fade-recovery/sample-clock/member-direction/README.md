# Opposite-sign control on the member IQ

The predicted −13.2576 ppm receiver recovered **eight new packets, two complete data units, one group and 40 directly supported words**. The exact opposite rate, +13.2576 ppm, added **zero** to each of those counts against the identical strongest prior assembly. The eight new packet positions of counter 43,908,104 were absent from both wrong-sign native profiles. The wrong-sign union still contributed independent observations of previously received bytes, with 149,035 checked native witnesses and 67,224 fully supported 22-octet words in total. The wave-rate conversion clipped 197 I/Q components. [Frozen follow-up](protocol.md) · [Wrong-sign receipts and waveform digests](results.json) · [Predicted-rate result](../wide/native.json)

This member-specific direction check was registered after the independent March comparison found that the opposite rate reproduced every corrected native word and 40 others. The two recordings establish different native responses to their independently measured physical clock. [March comparison](../native-transfer/README.md) · [Member listening excerpt](../wide/member-43908104-stable-12s.flac)

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TMPDIR=/dev/shm python -B examples/receiver-control/fade-recovery/sample-clock/member-direction/replay_opposite.py
```
