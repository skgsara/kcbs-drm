# Adaptive excitation filter in primary EVS ACELP

The 13.2 kb/s primary EVS SWB/TBE GENERIC and VOICED layouts carry one filter selector per 5 ms subframe. TS 26.443 `dec_gen_voic.c` calls `lp_filt_exc_dec()` after generating the adaptive excitation and before adding fixed-codebook innovation. In `lib_dec/lp_exc_d.c`, the 11.6 kb/s core reads one bit. Zero applies a centered three-tap FIR with coefficients 0.18, 0.64 and 0.18. One passes the adaptive excitation through unchanged. The filter has unit response at DC and amplitude 0.28 at the 6.4 kHz core Nyquist frequency. Applying it to audio requires the predicted excitation samples.

| Signalling octets | Subframe 0 | Subframe 1 | Subframe 2 | Subframe 3 | Typically direct |
| --- | ---: | ---: | ---: | ---: | --- |
| GENERIC `50..53`, `98..9b` | 64 | 105 | 149 | 190 | 0, 2, 3 |
| VOICED `58..5b` | 62 | 102 | 150 | 190 | 1, 2, 3 |

Positions are MSB-first, numbered from bit zero in each 33-octet EVS word. The reader checks the mode byte and each field byte independently against the transport evidence mask. It returns four signed selectors per word, with −1 for an unavailable observation. [Reader](../../../../scripts/evs_direct_adaptive_filter.py)

On the 84-second authored encoder input, all 4,868 selectors in the supported words matched the stock decoder, including all 3,651 available after applying the direct-octet projection. All 311,552 sampled excitation values matched the specified filter or pass-through operation. Low-pass filtering changed at least one sample on 3,452 subframes. The observer and independent stock decoder produced byte-identical PCM. [Execution receipt](results.json)

| IQ diversity projection | Low-pass | Full-band | Available 5 ms subframes |
| --- | ---: | ---: | ---: |
| 3,205 kHz | 5,170 | 4,040 | 9,210 |
| 6,140 kHz | 12,814 | 7,516 | 20,330 |

The receiver's acoustic-field CSV includes the four adaptive selectors and the nominal midpoint LSF index and 16 dimensionless interpolation weights. The midpoint index was available on 3,072 and 6,776 words respectively. All 53 earlier columns retain identical values across the 7,554 and 8,757 rows when compared with the previous exporter on the same projections. [Receiver regression](receiver.json) · [Midpoint stock verification](../lsf-visible/)

To reproduce the authored check and capture census, run from the repository root with the reference source, the independent EVS binaries and the two receiver projections in their recorded paths.

```sh
python scripts/test_evs_direct_adaptive_filter.py
python examples/dec01/direct-acoustics/acelp-observed-extra/verify.py /tmp/acelp-adaptive-filter.json
python examples/dec01/direct-acoustics/acelp-observed-extra/verify_receiver_csv.py /tmp/acelp-receiver.json
```
