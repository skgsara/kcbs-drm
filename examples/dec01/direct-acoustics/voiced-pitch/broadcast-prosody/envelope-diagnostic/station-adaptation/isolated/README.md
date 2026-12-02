# Station speech from one isolated November 28 IQ capture

The normal listener uses a fixed Korean acoustic graph and station-trained band-level weights with the following command. The stable music profile produces the second listening WAV on the same native clock.

```sh
python scripts/listen_kcbs_iq.py work/dec02-spectrum/simulcast-validation/6140-12k.cf32 work/listen-station-nov28 --sample-rate 12000 --station-speech --stable-music
```

**The final graph-enabled release reproduced all 9,497,600 signed speech samples from the independently sealed research prediction.** Both 19-second listening excerpts matched sample for sample. The single IQ file contained 3,600,000 complex pairs. The receiver verified 2,968 native packet witnesses, 742 complete units and 247 complete groups, yielding 14,840 contiguous received 22-octet words over 296.8 seconds. It reported zero complete 33-octet EVS words. The full music WAV had the same coverage. Both WAVs had zero rail samples. [Final release receipt](results.json) · [Listen at 57–76 s](../auditions/nov28-57-76-station-speech.flac) · [Listen at 95–114 s](../auditions/nov28-95-114-station-speech.flac)

| Installed asset | Bytes | Stored values |
| --- | ---: | ---: |
| Fixed Korean acoustic ONNX graph | 164,902,521 | 126,492,398 initializer elements across 289 initializers |
| Released station correction | 401,610 | 53,455 scalars in seven arrays |

The station correction includes 7,200 regression coefficients, 15 output offsets, 352 input-column indices, two 352-element normalization arrays, a 352 × 128 fixed projection and 128 projection offsets. Each array matched the received arm of the research fit. The shuffled training control is excluded from the release asset. The receipt lists all other installed fixed speech, music and codec assets with sizes and SHA-256 digests. [Model inventory](results.json)

The complete station speech WAV is SHA-256 `a836fcbc091d9dfb0665c6d207262d853764f95755cd88e176fdaf793a84dd75`, with peak magnitude 15,953 and a final station gain of 1.0. Its pitch-synchronous input has a whole-file gain of 0.608602, with 3,150 words receiving the harmonic treatment. The stable-music WAV is SHA-256 `4bc1be578d6604f7b728ebfac74108add1dacffd83657819ab91ea65b1b99681`, with peak magnitude 5,539. The new receiver and the earlier CF32 reception produced identical packets, units, groups, direct octet masks and wire bytes. The verified entire 20 ms timeline contained no reception gaps. [Full native report](receiver-report.json) · [Full listening report](listener-report.json)

The final 118-file manifest is SHA-256 `f836d45ff2e460213d489ab15eb9d511da684f6fabbb62747e9070d08d35c67a`. On the shared machine the complete command used 218.8 seconds elapsed, 127.5 seconds of user CPU time and 6.0 seconds of system CPU time. Maximum child RSS was 1,029,440 KiB. The earlier single-option release independently produced the same complete speech and music WAVs under its own manifest in 210.2 seconds elapsed. Runtime traces from each contained opens of the staged IQ, permitted acoustic graph, station model and bass correction weights. The preflight denied all five prohibited inputs. The receiver issued zero prohibited open attempts through the guarded interfaces. Each temporary stage was removed after its signed-array comparison. [Final stage and timed operations](results.json) · [Earlier release receipt](initial-release/results.json)

## Same release with the bundled carrier

A second isolated command added `--bundled-pitch` to the same options on the same final manifest. It used the identical 28.8 MB IQ, received every one of the same 14,840 words, and reproduced the graph-enabled command’s complete stable-music WAV byte for byte. The graph-free station speech matched all 9,497,600 samples of its own sealed prediction. Its WAV SHA-256 was `18460851b3d52e2427a8464a406cac2fdcd18a9fe5a1234af87b139b2f940332`. The graphs and graph packages were absent and the command made zero graph import attempts. It took 118.2 seconds on the same shared machine. All packet, unit, group, projection, native wire and normalized text-certificate hashes matched across configurations. [Graph-free receipt](../../../bundled-harmonics/station-transfer/isolated.json) · [Graph-free speech measurements and listening excerpts](../../../bundled-harmonics/station-transfer/README.md)

## Independent measurement

The research estimator sealed its forecast for all 9,497,600 signed samples before the production replay. Earlier acoustic scoring used a separate 6100 kHz AM recording at the published clock. The full-AM primary scores advanced from 0.30332 to 0.31167 on 57–76 seconds and from 0.25777 to 0.27121 on 95–114 seconds. Both values remain below the 0.60 roadmap criterion. Seven excerpts totaling 168 seconds from the November 15 station archive supplied the station model's training data. [Forecast](../held.json) · [Independent radio measurements](../results.json) · [Station training records](../training.json)

## Isolation

The driver stages files from the published runtime manifest, the single pinned acoustic graph, finite-input Dream and its private libraries, pinned Python packages, and the original 6140 kHz signal. The prepared receiver receives a fresh home and working directory. A Python open audit hook and a Linux preload guard reject access to the original checkout, external signal filenames and alternative ONNX graphs. Preflight exercises both Python and libc reads of the original IQ, the actual AM recording, the actual November 15 donor archive, an external test recording and an alternative graph. Separate logs distinguish those checks from runtime observations. The native audit covers the ordinary dynamic libc open, open64, openat, openat64, fopen and fopen64 interfaces. Direct system calls are outside that instrumentation. [Registration](protocol.md) · [Native guard](open_guard.c) · [Python guard](sitecustomize.py)

The historical CF32 reception recorded its temporary staging path in the packet witness ledger. The verifier checks the ledger and certificate at their original hashes, reconstructs only that path in a temporary comparison copy, and validates every witness against the surviving original MSC bytes. The original files are preserved. The new receiver authenticates the ledger in its own delivered directory. Raw historical paths in the published report record the location occupied during this run. [Verifier](verify.py)

To repeat the clean replay and signed comparison from the repository root, run the following with the project's Python environment, C compiler and finite-input Dream build available.

```sh
study=examples/dec01/direct-acoustics/voiced-pitch/broadcast-prosody/envelope-diagnostic/station-adaptation/isolated
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B "$study/verify.py"
```
