# Direct EVS excitation inside silent receiver words

The single-IQ speech listener preserves a 20 ms gap when any of the 22 directly carried octets are missing. A packet can still cover part of that word. On the original 6140 kHz file, CRC-checked packet fragments in ten such gaps specified **83 signed nonzero excitation samples**. On the original 3205 kHz file, two gaps supplied **17**. These are positions and amplitudes on the 12.8 kHz algebraic codebook grid, before pitch contribution, shaping and the speech synthesis filter. [6140 kHz pulse monitor](original-6140/innovation.flac) · [3205 kHz pulse monitor](original-3205/innovation.flac)

| Single-IQ output | Silent 20 ms words | Partial words with 1–21 octets | Direct octets in partial words | Exact GENERIC/VOICED samples, including zeros | Signed nonzeros | Exact 5 ms pitch periods | Complete three-band envelopes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Original 3205 kHz | 1,464 | 27 | 171 | 286 | 17 | 0 | 0 |
| Original 6140 kHz | 6,168 | 50 | 284 | 1,459 | 83 | 0 | 0 |
| November 27, 12:09 UTC 3205 kHz | 1,642 | 67 | 531 | 2,116 | 121 | 4 | 3 |
| Edogawa November 28, 6140 kHz, pilot-centred | 2,283 | 49 | 351 | 907 | 52 | 4 | 2 |
| Same Edogawa IQ, current listener before pilot centering | 2,402 | 47 | 329 | 799 | 44 | 2 | 2 |
| Member November 28, 3205 kHz, entire 22:48 IQ | 1,076 | 16 | 114 | 194 | 10 | 0 | 0 |

Each partial word was silent for exactly 640 samples in its native 32 kHz speech WAV. The verifier reconstructed every observed octet from its original packet coordinate, checked every contributing wire witness and checked the saved speech WAV digest. Reversing every unavailable bit left all reported components equal. Removing the mode removed every observation. Exact native pitch is a public codec parameter, and each spectral envelope covers only 6.15–6.55, 7.15–7.55 and 8.15–8.55 kHz. [Original 3205](original-3205/receipt.json) · [Original 6140](original-6140/receipt.json) · [November 27](nov27-120909/receipt.json) · [Edogawa](edogawa/receipt.json)

The sparse monitor preserves the native time grid and renders the first nonzero partial component with 0.5 seconds on either side when available. Ordinary complete words are silent in this diagnostic, so the short pulses are isolated. The raw excitation uses a fixed demonstration scale of 8,192 integer PCM counts per one codec unit. The band monitor imposes fixed phases on the three transmitted levels. The signed music and speech deliveries and their whole-word counts keep their original values. [November 27 pulse](nov27-120909/innovation.flac) · [November 27 three-band amplitude](nov27-120909/upper-bands.flac) · [Public 3GPP track verification](../../../dec01/direct-acoustics/partial-tracks/README.md)

## Independent radio checks

The 22:48 member recording independently supplied all 22 physical octets at every one of the 49 partially received Edogawa positions. The shared octets matched 351/351. All **907/907 excitation sample positions** matched, including 52 signed nonzeros. All four exact pitches and all six high-band levels matched. Displacing the independent radio by 20 ms changed 319/351 octets, 50/52 nonzero samples and four of four pitches. In the other direction Edogawa supplied nine of the member’s incomplete words in full. These corroborated 61 octets, 176 exact excitation samples and all ten nonzero samples. All ten nonzeros changed under the one-word displacement. The second radio entered only after single-radio reports were sealed. [Peer results at native and displaced times](peer.json) · [Cross-checker](peer.py) · [Member single-IQ result](member/receipt.json)

The corresponding TRANSITION layouts yielded 14 further known zero excitation samples on each original and no complete gained glottal impulse on any of the five tested deliveries. The sparse signed-waveform experiment then asked whether the physical components also predicted the independent receiver’s estimated speech. [TRANSITION control](transition/result.json) · [Procedure](transition/protocol.md) · [Signed comparison and contextual listening pair](waveform/README.md)

## Reproduce

Use any completed single-IQ listening output with its original packet witnesses available. The first command reads one receiver delivery. The following commands show how to inspect the resulting sparse archive.

```sh
study=examples/receiver-control/programme-listening/partial-word-fields
python -B "$study/gaps.py" work/dec02-spectrum/narrow-runtime/original-6140 work/partial-fields-6140
```

```python
import numpy as np

with np.load("work/partial-fields-6140/fields.npz", allow_pickle=False) as data:
    native_words = data["native_words"]
    values = data["pulses"]                    # shape (n, 4, 64)
    known = np.unpackbits(data["known_samples"], axis=-1).astype(bool)
    received_nonzero = known & (values != 0)
```

For each numeric native word, divide by 20 to obtain the native tick and slot. Dividing the tick by three gives the transport counter and phase. The saved EVS octets use their own Boolean mask. Unknown pitch lags use NaN and unknown upper-band levels use −1. The archive stores no inferred octets. [Frozen method](protocol.md) · [Source](gaps.py)
