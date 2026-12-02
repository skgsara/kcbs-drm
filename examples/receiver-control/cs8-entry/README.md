# Whole-file reception from signed 8-bit IQ

The whole-file receiver recovered all 600 original EVS words from signed 8-bit IQ in the authored EF0201 control. On a published 24-second November 19 broadcast window, its primary native MSC matched all 38,796 bytes of the archived result from disjoint samples. The broadcast yielded 17 complete transport groups and zero complete programme words. [Authored word score](authored.json) · [Broadcast receipt](nov19.json) · [Original November 19 comparison](../sign-iq/README.md)

Raw `.cs8` files contain signed int8 I,Q pairs. Supply their complex-pair sample rate and optionally the channel frequency minus the recording center in Hz. For example, the authored test moves the signal 12 kHz above the center of a 48 kHz recording before quantization.

```sh
python scripts/receive_drm_iq.py fixture.cs8 work/fixture-receiver \
  --sample-rate 48000 --offset-hz 12000 --diversity
```

The receiver converts the entire input once to centered 48 kHz stereo PCM16 and shares that intermediate across any requested diversity passes. `report.json` records the original format, bytes, rate, offset and consumed complex-pair count. `channel.json` records the half-open source range and converted frame count. Per-pass RF manifests describe the centered input to Dream. Stereo containers continue to use their own recorded sample rates.

## Authored clear service

Run from the repository root with the Python and native dependencies of the whole-file receiver. The replay script checks the pinned FLAC, shifts its frequency by +12 kHz, quantizes its real and imaginary components separately, and feeds the resulting raw file to the normal command. Only after reception does the scorer open the independent sender ledger.

```sh
python examples/receiver-control/cs8-entry/replay.py work/authored-cs8-replay > work/authored-cs8.json
cmp work/authored-cs8.json examples/receiver-control/cs8-entry/authored.json
```

The receiver consumed 1,670,400 pairs at 48 kHz (34.8 seconds). All ten intact group occurrences matched in chronological order, 150 words at each of the four positions, with zero differing bits and no words supplied for the damaged group. The output included 192,000 decoded PCM samples and ten text records. The clear-service identity made the primary pass sufficient.

## November 19 broadcast

The original wideband CS8 file is 597,076,480 bytes. The following bounded range request obtains the 43,776,000 bytes corresponding to seconds [156,180). The replay checks the published window hash, takes its even-numbered pairs and verifies their hash before passing the raw view to the receiver. That view contains 10,944,000 pairs at 456 kHz. The whole-file receiver operates at zero channel offset and runs all three diversity estimators.

```sh
curl -fLsS --range 284544000-328319999 --max-filesize 43776000 \
  https://github.com/skgsara/kcbs-drm/releases/download/samples-2026-11-28/onair_drm_6.140MHz_0.912Msps_20261119-173139.cs8 \
  -o work/nov19-window.cs8
python examples/receiver-control/cs8-entry/replay_broadcast.py work/nov19-window.cs8 \
  work/nov19-cs8-replay > work/nov19-cs8.json
cmp work/nov19-cs8.json examples/receiver-control/cs8-entry/nov19.json
```

The primary receiver emitted 53 native rows. Its transport assembler assigned 52 CRC-valid units to a counter and phase, covering 1,040 slots and 183,040 directly carried bits. Combining the three estimators produced the same counts. The odd-sample archive entered only the final byte comparison after reception. Both sample views originate at the same antenna. [Published window and even-pair hashes](../sign-iq/field/even-samples.json) · [Odd-view MSC](../sign-iq/field/odd-msc.bin)

### Complete November 19 recording

The same command also consumed all 298,538,240 complex sample pairs of the original 17:31:39 capture, or 327.345 seconds. Its SHA-256 is `0764eb4f22d318efdda8572efe78269796f6ae8bd6257b63738537c95617486f`. The one-pass receiver and the primary pass of the diversity receiver produced identical MSC, signalling, direct-field and estimated-level files. [Original recording](https://github.com/skgsara/kcbs-drm/releases/download/samples-2026-11-28/onair_drm_6.140MHz_0.912Msps_20261119-173139.cs8) · [Receiver receipts](whole-nov19.json)

| Reception | CRC-valid assigned units | Complete groups | Slots in accepted units | Directly carried bits including partial units | TCX level estimates | Verified audio words |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Primary | 732 | 235 | 14,640 | 2,587,488 | 5,838 | 0 |
| Three estimators on the same recording | 735 | 236 | 14,700 | 2,598,048 | 5,898 | 0 |

```sh
python scripts/receive_drm_iq.py original.cs8 work/nov19-default --sample-rate 912000
python scripts/receive_drm_iq.py original.cs8 work/nov19-diversity --sample-rate 912000 --diversity
python examples/dec01/direct-acoustics/check_reception.py work/nov19-diversity --default-runs work/nov19-default
```

The checker independently reads both reports and the underlying exports. Report and packet-provenance hashes include local paths. The original IQ, primary MSC and direct acoustic exports have content hashes that can be compared across work directories.

### Signed excitation samples and pitch

Subsequent full runs recovered 3,686 exact late GENERIC pitch changes, 10,606 additional gain-bounded subframes and 3,613 bounded speech-filter endpoints in the three-pass assembly. With `--reacquire`, the receiver observed seven additional packet coordinates without any mismatch on previously accepted wires. It recovered 238 complete groups and 3,697 exact late GENERIC changes. The ordinary primary output matched all sixteen checked files in both expanded invocations. Each run reported zero verified complete programme words. [Raw source hashes and native verification](../reacquisition/receiver.json)

On December 2, separate default and diversity invocations consumed the same 298,538,240 original IQ pairs. The default output and the diversity run’s primary output matched byte for byte on the MSC, signalling, direct slot projection and both new speech exports. Both reproduced the historical primary MSC hash, and all five prior innovation arrays matched their original contents in each assembly. [Follow-on verification and commands](whole-nov19-pulse-pitch.json)

| Observation from the complete recording | Primary | Three estimators |
|---|---:|---:|
| Additional signed nonzero samples on incomplete speech tracks | 1,345 | 1,345 |
| 20 ms slots containing those additional nonzeros | 1,198 | 1,198 |
| VOICED subframes with predictor-period bounds | 6,232 | 6,232 |
| Exact changes in VOICED predictor period between subframes | 3,110 | 3,110 |
| TCX20 slots with predictor-period bounds | 3,049 | 3,068 |

The additional speech excitation included 642 positive and 703 negative unit samples, plus 296,802 exact zeros. All four subframes in 1,558 VOICED words had bounds. The absolute periods remained unresolved throughout those words. The measured changes are exact differences in 12.8 kHz core samples. The TCX estimates gave octave 2 for 452 slots in each assembly. Both receivers supplied zero complete programme words on this capture. [Partial-track field definition](../../dec01/direct-acoustics/partial-tracks/README.md) · [TCX predictor bounds](../../dec01/direct-acoustics/tcx-ltp-pitch/README.md)

A subsequent complete `--sample-rate 912000 --diversity` run applied the across-word acoustic estimator. Its primary and diversity archives were byte-identical (SHA-256 `25954c932c2d3e98bf562accc375a32bb47e83c92cf56e5d705862ce743827bc`). Each contained 6,232 five-millisecond estimates across 641 separate runs and preserved all 3,110 exact within-word changes. Its longest run was 23 words, or 460 ms. [Estimator and independent speech tests](../../dec01/direct-acoustics/voiced-pitch/trajectory/README.md)
