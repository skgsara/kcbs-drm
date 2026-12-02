# Additional Dream acquisition starts on short recordings

Starting the receiver at fixed offsets within the same IQ recovered five additional CRC-valid data units on the November 19 17:09:40 recording. The initial trial improved one of four recordings and missed its two-source gate. We then registered the same schedule on the first 54 seconds of three other source recordings. All three recovered additional packets and at least one additional data unit. Every trial was run twice. The receiver now uses these starts with `--reacquire`. [Original protocol](protocol.md) · [Prospective prefix protocol](prefix-protocol.md) · [Replay counts and hashes](results.json)

| Source | Duration, s | Assigned packets, before → after | Valid data units | Three-phase groups | Slots with all 22 directly carried octets |
|---|---:|---:|---:|---:|---:|
| November 19, 17:00:52 CS8 | 53.70 | 52 → 52 | 13 → 13 | 2 → 2 | 260 → 260 |
| November 19, 17:09:40 CS8 | 68.80 | 578 → 596 | 143 → 148 | 45 → 47 | 2,888 → 2,979 |
| November 27, 3205 kHz WAV | 30.00 | 268 → 268 | 67 → 67 | 22 → 22 | 1,340 → 1,340 |
| November 27, 6140 kHz WAV | 30.00 | 268 → 268 | 67 → 67 | 22 → 22 | 1,340 → 1,340 |
| November 15, 3205 kHz WAV prefix | 54.00 | 458 → 483 | 113 → 120 | 35 → 38 | 2,288 → 2,414 |
| `6140you.wav` prefix, acquisition date unconfirmed | 54.00 | 381 → 392 | 95 → 96 | 29 → 29 | 1,905 → 1,959 |
| November 19, 17:31:39 CS8 prefix | 54.00 | 459 → 474 | 114 → 118 | 36 → 38 | 2,294 → 2,370 |

Each row uses a single source. The three prefixes contain exactly the first 54 seconds of the original native samples. Filtering and resampling consume only this interval. The two November 27 frequencies are simultaneous receptions of the same transmission, each decoded independently. On the first four inputs the prior three whole-file estimators and any former 64-second restarts form the baseline. On the prefix inputs the baseline uses the three whole-file estimators.

On inputs lasting 20–72 seconds inclusive, Wiener with one MLC iteration and linear-time with two iterations restart at 1.25, 3.5, 6, 18, 30, 42 and 54 seconds if at least 12 seconds remain. Each run consumes up to 64 seconds. The existing overlapping 64-second schedule also applies when the recording exceeds 64 seconds. Source ranges in the report are half-open integer native sample coordinates, with the fractional starts rounded to the nearest sample (ties to even). The centered, potentially resampled Dream input has a separate sample clock recorded in each RF manifest. A service counter is assigned from the received transport evidence.

To contribute, a run must identify A00002 on FAC, pass the native 182-byte packet CRC and support the assigned counter, phase and packet position. A complete 716-byte data unit has a separate CRC. The original four-source verifier compared every previously accepted packet, unit, group and projected octet against independent native wire witnesses. In the fixed study order, the 1.25, 3.5 and 18 second starts accounted for 4, 6 and 8 new packets at 17:09:40. Across the three prospective prefixes, both estimators contributed and starts as late as 42 seconds added data. [Verifier](verify.py) · [Original four-source check](verification.json)

The 91 additional fully direct slots increased estimated speech and music coverage on 17:09:40 from 57.76 to 59.58 seconds. Both 5.20-second estimates for the weaker 17:00:52 input reproduced byte-for-byte. These durations count samples covered by received slots and exclude inserted gaps. The receiver recovered zero complete programme words and zero literal text records from these captures. [WAV hashes, samples and text checks](playback.json)

## Running the receiver

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B scripts/receive_drm_iq.py work/dec02-spectrum/nov19-duet/170940.cs8 \
  work/170940-short-reacquired --sample-rate 912000 --reacquire --waveform-speech --estimate-music
```

The quantitative outputs are `diversity/transport/{packets,data_units,groups,direct-slots}.npz`. Individual native MSC dumps and FAC/SDC records remain in each window's `rf/` directory. The estimate flags produce gap-aware WAVs. The receiver reports complete programme words and literal text separately.

All seven short inputs reproduced the independently assembled archives byte-for-byte through the ordinary CLI. A 15-second prefix produced zero extra starts and reproduced the separate three-pass invocation (119 packets, 29 units, 9 groups). The complete 199.89-second November 15 input repeated the former eight windows exactly and returned identical archives (1,619 packets, 399 units, 125 groups). The independent verifier also checked the native packet and unit witnesses, each received slot, the original-clock window ranges, and both rendered raw-capture timelines. All three archived long recordings retained their original 8, 12 and 12 profile windows. [Integrated replay checker](integration_verify.py) · [Ten CLI outputs and three archived schedules](integration-verification.json)

The study expects the named earlier baselines and their pinned IQ sources. Supply a fresh `work/dec02-spectrum/short-reacquisition/` for a full replay. Run the additional frequency and narrow-channel experiments before the combined results summary.

```sh
study=examples/receiver-control/short-reacquisition
work=work/dec02-spectrum/short-reacquisition
for trial in first repeat; do
  python -B "$study/run.py" "$trial" 170052 170940 3205 6140
  python -B "$study/prefix.py" "$trial"
  python -B "$study/frequency.py" "$trial" 170052 170940 3205 6140
  python -B "$study/channel.py" "$trial" 170052 170940 3205 6140
done
python -B "$study/verify.py" --output "$work/verification.json"
python -B "$study/verify.py" --frequency --output "$work/frequency-verification.json"
python -B "$study/results.py" "$work/results.json"
python -B "$study/integration.py"
python -B "$study/integration_verify.py" > "$work/verified-integration.json"
python -B "$study/results.py" --playback "$work/playback.json"
```

## Additional receiver experiments

The follow-on techniques below were tested separately from the deployed schedule. Each count is the measured union for that specific experiment. The extra gains overlap across experiments.

- Two additional stock frequency-interpolation profiles brought 17:09:40 to 600 packets, 149 units and 47 groups. The extra profiles' shifted starts added zero beyond their whole-file passes. The other three full recordings showed zero gains. [Frequency protocol](frequency-protocol.md) · [Independent verification](frequency-verification.json)
- A narrow channel filter removed a strong +15 kHz interferer on both raw captures. It added one more packet, reaching 601/149/47 on 17:09:40, with no gains on the other three inputs. Repeated filtered IQ sample arrays, RF traces and accepted transport matched. [Channel protocol](channel-protocol.md) · [Both replays](results.json)
- Both raw recordings had a common frequency offset of about −13 Hz on the three DRM reference pilots. Combining frequency-corrected reception with the standard short restarts on 17:09:40 reached 608/151/48. The weak 17:00:52 recording gained zero. [Frequency measurements and packet verification](compensation/README.md)
- A stricter check on adjacent CRC-valid units bracketed by two received phase-zero counters established three extra absolute coordinates on 17:09:40. With the research frequency-profile traces the union reached 612/152/47. A separate experiment pairing partly observed native rows through matching wire bytes reached 608/151/48 with those traces. Neither method gained a coordinate in the other three full recordings. [Anchor protocol](anchor-protocol.md) · [Independent two-replay anchor verification](anchor-verification.json) · [Pairing protocol](pairing-protocol.md) · [Pairing result](pairing-result.json)
