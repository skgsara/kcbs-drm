# The bundled listening command on the Edogawa IQ

The command in the repository's quick start read all 8,640,000 complex samples of the bundled 6140 kHz recording. Its 6,557 complete observations of 22 native octets supported **131.14 seconds** on a 176.80-second listening timeline. All 1,461,120 speech samples in reception gaps were silent.

```sh
python scripts/listen_kcbs_iq.py \
  examples/nov27/validation/swb-gsc/7l4iou-6140-20261128T0002Z-iq48.flac \
  work/listen-edogawa --recover-narrow-lines --bundled-pitch --station-speech --stable-music
```

The packet, data-unit, group and directly received octet archives matched the earlier reception byte for byte. Applying the fixed station model separately to the earlier pitch waveform and its own native fields reproduced all **5,657,600 signed speech samples**. The speech peak magnitude was 16,246. The stable music WAV also reproduced the independent earlier result. The receiver verified zero complete 33-octet EVS words. [Complete WAV and model hashes](results.json) · [Verification script](verify.py) · [Earlier Edogawa reception and independent music render](../README.md)
