# Validating a large within-symbol pilot-spacing correction

A receiver can measure the spacing of the three DRM reference carriers even when irregular symbol boundaries interrupt the elapsed guard clock. On six independently authored, signed ADC recordings, the pilot-spacing fallback recovered **+449.35 and −449.40 ppm for injected +450 and −450 ppm**. It abstained on all four falsifying controls. Applying it to the nine previously registered field recordings produced zero new selections. The original 6140 kHz file motivated the fallback thresholds and is reported separately. [Frozen rule and fixtures](protocol.md) · [Measured gates and hashes](results.json)

| 192-second authored RF | ADC sample rate | Early / late wide-pair spacing (ppm) | Selected correction |
| --- | ---: | ---: | --- |
| +450 ppm, 50 extended guards | 22,050 Hz | +449.35 / +449.28 | +449.35 ppm |
| −450 ppm, 50 extended guards | 48,000 Hz | −449.40 / −449.41 | −449.40 ppm |
| Common tuning change alone | 22,050 Hz | +0.02 / −0.05 | Abstained |
| −450 ppm and middle pilot shifted +0.28 Hz | 48,000 Hz | −449.33 / −449.32 | Abstained |
| +450 ppm early, −450 ppm late | 44,100 Hz | +449.25 / −449.41 | Abstained |
| Variable guard length alone | 22,050 Hz | +0.00 / −0.01 | Abstained |

The positive recordings changed transmitted guard lengths by whole reference-pilot cycles at 50 individual boundaries. Both had zero uninterrupted 24–96-second guard timing pairs in either half. The biased-middle fixture had a stable wide-pair estimate, but its early adjacent-pair medians were −262.29 and −823.45 ppm, so it failed the three-carrier consistency check. The signed output of the production estimator agreed with the independent decision on all six controls. [Fixture generator and independent gate](controls.py)

The production survey reread all nine actual transfer recordings. All six per-half pair counts matched the frozen RF results for each source, with a maximum median difference of 7.11 × 10⁻¹⁵ ppm. Eight recordings abstained. The Daegu March 16 recording took its already qualified conventional route at +74.81 ppm. The earlier member recording likewise kept its guard-based −13.26 ppm. On the original 6140 IQ the early 750–3000 Hz spacing gave −450.94 ppm, the late half gave −452.70 ppm, and all six pair estimates passed the fallback. This source was already known when its thresholds were selected. [Transfer source registrations and RF measurements](../transfer/README.md) · [Per-source decisions](results.json) · [Independent production replays](transfer-replay.json)

## Where the 6140 receiver gained data

The measured sign added **245 fully supported 22-octet words** on the original 6140 recording. The inverted sign added 37. Known source-time bounds place 155 measured-sign words in the later 160-second spectral interval, where the inverse added seven. Another 60 measured-sign words appear after 304 seconds, beyond the last complete pilot-measurement window. The correction value came only from the first nine 16-second windows. The following ten windows also determined whether the fallback passed. [Native receiver comparison](../guard-harmonics/pilot-native.json) · [Timing and prior coverage](timing.json)

| Source interval | Measured sign, added packets / DUs / groups / words | Inverted sign, added packets / DUs / groups / words |
| --- | ---: | ---: |
| Early, 0–144 s | 6 / 1 / 0 / 30 | 6 / 1 / 0 / 30 |
| Held for timing agreement, 144–304 s | 31 / 8 / 1 / 155 | 1 / 1 / 0 / 7 |
| After last whole window, 304 s to end | 12 / 3 / 1 / 60 | 0 / 0 / 0 / 0 |
| **Total** | **49 / 12 / 2 / 245** | **7 / 2 / 0 / 37** |

The existing targeted-restart study places the first received native word between 0.4 and 3.6 seconds into the IQ. Every attributed packet, unit, group or word fit within its interval over that range at the nominal 20 ms word duration. The independent guard-harmonic study measured apparent elapsed-clock rates as large as 1,430 ppm. As a sensitivity check, widening the elapsed duration by ±2,000 ppm leaves the early and held-late counts unchanged. Of the 60 nominal terminal words, 29 remain definitely after 304 seconds and 31 straddle that boundary. The standard receiver rose from 9,512 to 9,757 supported words. The stronger research assembly had 9,572 words from extra restart windows. Its additions and the measured-sign additions were disjoint. Combining their separately verified coordinates gives 1,965 packets, 480 complete units, 137 complete groups and **9,817 supported words**. The inverted-sign counterpart gives 1,923 packets, 470 units, 135 groups and 9,609 words. Every complete unit in these counts already had a full native CRC receipt. [Prior restart coverage](../../targeted/README.md) · [Guard-harmonic measurements](../guard-harmonics/broadcast.json) · [Coordinate comparison](time_split.py)

Run the studies from the repository root with the prior input/transport receipts prepared. The authored signals use temporary RAM storage.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
study=examples/receiver-control/fade-recovery/sample-clock/pilot-spacing-controls
python -B "$study/controls.py"
python -B "$study/replay_transfer.py"
python -B "$study/time_split.py"
```
