# November 19 DRM pilot compensation

In two original 912 kHz CS8 recordings the three DRM frequency-reference pilots shared a −13 Hz offset. A matched frequency translation produced additional CRC-checked transport on the 17:09:40 recording. At 17:00:52 it added no accepted coordinates. The two sources were processed separately. [Protocol](protocol.md) · [Measurements and byte-agreement counts](result.json) · [Independent locked-schedule replay](repeat.json)

| UTC label | Independent 2 s windows | Median common shift, Hz | Median residual after +13 Hz rotation, Hz | New packets / units / groups over nominal | New over restart union |
|---|---:|---:|---:|---:|---:|
| 17:00:52 | 26 | −12.969 | +0.031 | 0 / 0 / 0 | 0 / 0 / 0 |
| 17:09:40 | 34 | −12.975 | +0.025 | 21 / 6 / 3 | 12 / 3 / 1 |

At 17:09:40 the nominal receiver accepted 578 packets, 143 units and 45 groups. The frequency-corrected run alone accepted 564, 139 and 43. Their unions by previously accepted coordinate comprise 599, 149 and 48. At 17:00:52 the corrected run alone accepted 51, 12 and 2 against the nominal 52, 13 and 2. All shared coordinates matched byte for byte, with native MSC witnesses and packet and unit CRCs checked. Reassembling the combined packets and rechecking each unit CRC produced the same counts. Including the previously tested short restart windows raised the 17:09:40 union to 608 packets, 151 complete units and 48 groups.

The stock modes A and B place frequency references at +750, +2250 and +3000 Hz. Median pilot-to-local-background ratios were 24.4–25.7 dB. The common offset varied by 0.07–0.09 Hz median absolute deviation within each recording. Estimates of the frequency-dependent slope changed sign between halves of each recording. These measurements support a common translation. They give insufficient evidence for resampling to correct a physical clock error. [Public Dream pilot map](../../../../work/dream-clear-control/src/dream/src/tables/TableCarMap.cpp)

The receiver uses a negative channel-selection offset to rotate these IQ files upward. The pilot check independently applies the matched rotation to disjoint windows of the original centered conversions. The trial used the original 64-second windows with 8-second overlap, covering starts 0 and 56 seconds on the longer recording and no restarts on the shorter one. The locked runner selects this registered schedule since the production receiver now also restarts at fractional offsets on short inputs. Run from the repository root after the named original and restart baselines are available.

```sh
base=work/dec02-spectrum
dst="$base/short-reacquisition/compensation-repeat"
for input in nov19-170052/170052 nov19-duet/170940; do
    name=${input##*/}
    python -B examples/receiver-control/short-reacquisition/compensation/locked_replay.py \
        "$base/$input.cs8" "$dst/$name" --dream work/dream-clear-control/dream
done
python -B examples/receiver-control/short-reacquisition/compensation/measure.py "$dst/reproduced.json" --corrected-root "$dst"
```
