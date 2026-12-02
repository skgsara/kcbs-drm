# Edogawa from the bundled IQ and models

The current quick start also enables the station-trained speech correction. It reproduced every speech sample from a separate render of the previous Edogawa reception. [Four-option command and full results](station/README.md)

The graph-free listener also completed the full 22:48 member recording on 3205 kHz in 10:50. Both long outputs matched separately calculated references on all 43,712,000 signed samples. [Full member command and twelve-second listening excerpts](member-complete/README.md)

This command read the complete three-minute Edogawa 6140 kHz recording and produced both signed listening WAVs. It works with the bundled speech models and the stable music option. The verified command ran with ONNX, ONNX Runtime and protobuf imports disabled, and with Python opening an ONNX graph denied. [Input IQ](../../../../../../nov27/validation/swb-gsc/7l4iou-6140-20261128T0002Z-iq48.flac) · [Complete results](results.json)

```sh
python scripts/listen_kcbs_iq.py \
    examples/nov27/validation/swb-gsc/7l4iou-6140-20261128T0002Z-iq48.flac \
    work/listen-edogawa --recover-narrow-lines --stable-music --bundled-pitch
```

Each WAV covers a 176.80-second native timeline. **131.14 seconds** are supported by 6,557 complete 22-octet words. All 1,461,120 samples in reception gaps remain silent. The four native transport archives reproduced the previous complete Edogawa replay byte for byte. All 8,487 packet observations were rechecked against their original native wire traces. The receiver verified zero complete EVS words.

**Music.** All 5,657,600 PCM samples matched the independently sealed quadrature rendition, with peak magnitude 4,829. **Speech.** The bundled estimator applied the received harmonic information on 1,582 words, with output gain 1.0 and peak magnitude 30,693. Both output files and the retained bundled speech base have verified hashes. [Independent two-radio quadrature experiment](../../../../../../dec01/direct-acoustics/music-donor-spectrum/artist-diversity/half-hop/bass-phase-origin/full-peer/README.md)

The same production music renderer was also tested on the member radio's previously verified native word projection. Its six complete natural runs covering this interval contained 20,726 words. On the Edogawa time span, the production member result matched its own independently sealed rendition on **all 5,657,600 samples**, including all 53,120 gap samples. Both production calculations therefore reproduced their respective sides of the 62.02-second cross-radio test. [Member receipt](member-music.json) · [Member renderer check](check_member_music.py)

The [guarded replay](run_guarded.py) runs the ordinary listener in a fresh output directory and checks that importing the graph packages, opening the acoustic graph and opening the other radio's music WAV are denied. The [delivery verifier](check_delivery.py) can be rerun independently against the resulting WAV and native files. The guard covers Python imports and file-open audit events. [Guard](guard/sitecustomize.py)

All 535 Python receiver tests passed with the stock EVS subprocess and the 22.5-minute receiver test enabled. The suite includes checks for independent PCM generation at block boundaries, source waveform preservation and silence at unreceived words.
