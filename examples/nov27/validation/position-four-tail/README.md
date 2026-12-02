# Is payload octet 30 clear in position four?

In two days of broadcasts, the received fourth-position octet behaved like the corresponding clear first-position octet when several nearby codec fields matched. The effect depended strongly on codec mode. This tests a proposed exception to the KCBS-2 payload layout. An individual fourth-position clear value remains unverified by this comparison.

## Comparison across November 25 and 26

For each target slot, find a first-position word received on the other date with exactly the same mode and payload octets 28, 29 and 31. If multiple words qualify, select one by a fixed hash of the target coordinates. Compare octet 30 only after this selection. The first-position comparison byte has a previously published mask column supported inside a CRC-checked text record's header or body. The fourth-position target is the original received octet. A control moves the target octet between words of the same date, position and mode. Multiple matches can come from the same counter, programme or comparison word. [Archive verification script](archive_control.py) · [Counts, input hashes and resampling by counter block](archive-summary.json)

| Target | Exact matches to the other date's supported first-position byte |
|---|---:|
| Position 1, previously text-supported value | 307 / 1,189 |
| Position 1, received value | 8 / 1,189 |
| Position 2, received value | 5 / 1,761 |
| Position 3, received value | 11 / 1,700 |
| Position 4, received value | **438 / 1,665** |
| Position 4, shifted control | 58 / 1,665 |

Of the 438 fourth-position matches, **402** came from mode `76` (SWB GSC INACTIVE). Requiring equality of all 22 directly received word octets produced zero cross-date comparisons for position four. The three-neighbour match measures a tendency across frames. It cannot certify equality of the underlying full words.

## Two valid values with identical codec history

Two 13.2 kb/s stock EVS encodes produced identical complete words for their first 67 slots. At slot 67, position four, they differed only at word bits 253 and 255. Payload octet 30 was `1B` in one encode and `1E` in the other. Thus even knowing the entire previous encoded stream and every other bit of this TCX20 word would leave those alternatives open. Run the following command from the repository root with the stock floating-point EVS encoder. [Original words and stream hashes](native-pair.json)

```sh
python examples/nov27/validation/check_native_word_pair.py --case tcx-p4-history --encoder /path/to/EVS_cod
```

## Training a forecast from IQ alone

For a separate prospective test we trained on the received fourth-position octet in three March IQ WAVs and the November 27 22:58 UTC IQ recording. The four files supplied 899 complete groups. Six duplicate groups in the two overlapping March windows counted once. A full replay from each IQ input reproduced all five demodulator outputs and the pooled group and data-unit archives byte for byte. The test used two fixed rules. The primary rule required a match on the mode and three neighbouring bytes. The secondary rule required a match on the mode and final payload byte. [Frozen protocol](protocol.md) · [Four source recordings and hashes](training-receipt.json) · [Predictor and scorer](received_tail.py)

Use a fresh output directory and the repository's patched offline Dream. The following commands run from the repository root. [Receiver build](../../../../build/README.md)

```sh
study=examples/nov27/validation/position-four-tail
work=replay-p4
for wav in recordings/*.wav; do
    name=$(basename "$wav" .wav)
    python scripts/demod_iq_window.py "$wav" "$work/train/$name" --seconds 600 --reception-profile wiener --mlc-iterations 1
    case "$wav" in
      *19_53_42Z*) python scripts/demod_iq_window.py "$wav" "$work/train/$name-end" --start 590 --seconds 600 --reception-profile wiener --mlc-iterations 1 ;;
    esac
done
python scripts/demod_iq_window.py examples/nov27/validation/rf-iterations/7l4iou-6140-20261127T2258Z-iq48.flac "$work/train/nov27" --seconds 180 --reception-profile wiener --mlc-iterations 1
python scripts/salvage_msc_packets.py "$work"/train/*/msc.bin --transport-only --out "$work/training-du"
for context in full last; do
    python "$study/received_tail.py" train "$work/table-$context.json" "$work/training-du/data_units.npz" --context "$context"
done
```

To reproduce the November 25–26 comparison separately, run `python examples/nov27/validation/position-four-tail/archive_control.py`.

In a development check, we left out the entire 22:58 recording and trained on March alone. Of 525 fourth-position slots, the primary model predicted ten received octets and got one right. The secondary model attempted 487 and got nine right, versus five for mode alone on those slots. Neither result justifies promoting the guesses to clear bytes in the receiver.

## Blind result on fresh 6140 kHz IQ

At 23:18 UTC on November 27, 7L4IOU in Edogawa recorded four minutes of KCBS-2. The full capture delivered 11,520,000 I/Q sample pairs with no receiver timestamp excursion longer than a sample. Both receiver settings yielded the same 1,891 assigned packets, 442 data units and **125 complete groups**. The primary counter was **43905954**. All 60 slots arrived. Its conservative projection covers 10,560 direct bits and leaves 5,280 unresolved. **Zero of the 60 clear words are complete.** The original WAV and the losslessly stored FLAC produced identical receiver dumps on independent offline Dream builds. [Full IQ recording, 35.9 MB](7l4iou-6140-20261127T2318Z-iq48.flac) · [Per-position results, primary-slot checks and digests](live-receipt.json)

| Fourth-position received octet 30 | Primary group, 15 slots | All 125 groups, 1,875 slots | Mode-only baseline on matched slots | Shifted control on comparable slots |
|---|---:|---:|---:|---:|
| Primary signature, mode and offsets 28, 29, 31 | 0 attempts | 0 / 2 correct | 0 / 2 | 0 / 2 |
| Secondary signature, mode and offset 31 | 1 / 10 correct | 33 / 1,777 correct | 20 / 1,777 | 19 / 1,774 |

On the 1,774 secondary predictions eligible for the shifted control, the unshifted result was 33 correct. Only 17 of the 1,875 fourth-position slots had mode `76`, which accounted for most matches in the two-day archive. Of the 33 correct live guesses, 26 had mode `F8`, four `FF` and three `51`. Each match can be verified against the octet actually received. This experiment rules out zero alternatives for its underlying clear value.

After the training commands above, use the same shell variables to reproduce the blind test. Seal both predictions before scoring either one. The full call to `score` writes one line of compact JSON containing every attempted slot, value and control result.

```sh
for count in 1 4; do
    python scripts/demod_iq_window.py "$study/7l4iou-6140-20261127T2318Z-iq48.flac" "$work/test/$count" --seconds 240 --mlc-iterations "$count"
done
python scripts/salvage_msc_packets.py "$work"/test/*/msc.bin --transport-only --out "$work/test-du"
for context in full last; do
    python "$study/received_tail.py" predict "$work/table-$context.json" "$work/test-du/data_units.npz" "$work/pred-$context.json"
done
python "$study/received_tail.py" score "$work/pred-full.json" 9a2e2ecc40766b7fee5ef645b3a19484c4efefa79f79d733a771f1576f8ed854 "$work/test-du/data_units.npz" "$work/score-full.json"
python "$study/received_tail.py" score "$work/pred-last.json" 911898eaffe6aef1d864aefe5737ba56d72979b4e39514a2b7303da026cf983e "$work/test-du/data_units.npz" "$work/score-last.json"
python scripts/project_evs_group.py "$work/test-du/data_units.npz" --counter 43905954
```

## Literal comparison at fixed data-unit offsets

The fourth-position candidate is payload offset 30, word column 31 when the mode occupies column zero. For the five cycles of each data unit the candidate is at offsets 136, 267, 398, 529 and 660. We compared the octet at each of those addresses and its two directly carried neighbors against the corresponding source columns. The scorer records equality counts and file identities. [Fixed-address scorer](literal_pairs.py) · [Comparison receipt](literal-pairs.json)

| Received or emitted units | Comparison source | Candidate matches | Left / right neighbor matches |
| --- | --- | ---: | ---: |
| November 27 KCBS 3205 kHz | Published programme reconstruction | 195 / 195 | 195 / 195 each |
| November 27 KCBS 6140 kHz | Same reconstruction and transmission | 195 / 195 | 195 / 195 each |
| Authored EF0201 clear test service | Independent original EVS encoder output | 600 / 600 | 600 / 600 each |
| Authored vowel IQ with variable filler | Independent original EVS encoder output | 5 / 1,440 | 1,440 / 1,440 each |
| Same authored vowels, altered filler | Same original EVS encoder output | 7 / 1,440 | 1,440 / 1,440 each |

The November 27 ledger identifies 225 position-four words as inferred and 150 as erasures. The published reconstruction procedure retained the received final octet in its accepted fourth-position words, so these literal equalities follow from how the comparison stream was made. The two IQ recordings verify transport agreement for the same transmission. The authored cases independently verify the address and byte numbering and show how the candidate follows the sender's choice of clear data or filler. Among these pairs the number of KCBS A00002 fourth-position words with an independently known source byte at this column is **zero**. The earlier statistical comparisons support the proposed transport layout but do not certify individual clear values. The standard projector consequently retains the uniform 22-octet evidence set. [Original reconstruction method](../../../../docs/nov27-mask-validation.md) · [Clear sender](../../../receiver-control/README.md) · [Variable-filler sender and scoring](../../../dec01/direct-acoustics/vowel-rf/README.md)

From the repository root, after preparing the original November 27 and authored vowel receiver runs, replay with `python examples/nov27/validation/position-four-tail/literal_pairs.py /tmp/kcbs-fourth-position.json` and compare the output with the checked-in receipt.
