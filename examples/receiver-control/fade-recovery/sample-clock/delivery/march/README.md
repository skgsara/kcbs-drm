# Released single-IQ receiver on the March 16 Daegu broadcast

The installed listener recovered **44,621 complete 22-octet observations**, covering 892.42 seconds, or 98.05% of the 910.12 seconds of recorded IQ. Its clock-diversity passes added 87 words in four stretches, spanning **1.74 seconds**. The first and longest addition starts 13.60 seconds after the first supported word and lasts 0.80 seconds. All 40 restored words in this stretch signal the TCX20 core. The other three stretches begin at 753.60, 753.82 and 754.74 seconds. [Hear the 12-second music estimate around the first restoration](daegu-restored-music-12s.flac)

The original recording is a 12 kHz stereo I/Q WAV containing 10,921,472 complex pairs (910.12 seconds). The public listener uses both measured clock directions on this capture, which independently met the guard-timing and pilot-spacing criteria at +74.81 ppm. The stronger research comparison had already combined ordinary reception, fade recovery and narrow-line subtraction before testing clock recovery. [Physical source and archived baseline](../../transfer/context.json) · [Prior signed-arm study](../../native-transfer/README.md)

The replay stages all 120 fixed files from Git commit `36598a1211498308b5554d28d75f805fb3818dc8`, and checks their SHA-256 digests against manifest `33cc125a66e0cce619b1ba6c7494ce9a593dbbeffaab1dff30739a6a44ef2871`. The one recording is copied into a private RAM directory together with the pinned Dream binary and its libraries. Python and native open guards restrict access to external signals and the original checkout. The bundled speech path runs without an acoustic graph. [Replay protocol](protocol.md) · [Staging and guard checks](replay.py) · [Post-run verifier](verify.py)

Run the public listener from the installed release package.

```sh
python -B scripts/listen_kcbs_iq.py input.wav out \
  --recover-sample-clock --station-speech --bundled-pitch --stable-music
```

Two independent checks of the earlier March archives establish the baselines for the additional receiver passes.

| Earlier assembly | Placed packets | Complete data units | Complete groups | Complete 22-octet observations | Checked packet witnesses |
| --- | ---: | ---: | ---: | ---: | ---: |
| Fade recovery | 8,894 | 2,211 | 725 | 44,461 | 62,591 |
| Fade and narrow-line recovery | 8,908 | 2,216 | 728 | 44,534 | 79,800 |

Both assemblies derive from the same Daegu recording. Every contributing native receiver pass identified the A00002 data service. Rechecking all complete data-unit tails produced zero CRC-backed text records in either baseline. [Historical March reception](../../transfer/context.json)

The release assembled 8,926 placed packets, 2,219 complete units and 728 complete groups. The verifier checked 114,771 packet observations against native receiver output. All four packet, unit, group and direct-octet archive hashes agreed with the independent signed-rate experiment. Both corrected IQ files and the four complete native FAC and MSC traces also matched. The added passes preserved all 979,988 previously read octets and contributed 1,962 more. The measured sign recovered 47 words and the opposite sign recovered all 87. Scanning all 2,219 completed unit tails yielded zero CRC-backed text records. The number of complete verified 33-octet EVS words was zero. [Earlier native rate comparison](../../native-transfer/results.json)

The command completed in 627.75 seconds on the shared machine. Both WAVs cover 45,380 native 20 ms positions. Separate reconstructions from the received octets matched every one of the 29,043,200 signed mono samples in each 32 kHz WAV. They shared the release’s field decoders and fixed model coefficients. All 485,760 samples in reception gaps were zero. The fixed station speech estimator used received pitch on 2,914 words. This checks reproducibility of the estimates. The programme’s words and music remain unidentified. [Signed verification methods](audio_reference.py) · [Full reception and signed-sample receipt](results.json)

To reproduce the full receipt, install the project dependencies and Dream, retain the earlier March native archives under `work/dec02-spectrum/fade-recovery/narrow-lines/transfer`, and run the verifier from the repository root.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B examples/receiver-control/fade-recovery/sample-clock/delivery/march/replay.py
```
