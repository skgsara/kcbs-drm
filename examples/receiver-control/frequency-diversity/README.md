# Changing the frequency interpolator on the same recording

Two additional whole-file Dream passes recovered seven additional CRC-valid packet coordinates on the November 19 raw IQ. They added no packet on either supplied WAV recording. All overlapping payloads matched byte for byte, and every previously accepted packet remained present. The full five-profile experiment is available through the study command below. The ordinary receiver's three whole-file profiles remain the default for `--diversity`. [Registered protocol](protocol.md) · [Field and packet counts](result.json)

| Original IQ | Accepted packets, three to five profiles | Complete data units | Complete groups | Additional fully projected 20 ms slots |
| --- | ---: | ---: | ---: | ---: |
| 3205 kHz | 1,578 to 1,578 | 389 to 389 | 121 to 121 | 0 |
| 6140 kHz | 1,859 to 1,859 | 453 to 453 | 131 to 131 | 0 |
| November 19 raw CS8 | 2,952 to 2,959 | 735 to 736 | 236 to 236 | 36 |

The extra raw-IQ packets supplied 797 additional clear octets, nine more exact late GENERIC pitch changes, nine additional bounded speech-filter endpoints and twenty additional gain observations. Both supplied WAVs reproduced every native MSC, received slot projection and acoustic export in separate runs. All three recordings yielded zero verified text records and zero complete programme words. Restarting acquisition on shorter windows recovered additional complete groups on these same recordings. [Time-window experiment](../reacquisition/README.md)

From the repository root, use fresh output directories. For raw CS8 add `--sample-rate 912000` to each receiver command. A second run of the study command can be compared with `--replay`.

```sh
d=examples/receiver-control/frequency-diversity
python scripts/receive_drm_iq.py capture.wav work/reference --diversity
python "$d/receive.py" capture.wav work/five
python "$d/compare.py" work/reference work/five
```
