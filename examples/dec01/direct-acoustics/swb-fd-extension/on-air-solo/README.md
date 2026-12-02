# November 19 solo coverage at the fixed clock

The 8.4-second solo passage supplied **zero FD-BWE spectral envelopes across 420 native slots**. The earlier receiver study found 419 observed programme words in this interval. None contributed a class or a pair of measured 6.15–6.55 and 7.15–7.55 kHz levels to the frozen field export. The comparison required 20 distinct eligible coordinates, so it ended at the coverage check, before either comparison waveform was opened. The passage supplies no measurement of high-band agreement at this clock. [Coverage receipt](coverage.json) · [Earlier playback and reference timing](../../nov19-duet/received-period/fixed-clock/README.md)

The nominated historical-frame-zero coordinate was 2,597,316,839. Adding 2,940 words fixed the tested start at 2,597,319,779, independently of this count. The earlier 217.56-second performance placement and the historical WAV’s position inside its MP3 were comparison inputs reserved for a qualifying reception. [Frozen protocol](protocol.md) · [Clock provenance](../../nov19-duet/received-period/time-sources.md)

To reproduce the native-only count from the already exported 17:31:39 receiver fields, run the following from the repository root. The command uses NumPy and writes to a new path.

```sh
s=examples/dec01/direct-acoustics/swb-fd-extension/on-air-solo
python -B "$s/coverage.py" work/solo-high-band-check.json
cmp work/solo-high-band-check.json "$s/coverage.json"
```
