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
