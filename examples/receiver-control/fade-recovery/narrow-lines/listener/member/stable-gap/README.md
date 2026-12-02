# Restoring 140 ms without changing distant music

One additional CRC-verified packet joined two listening runs in the 22:48 member IQ. With `--stable-music`, **every one of the 10,121,600 samples at least one second from the recovered words stayed identical** across the 318.40-second joined run. The default bass renderer changed 9,842,980 samples at those same positions. [Hear the missing sound return at 5.00 seconds](member-stable-restoration.flac) · [Counts, native coordinates and hashes](results.json)

The stereo excerpt plays the local-phase music renderer on both channels. The left channel uses the earlier packet set and has silence at 5.00–5.14 s. The right uses the additional packet. The gains and native clock are identical. All 67,217 earlier complete 22-octet observations matched the stronger replay, and the seven additions took coverage to 67,224.

| Positions in the joined run | Compared PCM samples | Changed with default bass | Changed with stable bass |
| --- | ---: | ---: | ---: |
| Previously received music | 10,184,320 | 9,900,810 | 52,916 |
| Previously silent seven words | 4,480 | 4,479 | 4,478 |
| At least one second from those words | 10,121,600 | 9,842,980 | 0 |

The verifier used the actual packet projections on either side of narrow-line recovery. It checked every retained octet and rendered the affected native runs from their true boundaries. It also reproduced the published count of 9,905,289 changed samples from the two complete default-profile WAVs. This measures the stability of rendering received data when a fade is filled. Programme fidelity is measured independently. [Original receiver runs](../README.md) · [Historical music quality](../../../../../../dec01/direct-acoustics/music-donor-spectrum/artist-diversity/half-hop/bass-phase-origin/README.md)

With the two member deliveries available, reproduce the stereo excerpt and receipt in a new directory from the repository root.

```sh
python -B examples/receiver-control/fade-recovery/narrow-lines/listener/member/stable-gap/check.py work/recheck-member-restoration
```
