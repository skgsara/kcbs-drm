# Same-IQ combination of Wiener and linear channel estimates

The combined estimate added no new packet, intact data unit or assigned audio position to the existing receiver on either original IQ recording. It recovered seven packet wires absent from the two fixed comparison runs. Earlier passes over the same IQ had received all seven. [Measurements](results.json)

Two time interpolators processed the same synchronized, complex OFDM carrier samples. The primary receiver used its normal Wiener time estimate and tracking. A second stock linear-time interpolator received the same pilot map, input vector and sample timing corrections. The experiment aligned their unequal delays, compared the complete original carrier vectors bit-for-bit, and applied the primary’s actual Wiener frequency-filter taps to both sets of time-interpolated pilots. A native linear-primary replay verified that every resulting linear frequency response matched its stock counterpart. [Registered study](protocol.md) · [Symbol alignment and negative controls](anchor/README.md)

Only carriers classified as MSC in all three possible frame positions received a blended soft observation. For the two complex channel estimates, mixing weights the two equalized points by squared channel magnitude. The resulting reliability uses their mean power, which keeps the scale of a single RF observation. This point minimizes the mean squared constellation error across the two channel estimates. The pinned Dream build then uses its normal axis-wise absolute-distance metric, deinterleaver and multilevel FEC. FAC, SDC, pilots and the primary tracking calculations follow the original receiver path. [Mixing equations](mix.inc) · [Selected service observer](service.inc)

| Original single-IQ recording | Stock Wiener, valid packets / complete DUs | Stock linear-time, valid packets / complete DUs | Combined, valid packets / complete DUs | Combined wires absent from both stock decodes | Combined wires absent from all comparison passes |
|---|---:|---:|---:|---:|---:|
| 6140 kHz | 1,976 / 461 | 2,172 / 511 | 1,980 / 461 | 3 | 0 |
| 3205 kHz | 1,760 / 396 | 1,786 / 404 | 1,752 / 394 | 4 | 0 |

The inputs were the full 316.53-second 6140 recording and the independently recorded 199.89-second November 15 3205 file. The instrumented pass with mixing disabled reproduced the complete original byte stream on both configurations for both inputs. The combined passes verified 11,587 and 7,454 aligned OFDM symbols and changed 1,639,929 and 1,054,642 MSC soft observations. Every decoded combined row reported native service `A00002`, stream ID 0, packet ID 0 and four 182-byte packets. Counts require the expected packet header and the transmitted physical CRC. Complete data-unit counts also require the second transmitted CRC. [Native measurements and hashes](results.json)

The two recordings are separate replications. Each receiver consumes one original IQ as input. The comparison uses already measured passes over that same file, including frequency, time, fade and reacquisition settings. The previous 6140 decodes contained 2,249 distinct valid wires and 527 independently intact native data units. The previous 3205 decodes contained 1,887 and 442. Every combined wire and intact DU occurred in that history. Adding the combined pass to the 17-pass original 6140 assembly reproduced all 1,904 assigned packets and 465 complete DUs. The 13-pass 3205 assembly likewise reproduced 1,675 assigned packets and 413 complete DUs. All assigned bodies matched and both assemblies had zero conflicts. Four full receiver repetitions reproduced the native dump hashes. [Comparison and coordinate checks](score.py) · [Prior traces and source identity](anchor/wider-history.json) · [Repeat hashes](replays.json)

The reproduction uses the project's prepared offline Dream source and matching objects at `work/dream-clear-control`, both supplied original IQ files, and the earlier same-IQ comparison dumps. Use a new path inside a writable private RAM filesystem. The runner copies a bounded build tree and stores temporary 48 kHz signal files there. It also records hashes of the source and rendered Dream input. [Runner](experiment.py) · [Research build](build.py)

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B examples/receiver-control/prefec-combining/experiment.py /dev/shm/kcbs-prefec-replay
python -B examples/receiver-control/prefec-combining/verify.py
```
